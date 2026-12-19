# Models and integrations

[Relay](../README.md) · [Setup](setup.md) · [Tools](tools.md) · [Architecture](architecture.md)

## Local inference with Ollama

Follow the [quick start](../README.md#quick-start) first. The default model is `qwen3:4b` on `http://127.0.0.1:11434/v1`. No external provider key is required for this path.

| Symptom | What to check |
| --- | --- |
| Dashboard does not open | Check the terminal. If port 8765 is occupied, start Relay with `python run.py --port 8787`. |
| Model service is unreachable | Start the Ollama app or run `ollama serve` in a separate terminal. |
| The model returns HTTP 404 | Run `ollama list` and compare the model tag with your configuration. |
| A tool is missing | Open **Tools** and check **Integrations**. Restart Relay after editing credentials or configuration. |
| Chat works but no actions are proposed | Choose a model with tool support or use a [direct command](tools.md). |

## FreeLLMAPI for multi-provider chat

[FreeLLMAPI](https://github.com/tashfeenahmed/freellmapi) runs separately. Use it for personal experimentation within your providers' terms and quotas. Relay needs one gateway key. No provider credentials are included.

1. Follow the [FreeLLMAPI install guide](https://github.com/tashfeenahmed/freellmapi/blob/main/docs/en/install/01-install.md) for desktop or Docker. Open its **Keys** page, connect at least one permitted provider and copy the **unified API key**. Use multiple providers if you want provider failover.
2. In the Relay folder run `py -3 connect_freellmapi.py` on Windows or `python3 connect_freellmapi.py` on macOS/Linux. The helper checks the catalog and saves the key in the ignored `.env` file. Enter it only at the hidden prompt. Alternatively set FREELLMAPI_KEY as an environment variable. The default API address is `http://127.0.0.1:3001/v1`. To change it, copy the `[freellmapi]` section from config.example.toml into config.toml and edit the base before running setup.
3. Restart Relay. Click the model name at the top, select a strategy or **Load ready models**, review the data-sharing notice and choose **Use for new chat**. You can use this option without running Ollama. The New chat button returns to your original default.
4. Send a short prompt such as “Give me one idea for a weekend project.” Look for a receipt showing the serving model, elapsed seconds and token count when reported. To test tool calls, choose a tool-capable route and ask “Add a task to review the README.” Check and approve the request. Slash commands bypass AI.

| Route | Use |
| --- | --- |
| Dashboard chain (auto) | Follow your chosen provider fallback order. |
| Balanced / Fast / Higher intelligence / Reliable / Budget | Ask the gateway to rank enabled models. These strategies can go outside your dashboard chain. Budget currently uses the balanced ranking. |
| Named profile | Use a profile created in FreeLLMAPI. |
| Ready model | Request an individual model. Models without advertised tool support run in chat-only mode. |

**Data boundary.** Even on localhost, FreeLLMAPI can send messages, saved memories, tool definitions and results to third-party providers. Disable providers you do not trust in FreeLLMAPI. Existing conversations keep their route. A selected gateway strategy may use different providers across rounds. Scheduled runs use the default `[model]` endpoint. The gateway is never an automatic fallback for local chats.

**Performance.** Relay requests ready models on demand, caches the list for 60 seconds and omits tool schemas in chat-only mode. It records routing details outside the prompt. The gateway manages upstream failover. Optionally set `fallback_local = true` to retry a transient gateway failure against your separate local `[model]` for the rest of that run. Relay does not automatically retry tool execution or access denials. The duplicate check compares exact arguments during a run. The gateway may have processed an interrupted inference request. Compare response receipts for your own workload before deciding which mode is faster.

**Troubleshooting.** If no models appear, check provider keys, quotas and enabled models. The helper tests discovery only. A ready entry is not a guarantee of working inference. On a 401 or 403, check the unified key and restart Relay. The [API reference](https://github.com/tashfeenahmed/freellmapi/blob/main/docs/en/api/01-rest-api.md) covers routing and model availability.

## Configure a different default model

The default endpoint is [Ollama's OpenAI-compatible API](https://docs.ollama.com/api/openai-compatibility). To change it, copy `config.example.toml` to `config.toml` and edit the model section. Restart Relay after every configuration change. Use a Chat Completions provider that accepts function tools and tool results.

```toml
[model]
base = "https://api.openai.com/v1"
name = "gpt-4.1-mini"
key_env = "RELAY_MODEL_KEY"
```

Copy `.env.example` to `.env` and set `RELAY_MODEL_KEY` locally for that example. Use your provider's actual model ID. Remote endpoints require HTTPS. A remote provider receives prompts, recent chat context, memory, tool descriptions and tool results, and may charge for use. Switching to a remote provider can send previous local context. The model label identifies the configured endpoint and does not guarantee connectivity.

## Connect services

Copy [the environment template](../.env.example) to `.env` if that file does not already exist. For custom tools, copy [the configuration template](../config.example.toml) to `config.toml`. Preserve any existing credentials when making changes.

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
