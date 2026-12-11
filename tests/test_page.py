"""The page's rendering, checked without a browser: the built page's own script is run by Node, and a test reads
the HTML it returns for a route. Skipped when Node is not installed; the page needs no Node to be built or opened."""
import html as html_module
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests.helpers import AS_OF, ROOT, exported_store  # noqa: E402

from aso.dashboard import site  # noqa: E402

NODE = shutil.which("node")
# JavaScript run before a render, to see the page on data the sample does not have.
EMPTY = "(payload.weeks = [], payload.snapshots = [], 0)"
GAPS = ("(payload.weeks.forEach(function (w) { ['lifecycle', 'money', 'ads', 'in_app'].forEach(function (f) { "
        "w.families[f] = { unavailable: { code: 'no_source', reason: 'The ' + f + ' series is not stored.' } }; }); }), "
        "payload.snapshots.forEach(function (s) { delete s.families.subscriptions; delete s.families.ratings; }), 0)")


def text_of(markup: str) -> str:
    """What a reader sees: tags dropped, entities decoded, whitespace collapsed."""
    return " ".join(html_module.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


@unittest.skipUnless(NODE, "node is not installed; the page's rendering is not checked here")
class PageCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import contextlib
        import io
        cls.tmp = tempfile.TemporaryDirectory()
        store = exported_store(cls.tmp.name)
        with contextlib.redirect_stdout(io.StringIO()):
            assert site.build(store / "data", Path(cls.tmp.name) / "public", "Tidepool") == 0
        cls.page = Path(cls.tmp.name) / "public" / "index.html"

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def js(self, expression: str) -> str:
        done = subprocess.run([NODE, str(ROOT / "tests" / "page_smoke.js"), str(self.page), expression],
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr[-600:])
        return done.stdout

    def render(self, route: str, today: str = AS_OF, first: str = "0") -> str:
        """The markup of a route; `first` is JavaScript run before it, to change the payload."""
        return self.js(f"({first}, ASO.render({route!r}, payload, {today!r}))")

    def read(self, route: str, today: str = AS_OF, first: str = "0") -> str:
        return text_of(self.render(route, today, first))

    def block(self, route: str, title: str, markup: str = None) -> str:
        """The markup of the block whose heading is `title`."""
        found = re.search(r'<section class="block[^"]*">\s*<h2>' + re.escape(title) + r"</h2>(.*?)</section>",
                          markup if markup is not None else self.render(route), re.S)
        self.assertIsNotNone(found, f"{route}: no block titled {title!r}")
        return found.group(1)


class ShippingOrder(unittest.TestCase):
    def test_the_page_and_the_report_order_what_is_not_shipped_alike(self):
        """The page reads only exported JSON, so the order lives on both sides: this keeps the two lists one."""
        from aso.ledger_report import SHIPS_FIRST
        js = (ROOT / "assets" / "dashboard" / "js" / "20-ledger.js").read_text(encoding="utf-8")
        found = re.search(r"ASO\.SHIPS = \[([^\]]*)\]", js)
        self.assertIsNotNone(found)
        self.assertEqual(tuple(re.findall(r'"([^"]+)"', found.group(1))), SHIPS_FIRST)
class Shell(PageCase):
    def test_escape(self):
        self.assertEqual(self.js("ASO.esc('<b>x</b> & \"y\"')"), "&lt;b&gt;x&lt;/b&gt; &amp; &quot;y&quot;")

    def test_series_of_a_flow(self):
        self.assertEqual(self.js("ASO.series(payload, 'store_funnel.impressions').map(function (e) { return e.value; })"),
                         "[1000,1200,1500]")
        self.assertEqual(self.js("ASO.series(payload, 'money.proceeds_usd').map(function (e) { return e.value; })"),
                         "[16.1,21,32.2]")
        self.assertEqual(self.js(f"({GAPS}, ASO.series(payload, 'money.proceeds_usd').map(function (e) {{ return e.unavailable.code; }}))"),
                         '["no_source","no_source","no_source"]')

    def test_series_of_a_stock_holds_only_the_days_it_was_read(self):
        self.assertEqual(self.js("ASO.series(payload, 'ranks.keys_read').map(function (e) { return e.id + ':' + e.value; })"),
                         '["2026-10-05:8","2026-10-19:8","2026-11-02:9","2026-11-09:2"]')
        self.assertEqual(self.js("ASO.series(payload, 'ratings.ratings_count').map(function (e) { return e.id + ':' + e.value; })"),
                         '["2026-11-03:10","2026-11-10:12"]')
        self.assertEqual(self.js(f"({EMPTY}, ASO.series(payload, 'ratings.ratings_count'))"), "[]")

    def test_the_navigation_marks_the_current_tab(self):
        nav = self.js("ASO.nav('#/keywords')")
        self.assertRegex(nav, r'<a href="#/keywords" aria-current="page">Keywords</a>')
        self.assertEqual(nav.count('aria-current="page"'), 1)
        self.assertEqual(re.findall(r">([^<]+)</a>", nav), ["Overview", "Ledger", "Notes", "Keywords", "Store funnel", "Money",
                                                          "Apple Ads", "In-app", "How data gets here"])
        self.assertIn('aria-current="page">Ledger</a>', self.js("ASO.nav('#/ledger?mark=worked')"))      # a filter does not leave the tab

    def test_an_unknown_route_says_so(self):
        self.assertIn("No such page", self.read("#/nope"))

    def test_numbers_are_formatted_by_unit(self):
        self.assertEqual(self.js("[ASO.fmt(1500, 'count'), ASO.fmt(0.444444, 'ratio'), ASO.fmt(-59.9, 'usd'), "
                                 "ASO.fmt(85.71, 'per_100'), ASO.fmt(4.5, 'stars'), ASO.fmt(12345.6, 'usd')]"),
                         '["1,500","44.4%","−$59.90","85.7","4.50","$12,345.60"]')


class Overview(PageCase):
    def test_sources_and_their_age(self):
        seen = self.read("#/")
        self.assertIn("Keyword ranks 2026-11-02 12 d", seen)     # the newest full sweep, not the 2-key read of 11-09
        self.assertIn("Store funnel 2026-11-10 4 d", seen)
        self.assertIn("Apple search popularity 2026-11-03 11 d", seen)
        self.assertNotIn('class="age stale"', self.render("#/"))       # no source is marked stale

    def test_what_the_store_holds_shows_its_day(self):
        seen = self.read("#/")
        for line in ("Subscriptions 2026-11-10 4 d", "Money 2026-11-10 4 d", "Apple Ads 2026-11-10 4 d"):
            self.assertIn(line, seen)

    def test_a_source_nothing_stores_says_so(self):
        seen = self.read("#/", first=EMPTY)
        for name in ("Keyword ranks", "Store funnel", "Install lifecycle", "Money", "Apple Ads", "In-app", "Subscriptions",
                     "Ratings and reviews", "Apple search popularity"):
            with self.subTest(source=name):
                self.assertIn(f"{name} Not stored yet", seen)

    def test_a_source_older_than_two_weeks_is_stale(self):
        seen = self.read("#/", "2026-12-01")
        self.assertIn("Keyword ranks 2026-11-02 29 d · stale", seen)
        self.assertIn("Store funnel 2026-11-10 21 d · stale", seen)

    def test_headline_tiles(self):
        seen = self.read("#/")
        self.assertIn("Hypotheses 8 4 judged · 2 due · 1 open · 1 not shipped", seen)
        self.assertIn("Keys in top 30 4 of 9 keys read · 2 in top 10 · sweep of 2026-11-02", seen)
        self.assertIn("First-time downloads 64 1,500 impressions · 4.3% download · week of 2026-11-02", seen)

    def test_headline_ranks_skip_a_partial_sweep(self):
        # the newest sweep (11-09) read 2 of 10 tracked keys; the headline stays on the last full one
        self.assertNotIn("sweep of 2026-11-09", self.read("#/"))

    def test_money_tiles(self):
        seen = self.read("#/")
        self.assertIn("MRR $16.00 read on 2026-11-10", seen)
        self.assertIn("Net cashflow $24.20 week of 2026-11-02", seen)

    def test_a_missing_figure_is_words_never_a_zero(self):
        markup = self.render("#/", first=EMPTY)
        for label in ("Keys in top 30", "First-time downloads", "MRR", "Net cashflow", "Deletions per 100 installs"):
            with self.subTest(tile=label):
                tile = re.search(r'<section class="tile">\s*<h3>' + re.escape(label) + r"</h3>(.*?)</section>", markup, re.S)
                self.assertIsNotNone(tile, label)
                self.assertIn("Not stored yet", text_of(tile.group(1)))
                self.assertIsNone(re.search(r"\b0\b", text_of(tile.group(1))))

    def test_a_figure_is_a_button_that_names_itself(self):
        markup = self.render("#/")
        self.assertRegex(markup, r'<button class="fig" data-fig="store_funnel.first_downloads" data-period="2026-11-02"[^>]*>64</button>')

    def test_ratings_and_charts_blocks(self):
        ratings = text_of(self.block("#/", "Ratings and reviews"))
        for line in ("Average rating 4.75", "Ratings 12", "Unanswered reviews 2", "Written reviews Nothing to measure"):
            self.assertIn(line, ratings)
        charts = text_of(self.block("#/", "Category charts"))
        self.assertIn("us Weather top-free #87", charts)
        self.assertIn("ua Weather top-free not in the chart", charts)
        self.assertIn("Ratings and reviews 2026-11-10 4 d", self.read("#/"))

    def test_blocks_of_a_store_that_read_neither_say_so(self):
        markup = self.render("#/", first=EMPTY)
        self.assertIn("Not stored yet", text_of(self.block("#/", "Category charts", markup)))
        self.assertNotIn('<button class="fig"', self.block("#/", "Ratings and reviews", markup))

    def test_the_charts_the_app_is_not_in_are_folded_and_the_sources_come_last(self):
        markup = self.render("#/")
        charts = self.block("#/", "Category charts", markup)
        self.assertRegex(charts, r"#87</span></span></li></ul><details><summary>1 chart with no position</summary>")
        self.assertLess(markup.index("Category charts"), markup.index("Sources and their age"))

    def test_a_chart_request_that_failed_is_not_a_chart_the_app_is_absent_from(self):
        fail = ("(payload.snapshots.forEach(function (s) { ((s.families.charts || {}).rows || []).forEach(function (r) { "
                "if (KEEP) { r.status = 'error'; r.position = null; } }); }), 0)")
        charts = text_of(self.block("#/", "Category charts", self.render("#/", first=fail.replace("KEEP", "true"))))
        self.assertIn("No chart could be read.", charts)                      # every request failed: nothing is known
        self.assertIn("2 requests failed", charts)
        self.assertNotIn("In none", charts)
        charts = text_of(self.block("#/", "Category charts", self.render("#/", first=fail.replace("KEEP", "r.market === 'us'"))))
        self.assertIn("In none of the 1 chart read.", charts)
        self.assertIn("1 chart with no position · 1 request failed", charts)

    def test_summary_blocks_link_to_their_tabs(self):
        markup = self.render("#/")
        for route in ("#/ledger", "#/keywords", "#/funnel"):
            self.assertIn(f'href="{route}"', markup)
        seen = text_of(markup)
        self.assertIn("2 due", seen)
        self.assertIn("H005", seen)


class Panel(PageCase):
    def test_a_ratio_shows_its_two_totals_its_definition_and_its_source(self):
        seen = text_of(self.js("ASO.panel(payload, 'store_funnel.page_cvr', '2026-11-02')"))
        # downloads made straight from the search results have no page view: on a real store this passed 100% for a
        # storefront, so the figure is named as a rate and its panel says it is not a share
        self.assertIn("Downloads per page view", seen)
        self.assertIn("can pass 100%", seen)
        self.assertNotIn("Page views that download", self.render("#/") + self.render("#/funnel"))
        self.assertIn("40.0%", seen)
        self.assertIn("64 of 160 (first-time downloads over product page views)", seen)
        self.assertIn("First-time downloads divided by product page views", seen)
        self.assertIn("asc-analytics", seen)
        self.assertIn("fetched 2026-11-10", seen)
        self.assertIn("Measured", seen)

    def test_a_missing_figure_shows_its_reason_and_code(self):
        seen = text_of(self.js(f"({GAPS}, ASO.panel(payload, 'money.proceeds_usd', '2026-11-02'))"))
        self.assertIn("Not stored yet", seen)
        self.assertIn("The money series is not stored.", seen)
        self.assertIn("no_source", seen)

    def test_a_split_by_storefront_is_listed(self):
        seen = text_of(self.js("ASO.panel(payload, 'store_funnel.impressions', '2026-11-02')"))
        self.assertIn("ua 600", seen)
        self.assertIn("us 900", seen)


class Ledger(PageCase):
    def card(self, title):
        return self.block("#/ledger", title)

    def test_judge_lists_what_is_due_oldest_first(self):
        seen = text_of(self.card("Judge"))
        self.assertIn("H005 ua tide phrases closed 11 d ago", seen)
        self.assertIn("C001 threads launch post closed 6 d ago", seen)
        self.assertLess(seen.index("H005"), seen.index("C001"))

    def test_decide_lists_the_queue_with_its_age(self):
        seen = text_of(self.card("Decide"))
        self.assertIn("Q001 needs a go — create the us penny flight queued 15 d ago", seen)
        self.assertIn("Q002 stage 1.0.1 metadata queued 2 d ago", seen)

    def test_next_is_the_ledgers_priority_order(self):
        rows = re.findall(r"<li>(.*?)</li>", self.card("Next by money at stake"), re.S)
        self.assertEqual(text_of(rows[0]), "us moon phase open hypothesis, not yet dominant #30 14.00")
        self.assertEqual(len(rows), 5)
        self.assertIn("tide tracker", text_of(rows[1]))                       # 11.25 comes second

    def test_what_is_in_flight_and_what_is_planned_are_rows_that_open_their_card(self):
        flying, planned = self.card("In flight"), self.card("Planned")
        self.assertEqual(re.findall(r'<button class="hyp short" data-hyp="([A-Z]\d+)">', flying), ["H006"])
        self.assertIn("H006 us surf forecast us keywords gain surf forecast ends 2026-11-26", text_of(flying))
        self.assertNotIn("d left", self.block("#/ledger", "In flight", self.render("#/ledger", "2026-12-03")))    # no count from the reader's clock
        self.assertEqual(re.findall(r'<button class="hyp short" data-hyp="([A-Z]\d+)">', planned), ["H007"])
        self.assertIn("1 written and not shipped H007 us paywall timing us paywall moves after the first chart draft", text_of(planned))

    def test_the_planned_ones_nearest_to_the_store_come_first_and_the_rest_are_a_link(self):
        first = ("(payload.hypotheses.hypotheses = ['draft', 'queued', 'idea', 'staged', 'draft', 'draft', 'draft', 'draft', 'draft', 'draft', "
                 "'draft', 'draft'].map(function (status, n) { return { id: 'H' + (100 + n), title: 't', change: null, markets: [], "
                 "state: 'not-shipped', status: status }; }), 0)")
        planned = self.block("#/ledger", "Planned", self.render("#/ledger", first=first))
        self.assertEqual(re.findall(r'data-hyp="(H\d+)"', planned)[:4], ["H103", "H101", "H100", "H104"])
        self.assertEqual(len(re.findall(r"data-hyp=", planned)), 10)
        self.assertIn('<a href="#/ledger?mark=not-shipped">All 12 not shipped</a>', planned)

    def test_one_square_per_hypothesis(self):
        markup = self.render("#/ledger")
        squares = re.findall(r'<button class="sq m-([a-z-]+)" data-hyp="([A-Z]\d+)" title="([^"]+)"></button>', markup)
        self.assertEqual(len(squares), 8)
        self.assertIn(("due", "H005", "H005 · due · ua tide phrases"), squares)          # the tooltip names the hypothesis
        self.assertIn(("worked", "H001", "H001 · worked · us tide tracker title"), squares)
        self.assertIn(("not-shipped", "H007", "H007 · not shipped · us paywall timing"), squares)

    def test_legend_counts(self):
        seen = text_of(self.render("#/ledger"))
        self.assertIn("1 worked 1 no-effect 1 adverse 1 withheld 2 due 1 open 1 not shipped", seen)
        self.assertIn("Of 4 judged, 1 worked.", seen)

    def test_what_worked_and_what_hurt_show_the_basket_and_no_typed_proof(self):
        self.assertEqual(text_of(self.card("What worked")), "H001 us tide tracker title 2 up · 0 down · 0 flat")
        self.assertEqual(text_of(self.card("What hurt")), "H003 us moon phase 0 up · 1 down · 0 flat")

    def test_timeline_has_one_bar_per_hypothesis_that_went_live(self):
        markup = self.render("#/ledger")
        bars = re.findall(r'<rect class="tl-bar m-([a-z-]+)"[^>]*><title>([^<]+)</title>', markup)
        self.assertEqual(len(bars), 7)                                        # H007 never shipped
        self.assertIn(("due", "H005 · due · 2026-10-20 → 2026-11-03"), bars)
        self.assertIn("today", text_of(markup))
        self.assertEqual(markup.count('<line class="tl-release"'), 1)           # the one release the store holds
        self.assertIn("1.0.0", text_of(markup))

    def test_due_card_shows_reads_queries_and_the_prediction(self):
        markup = self.render("#/ledger")
        card = re.search(r'<section class="block due-card" id="due-H005">(.*?)</section>', markup, re.S).group(1)
        seen = text_of(card)
        self.assertIn("H005 ua tide phrases", seen)
        self.assertIn("window closed 2026-11-03", seen)
        self.assertIn("1 read inside the window", seen)
        self.assertIn("приплив", seen)
        self.assertIn("графік припливів", seen)
        self.assertIn("Prediction", seen)
        self.assertEqual(card.count("<polyline"), 2)                           # one line per query of the basket
        self.assertIn("live 2026-10-20", seen)

    def test_due_card_of_a_channel_hypothesis_draws_no_rank_chart(self):
        markup = self.render("#/ledger")
        card = re.search(r'<section class="block due-card" id="due-C001">(.*?)</section>', markup, re.S).group(1)
        self.assertNotIn("<polyline", card)
        self.assertIn("not judged on rank", text_of(card))

    def test_text_from_a_hypothesis_file_is_escaped(self):
        markup = self.js("(payload.hypotheses.hypotheses.forEach(function (h) { h.title = '<b>x</b>'; h.prediction = '<i>y</i>'; }), "
                         "ASO.render('#/ledger', payload, '2026-11-14'))")
        self.assertNotIn("<b>x</b>", markup)
        self.assertNotIn("<i>y</i>", markup)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", markup)


class HypothesisList(PageCase):
    def rows(self, route="#/ledger"):
        return re.findall(r'<button class="hyp" data-hyp="([A-Z]\d+)">', self.render(route))

    def card(self, ident, first="0"):
        return self.js(f"({first}, ASO.hypCard(payload, {ident!r}, '2026-11-14'))")

    def test_every_hypothesis_is_a_row_newest_first(self):
        self.assertEqual(self.rows(), ["H007", "H006", "H005", "H004", "H003", "H002", "C001", "H001"])

    def test_a_filter_keeps_one_verdict_or_state_and_the_tab(self):
        self.assertEqual(self.rows("#/ledger?mark=worked"), ["H001"])
        self.assertEqual(self.rows("#/ledger?mark=due"), ["H005", "C001"])
        markup = self.render("#/ledger?mark=due")
        self.assertRegex(markup, r'<a class="filter" href="#/ledger\?mark=due" aria-current="true">due <strong>2</strong></a>')
        self.assertIn('<a class="filter" href="#/ledger">all <strong>8</strong></a>', markup)
        self.assertIn("No hypothesis is nope.", self.read("#/ledger?mark=nope"))

    def test_a_verdict_written_in_full_is_a_filter_of_its_own_and_drawn_as_its_first_word(self):
        first = "(payload.hypotheses.hypotheses[0].verdict = 'withheld: no rank signal', payload.hypotheses.hypotheses[0].state = 'judged', 0)"
        markup = self.render("#/ledger", first=first)
        self.assertIn("withheld: no rank signal <strong>1</strong>", markup)
        self.assertIn('<li><span class="sq m-withheld"></span><strong>1</strong> withheld: no rank signal</li>', markup)   # the legend too
        self.assertEqual(self.js("ASO.markClass('withheld: no rank signal')"), "m-withheld")
        self.assertEqual(self.js("ASO.markClass('')"), "m-judged")
        self.assertEqual(self.js("ASO.markClass('Worked')"), "m-worked")
        self.assertEqual(self.js("ASO.markClass('superseded')"), "m-judged")      # a word with no style is drawn, never a gap

    def test_a_store_with_no_hypothesis_says_so(self):
        self.assertIn("No hypothesis is written yet.", self.read("#/ledger", first="(payload.hypotheses.hypotheses = [], 0)"))

    def test_the_card_names_the_dialog_it_opens_in(self):
        self.assertIn('<h2 id="figure-title">', self.card("H001"))
        self.assertIn('<h2 id="figure-title">', self.card("H999"))

    def test_the_card_of_a_judged_hypothesis_gives_what_was_said_read_and_concluded(self):
        seen = text_of(self.card("H001"))
        for words in ("H001 us tide tracker title worked", "live 2026-10-06 · 21-day window to 2026-10-27", "signal: rank",
                      "Change us title leads with tide tracker", "Mechanism Invented for the sample store.",
                      "Queries tide tracker · tide times", "Prediction", "Kill criterion", "Verdict reasoning · 2026-10-28",
                      "Judged 2026-10-28: `worked`."):
            self.assertIn(words, seen)
        self.assertNotIn("not part of the reasoning", seen)                  # the amendment below it is another section

    def test_reasoning_keeps_its_paragraphs_joins_wrapped_lines_and_keeps_list_lines_apart(self):
        markup = self.card("H001")
        self.assertIn("moved up in the us storefront inside the window, and nothing else in the listing changed.", markup)
        self.assertIn("<br>- us `tide times`: from #120 to #60.", markup)
        self.assertEqual(self.js("ASO.prose('a\\nb\\n\\n- c\\n- d <i>')"), "<p>a b</p><p>- c<br>- d &lt;i&gt;</p>")

    def test_a_judged_hypothesis_with_no_reasoning_says_its_file_holds_none(self):
        self.assertIn('its file holds no "Verdict reasoning" section', text_of(self.card("H002")))

    def test_a_hypothesis_that_never_shipped_says_so_and_draws_no_chart(self):
        card = self.card("H007")
        self.assertRegex(text_of(card), r"never went live · \d+-day window")
        self.assertNotIn("<polyline", card)
        self.assertNotIn("holds no", text_of(card))                          # only a judged one is owed its reasoning

    def test_the_card_of_a_due_hypothesis_draws_its_reads(self):
        card = self.card("H005")
        self.assertIn("1 read inside the window", text_of(card))
        self.assertEqual(card.count("<polyline"), 2)

    def test_the_card_of_a_channel_hypothesis_draws_no_rank_chart(self):
        card = self.card("C001")
        self.assertNotIn("<polyline", card)
        self.assertIn("signal: channel", text_of(card))
        self.assertIn("Its evidence is in the channel figures of its window.", text_of(card))

    def test_an_unknown_hypothesis_says_so(self):
        self.assertIn("No such hypothesis", self.card("H999"))

    def test_text_from_the_files_is_escaped_in_the_card(self):
        card = self.card("H001", "(payload.hypotheses.hypotheses.forEach(function (h) { h.reasoning = { date: '<b>', text: '<script>x</script>' }; "
                                "h.title = '<img src=x>'; }), 0)")
        for raw in ("<script>", "<img", "<b>"):
            self.assertNotIn(raw, card)
        self.assertIn("&lt;script&gt;x&lt;/script&gt;", card)

    def test_a_query_is_read_and_a_broken_one_is_no_filter(self):
        self.assertEqual(self.js("ASO.query('#/ledger?mark=withheld%3A%20x&a=1')"), '{"mark":"withheld: x","a":"1"}')
        self.assertEqual(self.js("ASO.query('#/ledger?mark=%E0%A4%A')"), "{}")
        self.assertEqual(self.js("ASO.query('#/ledger')"), "{}")


class Notes(PageCase):
    def test_the_newest_decisions_come_first_as_written(self):
        seen = self.read("#/notes")
        self.assertLess(seen.index("Stage the 1.0.1 keyword field"), seen.index("Judge H001 as worked"))
        self.assertLess(seen.index("Judge H001 as worked"), seen.index("The first window is 21 days"))
        self.assertIn("2026-11-12 Stage the 1.0.1 keyword field", seen)
        self.assertIn("**Decision**: record `worked`; keep the title.", seen)         # as written: no markdown is interpreted

    def test_the_latest_cycle_report_is_there_unchanged(self):
        markup = self.render("#/notes")
        self.assertIn("aso_cycle_2026-11-10.md</span> · 2026-11-10", markup)
        self.assertNotIn("aso_cycle_2026-10-27", markup)                     # the older report is not shown
        self.assertIn("| us | 5 | 2 |", re.search(r'<pre class="report">(.*?)</pre>', markup, re.S).group(1))

    def test_what_the_store_holds_no_notes_of_says_so(self):
        seen = self.read("#/notes", first="(payload.notes.decisions = [], payload.notes.report = null, 0)")
        self.assertIn("decisions.md holds no entry dated on or before the day exported.", seen)
        self.assertIn("No cycle report yet.", seen)

    def test_text_from_the_store_is_escaped(self):
        markup = self.render("#/notes", first="(payload.notes.decisions[0].text = '<img src=x onerror=alert(1)>', "
                                              "payload.notes.decisions[0].title = '<b>t</b>', payload.notes.report.text = '<script>y</script>', 0)")
        for raw in ("<img", "<b>t", "<script>"):
            self.assertNotIn(raw, markup)
        self.assertIn("&lt;script&gt;y&lt;/script&gt;", markup)

    def test_a_cut_text_says_so(self):
        seen = self.read("#/notes", first="(payload.notes.decisions[0].truncated = true, payload.notes.report.truncated = true, 0)")
        self.assertIn("Cut here; the rest is in decisions.md.", seen)
        self.assertIn("Cut here; the rest is in the file.", seen)


class Keywords(PageCase):
    def test_band_chart_draws_full_sweeps_only(self):
        markup = self.render("#/keywords")
        self.assertEqual(markup.count('<rect class="col-track"'), 3)
        seen = text_of(markup)
        for day in ("2026-10-05", "2026-10-19", "2026-11-02"):
            self.assertIn(day, seen)
        self.assertIn("1 sweep left out as partial: 2026-11-09 read 2 of 10 tracked keys.", seen)
        self.assertIn("the scale stops at 90%", seen)                         # the tallest column is 8 of 9 keys
        self.assertRegex(markup, r'<text class="tl-axis" x="36" y="14" text-anchor="end">90%</text>')

    def test_sweep_table_holds_the_bands_and_the_share(self):
        rows = [text_of(r) for r in re.findall(r'<tr class="sweep">(.*?)</tr>', self.render("#/keywords"), re.S)]
        self.assertEqual(rows, ["2026-11-02 9 2 2 3 1 44.4%", "2026-10-19 8 1 3 2 1 50.0%", "2026-10-05 8 1 1 3 1 25.0%"])

    def test_storefronts_of_the_newest_full_sweep(self):
        seen = text_of(self.render("#/keywords"))
        self.assertIn("ua 50.0% of 4 read", seen)
        self.assertIn("us 40.0% of 5 read", seen)

    def test_gains_and_losses_come_sorted(self):
        markup = self.render("#/keywords")
        gains = [text_of(r) for r in re.findall(r"<li>(.*?)</li>", re.search(r"<h2>Largest gains</h2>(.*?)</section>", markup, re.S).group(1), re.S)]
        losses = [text_of(r) for r in re.findall(r"<li>(.*?)</li>", re.search(r"<h2>Largest losses</h2>(.*?)</section>", markup, re.S).group(1), re.S)]
        self.assertEqual(gains[0], "us tide times #120 → #60 +60")
        self.assertEqual(gains[1], "us tide tracker #40 → #7 +33")
        self.assertEqual(losses, ["us moon phase #8 → #30 −22"])
        self.assertNotIn("tidepool", " ".join(gains + losses))                # brand keys are not movers
        self.assertIn("2 entered the ranking · 1 fell out of depth", text_of(markup))

    def test_coverage_block(self):
        seen = text_of(self.render("#/keywords"))
        for line in ("Keys with a comparable pair 8", "Unmeasurable keys 1", "Failed requests so far 2", "Observations 38"):
            self.assertIn(line, seen)

    def test_every_tracked_key_has_a_row(self):
        markup = self.render("#/keywords")
        self.assertIn("<details><summary>12 keys on 4 sweep dates</summary>", markup)       # folded: a store holds a thousand
        rows = re.findall(r'<tr class="key( is-brand)?">(.*?)</tr>', markup, re.S)
        self.assertEqual(len(rows), 12)
        self.assertEqual(len([r for r in rows if r[0]]), 2)
        by_key = {text_of(r[1]).split(" target ")[0]: text_of(r[1]) for r in rows}
        self.assertIn("beyond depth", by_key["us sea level"])
        self.assertIn("no results", by_key["ua фаза місяця"])
        self.assertIn("#7", by_key["us tide tracker"])
        self.assertIn("+33", by_key["us tide tracker"])
        self.assertIn("head 41", by_key["us tide times"])

    def test_a_store_with_no_sweep_says_so(self):
        markup = self.js("(payload.snapshots = [], payload.keys.keys = [], payload.keys.dates = [], "
                         "ASO.render('#/keywords', payload, '2026-11-14'))")
        self.assertIn("Not stored yet", text_of(markup))


class Tabs(PageCase):
    def test_funnel_shows_closed_weeks_newest_first(self):
        rows = [text_of(r) for r in re.findall(r'<tr class="period">(.*?)</tr>', self.block("#/funnel", "Closed weeks"), re.S)]
        self.assertEqual(rows, ["2026-11-02 1,500 160 64 10.7% 40.0% 4.3%", "2026-10-26 1,200 150 45 12.5% 30.0% 3.8%",
                                "2026-10-19 1,000 100 40 10.0% 40.0% 4.0%"])

    def test_funnel_by_storefront_of_the_newest_week(self):
        block = self.block("#/funnel", "By storefront")
        rows = [text_of(r) for r in re.findall(r'<tr class="split-row">(.*?)</tr>', block, re.S)]
        self.assertEqual(rows, ["us 900 100 40 11.1% 40.0% 4.4%", "ua 600 60 24 10.0% 40.0% 4.0%"])
        self.assertIn("week of 2026-11-02", text_of(block))

    def test_a_family_nothing_stores_says_why_and_shows_no_figure(self):
        cases = [("#/funnel", "Install lifecycle", "The lifecycle series is not stored."),
                 ("#/money", "Money by closed week", "The money series is not stored."),
                 ("#/money", "Subscriptions", "No data file holds a reading of it."),
                 ("#/ads", "Apple Ads by closed week", "The ads series is not stored."),
                 ("#/in-app", "In-app", "The in_app series is not stored.")]
        for route, title, reason in cases:
            with self.subTest(block=title):
                block = self.block(route, title, self.render(route, first=GAPS))
                self.assertIn("Not stored yet", text_of(block))
                self.assertIn(reason, text_of(block))
                self.assertNotIn('<button class="fig"', block)               # no value, so nothing that looks like one

    def rows(self, route, title, row_class):
        return [text_of(r) for r in re.findall(rf'<tr class="{row_class}">(.*?)</tr>', self.block(route, title), re.S)]

    def test_money_by_closed_week_and_by_storefront(self):
        self.assertEqual(self.rows("#/money", "Money by closed week", "period"),
                         ["2026-11-02 $32.20 $8.00 $24.20 6 5", "2026-10-26 $21.00 $8.50 $12.50 3 4", "2026-10-19 $16.10 $5.00 $11.10 3 4"])
        self.assertEqual(self.rows("#/money", "Money by closed week", "split-row"),
                         ["us $28.00 $6.00 $22.00 4 4", "ua $4.20 $2.00 $2.20 2 1"])

    def test_subscription_reads(self):
        self.assertEqual(self.rows("#/money", "Subscriptions", "period"),
                         ["2026-11-10 4 1 $16.00 $52.00 41 70", "2026-11-03 3 2 $12.50 $40.00 30 55"])
        self.assertIn("MRR $16.00", text_of(self.block("#/money", "Subscriptions")))

    def test_apple_ads_by_closed_week_and_by_campaign(self):
        self.assertEqual(self.rows("#/ads", "Apple Ads by closed week", "period")[0], "2026-11-02 $8.00 400 38 10 9.5% $0.80")
        self.assertEqual(self.rows("#/ads", "Apple Ads by closed week", "split-row"),
                         ["9001 $6.00 300 30 10 10.0% $0.60", "9002 $2.00 100 8 0 8.0% –"])

    def test_apple_insight_rows(self):
        self.assertIn("us tide tracker #2 31.0%–40.0%", text_of(self.block("#/ads", "Impression share")))
        demand = text_of(self.block("#/ads", "Apple search popularity"))
        self.assertIn("us WEATHER tide times 41", demand)
        self.assertIn("us WEATHER 500 terms listed, lowest score 38", demand)
        self.assertIn("ua Apple lists nothing here", demand)
        self.assertIn("measured 2026-10-25 → 2026-10-31", demand)

    def test_a_terms_popularity_is_drawn_over_the_weeks_the_data_holds(self):
        """Demand is stored for every week since the app's start; the list shows the newest week, and draws how each
        term's score moved across the weeks it was listed in."""
        earlier = ("(function () { [['2026-10-17', 33], ['2026-10-24', 36]].forEach(function (week) { payload.snapshots.push("
                   "{ period: { kind: 'snapshot', id: week[0] }, families: { demand: { source: 'asc-ads-insights', "
                   "fetched_at: '2026-11-14', rows: [{ market: 'us', genre: 'WEATHER', term: 'tide times', popularity_100: week[1] }], "
                   "cuts: [] } } }); }); payload.snapshots.sort(function (a, b) { return a.period.id < b.period.id ? -1 : 1; }); })()")
        alone = self.block("#/ads", "Apple search popularity")
        self.assertNotIn("<svg", alone)                                   # one week is a point, not a line
        drawn = self.block("#/ads", "Apple search popularity", self.render("#/ads", first=earlier))
        self.assertIn("us WEATHER tide times 41", text_of(drawn))         # still the newest week's score
        self.assertRegex(drawn, r'<svg class="spark"[^>]*aria-label="tide times in us: Apple search popularity over 3 weeks"')
        self.assertEqual(len(re.findall(r"<polyline", drawn)), 1)

    def test_subscriptions_show_once_a_read_is_stored(self):
        markup = self.js("(payload.snapshots.push({ period: { kind: 'snapshot', id: '2026-11-12' }, families: { subscriptions: "
                         "{ source: 'revenuecat', fetched_at: '2026-11-12', figures: { mrr_usd: { value: 15 }, "
                         "active_subscriptions: { value: 6 }, active_trials: { unavailable: { code: 'no_data', reason: 'x' } } } } } }), "
                         "ASO.render('#/money', payload, '2026-11-14'))")
        seen = text_of(self.block("#/money", "Subscriptions", markup))
        self.assertIn("MRR $15.00", seen)
        self.assertIn("Active subscriptions 6", seen)
        self.assertIn("Active trials Nothing to measure", seen)

    def test_in_app_groups_what_the_store_holds_by_section(self):
        markup = self.js("(payload.weeks[2].families.in_app = { source: 'bigquery', fetched_at: '2026-11-10', figures: { "
                         "'funnel.first_open': { value: 40 }, 'funnel.cleanup_reached': { value: 18 }, "
                         "'compression.video_ok': { value: 12 } } }, ASO.render('#/in-app', payload, '2026-11-14'))")
        self.assertIn("first open 40", text_of(self.block("#/in-app", "funnel", markup)))
        self.assertIn("cleanup reached 18", text_of(self.block("#/in-app", "funnel", markup)))
        self.assertIn("video ok 12", text_of(self.block("#/in-app", "compression", markup)))

    def test_in_app_tab_reads_the_stored_weeks_newest_first(self):
        funnel = self.block("#/in-app", "funnel")
        self.assertEqual(re.findall(r"<th>([^<]+)</th>", funnel), ["Metric", "2026-11-02", "2026-10-26", "2026-10-19"])
        self.assertIn("first open 40 30 28", text_of(funnel))
        self.assertIn("video completed share 75.0% 68.8% 80.0%", text_of(self.block("#/in-app", "compression")))
        self.assertIn("onboarding buyers share 12.0% 10.0% 6.3%", text_of(self.block("#/in-app", "monetization")))

    def test_how_names_the_steps_the_rules_and_the_codes(self):
        seen = self.read("#/how")
        for word in ("Collect", "Export", "Build", "Not stored yet", "no_source", "Nothing to measure", "no_data",
                     "Not set up", "not_configured", "Could not be fetched", "unreachable", "Approximation"):
            self.assertIn(word, seen)
        for word in ("The written parts", "Verdict reasoning", "Latest cycle report", "reports/*cycle*.md", "decisions.md"):
            self.assertIn(word, seen)

    def test_every_tab_of_the_navigation_renders(self):
        for route in ("#/", "#/ledger", "#/notes", "#/keywords", "#/funnel", "#/money", "#/ads", "#/in-app", "#/how"):
            with self.subTest(route=route):
                self.assertNotIn("No such page", self.read(route))


if __name__ == "__main__":
    unittest.main()
