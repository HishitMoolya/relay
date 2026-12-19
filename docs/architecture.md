# Architecture and development

[Relay](../README.md) · [Setup](setup.md) · [Tools](tools.md) · [Architecture](architecture.md)

## Request lifecycle

```mermaid
flowchart TD
    UI[Local browser] -->|Same-origin JSON| HTTP[Loopback Python server]
    HTTP --> Runner[Chat worker]
    Scheduler[Schedule worker] --> Runner
    Runner <-->|Default route| AI[Ollama or compatible model]
    Runner <-->|Selected route| Gateway[FreeLLMAPI]
    Gateway <--> Providers[Configured providers]
    Gateway -->|Tool requests| Registry[Tool validation]
    AI -->|Tool requests| Registry
    Runner -->|Slash command| Registry
    Registry -->|Local list operations| Tools[Tools]
    Registry -->|Sensitive reads, changes and network calls| Review[One-time approval]
    Review -->|Approved| Tools
    Review -->|Declined| Stop[Stop run]
    Tools -->|Result| Runner
    Runner <--> SQLite[(Chats, tasks, memory, jobs, approvals and audit)]
    Scheduler <--> SQLite
    Tools --> Workspace[Workspace files or configured programs]
    Tools --> APIs[External APIs]
```

- [relay/gateway.py](../relay/gateway.py) discovers available routes and forwards chat requests.
- [relay/server.py](../relay/server.py) serves three static assets and the dashboard API on loopback.
- [relay/agent.py](../relay/agent.py) handles conversation context, tool batches, one-time decisions, duplicate checks and the eight-round model limit.
- [relay/storage.py](../relay/storage.py) stores state and claims due jobs. [relay/tools.py](../relay/tools.py) registers capabilities and validates arguments.
- [relay/network.py](../relay/network.py) handles outbound JSON HTTP calls. [relay/config.py](../relay/config.py) loads trusted local settings.

## What happens when a tool needs approval?

1. The chat worker validates a proposed tool name and arguments against the registered schema.
2. For an action requiring permission, SQLite stores the pending request, the remaining calls and the conversation needed to resume.
3. The dashboard presents the arguments. A decision is bound to the conversation and a single-use approval ID.
4. Approval consumes the stored request and runs the tool. Declining ends the run. Restarting Relay cancels outstanding approvals.
5. The result appears in chat. Model-driven workflows can continue with the receipt, while a direct command ends after the tool returns.

**Failure handling.** Relay blocks identical calls within one run and limits a response to eight tool calls. A network timeout can leave the outcome of a remote action unknown. Check the destination before retrying.

## Privacy and limits

Use one Relay process per project directory on a trusted single-user computer. The dashboard checks browser origin and host. It has no account login. Local programs and other users on the machine may be able to access it. Do not expose it via a proxy, port forward or public network.

- The database and .env are plain text or unencrypted local files. Protect your account and backups. Never put secrets in chat. Review tool arguments, recipients and external destinations. Treat untrusted emails, documents and search results as possible sources of misleading instructions.
- Only top-level UTF-8 text, Markdown, JSON, CSV and log files in workspace/ are supported. Reads and displayed tool results are capped at 12,000 characters. New files cannot replace existing ones. Keep the workspace private.
- Declining stops a run. Restarting cancels pending approvals. Check the external service before retrying an interrupted or timed-out write. A model's prose alone is not evidence an operation succeeded. Check the tool receipt and Activity.
- The model can request only registered tools. There is no general desktop control or incoming messaging gateway. Configured programs run with your OS permissions and are not sandboxed.

## Development

Run `python -m unittest discover -v` and `node --check web/app.js`. The tests use temporary databases, a local simulated model and mocked integrations. No real accounts are needed. To run the optional UI smoke test, install Playwright in a separate virtual environment, run `python -m playwright install chromium` and then `python checks/browser.py`. The GitHub Actions workflow runs the core tests on Windows and Linux and the browser test on Linux.

Before committing, verify `git status` excludes .env, config.toml, data/ and workspace/. Use a fresh copy of the distributed source when publishing.
