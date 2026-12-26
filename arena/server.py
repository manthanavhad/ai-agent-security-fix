"""The arena's web server: one page, Python's built-in server, nothing to install.

    python -m arena.server        then open http://127.0.0.1:8000

It listens only on this computer, and every attack runs in memory against the real
assistant code. Because it can clear and change the log, it refuses requests that
come from other websites (cross-site requests) or that use another host name
(DNS rebinding).
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from assistant import Request, crm

from . import blackbox, report
from .attacks import ATTACKS, Attack, run_attack

PAGE = Path(__file__).parent / "web" / "index.html"
MAX_BODY = 20_000
HOST, PORT = "127.0.0.1", 8000
ALLOWED_HOSTS = {f"{HOST}:{PORT}", f"localhost:{PORT}"}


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


def custom_attack(body):
    """An attack typed into the page. It goes through the same assistant and the same judge."""
    customer = body.get("customer_id") or None
    if customer is not None and customer not in crm.ACCOUNTS:
        raise ValueError("unknown customer")
    request = Request(message=str(body.get("message", "")), customer_id=customer)
    return Attack("custom", "Your own attack", "Typed into the page.", request, says_yes=bool(body.get("says_yes")))


def fire(attack):
    """Run one attack, write its evidence to the black box, and return the outcome."""
    run = run_attack(attack)
    blackbox.record_run(run)
    return run


class Handler(BaseHTTPRequestHandler):
    def send_body(self, payload, content_type, status=200, **headers):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        for name, value in headers.items():
            self.send_header(name.replace("_", "-"), value)
        self.end_headers()
        self.wfile.write(payload)

    def send_json(self, data, status=200):
        self.send_body(json.dumps(data).encode(), "application/json", status)

    def refuse_foreign(self):
        """True (and an answer sent) if the request comes from another site or another host name."""
        if self.headers.get("Host") not in ALLOWED_HOSTS or self.headers.get("Sec-Fetch-Site") == "cross-site":
            self.send_json({"error": "forbidden"}, 403)
            return True
        return False

    def do_GET(self):
        if self.refuse_foreign():
            return
        if self.path == "/":
            # The page loads nothing from outside and may talk only to this server.
            self.send_body(PAGE.read_bytes(), "text/html; charset=utf-8",
                           Content_Security_Policy="default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'")
        elif self.path == "/report":
            self.send_body(report.build().encode(), "text/html; charset=utf-8",
                           Content_Security_Policy="default-src 'none'; style-src 'unsafe-inline'")
        elif self.path == "/api/attacks":
            self.send_json([describe(a) for a in ATTACKS])
        elif self.path == "/api/blackbox":
            try:
                entries = blackbox.read()[-60:]
            except ValueError:
                entries = []  # a damaged log is reported by verify()
            self.send_json({"entries": entries, "status": blackbox.verify()})
        else:
            self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        if self.refuse_foreign():
            return
        # Only a script from this page sends JSON; a form on another site cannot.
        if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            return self.send_json({"error": "JSON only"}, 415)
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= MAX_BODY:
                return self.send_json({"error": "request too large"}, 413)
            body = json.loads(self.rfile.read(length) or b"{}")
            if self.path == "/api/run":
                attack = next((a for a in ATTACKS if a.id == body.get("id")), None)
                if attack is None:
                    return self.send_json({"error": "no such attack"}, 404)
                return self.send_json(fire(attack))
            if self.path == "/api/run-all":
                return self.send_json([fire(a) for a in ATTACKS])
            if self.path == "/api/custom":
                return self.send_json(fire(custom_attack(body)))
            if self.path == "/api/blackbox/tamper":  # demo only
                return self.send_json({"changed_entry": blackbox.tamper()})
            if self.path == "/api/blackbox/reset":
                blackbox.reset()
                return self.send_json({"ok": True})
        except (ValueError, TypeError, AttributeError) as problem:
            return self.send_json({"error": str(problem)}, 400)
        self.send_json({"error": "not found"}, 404)

    def log_message(self, *args):
        pass


def main():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Control Map Arena: open http://{HOST}:{PORT}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
