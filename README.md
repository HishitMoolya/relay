# Relay

A personal assistant that runs on your computer. Ask it to plan a day, turn a meeting note into tasks, prepare a GitHub issue or schedule a weekly review. Relay keeps the conversation in SQLite and pauses before running an action that needs your permission.

The runtime uses Python 3.11+ and its standard library. The dashboard uses plain JavaScript, CSS and Canvas. No build step or paid API is required for local use.

## Start in a few minutes

1. Install [Python](https://www.python.org/downloads/) 3.11 or later. The bundled SQLite must be 3.35+.
2. For AI chat, install [Ollama](https://ollama.com/download), start it and download the default model.

   ```shell
   ollama pull qwen3:4b
   ```

3. Extract the project and open its folder. On Windows double-click **Start-Relay.bat** or run `py -3 run.py`. On macOS or Linux run `python3 run.py`.
4. Your browser opens [127.0.0.1:8765](http://127.0.0.1:8765). Keep the terminal open. Press Ctrl+C to stop Relay. To use another port, run `python run.py --port 8787`.

If Ollama is running as a background app, you can use it directly. For a manual start, run `ollama serve` in a separate terminal. If chat gives a 404, check `ollama list` and the model name. The default is a compact tool-capable model. A larger model can improve multi-step planning at the cost of memory and latency.

### First run without a model

Send the following messages one at a time. Approve the first request and check the new item in **Tasks**.

```text
/task Prepare a project demo
/tasks
/remember I prefer brief answers with source links.
/write {"filename":"brief.md","content":"Prepare a release checklist and demo script."}
/read brief.md
/help
```

The **Tools** picker lists every available command and fills in argument templates. Slash commands call tools directly. With a model running, try “Read brief.md, suggest three next steps, then add the most urgent one to my tasks.” Review the proposed filename and task before approving.

## FreeLLMAPI for multi-provider chat

[FreeLLMAPI](https://github.com/tashfeenahmed/freellmapi) runs separately. Use it for personal experimentation within your providers' terms and quotas. Relay needs one gateway key. No provider credentials are included.

1. Follow the [FreeLLMAPI install guide](https://github.com/tashfeenahmed/freellmapi/blob/main/docs/en/install/01-install.md) for desktop or Docker. Open its **Keys** page, connect at least one permitted provider and copy the **unified API key**. Use multiple providers if you want provider failover.
2. In the updated Relay folder run `py -3 connect_freellmapi.py` on Windows or `python3 connect_freellmapi.py` on macOS/Linux. The helper checks the catalog and saves the key in the ignored .env file. Enter it only at the hidden prompt. Alternatively set FREELLMAPI_KEY as an environment variable. The default API address is http://127.0.0.1:3001/v1. To change it, copy the [freellmapi] section from config.example.toml into config.toml and edit the base before running setup.
3. Restart Relay. Click the model name at the top, select a strategy or **Load ready models**, review the data-sharing notice and choose **Use for new chat**. You can use this option without running Ollama. The New chat button returns to your original default.
4. Send a short prompt such as “Give me one idea for a weekend project.” Look for a receipt showing the serving model, elapsed seconds and token count when reported. To test tool calls, choose a tool-capable route and ask “Add a task to review the README.” Check and approve the request. Slash commands bypass AI.

| Route | Use |
| --- | --- |
| Dashboard chain (auto) | Follow your chosen provider fallback order. |
| Balanced / Fast / Higher intelligence / Reliable / Budget | Ask the gateway to rank enabled models. These strategies can go outside your dashboard chain. Budget currently uses the balanced ranking. |
| Named profile | Use a profile created in FreeLLMAPI. |
| Ready model | Request an individual model. Models without advertised tool support run in chat-only mode. |

**Data boundary.** Even on localhost, FreeLLMAPI can send messages, saved memories, tool definitions and results to third-party providers. Disable providers you do not trust in FreeLLMAPI. Existing conversations keep their route. A selected gateway strategy may use different providers across rounds. Scheduled runs use the default [model] endpoint. The gateway is never an automatic fallback for local chats.

**Performance.** Relay requests ready models on demand, caches the list for 60 seconds and omits tool schemas in chat-only mode. It records routing details outside the prompt. The gateway manages upstream failover. Optionally set `fallback_local = true` to retry a transient gateway failure against your separate local [model] for the rest of that run. Relay does not repeat previously executed tools or retry access denials. The gateway may have processed an interrupted inference request. Compare response receipts for your own workload before deciding which mode is faster.

**Troubleshooting.** If no models appear, check provider keys, quotas and enabled models. The helper tests discovery only. A ready entry is not a guarantee of working inference. On a 401 or 403, check the unified key and restart Relay. The [API reference](https://github.com/tashfeenahmed/freellmapi/blob/main/docs/en/api/01-rest-api.md) covers routing and model availability.

## Choose a model

The default endpoint is [Ollama's OpenAI-compatible API](https://docs.ollama.com/api/openai-compatibility). To change it, copy `config.example.toml` to `config.toml` and edit the model section. Restart Relay after every configuration change. Use a Chat Completions provider that accepts function tools and tool results.

```toml
[model]
base = "https://api.openai.com/v1"
name = "gpt-4.1-mini"
key_env = "RELAY_MODEL_KEY"
```

Copy `.env.example` to `.env` and set RELAY_MODEL_KEY locally for that example. Use your provider's actual model ID. Remote endpoints require HTTPS. A remote provider receives prompts, recent chat context, memory, tool descriptions and tool results, and may charge for use. Switching to a remote provider can send previous local context. The model label identifies the configured endpoint and does not guarantee connectivity.

## Connect services

Add only credentials for services you want to use. System environment variables take precedence over the local .env file. Use one KEY=value per line. Restart the process. Open **Integrations** to check configuration and **Tools** to try a command. Credentials and permissions are validated by the service at request time.

| Service | Setup | What you can do |
| --- | --- | --- |
| [GitHub](https://docs.github.com/en/rest/issues/issues) | Public reads work without a key. Set GITHUB_TOKEN to a fine-grained token restricted to selected repositories, with Issues read or write as needed. | `/issues owner/repo` lists up to ten issues from the first thirty results. `/issue` creates an issue. |
| [Brave Search](https://brave.com/search/api/) | BRAVE_API_KEY | `/search Python release notes` returns up to five results with URLs. |
| [Telegram](https://core.telegram.org/bots/api) | TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID. Start the bot in the target chat first. | `/telegram My report is ready` sends to a fixed chat. Outbound only. |
| Gmail | Google setup below | `/inbox is:unread` returns up to five snippets. `/email` sends a plain text message to one address. |
| Google Calendar | Google setup below | `/agenda` lists up to 25 events over seven days. `/event` adds an event to the primary calendar. |

### Google setup

1. In [Google Cloud Console](https://console.cloud.google.com/) create or choose a project. Enable Gmail API and/or Google Calendar API. Configure the OAuth consent screen and add yourself as a test user if applicable.
2. Create an OAuth client of type **Desktop app**. Enter GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env. Keep downloaded OAuth JSON outside this repository.
3. Run `python connect_google.py` on the computer running Relay. Choose permissions, sign in through Google and review the requested scopes. The helper uses [desktop OAuth with PKCE](https://developers.google.com/identity/protocols/oauth2/native-app) and writes a refresh token to .env.
4. Restart Relay. Google tools share credentials. A tool outside your granted scopes will fail. Reconnect if authorization expires. An existing short-lived GOOGLE_ACCESS_TOKEN also works when no refresh token is set.

### Add an external REST API

Define a fixed HTTPS endpoint in config.toml. Example for a [public dictionary API](https://api.datamuse.com/words?ml=cloud) that accepts a topic as a query parameter.

```toml
[api.related_words]
url = "https://api.datamuse.com/words"
method = "GET"
description = "Find words related to the topic in ml"
fields = ["ml"]
```

Restart, then send `/api_related_words cloud`. GET maps all fields to query parameters. POST maps them to a JSON object. Fields are required strings. For a bearer token set `key_env = "MY_API_TOKEN"` within that section and define the token in .env. Keep secrets out of URLs, arguments and descriptions. Only configure services you trust. JSON responses are limited to 2 MB. Redirects are refused.

### Fixed local commands

Enable named commands in config.toml using the example in config.example.toml. The full argument list is fixed by you. The model can request only the name, and you see the argument list before running it. Use absolute paths to trusted programs. Avoid shells, interpreters that execute workspace contents, and commands with large output. Commands run with your OS privileges in workspace/ with a reduced environment and a 20-second timeout. They are **not sandboxed**. No commands are configured by default.

## Scheduling and memory

Under **Schedules**, enter a prompt or slash command and select a local start time. For an offline demonstration, schedule `/tasks` a minute ahead. Look for a new chat in the sidebar. Daily and weekly repeats use fixed 24-hour and 168-hour intervals, so the wall-clock hour can shift across daylight saving changes. The scheduler checks every five seconds while Relay is running. Missed intervals coalesce into one run on restart. A job is claimed before execution, so an interrupted run may be lost. Approval requests remain interactive.

Saved memories are explicit. The model receives up to 25 recent memories within 3,000 characters and a window of up to 16 conversation entries. Deleting a memory does not erase past chat text. Remove conversations separately. Activity retains tool names, statuses and timestamps.

## Architecture

```mermaid
flowchart TD
    UI[Local browser] -->|Same-origin JSON| HTTP[Loopback Python server]
    HTTP --> Runner[Chat worker]
    Scheduler[Schedule worker] --> Runner
    Runner -->|Natural language| AI[Ollama or compatible model]
    Runner -->|Explicit new chat selection| Gateway[FreeLLMAPI]
    Gateway --> Providers[Configured providers]
    Providers --> Gateway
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

- `relay/server.py` serves three static assets and the dashboard API on loopback.
- `relay/agent.py` handles conversation context, tool batches, one-time decisions, duplicate checks and the eight-round model limit.
- `relay/storage.py` stores state and claims due jobs. `relay/tools.py` registers capabilities and validates arguments.
- `relay/network.py` handles outbound JSON HTTP calls. `relay/config.py` loads trusted local settings.

## Privacy and limits

Use one Relay process per project directory on a trusted single-user computer. The dashboard checks browser origin and host. It has no account login. Local programs and other users on the machine may be able to access it. Do not expose it via a proxy, port forward or public network.

- The database and .env are plain text or unencrypted local files. Protect your account and backups. Never put secrets in chat. Review tool arguments, recipients and external destinations. Treat untrusted emails, documents and search results as possible sources of misleading instructions.
- Only top-level UTF-8 text, Markdown, JSON, CSV and log files in workspace/ are supported. Reads and displayed tool results are capped at 12,000 characters. New files cannot replace existing ones. Keep the workspace private.
- Declining stops a run. Restarting cancels pending approvals. Check the external service before retrying an interrupted or timed-out write. A model's prose alone is not evidence an operation succeeded. Check the tool receipt and Activity.
- This is an independent project inspired by local agent workflows. It has no unrestricted desktop control, inbound messaging gateway or OpenClaw plugin compatibility. Tools and model quality determine what it can accomplish.

## Development

Run `python -m unittest discover -v` and `node --check web/app.js`. The tests use temporary databases, a local simulated model and mocked integrations. No real accounts are needed. To run the optional UI smoke test, install Playwright in a separate virtual environment, run `python -m playwright install chromium` and then `python checks/browser.py`. The GitHub Actions workflow runs the core tests on Windows and Linux and the browser test on Linux.

Before committing, verify `git status` excludes .env, config.toml, data/ and workspace/. Use a fresh copy of the distributed source when publishing.
