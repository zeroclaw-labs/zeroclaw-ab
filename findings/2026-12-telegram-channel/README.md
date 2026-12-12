# Does the telegram plugin behave like the built-in Telegram channel, and what does it cost?

Measured 2026-12-12 on one Linux x86_64 machine, with no model and no Telegram account
involved: 38 scripted conversations, three rounds, against a stand-in Bot API on loopback.

## The question

ZeroClaw has a Telegram channel built into the binary. [zeroclaw-plugins PR #195] rewrites the
`telegram` channel plugin to do what that channel does and publishes it as 0.5.0. A plugin
runs as a WebAssembly component: the host calls it, it cannot wake the host, and every Bot API
request goes through the host's `wasi:http`.

Three things to find out:

- Does a conversation through the plugin look the same as one through the built-in channel:
  to the person in the chat, to the model, and to Telegram?
- What does the plugin cost in time, requests, connections, CPU and memory?
- How much of the time is the host's? [ZeroClaw #13284] proposes that the host poll
  a channel plugin when one of its HTTP requests is answered, instead of only on a timer.

## Setup

Three arms. The first two run the same binary, so they differ by the channel only. The third
runs the same plugin file on a host that differs by the listener change only.

| Arm | Host | Channel |
|---|---|---|
| `builtin` (baseline) | ZeroClaw master `096ad0d384` | the built-in Telegram channel |
| `plugin` | the same binary | `telegram` 0.5.0 from zeroclaw-plugins `0c556fe` |
| `plugin_early_poll` | master `096ad0d384` with the change proposed in [ZeroClaw #13284] | the same plugin file |

The hosts were built with
`cargo build --locked --profile ci --features plugins-wasm-cranelift --bin zeroclaw`, and the
plugin with `cargo build --locked --target wasm32-wasip2 --release` in `plugins/telegram`.

One spec, [`specs/telegram.toml`](specs/telegram.toml): every scenario, three rounds, no
added network delay ([how the benchmark works](../../README.md#channel-benchmark)). The
machine was idle: its 1-minute load average was 0.1 at the start and 0.2 at the end.

To rerun, put the two host binaries at `bin/zeroclaw-m096` and `bin/zeroclaw-pr` and the
plugin's `manifest.toml` and `telegram.wasm` in `bin/telegram/`, all at the root of this
repository, and run `./zcab.py channel findings/2026-12-telegram-channel/specs/telegram.toml`.
A session takes about 85 minutes.

## Results

### Parity

28 of the 38 conversations were identical to the built-in channel's in all three views, in
every round, on both plugin arms. The listener change did not alter any view.

The ten that differ come down to six differences:

| Conversations | Views that differ | What differs |
|---|---|---|
| `photo`, `document`, `album` | all three | How a received file is described to the model. For a photo the built-in channel passes the caption and the picture. Through the plugin the model also reads a line naming the attached file and a `[Photo]` line. For a document the built-in channel gives the model the path of the saved file; the plugin has no workspace, so it gives the file's name only. The scripted model echoes what it is shown, so the reply and the size of the `sendMessage` differ too. |
| `voice` | all three | With transcription off, the built-in channel drops a voice note without a word. The plugin downloads it, tells the model a voice message arrived, and the model answers. |
| `approval_timeout` | person, calls | When nobody answers an approval prompt, the plugin rewrites the prompt to "⏳ Approval timed out: calculator" and removes its buttons. The built-in channel leaves the prompt and its buttons in the chat. |
| `stream`, `stream_long` | calls | The built-in channel sends a typing indicator when the message arrives. With a draft message shown, the host never asks a plugin for one. |
| `blocked` | calls | After Telegram refuses the formatted reply with 403, the built-in channel sends it again without formatting and is refused again. The plugin does not retry a 403. |
| `topic` | calls | The built-in channel addresses the typing indicator to `chat_id=<chat>:<topic>`, which the stand-in refuses with 400 as the Bot API documentation implies. The plugin sends `chat_id` and `message_thread_id`, and it is accepted. |

Not counted as differences, and reported in their own sections of the
[report](reports/telegram.md):

- **Commands.** At start-up the built-in channel registers `/new`, `/clear`, `/stop`, `/model`,
  `/models`, `/config` and one command per tool. The plugin registers the first three.
- **The system prompt.** The host adds a block of Telegram instructions (formatting, file
  markers) for the built-in channel only, because it keys the block on the channel's name.
- **The context line.** The host names the channel `telegram` in one case and `plugin` in the
  other.
- **The acknowledgement.** The built-in channel picks an emoji at random, and the stand-in
  refused one of its picks (⚡️) with 400. The host's own flow, which a plugin gets, uses 👀.

### Time

Medians of three rounds. Times are measured at the stand-in, from the moment the update is
queued.

| | `builtin` | `plugin` | `plugin_early_poll` |
|---|---|---|---|
| First request a message causes (median of the scenarios) | 1 ms | 199 ms | 2 ms |
| Reply sent (median of the scenarios) | 103 ms | 305 ms | 104 ms |
| Reply to a private text (`text`) | 103 ms | 306 ms | 106 ms |
| Reply, median of twelve turns (`latency`) | 77 ms | 374 ms | 58 ms |
| Reply, slowest of twelve turns (`latency`) | 140 ms | 540 ms | 116 ms |
| Reply to a photo that is downloaded (`photo`) | 189 ms | 1,298 ms | 118 ms |
| Reply to a document that is downloaded (`document`) | 191 ms | 1,314 ms | 116 ms |
| Reply to an album of two photos (`album`) | 1,082 ms | 5,325 ms | 2,153 ms |
| Notice to a sender who is not allowed (`unknown_sender`) | 1 ms | 690 ms | 8 ms |
| Two people answered while the model takes 3 s (`slow_model`) | 3,854 ms | 4,006 ms | 3,863 ms |
| Start of the daemon to its first `getUpdates` | 96 ms | 790 ms | 793 ms |
| SIGTERM to exit | 564 ms | 564 ms | 564 ms |

The scripted model answers in about 100 ms, which is most of every reply time above.

### Requests, connections, CPU and memory

| | `builtin` | `plugin` | `plugin_early_poll` |
|---|---|---|---|
| Requests besides `getUpdates`, all scenarios | 267 | 227 | 227 |
| `getUpdates` requests, all scenarios | 94 | 69 | 69 |
| Connections opened, all scenarios | 134 | 296 | 296 |
| `getUpdates` per idle minute (`idle`) | 2 | 2 | 2 |
| Daemon CPU, all scenarios | 1,010 ms | 1,280 ms | 1,350 ms |
| Daemon CPU per idle minute (`idle`) | 80 ms | 80 ms | 60 ms |
| Daemon memory (median of the scenarios) | 68 MB | 92 MB | 93 MB |

### Failures

| | `builtin` | `plugin` | `plugin_early_poll` |
|---|---|---|---|
| Requests Telegram refused in 60 s with a revoked token (`revoked`) | 13 | 2 | 2 |
| Reply to a message sent after three 502 answers (`server_errors`) | 5,125 ms | 5,112 ms | 4,120 ms |
| Reply to a message sent after another consumer's three polls (`conflict`) | 35,269 ms | 36,380 ms | 35,508 ms |
| Bot API back after 20 s to the first `getUpdates` (`outage`) | 4,984 ms | 4,732 ms | 2,112 ms |
| Bot API back to `/health` reporting ok (`outage`) | 9,622 ms | 39,534 ms | 39,824 ms |

Full report: [`reports/telegram.md`](reports/telegram.md). Per-run figures:
[`results/telegram.json`](results/telegram.json).

## What the runs show

- **The plugin's conversations match the built-in channel's**, apart from the six differences
  above. None of them is a lost or duplicated message. Two are the plugin doing more (a voice
  note reaches the model, a timed-out prompt says so), one is the built-in channel's typing
  indicator being refused in a forum topic, and one, how a file is described, changes what
  the model reads.
- **On master a plugin answers one listener pause late.** The host asks a channel plugin for
  messages on a timer: 50 ms after an empty answer, doubling to 500 ms. The plugin's long
  poll is answered the moment a message arrives, and the answer then waits for the timer. The
  first request a message causes came 199 ms after the message, against 1 ms for the built-in
  channel, and every reply was about 200 ms later.
- **Each further request a message needs waits again.** The plugin never waits for the
  network inside a call, so a downloaded file costs two more requests and two more pauses: a
  photo was answered in 1,298 ms against 189 ms.
- **With the listener change the pause is gone.** The first request came after 2 ms, a text
  was answered in 106 ms against 103 ms, and twelve turns in a row had a median of 58 ms
  against 77 ms. A photo was answered in 118 ms, faster than the built-in channel's 189 ms.
  The requests, connections and all three views were the same as on master.
- **The rounds agreed.** Across the three rounds the median time to the first request was
  0 to 1 ms, 194 to 202 ms and 2 ms on the three arms, and the request and connection counts
  of the plugin arms were the same in every round.
- **An album is slower through the plugin on either host.** The plugin waits longer than the
  built-in channel for the rest of an album before it hands the album over: 2,153 ms against
  1,082 ms with the listener change, and 5,325 ms without it.
- **The plugin opens a connection for every request**: 296 against 134. On loopback that is
  free. Over a real link it is a TLS handshake per request.
- **A plugin daemon starts later and uses more memory and CPU.** It made its first
  `getUpdates` 790 ms after start against 96 ms, and used 92 MB against 68 MB. CPU over the
  whole session was 27% higher than the built-in channel's on master and 34% higher with the
  listener change; the two plugin arms' per-round totals overlap (1,260 to 1,320 ms and 1,290
  to 1,370 ms). An idle minute cost the same on all three.
- **With a revoked token the plugin made 2 requests in a minute; the built-in channel made
  13.** After 502 answers and after a conflict both recovered in about the same time.
- **`/health` is slow to recover for a plugin.** After an outage both channels polled again
  within about five seconds of the Bot API coming back. `/health` reported ok after 9.6 s for
  the built-in channel and after 39.5 s for the plugin, because the host asks a plugin for its
  health every 30 s. The listener change does not touch that.

## Limits

- One machine, Linux on x86_64, one session. The arms ran interleaved on an idle machine.
- Loopback. A connection and a request cost nothing here, which flatters the plugin: it opens
  more than twice as many connections. No run used `[network] connect_ms` or `request_ms`.
- The stand-in is a reading of the Bot API documentation, not Telegram. Where the two differ,
  a parity result here says nothing about real Telegram. The `topic` difference in particular
  rests on the stand-in refusing a chat id that Telegram's documentation does not allow.
- The model is scripted: an echo, fixed text or one tool call. Nothing here measures how a
  real model reacts to the different description of a file.
- The plugin is one build, of a pull request that is still open. The host with the listener
  change was built from a working tree, which is why its version reads `096ad0d-dirty`; the
  change is the two commits on the branch linked from [ZeroClaw #13284].
- A plugin arm is told who the agent's peers are (`allowed_users`); the built-in channel gets
  that from the host. A setup that leaves it out would differ in `unknown_sender`.
- Timings come from the stand-in's clock and include its own handling, which is the same for
  every arm.
- The recorded system prompts had the machine's name and the temporary directory replaced
  after the run, with the function zcab now applies when it records them. The report built
  from the cleaned results is byte for byte the one the run wrote.

[zeroclaw-plugins PR #195]: https://github.com/zeroclaw-labs/zeroclaw-plugins/pull/195
[ZeroClaw #13284]: https://github.com/zeroclaw-labs/zeroclaw/issues/13284
