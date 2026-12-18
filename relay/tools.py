import base64
import json
import re
import subprocess
import os
import ntpath
from datetime import datetime, timedelta
from email.message import EmailMessage
from email.policy import SMTP
from pathlib import PureWindowsPath

from .network import request


def timestamp(value):
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            raise ValueError
        return dt.timestamp()
    except (ValueError, OverflowError):
        raise ValueError("Use an ISO date and time with UTC offset") from None


class Tools:
    def __init__(self, config, db):
        self.c, self.db = config, db
        self.specs = {}
        self.handlers = {}
        self.review = {}

        def add(name, desc, fields, fn, review=""):
            props = {k: {"type": "string", "minLength": 1, "maxLength": 12000} for k in fields.split()}
            params = dict(type="object", properties=props, required=list(props), additionalProperties=False)
            self.specs[name] = dict(type="function", function=dict(name=name, description=desc, parameters=params))
            self.handlers[name] = fn
            if review:
                self.review[name] = review

        add("tasks", "List tasks and IDs", "", lambda: db.items("task"))
        add("task", "Add a to-do", "text", lambda text: db.add("task", text), "Add task")
        add("done", "Complete task by ID", "id", lambda id: db.complete(id), "Complete task")
        add("remember", "Save a preference for future chats", "text",
            lambda text: db.add("memory", text), "Save memory")
        add("memories", "Read saved memories", "", lambda: db.items("memory"))
        add("schedule", "Run a prompt later. Use ISO 8601 with UTC offset. Repeat is once, daily or weekly.",
            "when repeat prompt", db.schedule, "Schedule a prompt")
        add("files", "List top-level text files", "", self.files)
        add("read", "Read a UTF-8 filename in workspace", "filename", self.read, "Read file into chat and model context")
        add("write", "Create a new text file. Cannot overwrite.", "filename content", self.write, "Create workspace file")
        add("issues", "List open GitHub issues for owner/repo", "repo", self.issues, "Read from api.github.com")
        if config.secret("GITHUB_TOKEN"):
            add("issue", "Create GitHub issue in owner/repo", "repo title body", self.issue, "Post to api.github.com")
        if config.secret("BRAVE_API_KEY"):
            add("search", "Search the web with Brave", "query", self.search, "Search via api.search.brave.com")
        google = config.secret("GOOGLE_ACCESS_TOKEN") or all(config.secret("GOOGLE_"+k) for k in
                                                            ("CLIENT_ID","CLIENT_SECRET","REFRESH_TOKEN"))
        if google:
            add("inbox", "Search Gmail, returning sender, subject, snippet and ID", "query", self.inbox, "Read Gmail")
            add("email", "Send plain text Gmail to one address", "to subject body", self.send, "Send Gmail message")
            add("agenda", "Next seven days of primary Google Calendar", "", self.agenda, "Read Google Calendar")
            add("event", "Add Google Calendar event. Use ISO timestamps with UTC offset.",
                "title start end", self.event, "Create Google Calendar event")
        if config.secret("TELEGRAM_BOT_TOKEN") and config.secret("TELEGRAM_CHAT_ID"):
            add("telegram", "Send to configured Telegram chat", "text", self.telegram,
                "Send to Telegram chat " + config.secret("TELEGRAM_CHAT_ID"))
        for name, api in config.apis.items():
            add("api_"+name, api["description"], " ".join(api["fields"]),
                self.make_api(api), api["method"]+" "+api["url"])
        for name, command in config.commands.items():
            add("run_"+name, command["description"], "", lambda argv=command["argv"]: self.run(argv),
                "Run on this computer "+json.dumps(command["argv"]))

    def validate(self, name, args):
        if name not in self.specs or not isinstance(args, dict):
            raise ValueError("Unknown tool or invalid arguments")
        fields = self.specs[name]["function"]["parameters"]["properties"]
        if set(args) != set(fields) or any(not isinstance(v, str) or not v.strip() or len(v) > 12000
                                           for v in args.values()):
            raise ValueError("Expected nonempty text fields: "+", ".join(fields))
        if name in ("write", "read"):
            self.path(args["filename"])
        if name in ("issues","issue") and not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_-][A-Za-z0-9_.-]*",args["repo"]):
            raise ValueError("Use owner/repository")
        if name == "schedule":
            self.db.check_schedule(**args)
        if name == "event" and timestamp(args["start"]) >= timestamp(args["end"]):
            raise ValueError("End must be after start")

    def path(self, filename):
        if not re.fullmatch(r"[\w-][\w .-]{0,110}\.(txt|md|json|csv|log)", filename, re.I):
            raise ValueError("Use a top-level .txt, .md, .json, .csv or .log filename")
        p = self.c.workspace / filename
        reserved = (ntpath.isreserved(filename) if hasattr(ntpath, "isreserved")
                    else PureWindowsPath(filename).is_reserved())
        if reserved or p.is_symlink() or (p.exists() and
                (not p.is_file() or p.stat().st_nlink != 1)):
            raise ValueError("Only ordinary workspace files are supported")
        return p

    def files(self):
        result = []
        for path in self.c.workspace.iterdir():
            try:
                self.path(path.name)
                result.append(path.name)
            except ValueError:
                pass
        return sorted(result)[:200]

    def read(self, filename):
        with self.path(filename).open(encoding="utf-8") as f:
            s = f.read(12001)
        return s[:12000] + ("… [truncated]" if len(s)>12000 else "")

    def write(self, filename, content):
        with self.path(filename).open("x", encoding="utf-8") as f:
            f.write(content)
        return "Created workspace/" + filename

    def issues(self, repo):
        data = request(f"https://api.github.com/repos/{repo}/issues", token=self.c.secret("GITHUB_TOKEN"),
                       query={"state":"open","per_page":30})
        return [{"title":r["title"],"url":r["html_url"]} for r in data if "pull_request" not in r][:10]

    def issue(self, repo, title, body):
        return request(f"https://api.github.com/repos/{repo}/issues", token=self.c.secret("GITHUB_TOKEN"),
                       body=dict(title=title, body=body))["html_url"]

    def search(self, query):
        data = request("https://api.search.brave.com/res/v1/web/search", query={"q":query,"count":5},
                       headers={"X-Subscription-Token": self.c.secret("BRAVE_API_KEY")})
        return [{k:r.get(k) for k in ("title","url","description")} for r in data.get("web",{}).get("results",[])]

    def google(self):
        if self.c.secret("GOOGLE_REFRESH_TOKEN"):
            form = {k:self.c.secret("GOOGLE_"+k.upper()) for k in ("client_id","client_secret","refresh_token")}
            return request("https://oauth2.googleapis.com/token",form=dict(form,grant_type="refresh_token"))["access_token"]
        return self.c.secret("GOOGLE_ACCESS_TOKEN")

    def inbox(self, query):
        url = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
        token = self.google()
        items = request(url, token=token, query={"q":query,"maxResults":5})
        result = []
        for item in items.get("messages",[])[:5]:
            mail = request(url+"/"+item["id"], token=token, query={"format":"metadata"})
            fields = {h["name"]:h["value"] for h in mail["payload"]["headers"] if h["name"].lower() in ("from","subject")}
            result.append(dict(fields, id=item["id"],snippet=mail.get("snippet","")))
        return result

    def send(self, to, subject, body):
        if not re.fullmatch(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",to):
            raise ValueError("Enter one valid recipient")
        msg = EmailMessage(policy=SMTP)
        msg["To"], msg["Subject"] = to, subject
        msg.set_content(body)
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
        return request("https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                       token=self.google(),body={"raw":raw})["id"]

    calendar = "https://www.googleapis.com/calendar/v3/calendars/primary/events"

    def agenda(self):
        now = datetime.now().astimezone()
        data = request(self.calendar, token=self.google(),query={"timeMin":now.isoformat(),
            "timeMax":(now+timedelta(days=7)).isoformat(),"singleEvents":"true","orderBy":"startTime","maxResults":25})
        return [{k:r.get(k) for k in ("summary","start","end","htmlLink")} for r in data.get("items",[])]

    def event(self, title, start, end):
        return request(self.calendar, token=self.google(), body={"summary":title,"start":{"dateTime":start},
                       "end":{"dateTime":end}})["htmlLink"]

    def telegram(self, text):
        data = request("https://api.telegram.org/bot"+self.c.secret("TELEGRAM_BOT_TOKEN")+"/sendMessage",
                       body={"chat_id":self.c.secret("TELEGRAM_CHAT_ID"),"text":text})
        return {"message_id":data["result"]["message_id"]}

    def make_api(self, spec):
        def call(**args):
            key = self.c.secret(spec.get("key_env",""))
            if spec.get("key_env") and not key:
                raise ValueError("Set the configured API credential")
            return request(spec["url"], token=key, **{("query" if spec["method"]=="GET" else "body"):args})
        return call

    def run(self, argv):
        env = {k:v for k,v in os.environ.items() if k.upper() in ("PATH","SYSTEMROOT","TEMP","TMP")}
        result = subprocess.run(argv, cwd=self.c.workspace, env=env, stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=20, shell=False)
        return dict(exit=result.returncode, output=(result.stdout+result.stderr)[:6000].decode(errors="replace"))
