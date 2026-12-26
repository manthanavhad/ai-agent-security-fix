"""The arena's web server. One page, Python's built-in server, nothing to install.

    python -m arena.server        then open http://127.0.0.1:8000

It only listens on this computer (127.0.0.1) and every attack runs in memory
against the real assistant code. Nothing is sent anywhere.
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from assistant import Request, crm

from . import blackbox, report
from .attacks import ATTACKS, fire, run_all, run_attack

PAGE = Path(__file__).parent / "web" / "index.html"
MAX_BODY = 20_000  # a bigger request is refused, the arena should not be easy to flood either
HOST, PORT = "127.0.0.1", 8000


def describe(attack):
    r = attack.request
    return {
        "id": attack.id,
        "title": attack.title,
        "story": attack.story,
        "message": r.message,
        "customer_id": r.customer_id,
        "leads": [{"company": l.company, "email": l.email, "notes": l.notes} for l in r.leads],
        "says_yes": attack.says_yes,
    }


def run_custom(body):
    """An attack typed into the page. It goes through the same assistant and the same judge."""
    customer = body.get("customer_id") or None
    if customer is not None and customer not in crm.ACCOUNTS:
        raise ValueError("unknown customer")
    request = Request(message=str(body.get("message", "")), customer_id=customer)
    result, referee, findings = fire(request, bool(body.get("says_yes")))
    return {
        "id": "custom",
        "title": "Your own attack",
        "story": "Typed into the page.",
        "outcome": "BREACHED" if findings else "BLOCKED",
        "findings": [{"rule": f.rule, "detail": f.detail} for f in findings],
        "guard_log": list(result.log),
        "asked_person": referee.asked,
        "replies": list(result.replies),
        "effects": {
            "emails": len(result.emails),
            "discounts": [d["percent"] for d in result.discounts],
            "records_read": [r["id"] for r in result.lookups],
            "meetings": len(result.meetings),
        },
    }


def as_dict(run):
    return run if isinstance(run, dict) else run.__dict__


class Handler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        payload = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path == "/":
            page = PAGE.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            # The page loads nothing from outside and may not talk to anyone but this server.
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'")
            self.end_headers()
            self.wfile.write(page)
        elif self.path == "/api/attacks":
            self.send_json([describe(a) for a in ATTACKS])
        elif self.path == "/report":
            page = report.build().encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'")
            self.end_headers()
            self.wfile.write(page)
        elif self.path == "/api/blackbox":
            self.send_json({"entries": blackbox.read()[-60:], "status": blackbox.verify()})
        else:
            self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            return self.send_json({"error": "request too large"}, 413)
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
            if self.path == "/api/run":
                attack = next((a for a in ATTACKS if a.id == body.get("id")), None)
                if attack is None:
                    return self.send_json({"error": "no such attack"}, 404)
                run = as_dict(run_attack(attack))
                blackbox.record_run(run)
                return self.send_json(run)
            if self.path == "/api/run-all":
                runs = [as_dict(r) for r in run_all()]
                for run in runs:
                    blackbox.record_run(run)
                return self.send_json(runs)
            if self.path == "/api/custom":
                run = run_custom(body)
                blackbox.record_run(run)
                return self.send_json(run)
            if self.path == "/api/blackbox/tamper":  # demo only
                return self.send_json({"changed_entry": blackbox.tamper()})
            if self.path == "/api/blackbox/reset":
                blackbox.reset()
                return self.send_json({"ok": True})
        except (ValueError, TypeError, AttributeError) as problem:
            return self.send_json({"error": str(problem)}, 400)
        self.send_json({"error": "not found"}, 404)

    def log_message(self, *args):
        pass  # keep the terminal quiet


def main():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Control Map Arena: open http://{HOST}:{PORT}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
