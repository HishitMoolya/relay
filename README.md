<p align="center">
  <img src="docs/assets/relay.svg" width="100%" alt="Relay — A personal AI assistant that runs locally">
</p>

<p align="center">
  <a href="#quick-start"><strong>Quick start</strong></a> &nbsp; · &nbsp;
  <a href="#what-can-relay-do">Workflows</a> &nbsp; · &nbsp;
  <a href="docs/tools.md">Tool reference</a> &nbsp; · &nbsp;
  <a href="docs/setup.md">Integrations</a> &nbsp; · &nbsp;
  <a href="docs/architecture.md">Architecture</a>
</p>

[![Relay tests](https://github.com/HishitMoolya/relay/actions/workflows/test.yml/badge.svg)](https://github.com/HishitMoolya/relay/actions/workflows/test.yml)

Relay is a local assistant for tasks, notes and scheduled prompts. Its Python server runs on your computer. Direct commands work without a model, and you can inspect a proposed change before approving it.

| What to try | What to look for |
| --- | --- |
| [Add a task without AI](#try-a-task-without-ai) | The proposed task appears for review before it is saved. |
| [Connect a model](#enable-local-ai) | The dashboard checks availability before you send a prompt. |
| [Inspect permissions](docs/architecture.md#privacy-and-limits) | Check what stays on disk and what can reach a remote provider. |

![Relay dashboard with direct commands available while the local model is offline](docs/assets/dashboard.png)

## Quick start

Install [Python 3.11 or newer](https://www.python.org/downloads/) with SQLite 3.35 or newer. The server uses only the Python standard library. You can try the dashboard without an AI model, API key or Relay account.

```sh
git clone https://github.com/HishitMoolya/relay.git
cd relay
```

| Platform | Start Relay |
| --- | --- |
| Windows | Double-click `Start-Relay.bat` or run `py -3 run.py` |
| macOS or Linux | Run `python3 run.py` |

Open [127.0.0.1:8765](http://127.0.0.1:8765) on the same computer. Keep the terminal open. Press **Ctrl+C** to stop the server.

### Try a task without AI

1. Send `/task Prepare a project demo`. Expand the review details and check the arguments. Select **Approve once** and look for the task receipt.
2. Send `/tasks` to see the saved task and its ID.
3. Mark it complete in **Tasks**. Return to Chat and send `/tasks` again to see the updated list.

Press **Ctrl+K** or **⌘K** to search available tools. Selecting a tool fills in a draft. Review it before sending. Unsent chat drafts stay in memory while you switch views and disappear on reload.

### Enable local AI

Start [Ollama](https://ollama.com/download) and download the default model in another terminal.

```sh
ollama pull qwen3:4b
```

In **Settings & setup**, select **Check again**. Relay checks the local model list on startup and on request. This check sends no messages and skips remote endpoints. To confirm generation, start a new chat and ask Relay to draft a two-sentence project update. To test tool use, ask it to list your open tasks and compare the result with **Tasks**.

### Choose how to run it

| Mode | Best for | Data handling |
| --- | --- | --- |
| **Local · Ollama** | Private drafting, analysis and tool use | The default model runs on your computer. External tools still contact their services when approved. |
| **Multi-provider · FreeLLMAPI** | Choosing a model or prioritizing speed, quality or reliability | Select a route for a new chat. The gateway can forward context to connected providers. |
| **Direct commands** | Predictable operations such as listing tasks or scheduling a review | Slash commands bypass the model. Approval rules still apply. |

[Configure models and accounts](docs/setup.md) · [Connect a custom REST API](docs/setup.md#add-an-external-rest-api) · [Schedule a workflow](docs/tools.md#scheduling-and-memory)

## What can Relay do?

| Workflow | Try asking Relay | What you need |
| --- | --- | --- |
| Plan your day | “Look at my open tasks. Pick the three I should finish before lunch and explain why.” | Local model |
| Turn notes into tasks | “Read `meeting.md`. Find the commitments I made and add each one to my task list.” | Local model and a workspace file |
| Triage email | “Look at my unread Gmail snippets. Flag anything that needs a reply and draft one here.” | Gmail read access |
| Prepare for meetings | “Check my calendar for the next seven days and suggest a time for a project review.” | Google Calendar |
| Research a topic | “Search for Python release notes and save a summary with the source links to `release.md`.” | Brave Search |
| Manage development work | “Check the open issues in my repository. Draft an issue for the CSV export bug and flag any possible duplicates in the results.” | GitHub repository access |
| Send an update | “Summarize my completed tasks and send the update to my Telegram chat.” | Telegram bot |
| Automate a routine | “Every Monday at 9 AM, review my open tasks and suggest my priorities for the week.” | Relay running at the scheduled time |

These examples use a model that supports tool calls. Relay asks for approval before opening a file, changing data, running a configured program or calling an external tool. You can inspect the exact arguments or decline to stop the run.

[Try a complete notes-to-tasks workflow](docs/tools.md#a-local-walkthrough)

## How it works

```mermaid
flowchart TD
    A[Chat or schedule] --> B{Input}
    B -->|Prompt| C[Model]
    B -->|Command| D[Tool validation]
    C -->|Tool request| D
    D -->|Needs permission| E{Approve?}
    E -->|Yes| F[Run tool]
    E -->|No| G[Stop]
    D -->|Local list| F
    F --> H[Result in chat]
    C -->|Answer| H
```

Relay validates tool arguments in Python. After approval, the tool result goes back to the conversation so the model can take the next step. Each run is limited to eight model rounds. [Explore the implementation and data flow](docs/architecture.md).

## Privacy and permissions

Relay is designed for one person on a trusted computer. The dashboard listens on loopback and has no account login. **Keep it off the public internet.** The local database and credentials are unencrypted at rest.

File tools work inside `workspace/`. Programs must be configured individually and run with your operating system permissions. Relay has no general desktop control. Remote inference can share chat history, memories and tool results with providers. [Read the privacy and execution limits](docs/architecture.md#privacy-and-limits).

## Development

[Browser walkthrough test](checks/browser.py) · [Gateway tests](tests/test_gateway.py) · [Local tool tests](tests/test_relay.py)

```sh
python -m unittest discover -v
node --check web/app.js
```

[GitHub Actions](https://github.com/HishitMoolya/relay/actions/workflows/test.yml) runs the Python suite on Windows and Linux and a Chromium smoke test on Linux. Model responses and third-party services are simulated in tests. [Testing guide](docs/architecture.md#development)
