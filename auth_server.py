from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, urlencode
from colorama import Back, Style
import json
import random
import string
import time

HOST = "127.0.0.1"
PORT = 8000

codes = {}   # auth_code -> {client_id, issued_at}
tokens = {}  # access_token -> {client_id, issued_at, scope}



def random_string(n=24):
    return ''.join(random.choices(string.ascii_letters + string.digits, k=n))



def html_page(title, body_html):
    return f"""<!DOCTYPE html>
<html>
  <head><meta charset="utf-8"><title>{title}</title></head>
  <body style="font-family: sans-serif; line-height:1.45; max-width: 720px;">
    <h1>{title}</h1>
    {body_html}
    <hr/>
    <small>Auth Server @ http://{HOST}:{PORT}</small>
  </body>
</html>"""



class AuthHandler(BaseHTTPRequestHandler):
    server_version = "AuthServer/0.1"

    def _send(self, code=200, headers=None, body=b""):
        self.send_response(code)
        if headers:
            for k, v in headers.items():
                self.send_header(k, v)
        self.send_header("Connection", "close")
        self.end_headers()
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.wfile.write(body)

    def log_msg(self, *args):
        print("[AUTH]", *args, flush=True)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        self.log_msg(Back.GREEN + "GET" + Style.RESET_ALL, path, "query:", dict((k, v[0]) for k, v in query.items()))

        if path == "/":
            return self._send(200, {"Content-Type": "text/html"},
                              html_page("OAuth2 Auth/Token Server",
                                        "<p>Use <code>/authorize</code> to start, and <code>/token</code> to exchange a code.</p>"))

        # Step A: Authorization endpoint → shows Login page first
        if path == "/authorize":
            response_type = query.get("response_type", [""])[0]
            client_id = query.get("client_id", [""])[0]
            redirect_uri = query.get("redirect_uri", [""])[0]
            state = query.get("state", [""])[0]

            if response_type != "code":
                return self._send(400, body="Invalid response_type")

            if not client_id or not redirect_uri:
                return self._send(400, body="Missing client_id or redirect_uri")

            # Render a simple "login" page (fake)
            login_qs = urlencode({
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "state": state
            })
            body = f"""
            <ol>
              <li>Client redirected you here with <b>response_type=code</b>.</li>
              <li>Next, we simulate a login.</li>
            </ol>
            <form method="GET" action="/login">
              <input type="hidden" name="client_id" value="{client_id}">
              <input type="hidden" name="redirect_uri" value="{redirect_uri}">
              <input type="hidden" name="state" value="{state}">
              <button type="submit">Continue (Fake Login)</button>
            </form>
            """
            return self._send(200, {"Content-Type": "text/html"}, html_page("Login", body))

        # Step B: Fake login → shows consent page
        if path == "/login":
            client_id = query.get("client_id", [""])[0]
            redirect_uri = query.get("redirect_uri", [""])[0]
            state = query.get("state", [""])[0]
            consent_qs = urlencode({
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "state": state
            })
            body = f"""
            <p>Login successful (simulated).</p>
            <p>Next, consent:</p>
            <form method="GET" action="/consent">
              <input type="hidden" name="client_id" value="{client_id}">
              <input type="hidden" name="redirect_uri" value="{redirect_uri}">
              <input type="hidden" name="state" value="{state}">
              <button type="submit" name="decision" value="allow">Allow</button>
              <button type="submit" name="decision" value="deny">Deny</button>
            </form>
            """
            return self._send(200, {"Content-Type": "text/html"}, html_page("Consent", body))

        # Step C: Consent → issue code and redirect back (or error)
        if path == "/consent":
            decision = query.get("decision", ["deny"])[0]
            client_id = query.get("client_id", [""])[0]
            redirect_uri = query.get("redirect_uri", [""])[0]
            state = query.get("state", [""])[0]

            if decision != "allow":
                # redirect with error for realism
                location = f"{redirect_uri}?error=access_denied"
                if state:
                    location += f"&state={state}"
                self.log_msg(Back.RED + "Consent denied, redirect:" + Style.RESET_ALL, location)
                return self._send(302, {"Location": location})

            # Approved: issue authorization code
            auth_code = random_string()
            codes[auth_code] = {"client_id": client_id, "issued_at": time.time()}
            location = f"{redirect_uri}?code={auth_code}"
            if state:
                location += f"&state={state}"
            self.log_msg(Back.GREEN + "Consent allowed, redirect with code:" + Style.RESET_ALL, location)
            return self._send(302, {"Location": location})

        # Protected resource (for demo) - expects Bearer token
        if path == "/resource":
            # Expect header Authorization: Bearer <token>
            authz = self.headers.get("Authorization", "")
            parts = authz.split()
            if len(parts) == 2 and parts[0].lower() == "bearer":
                access_token = parts[1]
                info = tokens.get(access_token)
                if info:
                    payload = {
                        "subject": "demo-user",
                        "client_id": info["client_id"],
                        "issued_at": info["issued_at"],
                        "scope": info.get("scope", "demo.read"),
                        "message": "Here is protected data visible only with a valid access token."
                    }
                    return self._send(200, {"Content-Type": "application/json"}, json.dumps(payload))
            return self._send(401, {"Content-Type": "application/json"}, json.dumps({"error": "invalid_token"}))

        return self._send(404, body="Not found")

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/token":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length).decode("utf-8")
            params = parse_qs(body)
            self.log_msg(Back.YELLOW + "POST /token body:" + Style.RESET_ALL, dict((k, v[0]) for k, v in params.items()))

            grant_type = (params.get("grant_type", [""])[0] or "").strip()
            code_val   = (params.get("code", [""])[0] or "").strip()
            client_id  = (params.get("client_id", [""])[0] or "").strip()

            if grant_type != "authorization_code":
                return self._send(400, body="Invalid grant_type")

            if not code_val or code_val not in codes:
                return self._send(400, body="Invalid or missing code")

            if codes[code_val]["client_id"] != client_id:
                return self._send(400, body="Code does not belong to client_id")

            # Exchange code for token
            access_token = random_string()
            tokens[access_token] = {
                "client_id": client_id,
                "issued_at": time.time(),
                "scope": "demo.read"
            }
            del codes[code_val]

            resp = {
                "access_token": access_token,
                "token_type": "Bearer",
                "expires_in": 3600,
                "scope": "demo.read"
            }
            headers = {"Content-Type": "application/json"}
            return self._send(200, headers, json.dumps(resp))

        return self._send(404, body="Not found")



if __name__ == "__main__":
    httpd = HTTPServer((HOST, PORT), AuthHandler)
    httpd.timeout = 1
    
    print(f"Auth server running on http://{HOST}:{PORT}", flush=True)
    
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("Shutting down...")
        httpd.server_close()
        exit(0)
