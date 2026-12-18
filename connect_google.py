"""One-time Google desktop consent for Relay. Run from a private computer."""
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
import secrets
import time
import webbrowser
from urllib.parse import parse_qs, urlencode, urlsplit
from relay.config import Config
from relay.network import request


def authorize():
    cfg = Config()
    client = cfg.secret("GOOGLE_CLIENT_ID")
    secret = cfg.secret("GOOGLE_CLIENT_SECRET")
    if not client or not secret:
        raise SystemExit("Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env first.")
    choices = {"1":"gmail.readonly","2":"gmail.send","3":"calendar.events"}
    picked = input("Select permissions separated by spaces (1 read Gmail, 2 send Gmail, 3 calendar events): ").split()
    if not picked or any(k not in choices for k in picked):
        raise SystemExit("No valid selection")
    scope = " ".join("https://www.googleapis.com/auth/"+choices[k] for k in picked)
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    result = {}

    class Callback(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def do_GET(self):
            params = parse_qs(urlsplit(self.path).query)
            if params.get("state") != [state]:
                self.send_error(400)
                return
            result["code"] = params.get("code",[None])[0]
            self.send_response(200)
            self.send_header("Content-Type","text/plain")
            self.send_header("Cache-Control","no-store")
            self.end_headers()
            self.wfile.write(b"Return to the Relay terminal to check the result. You can close this tab.")

    with HTTPServer(("127.0.0.1",0),Callback) as server:
        redirect = f"http://127.0.0.1:{server.server_port}/"
        server.timeout = 1
        url = "https://accounts.google.com/o/oauth2/v2/auth?"+urlencode(dict(client_id=client,
            redirect_uri=redirect,response_type="code",scope=scope,state=state,access_type="offline",
            prompt="consent",code_challenge=challenge,code_challenge_method="S256"))
        if not webbrowser.open(url):
            print("Open the following URL on this computer:",url)
        deadline = time.monotonic()+180
        while not result and time.monotonic()<deadline:
            server.handle_request()
    if not result.get("code"):
        raise SystemExit("Consent declined or timed out")
    tokens = request("https://oauth2.googleapis.com/token",form=dict(client_id=client,client_secret=secret,
        code=result["code"],code_verifier=verifier,redirect_uri=redirect,grant_type="authorization_code"))
    if not tokens.get("refresh_token"):
        raise SystemExit("No refresh token returned. Review your Google OAuth configuration.")
    path = cfg.root/".env"
    lines = path.read_text("utf-8-sig").splitlines() if path.exists() else []
    lines = [line for line in lines if line.partition("=")[0].strip()!="GOOGLE_REFRESH_TOKEN"]
    lines.append("GOOGLE_REFRESH_TOKEN="+tokens["refresh_token"])
    temp = cfg.data/("oauth-"+secrets.token_hex(12))
    try:
        with temp.open("x",encoding="utf-8") as f:
            os.chmod(temp,0o600)
            f.write("\n".join(lines)+"\n")
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)
    print("Saved refresh token locally. Restart Relay. Only granted permissions will work.")


if __name__=="__main__":
    authorize()
