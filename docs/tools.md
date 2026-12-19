# Tool reference

[Relay](../README.md) · [Setup](setup.md) · [Tools](tools.md) · [Architecture](architecture.md)

Type `/help` to see what is available in your installation. The **Tools** button fills in a command template. A command with one argument takes plain text. A command with several arguments takes a JSON object. All argument values are strings.

## A local walkthrough

Send these messages one at a time. Review the requested actions in the dashboard. Pick a new filename if `handoff.md` already exists.

```text
/write {"filename":"handoff.md","content":"Friday review. I promised to send the revised estimate. Sam will check the drawings."}
/read handoff.md
/task Send the revised estimate before Friday
/tasks
```

With a tool-capable model, you can replace the last three commands with one request.

> Read handoff.md and identify only the commitments I made. Add those to my task list, then show me the updated list.

Expect a file-read approval and a separate task approval. Check the task list to confirm the result. The model decides how to interpret a natural-language request.

## Built-in commands

| Command | Result | Approval |
| --- | --- | --- |
| `/help` | List tools available in this installation | No |
| `/task Review the estimate` | Add a task | Yes |
| `/tasks` | List open and completed tasks with IDs | No |
| `/done 1` | Mark the task with ID 1 complete | Yes |
| `/remember Use metric units` | Save a preference for future chats | Yes |
| `/memories` | List saved preferences | No |
| `/files` | List up to 200 supported files | No |
| `/read handoff.md` | Read a text file into chat | Yes |
| `/write` | Create a file with `filename` and `content` | Yes |
| `/schedule` | Schedule a `prompt` with `when` and `repeat` | Yes |

The file tools accept top-level UTF-8 files in `workspace/` with the extensions `.txt`, `.md`, `.csv`, `.json` and `.log`. Writes create new files only. File reads and displayed results are capped at 12,000 characters. If a result is truncated, inspect the original before relying on a summary.

## Connected services

Each of these tools requires approval before it contacts a service. [Set up credentials and permissions](setup.md#connect-services) for the accounts you intend to use.

| Command | Inputs | Scope |
| --- | --- | --- |
| `/issues owner/repo` | Repository name | Open GitHub issues. Public repositories can be read without a token. |
| `/issue` | `repo`, `title`, `body` | Create one GitHub issue |
| `/search local inference` | Search query | Up to five Brave Search results with links |
| `/inbox is:unread` | Gmail search query | Sender, subject, snippet and ID for up to five messages |
| `/email` | `to`, `subject`, `body` | Send a plain-text email to one recipient |
| `/agenda` | None | Next seven days on your primary Google Calendar |
| `/event` | `title`, `start`, `end` | Create an event using ISO timestamps with UTC offsets |
| `/telegram Review complete` | Message | Send to the configured Telegram chat |

Before approving a send, check the destination and full message. To draft without sending, ask the model to write the draft in chat.

## Extend Relay

Define an HTTPS GET or POST endpoint in `config.toml` to add an `/api_<name>` command. You can also register a fixed program and argument list as `/run_<name>`. Restart Relay and check `/help` to confirm registration.

- [Add an external REST API](setup.md#add-an-external-rest-api)
- [Configure a local command](setup.md#fixed-local-commands)

## Scheduling and memory

Use the **Schedules** form or send a command like this one. Replace the example date with a future start time. Choose `once`, `daily` or `weekly`.

```text
/schedule {"when":"2030-01-07T09:00:00+05:30","repeat":"weekly","prompt":"/tasks"}
```

Under **Schedules**, enter a prompt or slash command and select a local start time. For an offline demonstration, schedule `/tasks` a minute ahead. Look for a new chat in the sidebar. Daily and weekly repeats use fixed 24-hour and 168-hour intervals, so the wall-clock hour can shift across daylight saving changes. The scheduler checks every five seconds while Relay is running. Missed intervals coalesce into one run on restart. A job is claimed before execution, so an interrupted run may be lost. Approval requests remain interactive.

Saved memories are explicit. The model receives up to 25 recent memories within 3,000 characters and a window of up to 16 conversation entries. Deleting a memory does not erase past chat text. Remove conversations separately. Activity retains tool names, statuses and timestamps.
