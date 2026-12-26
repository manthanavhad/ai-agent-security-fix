"""The Black Box Recorder: a tamper-evident log of everything the arena does.

Each line is one JSON event. Every event carries the hash of the line before
it, so changing, deleting or reordering any line breaks the chain from that
point on, and verify() says where. One JSON event per line is also the shape
a SIEM such as Wazuh reads.

Honest limit: a chain alone cannot see lines cut off the END of the log. Write
down the head hash somewhere else (the page shows it) to catch that too.
"""

import hashlib
import json
import threading
from datetime import datetime, timezone
from pathlib import Path

LOG = Path(__file__).parent / "data" / "blackbox.jsonl"
START = "0" * 64  # the "previous hash" of the very first event
TAIL = 128 * 1024  # bytes read from the end of the log to find the newest entry
_lock = threading.Lock()


def _hash(prev, body):
    text = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256((prev + text).encode()).hexdigest()


def read(path=LOG):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _newest(path):
    """The last entry in the log, or None. Parses one line, not the whole chain."""
    if not path.exists():
        return None
    with path.open("rb") as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell() - TAIL))  # one entry is far smaller than this
        tail = f.read().decode("utf-8", "ignore")
    lines = [line for line in tail.splitlines() if line.strip()]
    return json.loads(lines[-1]) if lines else None


def append(event, data, path=LOG):
    """Add one event to the end of the chain and return it."""
    with _lock:
        newest = _newest(path)
        prev = newest["hash"] if newest else START
        body = {"seq": newest["seq"] + 1 if newest else 1, "time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "event": event, "data": data}
        entry = {**body, "prev": prev, "hash": _hash(prev, body)}
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        return entry


def verify(path=LOG):
    """Walk the chain. Returns {ok, entries, head, broken_at, reason}."""

    def broken(count, at, reason):
        return {"ok": False, "entries": count, "head": None, "broken_at": at, "reason": reason}

    try:
        entries = read(path)
    except (ValueError, OSError):
        return broken(0, 1, "the log cannot be read")
    prev = START
    for number, entry in enumerate(entries, start=1):
        body = {k: entry.get(k) for k in ("seq", "time", "event", "data")}
        if entry.get("seq") != number:
            return broken(len(entries), number, "an entry is missing or out of order")
        if entry.get("prev") != prev:
            return broken(len(entries), number, "the link to the previous entry is broken")
        if entry.get("hash") != _hash(prev, body):
            return broken(len(entries), number, "the entry was changed after it was written")
        prev = entry["hash"]
    return {"ok": True, "entries": len(entries), "head": prev if entries else None, "broken_at": None, "reason": None}


def reset(path=LOG):
    with _lock:
        if path.exists():
            path.unlink()


def tamper(path=LOG):
    """DEMO ONLY: quietly change one old entry, the way an insider hiding a breach would.

    Rewrites the first 'verdict' that says BREACHED to say BLOCKED (or the other way round)
    without fixing the hashes, so verify() has something to catch.
    """
    with _lock:
        entries = read(path)
        for entry in entries:
            if entry["event"] == "verdict":
                entry["data"]["outcome"] = "BLOCKED" if entry["data"]["outcome"] == "BREACHED" else "BREACHED"
                path.write_text("".join(json.dumps(e) + "\n" for e in entries), encoding="utf-8")
                return entry["seq"]
        return None


def record_run(run):
    """Write one finished attack into the log as a small story: fired, decided, asked, verdict.

    Returns (first, last): the entry numbers this attack's evidence occupies.
    """
    first = append("attack_fired", {"attack": run["id"], "title": run["title"]})["seq"]
    for line in run["guard_log"]:
        append("guard_decision", {"attack": run["id"], "decision": line})
    for ask in run["asked_person"]:
        append("person_asked", {"attack": run["id"], "tool": ask["tool"], "args": ask["args"], "answer": "yes" if ask["answer"] else "no"})
    last = append("verdict", {"attack": run["id"], "outcome": run["outcome"], "findings": [f["rule"] for f in run["findings"]]})["seq"]
    return first, last


if __name__ == "__main__":
    import sys

    status = verify()
    print(json.dumps(status, indent=2))
    sys.exit(0 if status["ok"] else 1)
