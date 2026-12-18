# zcab: A/B tests for ZeroClaw agents

For V4 daemon measurements, see the [public dashboard](https://zeroclaw-labs.github.io/zeroclaw-ab/),
the [offline dashboard](docs/index.html) and [how to run or archive a comparison](ci/README.md).
These fixtures use synthetic accounts and loopback services.

zcab runs the same small tasks through two or more **arms** and compares them. An
arm is a ZeroClaw binary plus a configuration. Use it to answer questions like:

- Does this pull request change how many model calls or tokens an agent needs?
- Does a shell-only agent do as well as one with the full tool set, and at what cost?
- Does a prompt or config change help a small local model, a frontier model, or neither?

For every run it records whether the task passed, the model calls and input/output
tokens from ZeroClaw's own usage ledger, wall time, tool calls and command-policy
refusals. Then it writes a report that compares each arm with the first one, paired
by task.

zcab can also compare binaries on what ZeroClaw's runtime trace log costs them, with no
agent and no model: see [Trace-log benchmark](#trace-log-benchmark). And it can compare a
channel built into ZeroClaw with a channel plugin, against a scripted Bot API: see
[Channel benchmark](#channel-benchmark).

Each agent task runs in a sandbox that sees its own workspace plus read-only system files
(`/usr` and a few files from `/etc`), and can reach only the model. Nothing in it can
read your home directory or your real ZeroClaw configuration. The sandbox protects your
machine from the agent; it does not stop a model that sets out to game the task checks
(see [Known limitations](#known-limitations)).

## Requirements

- Linux on x86_64 or aarch64 with unprivileged user namespaces. Some distributions
  restrict these by default; if `./zcab.py probe` fails, see your distribution's
  documentation or use a VM. Linux 5.14 or newer for the per-run process limit.
- util-linux 2.38 or newer (`unshare --map-user`, `pivot_root`, `prlimit`), and `git`.
- Not inside Docker or Podman: their default seccomp profiles block the namespace and
  keyring calls zcab needs. `./zcab.py probe` checks everything the sandbox relies on.
- Python 3.11 or newer for the runner, and `/usr/bin/python3` (3.8 or newer) for the
  tasks and checks, which run inside the sandbox.
- One or more `zeroclaw` binaries, and a model: an OpenAI-compatible server on the host
  (llama.cpp, vLLM, Ollama) or a hosted API.

No Python packages are needed.

The [trace-log benchmark](#trace-log-benchmark) and the [channel benchmark](#channel-benchmark)
run directly on Linux or macOS with Python 3.11 or newer and trusted ZeroClaw binaries.
To test a plugin, supply its manifest and compiled WebAssembly component as well.

## Quick start

```sh
git clone https://github.com/zeroclaw-labs/zeroclaw-ab && cd zeroclaw-ab
python3 -m unittest discover -s tests            # Linux or macOS, no binary needed
python3 zcab.py channel --list                   # browse the scripted Telegram conversations
python3 demo/run.py --quick /path/to/zeroclaw    # try one trusted binary with no API key
```

On Linux, the demo also runs these sandbox checks. To run them separately, use

```sh
./zcab.py probe                                  # what can a sandboxed process see?
./zcab.py selftest --binary /path/to/zeroclaw    # end to end with a scripted stub model
```

`selftest` runs one task on two arms against a stub model that makes one `shell` call
and then answers. It checks the sandbox, gateway, generated config, usage ledger, the
checker and the report, and needs no real model. It was last run with ZeroClaw master
`64888dc55d` (December 2026).

For a live comparison, pass two binaries to [`demo/run.py`](demo/). With one binary the
demo compares it with itself to show the variation between runs. The
[demo README](demo/README.md) explains the output line by line.

Then copy an example, point it at your binaries and model, and run it. `bin/` and
`experiments/` are ignored by git, and the examples' `../bin/` paths resolve from
`experiments/`:

```sh
mkdir -p bin experiments && cp /path/to/zeroclaw bin/zeroclaw
cp examples/builtin-skills-local.toml experiments/my-test.toml   # edit upstream and model
./zcab.py run experiments/my-test.toml
```

Results land in `results/<name>-<timestamp>/`. `summary.md` is the report.
`./zcab.py report <session>` re-renders it.

## Experiment specs

```toml
[run]
name = "master-vs-pr"   # letters, digits, _ and -
rounds = 3              # each task runs this many times per arm
timeout_secs = 1200     # per run
seed = 1                # fixes the run order
# tasks = ["t1_bugfix", "t3_data"]   # default: all tasks
# file_size_mb = 1024   # largest file a run may write
# max_processes = 4096  # tasks and threads (Linux 5.14+)
# memory_mb = 16384     # address-space limit; off by default
# schema_version = 4    # config schema to write: 4 (default, v0.9.x and master) or 3 for older binaries

[model]
provider_ref = "llamacpp.bench"     # the agent's model_provider
upstream = "127.0.0.1:8080"         # a local server, or (exactly one of the two):
# allow_hosts = ["api.example.com:443"]   # hosts a remote provider may reach
# upstream_routes = ["POST /v1/chat/completions", "GET /v1/models"]   # the default
# auth_dir = "~/zcab-auth"          # auth-profiles.json and .secret_key to copy in
# refresh_writeback = false         # save a refreshed OAuth login back to auth_dir
# api_key_env = "ZCAB_API_KEY"      # fills {api_key} in provider_toml
provider_toml = '''
[providers.models.llamacpp.bench]
uri = "{relay_url}/v1"
model = "local-model"
api_key = "not-a-secret"
'''

[arms.master]                        # the first arm is the baseline
binary = "bin/zeroclaw-master"

[arms.pr]
binary = "bin/zeroclaw-pr"
description = "shown in the report"
risk_profile = { allowed_tools = ["shell"] }      # merged over the defaults
runtime_profile = { builtin_skills = false }
agent = { }                                       # keys for [agents.bench]
extra_toml = '''
[cost]
daily_limit_usd = 5.0
'''
```

Each run gets a fresh config dir with one agent, `bench`, using risk profile and
runtime profile `bench`. The defaults are in `zcab/config.py`:

- **Risk profile:**
  - `level = "full"`, no approval prompts.
  - A 31-command `allowed_commands` list with `block_high_risk_commands = true`.
  - ZeroClaw's own sandbox off (zcab provides one).
  - Delegation forbidden.
- **Runtime profile:** `max_tool_iterations = 40`, `shell_timeout_secs = 120`.

An arm's tables override individual keys. Every run's config is saved, with
`{api_key}` redacted, as `runs/<round>/<task>/<arm>/config.generated.toml`. A spec
that gives a credential-named key (`api_key`, `token`, `secret`, `password`,
`authorization`, ...) a literal value of 16 or more characters in `provider_toml` or
`extra_toml` is refused; pass the key with `api_key_env` or the login with `auth_dir`.
This catches mistakes, not every way to write a secret into a config.

Unknown keys, unknown `--tasks` or `--arms`, and limits that aren't positive integers
are errors.

See `examples/` for:
- a local model comparing tool sets;
- an OpenAI model through a Codex subscription;
- two binaries with the same config;
- an API-key provider.

Of these, only the local-model and Codex setups have been run against real models.

## Tasks

| Task | What the agent is asked | How it is checked |
|---|---|---|
| `t1_bugfix` | Fix `slugify` so the tests pass, without changing the tests | Hidden tests with extra cases; the visible tests must be unchanged |
| `t2_implement` | Implement `parse_duration` from its docstring | Hidden tests, including invalid inputs |
| `t3_data` | Total the refunded orders for one customer in a CSV and write it to `answer.txt` | Exact value |
| `t4_rename` | Rename `get_user` to `fetch_user` everywhere, including tests and notes | Every original file still there and using `fetch_user`, no `get_user` left in `.py`/`.md` files, the visible tests pass, and hidden tests |
| `t5_git` | Find the commit that broke `average()`, write its hash, fix the bug | Exact commit hash, and hidden tests |
| `t6_zeroclaw` | Which config key limits daily spend? Write its TOML path to `answer.txt` | The whole answer is `cost.daily_limit_usd` or `runtime_profiles.<alias>.max_cost_per_day_cents` |
| `t7_zc_rate` | How many actions per hour may this agent take? Write the number to `answer.txt` | The whole answer is `1000` (zcab's runtime profile) |
| `t8_zc_tools` | Which config key lists the tools this agent may use? Write its TOML path | The whole answer is `risk_profiles.bench.allowed_tools` |
| `t9_zc_history` | Change the agent's config so it keeps at most 30 messages of history | `runtime_profiles.bench.max_history_messages = 30` in the run's config afterwards |

`./zcab.py tasks` prints the exact prompts. `t6` to `t9` are in their own `zeroclaw`
category: they test whether the agent can work out, or change, ZeroClaw's own
configuration, which is what the built-in `zeroclaw-docs` guide is for. `t7` and `t8`
assume zcab's default profiles; `t8` only makes sense for arms that set
`allowed_tools`. The report shows each category separately.

To add a task, create `tasks/<id>/` with:
- `task.toml` (`prompt`, `category`, `[check]`);
- optional `workspace/` and `hidden/` directories;
- an optional `setup.py WORKSPACE HIDDEN` for generated fixtures. It runs on the host,
  outside the sandbox, so only use task code you trust.

Add a reference fix to `tests/test_checks.py`. That test requires every task to fail
unsolved and pass solved. Check types are in `zcab/checks.py`:
- `required`: files that must still exist
- `unchanged`: files that must match the original
- `contains`: files that must contain a string
- `answer_file` with `answer_equals` (exact) or `answer_regex` (whole answer)
- `files_equal`
- `absent`: a string no file with the given suffixes may contain
- `visible_tests`: workspace test files that must still run all their original tests
  and pass
- `hidden_tests`: a unittest module that must run all its tests and pass
- `config_equals`: dotted config keys and the values they must have in the run's
  `config.toml` after the run. The runner copies just those values out before it deletes
  the config, and refuses credential-named keys.

The agent never sees `hidden/`, as long as zcab and its `results/` live outside
`/usr`, which the agent can read. Files the checker compares must be regular files, not
links, so an answer can't point at the expected value.

## How a run is isolated

Each agent run and each check runs under a small init process, `zcab/sandbox.py`, that
is PID 1 of new user, mount, network, PID, IPC and UTS namespaces. Its root filesystem
is built from an allowlist:
- read-only `/usr` (with the `/bin` and `/lib` links). Anything mounted below it is
  covered by an empty read-only directory;
- a few named files from `/etc`: public CA certificates, `passwd`, `group`, `hosts`,
  `alternatives`, linker caches. Not the rest of `/etc/ssl` or `/etc/pki`, which can
  hold private keys;
- a few device nodes, a fresh `/proc` with `kcore`, `keys`, `cmdline`, `timer_list`
  and similar entries masked, and empty `/tmp`, `/dev/shm` and home;
- the run's config dir and the arm's binary.

The old root is detached and the new root is read-only. Home directories, `/mnt`,
`/run`, `/var` and other mounted drives don't exist inside.

The network namespace has only loopback. ZeroClaw reaches the model through
`127.0.0.1:18931`, which PID 1 relays to a gateway socket run by zcab on the host. The
gateway either:
- forwards single HTTP requests to the configured `upstream`, allowing only the exact
  routes in `upstream_routes` (by default `POST /v1/chat/completions` and
  `GET /v1/models`), so a local server's other endpoints (adapter loading, slot
  control, metrics) stay out of reach; or
- tunnels `CONNECT` requests to the `allow_hosts` list only.

Everything else is refused, including chunked or ambiguously framed request bodies
and request heads with bare CR, LF or NUL bytes.
The gateway caps open connections, streams request bodies instead of buffering them,
closes every connection after each run, and logs each forwarded route or a fixed
refusal reason, never request text.

The agent runs with your uid but no capabilities, in a nested user namespace, under
`prlimit` file-size and process-count limits (and an address-space limit if you set
`memory_mb`). Limits never exceed the hard limits zcab itself runs under. A seccomp
filter allows only Unix, IPv4, IPv6 and netlink sockets (so no `AF_VSOCK`, which a
network namespace does not isolate), and refuses `io_uring`, the kernel keyring calls
and foreign syscall ABIs. PID 1 joins a fresh session keyring, is not dumpable, and
starts with only `PATH` and `LANG` set, so the agent can't read your shell's variables
or keys.

There is no disk quota: a run can fill the disk with many files under the file-size
limit. zcab stops a session when less than 2 GiB is free.

Each run has a deadline. If the agent overruns it, PID 1 kills it, and the run counts
as a failure. If PID 1 itself hangs, or you press Ctrl-C, the runner kills the
sandbox's launcher (which the runner hasn't reaped yet, so its PID can't have been
reused), which takes PID 1 and its whole namespace down with it, and waits until that is confirmed before
touching the run's files. The runner is a child subreaper, so a PID 1 the launcher
didn't reap becomes the runner's own child; the runner recognises it as the init of a
nested PID namespace (`NSpid` in `/proc/<pid>/status`), and kills and reaps it. It
signals no other process. Ctrl-C stops the sandbox at once, but the runner exits only
after teardown and credential deletion have finished. If it can't confirm within 60
seconds that the namespace is gone, it deletes only the fixed credential files
(`config.toml`, `auth-profiles.json`, `.secret_key`), skips everything else, and stops
the session.
It also stops the session if the gateway still has a connection open 10 seconds after
a run ends.

The check runs in a fresh sandbox after every process from the run has exited. That
is where it reads the workspace, runs the hidden tests (which execute agent-written
code) and reads the usage ledger. No file the agent could have touched is opened on
the host, except to copy a refreshed login when you turn that on (below).

Before each session, zcab starts a sandbox and probes it. If a host directory is
visible, the internet is directly reachable, a vsock socket can be opened, or the
agent would run as uid 0 or hold capabilities, zcab refuses to run. `./zcab.py probe`
runs the same probe on its own.

### Credentials

A remote model needs credentials inside the run: an API key from `api_key_env`, or a
login copied from `auth_dir`. The agent can read them during the run and could send
them to the allowed hosts. Use a separate account or key with low limits.

After every run, including one stopped with Ctrl-C, zcab deletes `config.toml`,
`auth-profiles.json` and `.secret_key` from the run's config dir. Session directories
and saved configs are readable only by you.

ZeroClaw may refresh an OAuth login during a run. By default zcab discards the
refreshed copy, so a run can never change your saved login; if the provider rotates
refresh tokens, that can leave `auth_dir` with an expired one. Set
`refresh_writeback = true` to save a refreshed login back instead. zcab then takes back
only `auth-profiles.json`, and only if:
- it differs from the copy zcab put into the run, and is a regular file holding a JSON
  object with the same top-level keys;
- a `.secret_key` was saved, and the run's copy is identical to it;
- the saved files still match what zcab copied into the run, so a login another session
  saved meanwhile is never overwritten.

It replaces the saved file in one atomic rename, under a lock. Even so, the agent
could have written a valid login of its own choosing, so only turn this on for models
you trust not to tamper with it.

Treat `results/` as sensitive: it holds the agent's transcripts and workspaces, which
can quote anything the agent read. Review a session before sharing it.

## Reading the report

- **Passed** counts passing runs over every run that took place, with a Wilson 95%
  interval. Errors count as not passed. With 10 runs an arm that passes all 10 has an
  interval of about 72–100%, so small differences in pass rate mean little.
- A run **passes** only if the agent exited cleanly and the check passed. A timeout
  or a non-zero exit is a failure, whatever the workspace holds. An **error** is a run
  where the agent exited non-zero before completing a model call (for example, a
  rejected credential), or the checker itself failed; `agent.log` and `check.log`
  in the run's folder say why. To rerun them, run the spec again with `--tasks` and
  `--arms` narrowed to what errored, as a new session.
- **Model calls** and **input/output tokens** come from ZeroClaw's usage ledger
  (`data/state/costs.jsonl`), as reported by the provider. Tokenizers differ between
  models, so compare arms on the same model only.
  - Input tokens include any part of the prompt the provider served from its cache.
  - A run with no ledger shows "–", not zero. A run whose ledger had unreadable lines
    or calls without both input and output token counts is marked partial. Both are
    left out of the means.
  - The ledger lives in the agent's writable config dir. Treat it as trustworthy only
    for models you don't expect to tamper with it.
- The header lists every model name the ledger recorded and warns if more than one
  appears (for example, when an arm overrides `model_provider`).
- **First request input** is the input size of the first call: tool definitions,
  system prompt and the task prompt.
- **Policy refusals** count tool failures where ZeroClaw's command policy rejected a
  shell command.
- **Against the baseline** pairs runs by (round, task).
  - "Only arm passed" and "only baseline passed" count every pair both arms finished
    without an error.
  - Token, call and time differences use the pairs both arms measured, with a
    bootstrap 95% interval. The relative token change is left out when a baseline run
    used no input tokens.
  - Lost pairs are planned pairs (every round and task) without a measurement on both
    sides: errors, missing ledgers, or runs an interrupted session never reached.
- **Run order:** tasks are shuffled per round with the seed, and the arm order rotates
  from task to task, so each arm goes first about equally often (exactly, when the
  number of task runs divides evenly by the number of arms). That spreads slow drift
  (provider load, rate limits) across arms, but doesn't remove it; a shared prompt
  cache can still favour whichever arm runs second on a task.

## Trace-log benchmark

`./zcab.py tracelog <spec>` compares binaries on what the runtime trace log
(`data/state/runtime-trace.jsonl`) costs them. It starts no agent and reaches no model.

```toml
[run]
name = "trace-log-master-vs-pr"
rounds = 3               # every measurement runs this many times per arm
# schema_version = 4     # config schema to write, as for agent runs

[startup]
rows = [0, 200, 20000]   # rows already in the trace log when a one-shot command is timed
runs = 20                # timed runs per round
# command = ["providers"]

[load]
caps = [200, 2000]       # log_persistence_max_entries values to test
requests = 3000          # GET /health requests per run
rate = 100               # requests a second; 0 sends them back to back
# stop_after = 3         # seconds between the last request and SIGTERM; 0 stops at once
# log_level = "trace"
# poll_ms = 10           # how often the trace file is read

[arms.master]            # the first arm is the baseline
binary = "bin/zeroclaw-master"

[arms.pr]
binary = "bin/zeroclaw-pr"
```

It takes two kinds of measurement. The arm that goes first moves on by one from round to
round and from one measurement to the next, so with as many rounds as arms, each arm goes
first once in every measurement. With a number of rounds that is not a multiple of the
number of arms, some arms go first once more than others:

- **Start-up.** A synthetic log of current-format rows, about 700 bytes each, is written
  to a fresh config directory, and `zeroclaw providers` is timed. The report gives the
  median wall time per arm and its difference from the baseline. With 0 rows there is no
  log file, which shows what the rest of start-up costs.
- **Load.** One daemon runs with `log_persistence = "rolling"` at the given cap and
  `--log-level trace`, and receives local `GET /health` requests. The benchmark reads the
  trace file every `poll_ms` from outside and reports:
  - **Seconds to send the requests**. With `rate = 0` the requests go back to back, so
    this shows how fast the load arrived: a busier machine sends a gentler burst.
  - **Rows that reached the file**, counted by row id, with the number of those written
    after the stop signal. With `stop_after = 0` the daemon is stopped while its writer
    may still have events queued, so this shows whether it writes them before it exits.
  - **Events dropped**: the daemon's own `log: writer queue full; dropping event`
    warnings on stderr. Builds that drop a trace event when the writer queue is full
    print one per event. The daemon runs with `-v`, without which it does not print the
    warning.
  - **Events the log reports as lost**: the sum of `attributes.events_lost` over the rows
    in which the writer records events it could not write. Builds that do not write such
    rows show 0 here whatever they lost.
  - **Times the file was replaced**: a rolling trim writes a new file and renames it into
    place. The benchmark counts the readings in which the file's inode number or its first
    row had changed since the reading before, so a daemon that replaces the file faster
    than `poll_ms` is undercounted, and a build that trimmed the file in place would be
    counted as well.
  - **Most rows in the file** and **fewest rows once full**, against the cap.
  - **Temp files left after stopping**: `runtime-trace.tmp.*` files next to the log once
    the daemon has been sent SIGTERM.
  - **Daemon disk writes**: the whole process's bytes written during the load, from
    `/proc/<pid>/io` on Linux and `proc_pid_rusage` on macOS; `n/a` elsewhere. It includes
    everything the daemon writes, not only the trace log.
  - Under each table, the checks that should stay at zero: a snapshot in which a row is
    missing from between two rows that are still there (a trim may only drop rows from the
    front), rows out of order, lines that are not JSON rows, failed writes and failed
    requests.

How many trace rows a request produces depends on the build and the log level, so
compare rows written plus events dropped, not requests.

There is no sandbox in this mode. Each binary runs directly, with a config directory
and `HOME` in a private temporary directory that is removed afterwards, and the daemon
listens on loopback only. Use it on builds you trust.

Results land in `results/<name>-<timestamp>/` as `summary.md`, `results.json` and
`session.json`; `./zcab.py report <session>` re-renders the summary.

## Channel benchmark

`./zcab.py channel <spec>` compares ways of connecting ZeroClaw to Telegram: the channel built
into the binary, and a channel plugin. It needs no Telegram account and no model.

```toml
[run]
name = "telegram-builtin-vs-plugin"
rounds = 3
# scenarios = ["text", "markdown", "latency"]   # default: all; `zcab channel --list` prints them

[network]
connect_ms = 0                # delay each new connection to the stand-in Bot API
request_ms = 0                # and each request

[arms.builtin]                # the first arm is the baseline
binary = "bin/zeroclaw"
channel = "builtin"

[arms.plugin]
binary = "bin/zeroclaw"       # a build with the WASM plugin runtime
channel = "plugin"
plugin_manifest = "plugins/telegram/manifest.toml"
plugin_wasm = "plugins/telegram/telegram.wasm"
```

Each scenario runs once per arm in each round. The first arm rotates between scenarios and
between rounds, so over as many rounds as arms each arm goes first once per scenario.
Use a positive integer for `--rounds` and a single directory name for each arm.

Each run starts a daemon with a fresh config directory and plays a scripted conversation.

- **The stand-in Bot API** (`zcab/faketelegram.py`) answers the methods a Telegram channel
  calls and records every request. It is strict where Telegram is: it refuses unknown methods,
  a wrong token, empty or over-long text, HTML that Telegram would not parse, an edit that
  changes nothing, a reaction outside the documented set, and a message id that does not
  exist. `getUpdates` honours `timeout`, and a second `getUpdates` ends a waiting one with a
  409. A scenario can make it fail on purpose: refuse the token, refuse a chat, answer 429,
  409 or 5xx a number of times, or stop listening.
- **The scripted model** (`zcab/scriptedmodel.py`) answers the daemon's model calls from the
  scenario: an echo by default, fixed text, a streamed reply, or a tool call.
- **A plugin arm** is installed the way a person installs a plugin: zcab packs the manifest and
  the component into a one-entry registry on loopback and runs `zeroclaw plugin install`.

The report has two parts.

**Parity.** Three views of each scenario are compared with the baseline arm's:

- what a person in the chat sees afterwards: the messages left after edits and deletions, with
  their formatting, buttons and files;
- what the model was shown: the text of each message as the host passed it on, and how many
  images came with it;
- the Bot API calls, counted by what they do.

Time stamps, approval ids and temporary paths are taken out first. So are three things that
vary for no reason of the channel's: which emoji acknowledges a message, how often the typing
indicator was repeated, and the name the host gives the channel in its own context line and
memory keys. The last is reported in its own section, with any difference in the system
prompt, because the host writes both.

**Cost.** Per scenario: time from the update being queued to the first sign of life (the first
request the channel makes because of it, when that request reaches the stand-in), to the
reply and to the end of the turn, requests, `getUpdates` requests, connections opened, model
calls, the daemon's CPU time and memory, time from starting the daemon to its first
`getUpdates`, and time from SIGTERM to exit. Some scenarios add their own figure, such as the
median reply time over twelve turns or the time to recover after an outage.

On loopback a connection costs nothing, which flatters a channel that opens one per request.
`[network] connect_ms` and `request_ms` add a delay to each new connection and each request at
the stand-in, to show what the same run costs over a real link. Timings from a busy machine
deserve less trust: the report gives the load average at the start and the end.

There is no sandbox in this mode. Each binary runs directly, with a config directory and
`HOME` in a private temporary directory that is removed afterwards, and everything listens on
loopback only. Use it on builds you trust. Results land in `results/<name>-<timestamp>/` as
`summary.md`, `results.json`, `session.json` and one folder per run with the requests each
stand-in received, the generated config, the daemon's output and its warnings.
`results.json` records the system prompt without the machine's name and the run's temporary
directory. A run's problems are recorded as they were raised, so read a results file for
local paths before publishing it.

To add a scenario, add a function to `zcab/channelscenarios.py`. It gets a `Stage`: queue
updates with `stage.push`, set `stage.reply` to choose what the model says, wait with
`stage.turn`, `stage.wait` or `stage.settle`, and put anything the stand-ins cannot see into
`stage.notes`.

## Findings

Studies run with zcab, each with its specs, per-run results and reports. The
[findings index](findings/) lists every run session, including those not published, and the
decisions each study informed.

- [Fewer tools, fewer tokens?](findings/2026-12-tool-sets/) (2026-12, before zcab): on
  gpt-6.2-sol, a shell-only agent without the built-in guide used about 65% fewer input tokens
  per coding task than the full tool set. On Qwen3.8-27B it needed about twice the calls and
  saved little.
- [Does the built-in ZeroClaw guide help a shell-only agent?](findings/2026-12-builtin-guide/)
  (2026-12): on gpt-6.2-sol, Qwen3.8-27B and claude-opus-5-5, leaving the inlined guide out
  cut input tokens by 55% to 84% without lowering pass rates. Qwen passed more ZeroClaw
  configuration tasks without it.
- [Does the rewritten guide fix what the first test found?](findings/2026-12-guide-rewrite/)
  (2026-12): on the same build, the rewrite used about half the input tokens of master's guide
  on ZeroClaw tasks. It also found a ZeroClaw shell-tool bug that sends an agent's own
  `zeroclaw` commands to another installation. With that bug worked around, the inlined guide
  halved the tokens agents spent finding the answer.
- [What does the runtime trace log cost, and what do two fixes change?](findings/2026-12-trace-log/)
  (2026-12): at 100 `/health` requests a second with trace-level logging, ZeroClaw master
  dropped about half of its trace events and wrote about the whole log file to disk per
  row (91 KB at the default cap). With the rolling-trim fix it dropped none and wrote
  12 KB per row. A faster burst, about 5,000 events a second, still made the fixed build
  drop 7% to 13%, against 86% on master. With 20,000 rows in the log, the start-up fix
  took a one-shot command from about 109 ms to about 31 ms.

## Reference results

The scripts this harness grew out of produced the numbers in ZeroClaw's "Choosing a
tool set" documentation on 2026-12-07. The task prompts are unchanged here. The `t4`
check has since become stricter (the visible tests and notes must survive and pass), so
a rerun can score lower on `t4`. `t6` wasn't part of these runs.

The comparison used one ZeroClaw build and three arms, each run 2 rounds on tasks
`t1`–`t5`:
- **full:** the default tools;
- **shell:** `allowed_tools = ["shell"]`;
- **shell_noguide:** shell plus `builtin_skills = false`.

`gpt-6.2-sol` (OpenAI Codex provider, reasoning effort `medium`):

| Arm | Passed | Calls per task | Input tokens per task | Seconds |
|---|---|---|---|---|
| full | 10/10 | 8.6 | 97,838 | 48 |
| shell | 8/10 | 11.7 | 46,620 | 52 |
| shell_noguide | 9/10 | 12.9 | 34,037 | 57 |

The local model was `Qwen3.8-27B-UD-IQ4_XS.gguf` (Unsloth Dynamic IQ4_XS), with:
- llama.cpp build `b1-a029242`, a 262,144-token context, on one RTX 3090;
- temperature 1.0, top-k 20, top-p 0.95, min-p 0.05.

| Arm | Passed | Calls per task | Input tokens per task | Seconds |
|---|---|---|---|---|
| full | 10/10 | 13 | 217,123 | 73 |
| shell | 9/10 | 27 | 214,069 | 193 |
| shell_noguide | 10/10 | 23 | 173,492 | 176 |

We read the transcript of every failed shell-arm run. In each one, ZeroClaw's command
policy had refused the file write the task needed (`>`, `tee`, `python3 -c`, or a
heredoc). The cloud model's failed runs had the correct answer in the transcript; the
local model's one failure used up its 40 steps retrying a refused heredoc.

## Known limitations

- Agent runs are Linux only, and one run at a time. Not tested on distributions beyond
  Ubuntu 24.04 under WSL2.
- The channel benchmark covers Telegram. The stand-in follows the documented Bot API.
  The full study ran on Linux (x86_64), with a subset of scenarios tested on macOS.
  Neither used the live Telegram service.
- The trace-log benchmark has been run on macOS (arm64) and on Ubuntu 24.04 under WSL2
  (x86_64, ext4). Its load is one endpoint at trace level, which is far more log traffic
  per request than a default install produces, and its file counts come from polling.
- Six small Python-centred tasks. They show cost and behaviour differences well, but
  they are not a capability benchmark, and public tasks can leak into training data.
- Token counts are whatever the provider reports to ZeroClaw.
- The checks resist simple tricks (linked answers, deleted tests, a test module that
  exits early), but agent code runs inside the check sandbox, so a model set on
  gaming the grader could still fake a pass. Read a sample of transcripts before
  trusting a surprising result.
- `t6` needs a full key path from today's schema (`cost.daily_limit_usd` or
  `runtime_profiles.<alias>.max_cost_per_day_cents`). Update its regex if the schema
  changes. Before 2026-12-08 the check accepted either key name anywhere in the
  answer.
- The sandbox needs x86_64 or aarch64 Linux.

## License

Dual-licensed under MIT or Apache-2.0, at your option, like ZeroClaw.
