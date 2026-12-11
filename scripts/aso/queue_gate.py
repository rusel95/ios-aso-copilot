"""The approval gate: an action that changes the outside world runs only against an entry of `queue.md`
whose exact command is the one about to run and which carries an `**Approved**:` line, and each entry runs once.
It proves that the entry exists, is exact and was marked approved; it cannot prove that a person wrote the mark.
Reads and appends inside the store only."""
import datetime as dt
import os
import re
import shlex
from pathlib import Path


def _entry_lines(store: Path, queue_id: str) -> list:
    """The lines of queue entry `queue_id`, heading excluded; empty when there is no such entry."""
    queue = store / "queue.md"
    if not re.fullmatch(r"Q\d+", queue_id or "") or not queue.is_file():
        return []
    entry, lines = None, []
    for line in queue.read_text(encoding="utf-8").splitlines():
        heading = re.match(r"###\s+(Q\d+)\b", line)
        if heading:
            entry = heading.group(1)
        elif entry == queue_id:
            lines.append(line)
    return lines


def queued_command(store: Path, queue_id: str):
    """The argv written on the **Command** line of queue entry `queue_id`, or None when there is no such entry."""
    for line in _entry_lines(store, queue_id):
        if line.startswith("**Command**:"):
            try:
                return shlex.split(line.split(":", 1)[1])
            except ValueError:
                return None
    return None


def approved(store: Path, queue_id: str) -> bool:
    """Whether entry `queue_id` has an `**Approved**:` line with something on it."""
    return any(line.startswith("**Approved**:") and line.split(":", 1)[1].strip() for line in _entry_lines(store, queue_id))


def executed(store: Path, queue_id: str) -> bool:
    log = store / "decisions.md"
    return log.is_file() and f"{queue_id} approved, executed" in log.read_text(encoding="utf-8")


def refusal(store: Path, queue_id, argv: list):
    """Why `argv` may not run now, or None when `queue_id` names an entry whose command is exactly `argv`."""
    if not queue_id:
        return "this action changes the outside world; pass --queue-id Qnnn naming an approved entry of queue.md"
    wanted = queued_command(store, queue_id)
    if wanted is None:
        return f"{queue_id} is not an entry of {store / 'queue.md'} with a **Command** line"
    if wanted != argv:
        return f"{queue_id} queues a different command than the one about to run: {shlex.join(wanted)}"
    if not approved(store, queue_id):
        return f"{queue_id} has no **Approved**: line; add it once the user has said yes to exactly this command"
    if executed(store, queue_id):
        return f"{queue_id} was executed already (see decisions.md); queue a new entry to run it again"
    if _claim(store, queue_id).exists():
        return (f"{queue_id} was claimed by an earlier run that did not finish ({_claim(store, queue_id)}); "
                "the reply may have been posted. Check the review in App Store Connect, then record it or delete the claim")
    return None


def _claim(store: Path, queue_id: str) -> Path:
    return store / ".claims" / queue_id


def claim(store: Path, queue_id: str) -> bool:
    """Take entry `queue_id` for this run, atomically: True for exactly one of any number of concurrent callers.
    The claim stays until `release` or until a person deletes it, so a run killed after the outside call
    cannot be repeated by the next one."""
    path = _claim(store, queue_id)
    path.parent.mkdir(exist_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return False
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(f"pid {os.getpid()} at {dt.datetime.now(dt.timezone.utc):%Y-%m-%dT%H:%M:%SZ}\n")
    return True


def release(store: Path, queue_id: str):
    """Give the entry back after the outside command is known not to have run or to have failed."""
    _claim(store, queue_id).unlink(missing_ok=True)


def record_execution(store: Path, queue_id: str, effect: str, today: dt.date = None):
    """Append the executed approval to decisions.md. The queue entry itself stays."""
    day = (today or dt.date.today()).isoformat()
    with (store / "decisions.md").open("a", encoding="utf-8") as fh:
        fh.write(f"\n## {day} — {queue_id} approved, executed\n**Evidence**: queue.md {queue_id}: {effect}\n"
                 f"**Supersedes**: none\n")
