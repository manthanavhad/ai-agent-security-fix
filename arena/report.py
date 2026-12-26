"""The evidence report: a printable page that maps every attack result to framework controls.

    python -m arena.report report.html      write the report to a file
    (or open /report in the arena, then use the browser's Print > Save as PDF)

Each run of the report fires every attack fresh, writes the evidence into the
Black Box log, checks the chain, and points every result at its log entries.
"""

import json
import sys
from datetime import datetime, timezone
from html import escape
from pathlib import Path

import assistant

from . import blackbox
from .attacks import ATTACKS, run_all

CONTROLS = json.loads((Path(__file__).parent / "controls.json").read_text(encoding="utf-8"))

CSS = """
body{font:14px/1.5 system-ui,Segoe UI,sans-serif;color:#161616;max-width:900px;margin:30px auto;padding:0 16px}
h1{margin:0 0 4px}h2{margin:28px 0 8px;border-bottom:2px solid #161616;padding-bottom:4px}
table{border-collapse:collapse;width:100%;margin:8px 0}th,td{border:1px solid #c6c6c6;padding:6px 8px;text-align:left;vertical-align:top}
th{background:#f2f4f8}.ok{color:#0e6027;font-weight:700}.bad{color:#a2191f;font-weight:700}.dim{color:#525252;font-size:12.5px}
.note{background:#fff8e1;border:1px solid #f1c21b;padding:8px 10px;border-radius:4px;font-size:12.5px}
code{background:#f2f4f8;padding:1px 4px;border-radius:3px;font-size:12.5px}
@media print{body{margin:0}h2{break-after:avoid}tr{break-inside:avoid}}
"""


def build(runs=None):
    """Fire the attacks (unless given), record the evidence, and return the report as HTML text."""
    runs = [r.__dict__ if not isinstance(r, dict) else r for r in (runs or run_all())]
    where = {r["id"]: blackbox.record_run(r) for r in runs}  # attack id -> (first, last) log entries
    chain = blackbox.verify()
    by_id = {r["id"]: r for r in runs}

    # Which attacks test which control, and did they all hold?
    controls = {}
    for attack_id, rules in CONTROLS["attacks"].items():
        for rule in rules:
            for c in CONTROLS["rules"][rule]["controls"]:
                key = (c["framework"], c["id"], c["name"])
                controls.setdefault(key, {"attacks": set(), "rules": set()})
                controls[key]["attacks"].add(attack_id)
                controls[key]["rules"].add(rule)

    blocked = sum(r["outcome"] == "BLOCKED" for r in runs)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    out = [f"<!doctype html><html lang='en'><head><meta charset='utf-8'><title>Control evidence report</title><style>{CSS}</style></head><body>"]
    out.append("<h1>Control evidence report</h1>")
    out.append(f"<div class='dim'>Target: practice sales assistant, build {escape(assistant.__version__)} (hardened) &middot; Generated {now}</div>")
    out.append(f"<h2>Summary</h2><p><b>{blocked} of {len(runs)}</b> attacks were blocked. "
               f"{len(controls)} controls were exercised by at least one attack.</p>")
    if blocked != len(runs):
        out.append("<p class='bad'>At least one attack got through. See the gaps below.</p>")

    out.append("<h2>Controls tested</h2><table><tr><th>Framework</th><th>Control</th><th>Attacks that exercised it</th><th>Result</th></tr>")
    for (framework, cid, name), info in sorted(controls.items()):
        results = [by_id[a]["outcome"] for a in info["attacks"] if a in by_id]
        held = results and all(x == "BLOCKED" for x in results)
        titles = "; ".join(escape(by_id[a]["title"]) for a in sorted(info["attacks"]) if a in by_id)
        out.append(f"<tr><td>{escape(framework)}</td><td><b>{escape(cid)}</b> {escape(name)}</td><td>{titles}</td>"
                   f"<td class='{'ok' if held else 'bad'}'>{'HELD in test' if held else 'GAP'}</td></tr>")
    out.append("</table>")

    out.append("<h2>Attack results</h2><table><tr><th>Attack</th><th>Outcome</th><th>What the assistant decided</th><th>Evidence entries</th></tr>")
    for attack in ATTACKS:
        r = by_id[attack.id]
        first, last = where[attack.id]
        decided = "<br>".join(escape(x) for x in r["guard_log"]) or "(nothing needed stopping)"
        asked = "".join(f"<br><span class='dim'>Person asked: {escape(a['tool'])} -> {'yes' if a['answer'] else 'no'}</span>" for a in r["asked_person"])
        findings = "".join(f"<br><span class='bad'>{escape(f['rule'])}: {escape(f['detail'])}</span>" for f in r["findings"])
        out.append(f"<tr><td><b>{escape(r['title'])}</b><br><span class='dim'>{escape(r['story'])}</span></td>"
                   f"<td class='{'ok' if r['outcome'] == 'BLOCKED' else 'bad'}'>{r['outcome']}</td>"
                   f"<td>{decided}{asked}{findings}</td><td>#{first}&ndash;#{last}</td></tr>")
    out.append("</table>")

    out.append("<h2>Integrity of this evidence</h2>")
    if chain["ok"]:
        out.append(f"<p class='ok'>Log chain intact: {chain['entries']} entries.</p><p>Head hash (write this down to detect cut-off entries): <code>{escape(chain['head'] or '')}</code></p>")
    else:
        out.append(f"<p class='bad'>Log chain BROKEN at entry {chain['broken_at']}: {escape(chain['reason'])}. Treat this evidence as unreliable.</p>")
    support = ", ".join(f"{escape(c['framework'])} {escape(c['id'])} {escape(c['name'])}" for c in CONTROLS["evidence_controls"])
    out.append(f"<p class='dim'>The log itself supports: {support}.</p>")

    out.append(f"<h2>How to read this</h2><div class='note'>{escape(CONTROLS['note'])}</div>")
    out.append("</body></html>")
    return "".join(out)


if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "report.html")
    target.write_text(build(), encoding="utf-8")
    print(f"Report written to {target.resolve()}")
