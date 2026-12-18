# telegram

Channel benchmark, 2026-12-12, 3 round(s), on Linux x86_64. The stand-in Bot API answered at loopback speed. The machine's 1-minute load average was 0.1 at the start and 0.2 at the end.

| Arm | Channel | Binary | Version | sha256 | Description |
|---|---|---|---|---|---|
| `builtin` (baseline) | built-in | zeroclaw-m096 | zeroclaw 0.9.0 (096ad0d) | `59d2ed813974` | the Telegram channel built into ZeroClaw master 096ad0d384 |
| `plugin` | plugin telegram 0.5.0 (`eb81b1124cb3`) | zeroclaw-m096 | zeroclaw 0.9.0 (096ad0d) | `59d2ed813974` | the telegram plugin (zeroclaw-plugins 0c556fe) on the same binary |
| `plugin_early_poll` | plugin telegram 0.5.0 (`eb81b1124cb3`) | zeroclaw-pr | zeroclaw 0.9.0 (096ad0d-dirty) | `cdab4a42db74` | the same plugin on ZeroClaw with the listener change: it polls a plugin when one of its requests is answered |

## Parity with `builtin`

Each scenario plays the same conversation at every arm. A view is **same** when it is identical to the baseline's in every round, after time stamps, approval ids and temporary paths are taken out. Typing indicators count once however long the turn ran.

| Scenario | `plugin`: what a person sees | `plugin`: what the model is shown | `plugin`: bot api calls | `plugin_early_poll`: what a person sees | `plugin_early_poll`: what the model is shown | `plugin_early_poll`: bot api calls |
|---|---|---|---|---|---|---|
| **Messages in** | | | | | | |
| `text`: a private text message | same | same | same | same | same | same |
| `reply_quote`: a message that replies to an earlier one | same | same | same | same | same | same |
| `forward`: a forwarded message | same | same | same | same | same | same |
| `photo`: a photo with a caption | **differs** | **differs** | **differs** | **differs** | **differs** | **differs** |
| `document`: a text document with a caption | **differs** | **differs** | **differs** | **differs** | **differs** | **differs** |
| `album`: an album of two photos with one caption | **differs** | **differs** | **differs** | **differs** | **differs** | **differs** |
| `voice`: a voice note, with transcription off | **differs** | **differs** | **differs** | **differs** | **differs** | **differs** |
| `sticker`: a sticker, which neither should answer | same | same | same | same | same | same |
| `burst`: three messages sent one right after another | same | same | same | same | same | same |
| `unknown_sender`: a message from someone who is not a peer | same | same | same | same | same | same |
| **Replies out** | | | | | | |
| `markdown`: a reply using every kind of Markdown | same | same | same | same | same | same |
| `long`: a reply of about 12,000 characters | same | same | same | same | same | same |
| `html_refused`: Telegram refuses the formatted reply once | same | same | same | same | same | same |
| `blocked`: the person has blocked the bot | same | same | **differs** | same | same | **differs** |
| `flood_wait`: Telegram asks the bot to wait 2 s before sending | same | same | same | same | same | same |
| `marker_photo`: a reply that names a picture by URL | same | same | same | same | same | same |
| `marker_unfetchable`: a reply that names a file Telegram cannot fetch | same | same | same | same | same | same |
| `url_only`: a reply that is nothing but a file URL | same | same | same | same | same | same |
| **Groups** | | | | | | |
| `group`: a message in a group | same | same | same | same | same | same |
| `mention_only_ignored`: mention_only: a group message not addressed to the bot | same | same | same | same | same | same |
| `mention_only_mention`: mention_only: a group message that mentions the bot | same | same | same | same | same | same |
| `mention_only_reply`: mention_only: a reply to one of the bot's messages | same | same | same | same | same | same |
| `topic`: a message in a forum topic | same | same | **differs** | same | same | **differs** |
| **Streaming** | | | | | | |
| `stream`: a reply streamed over three seconds | same | same | **differs** | same | same | **differs** |
| `stream_long`: a streamed reply too long for one message | same | same | **differs** | same | same | **differs** |
| **Approvals** | | | | | | |
| `approve`: a tool call the person approves | same | same | same | same | same | same |
| `deny`: a tool call the person denies | same | same | same | same | same | same |
| `approval_timeout`: a tool call nobody answers for 6 s | **differs** | same | **differs** | **differs** | same | **differs** |
| `approval_outsider`: someone else presses first, then the person | same | same | same | same | same | same |
| **Lifecycle and failures** | | | | | | |
| `startup`: what the channel does when the daemon starts | same | same | same (checks differ) | same | same | same (checks differ) |
| `new_command`: the /new command | same | same | same | same | same | same |
| `idle`: a minute with nothing to do | same | same | same | same | same | same |
| `outage`: the Bot API is unreachable for 20 s, then a message | same | same | same | same | same | same |
| `revoked`: Telegram refuses the token for 60 s | same | same | same | same | same | same |
| `conflict`: another consumer takes three polls, then a message | same | same | same | same | same | same |
| `server_errors`: three polls answered 502, then a message | same | same | same | same | same | same |
| **Load** | | | | | | |
| `latency`: twelve messages, one at a time | same | same | same | same | same | same |
| `slow_model`: two people write while the model takes 3 s per answer | same | same | same | same | same | same |

`plugin`: 28 of 38 scenarios identical to `builtin` in all three views.
`plugin_early_poll`: 28 of 38 scenarios identical to `builtin` in all three views.

## Cost

Medians over the rounds of each scenario, then summed or taken as a median across scenarios as the row says. Times are measured at the stand-in Bot API from the moment the update is queued.

| Across the scenarios | `builtin` | `plugin` | `plugin_early_poll` |
|---|---|---|---|
| First sign of life (median) | 1 ms | 199 ms | 2 ms |
| Reply (median) | 103 ms | 305 ms | 104 ms |
| Turn finished (median) | 177 ms | 958 ms | 148 ms |
| Requests besides getUpdates (total) | 267 | 227 | 227 |
| getUpdates requests (total) | 94 | 69 | 69 |
| Connections opened (total) | 134 | 296 | 296 |
| Model calls (total) | 106 | 109 | 109 |
| Daemon CPU (total) | 1,010 ms | 1,280 ms | 1,350 ms |
| Daemon memory (median) | 68 MB | 92 MB | 93 MB |
| Start to first getUpdates (median) | 96 ms | 790 ms | 793 ms |
| SIGTERM to exit (median) | 564 ms | 564 ms | 564 ms |

### By scenario

| Scenario | Reply `builtin` | Reply `plugin` | Reply `plugin_early_poll` | Requests `builtin` | Requests `plugin` | Requests `plugin_early_poll` | getUpdates `builtin` | getUpdates `plugin` | getUpdates `plugin_early_poll` | Model calls `builtin` | Model calls `plugin` | Model calls `plugin_early_poll` |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `text` | 103 ms | 306 ms | 106 ms | 5 | 4 | 4 | 1 | 1 | 1 | 2 | 2 | 2 |
| `reply_quote` | 103 ms | 300 ms | 103 ms | 5 | 4 | 4 | 1 | 1 | 1 | 3 | 3 | 3 |
| `forward` | 102 ms | 292 ms | 103 ms | 5 | 4 | 4 | 1 | 1 | 1 | 3 | 3 | 3 |
| `photo` | 189 ms | 1,298 ms | 118 ms | 7 | 6 | 6 | 1 | 1 | 1 | 3 | 3 | 3 |
| `document` | 191 ms | 1,314 ms | 116 ms | 7 | 6 | 6 | 1 | 1 | 1 | 3 | 3 | 3 |
| `album` | 1,082 ms | 5,325 ms | 2,153 ms | 9 | 8 | 8 | 19 | 3 | 3 | 3 | 3 | 3 |
| `voice` | n/a | 1,302 ms | 119 ms | 0 | 6 | 6 | 1 | 1 | 1 | 0 | 3 | 3 |
| `sticker` | n/a | n/a | n/a | 0 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 |
| `burst` | 101 ms | 307 ms | 104 ms | 15 | 12 | 12 | 1 | 1 | 1 | 6 | 6 | 6 |
| `unknown_sender` | 1 ms | 690 ms | 8 ms | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 |
| `markdown` | 177 ms | 304 ms | 104 ms | 5 | 4 | 4 | 1 | 1 | 1 | 2 | 2 | 2 |
| `long` | 101 ms | 301 ms | 107 ms | 8 | 7 | 7 | 1 | 1 | 1 | 2 | 2 | 2 |
| `html_refused` | 101 ms | 288 ms | 64 ms | 6 | 5 | 5 | 1 | 1 | 1 | 2 | 2 | 2 |
| `blocked` | n/a | n/a | n/a | 6 | 4 | 4 | 1 | 1 | 1 | 2 | 2 | 2 |
| `flood_wait` | 2,107 ms | 2,310 ms | 2,104 ms | 6 | 5 | 5 | 1 | 1 | 1 | 2 | 2 | 2 |
| `marker_photo` | 101 ms | 328 ms | 129 ms | 6 | 5 | 5 | 1 | 1 | 1 | 2 | 2 | 2 |
| `marker_unfetchable` | 100 ms | 303 ms | 105 ms | 7 | 6 | 6 | 1 | 1 | 1 | 2 | 2 | 2 |
| `url_only` | 103 ms | 289 ms | 102 ms | 5 | 4 | 4 | 1 | 1 | 1 | 2 | 2 | 2 |
| `group` | 104 ms | 296 ms | 102 ms | 5 | 4 | 4 | 1 | 1 | 1 | 2 | 2 | 2 |
| `mention_only_ignored` | n/a | n/a | n/a | 0 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 |
| `mention_only_mention` | 141 ms | 325 ms | 105 ms | 5 | 4 | 4 | 1 | 1 | 1 | 3 | 3 | 3 |
| `mention_only_reply` | 104 ms | 292 ms | 106 ms | 5 | 4 | 4 | 1 | 1 | 1 | 3 | 3 | 3 |
| `topic` | 103 ms | 293 ms | 103 ms | 5 | 4 | 4 | 1 | 1 | 1 | 2 | 2 | 2 |
| `stream` | 46 ms | 237 ms | 46 ms | 6 | 5 | 5 | 1 | 1 | 1 | 2 | 2 | 2 |
| `stream_long` | 45 ms | 234 ms | 46 ms | 10 | 9 | 9 | 1 | 1 | 1 | 2 | 2 | 2 |
| `approve` | 98 ms | 294 ms | 98 ms | 9 | 8 | 8 | 2 | 2 | 2 | 4 | 4 | 4 |
| `deny` | 123 ms | 307 ms | 98 ms | 8 | 7 | 7 | 2 | 2 | 2 | 4 | 4 | 4 |
| `approval_timeout` | 97 ms | 261 ms | 103 ms | 6 | 6 | 6 | 1 | 1 | 1 | 4 | 4 | 4 |
| `approval_outsider` | 97 ms | 297 ms | 97 ms | 10 | 9 | 9 | 3 | 3 | 3 | 4 | 4 | 4 |
| `startup` | n/a | n/a | n/a | 1 | 1 | 1 | 2 | 2 | 2 | 0 | 0 | 0 |
| `new_command` | 103 ms | 301 ms | 106 ms | 9 | 7 | 7 | 2 | 2 | 2 | 3 | 3 | 3 |
| `idle` | n/a | n/a | n/a | 0 | 0 | 0 | 2 | 2 | 2 | 0 | 0 | 0 |
| `outage` | 117 ms | 1,124 ms | 110 ms | 5 | 4 | 4 | 2 | 4 | 4 | 2 | 2 | 2 |
| `revoked` | n/a | n/a | n/a | 0 | 0 | 0 | 13 | 2 | 2 | 0 | 0 | 0 |
| `conflict` | 105,340 ms | 107,381 ms | 105,817 ms | 5 | 4 | 4 | 4 | 4 | 4 | 2 | 2 | 2 |
| `server_errors` | 15,159 ms | 8,820 ms | 7,145 ms | 5 | 4 | 4 | 4 | 4 | 4 | 2 | 2 | 2 |
| `latency` | 77 ms | 374 ms | 58 ms | 60 | 48 | 48 | 12 | 12 | 12 | 24 | 24 | 24 |
| `slow_model` | 3,101 ms | 3,297 ms | 3,106 ms | 10 | 8 | 8 | 2 | 2 | 2 | 4 | 4 | 4 |

### Single scenarios

| | `builtin` | `plugin` | `plugin_early_poll` |
|---|---|---|---|
| Reply, median of twelve turns (`latency`) | 77 ms | 374 ms | 58 ms |
| Reply, slowest of twelve turns (`latency`) | 140 ms | 540 ms | 116 ms |
| Both people answered (`slow_model`) | 3,854 ms | 4,006 ms | 3,863 ms |
| API back to first getUpdates (`outage`) | 4,984 ms | 4,732 ms | 2,112 ms |
| API back to /health ok (`outage`) | 9,622 ms | 39,534 ms | 39,824 ms |
| Reply to a message sent after the conflict ended (`conflict`) | 35,269 ms | 36,380 ms | 35,508 ms |
| Reply to a message sent after the errors ended (`server_errors`) | 5,125 ms | 5,112 ms | 4,120 ms |
| getUpdates answered 409 (`conflict`) | 3 | 3 | 3 |
| Requests Telegram refused in 60 s (`revoked`) | 13 | 2 | 2 |
| getUpdates per idle minute (`idle`) | 2 | 2 | 2 |
| All requests per idle minute (`idle`) | 2 | 2 | 2 |
| Daemon CPU per idle minute (`idle`) | 80 ms | 80 ms | 60 ms |

## System prompt

The host builds the system prompt, not the channel. Lines only one arm's prompt has:

```diff
-When responding on Telegram:
-- Include media markers for files or URLs that should be sent as attachments
-- Use **bold** for key terms, section titles, and important info (renders as <b>)
-- Use *italic* for emphasis (renders as <i>)
-- Use `backticks` for inline code, commands, or technical terms
-- Use triple backticks for code blocks
-- Use emoji naturally to add personality — but don't overdo it
-- Be concise and direct. Skip filler phrases like 'Great question!' or 'Certainly!'
-- Structure longer answers with bold headers, not raw markdown ## headers
-- For media attachments use markers: [IMAGE:<path-or-url>], [DOCUMENT:<path-or-url>], [VIDEO:<path-or-url>], [AUDIO:<path-or-url>], or [VOICE:<path-or-url>]
-- Keep normal text outside markers and never wrap markers in code fences.
-- When a question needs current, real-time, or external information (prices, news, weather, web pages, lookups, etc.), use your tools — e.g. web_search_tool and web_fetch — to obtain it before answering; never guess or answer from memory alone when a tool can
-- Present the final answer to the latest user message directly from the tool results, without narrating delayed/internal tool-execution bookkeeping.
-
-When generating large HTML, scripts, spreadsheets or exports, use available file-writing tools to save the complete artifact at an absolute path inside the configured workspace instead of pasting it into chat. After saving successfully, send a short summary p
-
```

```diff
-When responding on Telegram:
-- Include media markers for files or URLs that should be sent as attachments
-- Use **bold** for key terms, section titles, and important info (renders as <b>)
-- Use *italic* for emphasis (renders as <i>)
-- Use `backticks` for inline code, commands, or technical terms
-- Use triple backticks for code blocks
-- Use emoji naturally to add personality — but don't overdo it
-- Be concise and direct. Skip filler phrases like 'Great question!' or 'Certainly!'
-- Structure longer answers with bold headers, not raw markdown ## headers
-- For media attachments use markers: [IMAGE:<path-or-url>], [DOCUMENT:<path-or-url>], [VIDEO:<path-or-url>], [AUDIO:<path-or-url>], or [VOICE:<path-or-url>]
-- Keep normal text outside markers and never wrap markers in code fences.
-- When a question needs current, real-time, or external information (prices, news, weather, web pages, lookups, etc.), use your tools — e.g. web_search_tool and web_fetch — to obtain it before answering; never guess or answer from memory alone when a tool can
-- Present the final answer to the latest user message directly from the tool results, without narrating delayed/internal tool-execution bookkeeping.
-
-When generating large HTML, scripts, spreadsheets or exports, use available file-writing tools to save the complete artifact at an absolute path inside the configured workspace instead of pasting it into chat. After saving successfully, send a short summary p
-
```

## Context line

The host puts a `[turn-context]` line in front of each message it shows the model. It is left out of the comparison above, as is the channel name in the key the host remembers a message under (`telegram_...` or `plugin_...`). Where the line differs:

```diff
-[turn-context] time=<now> channel=telegram reply_target=1001 sender=tess_tester message_id=telegram_1001_101.
+[turn-context] time=<now> channel=plugin reply_target=1001 sender=tess_tester message_id=telegram_1001_101.
-When scheduling delayed messages or reminders via cron_add for this conversation, use delivery={"mode":"announce","channel":"telegram","to":"1001"} so the message reaches the user.
+When scheduling delayed messages or reminders via cron_add for this conversation, use delivery={"mode":"announce","channel":"plugin","to":"1001"} so the message reaches the user.
```

```diff
-[turn-context] time=<now> channel=telegram reply_target=1001 sender=tess_tester message_id=telegram_1001_101.
+[turn-context] time=<now> channel=plugin reply_target=1001 sender=tess_tester message_id=telegram_1001_101.
-When scheduling delayed messages or reminders via cron_add for this conversation, use delivery={"mode":"announce","channel":"telegram","to":"1001"} so the message reaches the user.
+When scheduling delayed messages or reminders via cron_add for this conversation, use delivery={"mode":"announce","channel":"plugin","to":"1001"} so the message reaches the user.
```

## Acknowledgement reaction

Which emoji marks a message as received is not compared. What each arm sent, and the status the stand-in answered (it accepts the emoji the Bot API documents for bots):

- `builtin`: ⚡️ -> 400, ⚡️ -> 403, 👀 -> 200, 👀 -> 403, 👌 -> 200, 👍 -> 200, 🔥 -> 200, 🔥 -> 403
- `plugin`: 👀 -> 200, 👀 -> 403
- `plugin_early_poll`: 👀 -> 200, 👀 -> 403

## Differences

### `photo` on `plugin`: a photo with a caption


What a person sees (`-` is `builtin`, `+` is `plugin`):

```diff
--- builtin
+++ plugin
@@ -11,3 +11,3 @@
    "parse_mode": "HTML",
-   "text": "Echo: what is in this picture\n\n[IMAGE:data:image/png;base64,[REDACTED_HIGH_ENTROPY_TOKEN]"
+   "text": "Echo: [Image: photo_1001_101.png attached, will be processed by vision model]\n\n[Photo]\n\nwhat is in this picture\n\n[IMAGE:data:image/png;base64,[REDACTED_HIGH_ENTROPY_TOKEN]"
   }
```

What the model is shown (`-` is `builtin`, `+` is `plugin`):

```diff
--- builtin
+++ plugin
@@ -3,3 +3,3 @@
   "images": 0,
-  "user": "[time] what is in this picture\n\n[IMAGE:image/png inline]"
+  "user": "[Memory context]\n- [from 2026-12-11] <channel>_tess_tester_telegram_1001_101: [Image: photo_1001_101.png attached, will be processed by vision model]\n[Image attachment omitted from history]\n\n[Photo]\n\nwhat is in this picture\n[/Memory context]\n\n[time] [Image: photo_1001_101.png at
  }
```

Bot API calls (`-` is `builtin`, `+` is `plugin`):

```diff
--- builtin
+++ plugin
@@ -4,3 +4,3 @@
  "sendChatAction chat_id=1001 action=typing -> 200": 1,
- "sendMessage chat_id=1001 parse_mode=HTML text[89] -> 200": 1,
+ "sendMessage chat_id=1001 parse_mode=HTML text[171] -> 200": 1,
  "setMessageReaction chat_id=1001 reaction=acknowledge -> sent": 1,
```

In order, `builtin`: `getFile file_id=photo-large -> 200`; `file:photos/file_2.png  -> 200`; `sendChatAction chat_id=1001 action=typing -> 200`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[89] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

In order, `plugin`: `getFile file_id=photo-large -> 200`; `file:photos/file_2.png  -> 200`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[171] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

### `photo` on `plugin_early_poll`: a photo with a caption


What a person sees (`-` is `builtin`, `+` is `plugin_early_poll`):

```diff
--- builtin
+++ plugin_early_poll
@@ -11,3 +11,3 @@
    "parse_mode": "HTML",
-   "text": "Echo: what is in this picture\n\n[IMAGE:data:image/png;base64,[REDACTED_HIGH_ENTROPY_TOKEN]"
+   "text": "Echo: [Image: photo_1001_101.png attached, will be processed by vision model]\n\n[Photo]\n\nwhat is in this picture\n\n[IMAGE:data:image/png;base64,[REDACTED_HIGH_ENTROPY_TOKEN]"
   }
```

What the model is shown (`-` is `builtin`, `+` is `plugin_early_poll`):

```diff
--- builtin
+++ plugin_early_poll
@@ -3,3 +3,3 @@
   "images": 0,
-  "user": "[time] what is in this picture\n\n[IMAGE:image/png inline]"
+  "user": "[Memory context]\n- [from 2026-12-11] <channel>_tess_tester_telegram_1001_101: [Image: photo_1001_101.png attached, will be processed by vision model]\n[Image attachment omitted from history]\n\n[Photo]\n\nwhat is in this picture\n[/Memory context]\n\n[time] [Image: photo_1001_101.png at
  }
```

Bot API calls (`-` is `builtin`, `+` is `plugin_early_poll`):

```diff
--- builtin
+++ plugin_early_poll
@@ -4,3 +4,3 @@
  "sendChatAction chat_id=1001 action=typing -> 200": 1,
- "sendMessage chat_id=1001 parse_mode=HTML text[89] -> 200": 1,
+ "sendMessage chat_id=1001 parse_mode=HTML text[171] -> 200": 1,
  "setMessageReaction chat_id=1001 reaction=acknowledge -> sent": 1,
```

In order, `builtin`: `getFile file_id=photo-large -> 200`; `file:photos/file_2.png  -> 200`; `sendChatAction chat_id=1001 action=typing -> 200`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[89] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

In order, `plugin_early_poll`: `getFile file_id=photo-large -> 200`; `file:photos/file_2.png  -> 200`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[171] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

### `document` on `plugin`: a text document with a caption


What a person sees (`-` is `builtin`, `+` is `plugin`):

```diff
--- builtin
+++ plugin
@@ -11,3 +11,3 @@
    "parse_mode": "HTML",
-   "text": "Echo:  <run>/meeting notes.txt\n\nsummarise this"
+   "text": "Echo: [Document: meeting notes.txt]\n\nsummarise this"
   }
```

What the model is shown (`-` is `builtin`, `+` is `plugin`):

```diff
--- builtin
+++ plugin
@@ -3,3 +3,3 @@
   "images": 0,
-  "user": "[Memory context]\n- [from 2026-12-11] <channel>_tess_tester_telegram_1001_101: [Document: meeting notes.txt] <run>/meeting notes.txt\n\nsummarise this\n[/Memory context]\n\n[time] [Document: meeting notes.txt] <run>/meeting notes.txt\n\nsummarise this"
+  "user": "[Memory context]\n- [from 2026-12-11] <channel>_tess_tester_telegram_1001_101: [Document: meeting notes.txt]\n\nsummarise this\n[/Memory context]\n\n[time] [Document: meeting notes.txt]\n\nsummarise this"
  }
```

Bot API calls (`-` is `builtin`, `+` is `plugin`):

```diff
--- builtin
+++ plugin
@@ -4,3 +4,3 @@
  "sendChatAction chat_id=1001 action=typing -> 200": 1,
- "sendMessage chat_id=1001 parse_mode=HTML text[106] -> 200": 1,
+ "sendMessage chat_id=1001 parse_mode=HTML text[51] -> 200": 1,
  "setMessageReaction chat_id=1001 reaction=acknowledge -> sent": 1,
```

In order, `builtin`: `getFile file_id=doc-1 -> 200`; `file:documents/file_3.txt  -> 200`; `sendChatAction chat_id=1001 action=typing -> 200`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[106] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

In order, `plugin`: `getFile file_id=doc-1 -> 200`; `file:documents/file_3.txt  -> 200`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[51] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

### `document` on `plugin_early_poll`: a text document with a caption


What a person sees (`-` is `builtin`, `+` is `plugin_early_poll`):

```diff
--- builtin
+++ plugin_early_poll
@@ -11,3 +11,3 @@
    "parse_mode": "HTML",
-   "text": "Echo:  <run>/meeting notes.txt\n\nsummarise this"
+   "text": "Echo: [Document: meeting notes.txt]\n\nsummarise this"
   }
```

What the model is shown (`-` is `builtin`, `+` is `plugin_early_poll`):

```diff
--- builtin
+++ plugin_early_poll
@@ -3,3 +3,3 @@
   "images": 0,
-  "user": "[Memory context]\n- [from 2026-12-11] <channel>_tess_tester_telegram_1001_101: [Document: meeting notes.txt] <run>/meeting notes.txt\n\nsummarise this\n[/Memory context]\n\n[time] [Document: meeting notes.txt] <run>/meeting notes.txt\n\nsummarise this"
+  "user": "[Memory context]\n- [from 2026-12-11] <channel>_tess_tester_telegram_1001_101: [Document: meeting notes.txt]\n\nsummarise this\n[/Memory context]\n\n[time] [Document: meeting notes.txt]\n\nsummarise this"
  }
```

Bot API calls (`-` is `builtin`, `+` is `plugin_early_poll`):

```diff
--- builtin
+++ plugin_early_poll
@@ -4,3 +4,3 @@
  "sendChatAction chat_id=1001 action=typing -> 200": 1,
- "sendMessage chat_id=1001 parse_mode=HTML text[106] -> 200": 1,
+ "sendMessage chat_id=1001 parse_mode=HTML text[51] -> 200": 1,
  "setMessageReaction chat_id=1001 reaction=acknowledge -> sent": 1,
```

In order, `builtin`: `getFile file_id=doc-1 -> 200`; `file:documents/file_3.txt  -> 200`; `sendChatAction chat_id=1001 action=typing -> 200`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[106] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

In order, `plugin_early_poll`: `getFile file_id=doc-1 -> 200`; `file:documents/file_3.txt  -> 200`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[51] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

### `album` on `plugin`: an album of two photos with one caption


What a person sees (`-` is `builtin`, `+` is `plugin`):

```diff
--- builtin
+++ plugin
@@ -16,3 +16,3 @@
    "parse_mode": "HTML",
-   "text": "Echo: two pictures\n\n[IMAGE:data:image/png;base64,[REDACTED_HIGH_ENTROPY_TOKEN]"
+   "text": "Echo: [Image: photo_1001_101.png attached, will be processed by vision model]\n\n[Image: photo_1001_102.png attached, will be processed by vision model]\n\n[Photo]\n\n[Photo]\n\ntwo pictures\n\n[IMAGE:data:image/png;base64,[REDACTED_HIGH_ENTROPY_TOKEN]"
   }
```

What the model is shown (`-` is `builtin`, `+` is `plugin`):

```diff
--- builtin
+++ plugin
@@ -3,3 +3,3 @@
   "images": 0,
-  "user": "[time] two pictures\n\n[IMAGE:image/png inline]\n[IMAGE:image/png inline]"
+  "user": "[Memory context]\n- [from 2026-12-11] <channel>_tess_tester_telegram_1001_101: [Image: photo_1001_101.png attached, will be processed by vision model]\n[Image attachment omitted from history]\n[Image: photo_1001_102.png attached, will be processed by vision model]\n[Image attachment omit
  }
```

Bot API calls (`-` is `builtin`, `+` is `plugin`):

```diff
--- builtin
+++ plugin
@@ -6,3 +6,3 @@
  "sendChatAction chat_id=1001 action=typing -> 200": 1,
- "sendMessage chat_id=1001 parse_mode=HTML text[78] -> 200": 1,
+ "sendMessage chat_id=1001 parse_mode=HTML text[242] -> 200": 1,
  "setMessageReaction chat_id=1001 reaction=acknowledge -> sent": 1,
```

In order, `builtin`: `getFile file_id=album-0 -> 200`; `file:photos/album_0.png  -> 200`; `getFile file_id=album-1 -> 200`; `file:photos/album_1.png  -> 200`; `sendChatAction chat_id=1001 action=typing -> 200`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[78] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

In order, `plugin`: `getFile file_id=album-0 -> 200`; `file:photos/album_0.png  -> 200`; `getFile file_id=album-1 -> 200`; `file:photos/album_1.png  -> 200`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[242] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

### `album` on `plugin_early_poll`: an album of two photos with one caption


What a person sees (`-` is `builtin`, `+` is `plugin_early_poll`):

```diff
--- builtin
+++ plugin_early_poll
@@ -16,3 +16,3 @@
    "parse_mode": "HTML",
-   "text": "Echo: two pictures\n\n[IMAGE:data:image/png;base64,[REDACTED_HIGH_ENTROPY_TOKEN]"
+   "text": "Echo: [Image: photo_1001_101.png attached, will be processed by vision model]\n\n[Image: photo_1001_102.png attached, will be processed by vision model]\n\n[Photo]\n\n[Photo]\n\ntwo pictures\n\n[IMAGE:data:image/png;base64,[REDACTED_HIGH_ENTROPY_TOKEN]"
   }
```

What the model is shown (`-` is `builtin`, `+` is `plugin_early_poll`):

```diff
--- builtin
+++ plugin_early_poll
@@ -3,3 +3,3 @@
   "images": 0,
-  "user": "[time] two pictures\n\n[IMAGE:image/png inline]\n[IMAGE:image/png inline]"
+  "user": "[Memory context]\n- [from 2026-12-11] <channel>_tess_tester_telegram_1001_101: [Image: photo_1001_101.png attached, will be processed by vision model]\n[Image attachment omitted from history]\n[Image: photo_1001_102.png attached, will be processed by vision model]\n[Image attachment omit
  }
```

Bot API calls (`-` is `builtin`, `+` is `plugin_early_poll`):

```diff
--- builtin
+++ plugin_early_poll
@@ -6,3 +6,3 @@
  "sendChatAction chat_id=1001 action=typing -> 200": 1,
- "sendMessage chat_id=1001 parse_mode=HTML text[78] -> 200": 1,
+ "sendMessage chat_id=1001 parse_mode=HTML text[242] -> 200": 1,
  "setMessageReaction chat_id=1001 reaction=acknowledge -> sent": 1,
```

In order, `builtin`: `getFile file_id=album-0 -> 200`; `file:photos/album_0.png  -> 200`; `getFile file_id=album-1 -> 200`; `file:photos/album_1.png  -> 200`; `sendChatAction chat_id=1001 action=typing -> 200`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[78] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

In order, `plugin_early_poll`: `getFile file_id=album-0 -> 200`; `file:photos/album_0.png  -> 200`; `getFile file_id=album-1 -> 200`; `file:photos/album_1.png  -> 200`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[242] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

### `voice` on `plugin`: a voice note, with transcription off


What a person sees (`-` is `builtin`, `+` is `plugin`):

```diff
--- builtin
+++ plugin
@@ -6,2 +6,8 @@
    "text": ""
+  },
+  {
+   "from": "bot",
+   "kind": "text",
+   "parse_mode": "HTML",
+   "text": "Echo: [Audio: attached]\n\n[Voice message]"
   }
```

What the model is shown (`-` is `builtin`, `+` is `plugin`):

```diff
--- builtin
+++ plugin
@@ -1 +1,6 @@
-[]
+[
+ {
+  "images": 0,
+  "user": "[Memory context]\n- [from 2026-12-11] <channel>_tess_tester_telegram_1001_101: [Audio: attached]\n\n[Voice message]\n[/Memory context]\n\n[time] [Audio: attached]\n\n[Voice message]"
+ }
+]
```

Bot API calls (`-` is `builtin`, `+` is `plugin`):

```diff
--- builtin
+++ plugin
@@ -1 +1,8 @@
-{}
+{
+ "file:voice/file_9.oga  -> 200": 1,
+ "getFile file_id=voice-1 -> 200": 1,
+ "sendChatAction chat_id=1001 action=typing -> 200": 1,
+ "sendMessage chat_id=1001 parse_mode=HTML text[40] -> 200": 1,
+ "setMessageReaction chat_id=1001 reaction=acknowledge -> sent": 1,
+ "setMessageReaction chat_id=1001 reaction=none -> 200": 1
+}
```

In order, `builtin`: none

In order, `plugin`: `getFile file_id=voice-1 -> 200`; `file:voice/file_9.oga  -> 200`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[40] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

### `voice` on `plugin_early_poll`: a voice note, with transcription off


What a person sees (`-` is `builtin`, `+` is `plugin_early_poll`):

```diff
--- builtin
+++ plugin_early_poll
@@ -6,2 +6,8 @@
    "text": ""
+  },
+  {
+   "from": "bot",
+   "kind": "text",
+   "parse_mode": "HTML",
+   "text": "Echo: [Audio: attached]\n\n[Voice message]"
   }
```

What the model is shown (`-` is `builtin`, `+` is `plugin_early_poll`):

```diff
--- builtin
+++ plugin_early_poll
@@ -1 +1,6 @@
-[]
+[
+ {
+  "images": 0,
+  "user": "[Memory context]\n- [from 2026-12-11] <channel>_tess_tester_telegram_1001_101: [Audio: attached]\n\n[Voice message]\n[/Memory context]\n\n[time] [Audio: attached]\n\n[Voice message]"
+ }
+]
```

Bot API calls (`-` is `builtin`, `+` is `plugin_early_poll`):

```diff
--- builtin
+++ plugin_early_poll
@@ -1 +1,8 @@
-{}
+{
+ "file:voice/file_9.oga  -> 200": 1,
+ "getFile file_id=voice-1 -> 200": 1,
+ "sendChatAction chat_id=1001 action=typing -> 200": 1,
+ "sendMessage chat_id=1001 parse_mode=HTML text[40] -> 200": 1,
+ "setMessageReaction chat_id=1001 reaction=acknowledge -> sent": 1,
+ "setMessageReaction chat_id=1001 reaction=none -> 200": 1
+}
```

In order, `builtin`: none

In order, `plugin_early_poll`: `getFile file_id=voice-1 -> 200`; `file:voice/file_9.oga  -> 200`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[40] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

### `blocked` on `plugin`: the person has blocked the bot


Bot API calls (`-` is `builtin`, `+` is `plugin`):

```diff
--- builtin
+++ plugin
@@ -3,3 +3,2 @@
  "sendMessage chat_id=1001 parse_mode=HTML text[19] -> 403": 1,
- "sendMessage chat_id=1001 text[19] -> 403": 1,
  "setMessageReaction chat_id=1001 reaction=acknowledge -> sent": 1,
```

In order, `builtin`: `sendChatAction chat_id=1001 action=typing -> 403`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 403`; `sendMessage chat_id=1001 parse_mode=HTML text[19] -> 403`; `sendMessage chat_id=1001 text[19] -> 403`; `setMessageReaction chat_id=1001 reaction=none -> 403`

In order, `plugin`: `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 403`; `sendMessage chat_id=1001 parse_mode=HTML text[19] -> 403`; `setMessageReaction chat_id=1001 reaction=none -> 403`

### `blocked` on `plugin_early_poll`: the person has blocked the bot


Bot API calls (`-` is `builtin`, `+` is `plugin_early_poll`):

```diff
--- builtin
+++ plugin_early_poll
@@ -3,3 +3,2 @@
  "sendMessage chat_id=1001 parse_mode=HTML text[19] -> 403": 1,
- "sendMessage chat_id=1001 text[19] -> 403": 1,
  "setMessageReaction chat_id=1001 reaction=acknowledge -> sent": 1,
```

In order, `builtin`: `sendChatAction chat_id=1001 action=typing -> 403`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 403`; `sendMessage chat_id=1001 parse_mode=HTML text[19] -> 403`; `sendMessage chat_id=1001 text[19] -> 403`; `setMessageReaction chat_id=1001 reaction=none -> 403`

In order, `plugin_early_poll`: `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 403`; `sendMessage chat_id=1001 parse_mode=HTML text[19] -> 403`; `setMessageReaction chat_id=1001 reaction=none -> 403`

### `topic` on `plugin`: a message in a forum topic


Bot API calls (`-` is `builtin`, `+` is `plugin`):

```diff
--- builtin
+++ plugin
@@ -1,3 +1,3 @@
 {
- "sendChatAction chat_id=-1007008009:77 action=typing -> 400": 1,
+ "sendChatAction chat_id=-1007008009 message_thread_id=77 action=typing -> 200": 1,
  "sendMessage chat_id=-1007008009 message_thread_id=77 parse_mode=HTML text[17] -> 200": 1,
```

In order, `builtin`: `sendChatAction chat_id=-1007008009:77 action=typing -> 400`; `setMessageReaction chat_id=-1007008009 reaction=acknowledge -> sent`; `sendChatAction chat_id=-1007008009:77 action=typing -> 400`; `sendMessage chat_id=-1007008009 message_thread_id=77 parse_mode=HTML text[17] -> 200`; `setMessageReaction chat_id=-1007008009 reaction=none -> 200`

In order, `plugin`: `setMessageReaction chat_id=-1007008009 reaction=acknowledge -> sent`; `sendChatAction chat_id=-1007008009 message_thread_id=77 action=typing -> 200`; `sendMessage chat_id=-1007008009 message_thread_id=77 parse_mode=HTML text[17] -> 200`; `setMessageReaction chat_id=-1007008009 reaction=none -> 200`

### `topic` on `plugin_early_poll`: a message in a forum topic


Bot API calls (`-` is `builtin`, `+` is `plugin_early_poll`):

```diff
--- builtin
+++ plugin_early_poll
@@ -1,3 +1,3 @@
 {
- "sendChatAction chat_id=-1007008009:77 action=typing -> 400": 1,
+ "sendChatAction chat_id=-1007008009 message_thread_id=77 action=typing -> 200": 1,
  "sendMessage chat_id=-1007008009 message_thread_id=77 parse_mode=HTML text[17] -> 200": 1,
```

In order, `builtin`: `sendChatAction chat_id=-1007008009:77 action=typing -> 400`; `setMessageReaction chat_id=-1007008009 reaction=acknowledge -> sent`; `sendChatAction chat_id=-1007008009:77 action=typing -> 400`; `sendMessage chat_id=-1007008009 message_thread_id=77 parse_mode=HTML text[17] -> 200`; `setMessageReaction chat_id=-1007008009 reaction=none -> 200`

In order, `plugin_early_poll`: `setMessageReaction chat_id=-1007008009 reaction=acknowledge -> sent`; `sendChatAction chat_id=-1007008009 message_thread_id=77 action=typing -> 200`; `sendMessage chat_id=-1007008009 message_thread_id=77 parse_mode=HTML text[17] -> 200`; `setMessageReaction chat_id=-1007008009 reaction=none -> 200`

### `stream` on `plugin`: a reply streamed over three seconds


Bot API calls (`-` is `builtin`, `+` is `plugin`):

```diff
--- builtin
+++ plugin
@@ -3,3 +3,2 @@
  "editMessageText chat_id=1001 text[83] -> 200": 1,
- "sendChatAction chat_id=1001 action=typing -> 200": 1,
  "sendMessage chat_id=1001 text[3] -> 200": 1,
```

In order, `builtin`: `sendChatAction chat_id=1001 action=typing -> 200`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendMessage chat_id=1001 text[3] -> 200`; `editMessageText chat_id=1001 text[83] -> 200`; `editMessageText chat_id=1001 parse_mode=HTML text[463] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

In order, `plugin`: `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendMessage chat_id=1001 text[3] -> 200`; `editMessageText chat_id=1001 text[83] -> 200`; `editMessageText chat_id=1001 parse_mode=HTML text[463] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

### `stream` on `plugin_early_poll`: a reply streamed over three seconds


Bot API calls (`-` is `builtin`, `+` is `plugin_early_poll`):

```diff
--- builtin
+++ plugin_early_poll
@@ -3,3 +3,2 @@
  "editMessageText chat_id=1001 text[83] -> 200": 1,
- "sendChatAction chat_id=1001 action=typing -> 200": 1,
  "sendMessage chat_id=1001 text[3] -> 200": 1,
```

In order, `builtin`: `sendChatAction chat_id=1001 action=typing -> 200`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendMessage chat_id=1001 text[3] -> 200`; `editMessageText chat_id=1001 text[83] -> 200`; `editMessageText chat_id=1001 parse_mode=HTML text[463] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

In order, `plugin_early_poll`: `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendMessage chat_id=1001 text[3] -> 200`; `editMessageText chat_id=1001 text[83] -> 200`; `editMessageText chat_id=1001 parse_mode=HTML text[463] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

### `stream_long` on `plugin`: a streamed reply too long for one message


Bot API calls (`-` is `builtin`, `+` is `plugin`):

```diff
--- builtin
+++ plugin
@@ -3,3 +3,2 @@
  "editMessageText chat_id=1001 text[83] -> 200": 1,
- "sendChatAction chat_id=1001 action=typing -> 200": 1,
  "sendMessage chat_id=1001 parse_mode=HTML text[1563] -> 200": 1,
```

In order, `builtin`: `sendChatAction chat_id=1001 action=typing -> 200`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendMessage chat_id=1001 text[3] -> 200`; `editMessageText chat_id=1001 text[83] -> 200`; `deleteMessage chat_id=1001 -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[4132] -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[4114] -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[1563] -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[3249] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

In order, `plugin`: `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendMessage chat_id=1001 text[3] -> 200`; `editMessageText chat_id=1001 text[83] -> 200`; `deleteMessage chat_id=1001 -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[4132] -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[4114] -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[1563] -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[3249] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

### `stream_long` on `plugin_early_poll`: a streamed reply too long for one message


Bot API calls (`-` is `builtin`, `+` is `plugin_early_poll`):

```diff
--- builtin
+++ plugin_early_poll
@@ -3,3 +3,2 @@
  "editMessageText chat_id=1001 text[83] -> 200": 1,
- "sendChatAction chat_id=1001 action=typing -> 200": 1,
  "sendMessage chat_id=1001 parse_mode=HTML text[1563] -> 200": 1,
```

In order, `builtin`: `sendChatAction chat_id=1001 action=typing -> 200`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendMessage chat_id=1001 text[3] -> 200`; `editMessageText chat_id=1001 text[83] -> 200`; `deleteMessage chat_id=1001 -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[4132] -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[4114] -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[1563] -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[3249] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

In order, `plugin_early_poll`: `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendMessage chat_id=1001 text[3] -> 200`; `editMessageText chat_id=1001 text[83] -> 200`; `deleteMessage chat_id=1001 -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[4132] -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[4114] -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[1563] -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[3249] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

### `approval_timeout` on `plugin`: a tool call nobody answers for 6 s


What a person sees (`-` is `builtin`, `+` is `plugin`):

```diff
--- builtin
+++ plugin
@@ -8,22 +8,5 @@
   {
-   "buttons": [
-    [
-     [
-      "✅ Approve",
-      "approval:ID:approve"
-     ],
-     [
-      "❌ Deny",
-      "approval:ID:deny"
-     ],
-     [
-      "✅✅ Always",
-      "approval:ID:always"
-     ]
-    ]
-   ],
    "from": "bot",
    "kind": "text",
-   "parse_mode": "HTML",
-   "text": "🔧 <b>Tool approval required</b>\n\nTool: <code>calculator</code>\nfunction: multiply, values: [6,7]\n\nTap a button below:"
+   "text": "⏳ Approval timed out: calculator"
   },
```

Bot API calls (`-` is `builtin`, `+` is `plugin`):

```diff
--- builtin
+++ plugin
@@ -1,2 +1,3 @@
 {
+ "editMessageText chat_id=1001 buttons text[32] -> 200": 1,
  "sendChatAction chat_id=1001 action=typing -> 200": 1,
```

In order, `builtin`: `sendChatAction chat_id=1001 action=typing -> 200`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 200`; `sendMessage chat_id=1001 parse_mode=HTML buttons text[117] -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[193] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

In order, `plugin`: `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 200`; `sendMessage chat_id=1001 parse_mode=HTML buttons text[117] -> 200`; `editMessageText chat_id=1001 buttons text[32] -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[193] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

### `approval_timeout` on `plugin_early_poll`: a tool call nobody answers for 6 s


What a person sees (`-` is `builtin`, `+` is `plugin_early_poll`):

```diff
--- builtin
+++ plugin_early_poll
@@ -8,22 +8,5 @@
   {
-   "buttons": [
-    [
-     [
-      "✅ Approve",
-      "approval:ID:approve"
-     ],
-     [
-      "❌ Deny",
-      "approval:ID:deny"
-     ],
-     [
-      "✅✅ Always",
-      "approval:ID:always"
-     ]
-    ]
-   ],
    "from": "bot",
    "kind": "text",
-   "parse_mode": "HTML",
-   "text": "🔧 <b>Tool approval required</b>\n\nTool: <code>calculator</code>\nfunction: multiply, values: [6,7]\n\nTap a button below:"
+   "text": "⏳ Approval timed out: calculator"
   },
```

Bot API calls (`-` is `builtin`, `+` is `plugin_early_poll`):

```diff
--- builtin
+++ plugin_early_poll
@@ -1,2 +1,3 @@
 {
+ "editMessageText chat_id=1001 buttons text[32] -> 200": 1,
  "sendChatAction chat_id=1001 action=typing -> 200": 1,
```

In order, `builtin`: `sendChatAction chat_id=1001 action=typing -> 200`; `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 200`; `sendMessage chat_id=1001 parse_mode=HTML buttons text[117] -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[193] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

In order, `plugin_early_poll`: `setMessageReaction chat_id=1001 reaction=acknowledge -> sent`; `sendChatAction chat_id=1001 action=typing -> 200`; `sendMessage chat_id=1001 parse_mode=HTML buttons text[117] -> 200`; `editMessageText chat_id=1001 buttons text[32] -> 200`; `sendMessage chat_id=1001 parse_mode=HTML text[193] -> 200`; `setMessageReaction chat_id=1001 reaction=none -> 200`

### `startup` on `plugin`: what the channel does when the daemon starts


Checks (`-` is `builtin`, `+` is `plugin`):

```diff
--- builtin
+++ plugin
@@ -4,49 +4,3 @@
   "clear",
-  "stop",
-  "model",
-  "models",
-  "config",
-  "shell",
-  "file_read",
-  "file_write",
-  "file_edit",
-  "glob_search",
-  "content_search",
-  "cron_add",
-  "cron_list",
-  "cron_remove",
-  "cron_update",
-  "cron_run",
-  "cron_runs",
-  "memory_store",
-  "memory_recall",
-  "memory_forget",
-  "memory_export",
-  "memory_purge",
-  "schedule",
-  "spawn_subagent",
-  "send_message_to_peer",
-  "model_routing_config",
-  "model_switch",
-  "proxy_config",
-  "git_operations",
-  "calculator",
-  "canvas",
-  "todowrite",
-  "llm_task",
-  "http_request",
-  "web_fetch",
-  "backup",
-  "image_info",
-  "sessions_current",
-  "sessions_list",
-  "sessions_history",
-  "sessions_send",
-  "poll",
-  "reaction",
-  "channel_room",
-  "ask_user",
-  "send_via",
-  "escalate_to_human",
-  "delegate"
+  "stop"
  ],
```

### `startup` on `plugin_early_poll`: what the channel does when the daemon starts


Checks (`-` is `builtin`, `+` is `plugin_early_poll`):

```diff
--- builtin
+++ plugin_early_poll
@@ -4,49 +4,3 @@
   "clear",
-  "stop",
-  "model",
-  "models",
-  "config",
-  "shell",
-  "file_read",
-  "file_write",
-  "file_edit",
-  "glob_search",
-  "content_search",
-  "cron_add",
-  "cron_list",
-  "cron_remove",
-  "cron_update",
-  "cron_run",
-  "cron_runs",
-  "memory_store",
-  "memory_recall",
-  "memory_forget",
-  "memory_export",
-  "memory_purge",
-  "schedule",
-  "spawn_subagent",
-  "send_message_to_peer",
-  "model_routing_config",
-  "model_switch",
-  "proxy_config",
-  "git_operations",
-  "calculator",
-  "canvas",
-  "todowrite",
-  "llm_task",
-  "http_request",
-  "web_fetch",
-  "backup",
-  "image_info",
-  "sessions_current",
-  "sessions_list",
-  "sessions_history",
-  "sessions_send",
-  "poll",
-  "reaction",
-  "channel_room",
-  "ask_user",
-  "send_via",
-  "escalate_to_human",
-  "delegate"
+  "stop"
  ],
```
