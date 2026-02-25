from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, urlencode
from colorama import Back, Style
import http.client
import json

HOST = "127.0.0.1"
PORT = 9000

CLIENT_ID = "demo-client"
AUTH_SERVER_HOST = "localhost"
AUTH_SERVER_PORT = 8000
REDIRECT_URI = f"http://{HOST}:{PORT}/callback"



def post_form(host, port, path, data):
    body = urlencode(data)
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Content-Length": str(len(body)),
        "Connection": "close"
    }
    conn = http.client.HTTPConnection(host, port, timeout=5)
    conn.request("POST", path, body=body, headers=headers)
    resp = conn.getresponse()
    content = resp.read().decode("utf-8")
    status = resp.status
    conn.close()
    return status, content



def get_with_bearer(host, port, path, token):
    headers = {"Authorization": f"Bearer {token}", "Connection": "close"}
    conn = http.client.HTTPConnection(host, port, timeout=5)
    conn.request("GET", path, body=None, headers=headers)
    resp = conn.getresponse()
    content = resp.read().decode("utf-8")
    status = resp.status
    conn.close()
    return status, content



def html_page(title, body_html):
    return f"""<!DOCTYPE html>
<html>
  <head><meta charset="utf-8"><title>{title}</title></head>
  <body style="font-family: sans-serif; line-height:1.45; max-width: 720px;">
    <h1>{title}</h1>
    {body_html}
    <hr/>
    <small>Client App @ http://{HOST}:{PORT}</small>
  </body>
</html>"""



class ClientHandler(BaseHTTPRequestHandler):
    server_version = "ClientApp/0.1"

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
        print("[CLIENT]", *args, flush=True)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        self.log_msg(Back.GREEN + "GET" + Style.RESET_ALL, path, "query:", dict((k, v[0]) for k, v in query.items()))

        if path == "/":
            html = html_page(
                "Demo OAuth2 Client",
                """
                <ol>
                  <li>Click the button below to start the Authorization Code flow.</li>
                  <li>You will see <b>Login</b> and <b>Consent</b> pages on the Auth Server.</li>
                  <li>You will be redirected back here with <code>?code=...</code>.</li>
                  <li>We will exchange the code for an access token and call a protected resource.</li>
                </ol>
                <p><a href="/login"><button>Login with OAuth Server</button></a></p>
                """
            )
            return self._send(200, {"Content-Type": "text/html"}, html)

        if path == "/login":
            # Redirect user to /authorize at the auth server with clear parameters
            qs = urlencode({
                "response_type": "code",
                "client_id": CLIENT_ID,
                "redirect_uri": REDIRECT_URI,
                "state": "xyz"
            })
            location = f"http://{AUTH_SERVER_HOST}:{AUTH_SERVER_PORT}/authorize?{qs}"
            self.log_msg(Back.MAGENTA + "Redirecting to" + Style.RESET_ALL, location)
            return self._send(302, {"Location": location})

        if path == "/callback":
            # Display received parameters
            code_val = query.get("code", [""])[0]
            state = query.get("state", [""])[0]
            error = query.get("error", [""])[0]

            if error:
                html = html_page(
                    "Authorization Error",
                    f"<p><b>Authorization failed:</b> {error}</p>"
                    f"<p><a href='/'>Go back</a></p>"
                )
                return self._send(200, {"Content-Type": "text/html"}, html)

            # Narrate: show code and then exchange
            parts = [f"<p>Received <code>code</code>: <b>{code_val}</b></p>",
                     f"<p>Received <code>state</code>: <b>{state}</b></p>",
                     "<hr/>",
                     "<h2>Exchanging code for access token...</h2>"]

            self.log_msg(Back.BLUE + "Callback received code:" + Style.RESET_ALL, code_val, Back.BLUE + "state:" + Style.RESET_ALL, state)

            status, content = post_form(
                AUTH_SERVER_HOST, AUTH_SERVER_PORT, "/token",
                {
                    "grant_type": "authorization_code",
                    "code": code_val,
                    "client_id": CLIENT_ID,
                    "redirect_uri": REDIRECT_URI
                }
            )
            self.log_msg(Back.YELLOW + "POST / Token endpoint response:" + Style.RESET_ALL, status, content)

            token_json = None
            try:
                token_json = json.loads(content)
                pretty_token = json.dumps(token_json, indent=2)
            except Exception:
                pretty_token = content

            parts.append("<h3>Token response</h3>")
            parts.append(f"<pre>{pretty_token}</pre>")

            # If token was received, call the protected resource
            if isinstance(token_json, dict) and "access_token" in token_json:
                token = token_json["access_token"]
                parts.append("<hr/>")
                parts.append("<h2>Calling Protected Resource with Bearer token...</h2>")
                r_status, r_content = get_with_bearer(
                    AUTH_SERVER_HOST, AUTH_SERVER_PORT, "/resource", token
                )
                try:
                    r_pretty = json.dumps(json.loads(r_content), indent=2)
                except Exception:
                    r_pretty = r_content
                self.log_msg(Back.CYAN + "Resource response:" + Style.RESET_ALL, r_status, r_content)
                parts.append(f"<h3>Resource response (status {r_status})</h3>")
                parts.append(f"<pre>{r_pretty}</pre>")
            else:
                parts.append("<p><b>Token exchange failed.</b></p>")

            html = html_page("OAuth2 Callback", "\n".join(parts))
            return self._send(200, {"Content-Type": "text/html"}, html)

        return self._send(404, body="Not found")



if __name__ == "__main__":
    httpd = HTTPServer((HOST, PORT), ClientHandler)
    httpd.timeout = 1

    print(f"Client app running on http://{HOST}:{PORT}", flush=True)
    
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("Shutting down...")
        httpd.server_close()
        exit(0)