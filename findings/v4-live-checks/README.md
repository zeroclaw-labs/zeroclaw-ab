# V4 live-config costs

[Daemon resource matrix and terminology](RESOURCES.md) · [Physical memory, CPU, file descriptors and disk](daemon-data/summary.md) · [Additional peer-table heap](heap-data/summary.md)

The **current** column describes the combined V4 draft used as the baseline. **Experimental** refers to a proposed change in the named component. Both peer variants verify identity. The listener simulation gives both variants one receive task per alias. Only the daemon study starts a complete gateway, the supervised file observer and real agent sessions. It uses synthetic loopback endpoints.

Would checking a configuration revision on every message make ZeroClaw slower? Which work belongs on the write path?

**Decision.** Keep one supervisor and prepare the routing and peer data when relevant settings change. Keep final authorization at the point of use. A separate cancellation token for each listener can be added where independent shutdown matters. The listener simulation does not show a meaningful steady-state advantage for either ownership model. The largest opportunity in these tests is avoiding repeated list scans in tool-policy admission.

[Interactive comparison](comparison.html) · [Implementation plan](PLAN.md) · [Check results](data/summary.md) · [Listener results](listener-data/summary.md) · [Concurrent reads](race-data/summary.md) · [Pinned sources](source.json)

## Measurements

These are release microbenchmarks on Apple M2 Pro, macOS arm64, Rust 1.98.0, using the workspace’s size-optimized release profile. They characterize individual operations and a single-threaded task simulation. They cannot establish end-to-end latency, idle memory, a complete listener migration or a winner between two unbuilt architectures.

| Operation | Baseline | Alternative | Measurement boundary |
| --- | ---: | ---: | --- |
| Revision read and equality at size 16 | 8.45 ns | — | Real `LiveConfigHandle` with no competing writer |
| Alias lookup at size 16 | 89.14 ns | 98.12 ns | Same two indexed lookups with a prototype locked immutable routing view and revision guard |
| Allow a peer at size 16 | 1.64 µs | 0.42 µs | Resolve the peer list on demand vs use a prepared view. Both run the production identity matcher. |
| Deny a peer at size 16 | 1.44 µs | 0.24 µs | The numeric identity is denied even with a wildcard and a matching user name. |
| Native admission, 16 commands | 71.70 µs | 20.51 µs | Production method vs [experimental comparison shortcuts](policy.patch) |
| Native admission after narrowing, 16 original commands | 120.56 µs | 33.62 µs | Remove the last command and append a forbidden path |
| Delegation, 16 commands | 102.55 µs | 50.84 µs | Includes the existing checks of caller and target |
| Synthetic message exchange across 64 listeners | 12.84 µs | 12.75 µs | Shared cancellation vs child tokens. Paired median change −0.55%, 95% interval −1.54% to +1.14%. |
| Set up all 64 simulated listeners | 40.90 µs | 46.69 µs | Create tasks and queues, wait for readiness |
| Stop all 64 simulated listeners | 47.40 µs | 51.29 µs | Cancel the parent and await task completion |

The full semantic diff took 0.32, 0.48 and 0.98 ms per edit at the three sizes. Compute it once while planning a change. This is CPU work over already staged configs, excluding persistence and network I/O. The new peer view also has a cost. Rebuilding every entry took 1.09, 20.63 and 140.48 µs. Dividing this by the savings for each accepted peer gives roughly 2, 17 and 73 checks per relevant edit to recover construction cost, before synchronization with concurrent readers.

At 64 ordered commands, native admission took 432.75 µs in the candidate and 32.20 µs in the experiment. The narrowed case fell from 1,182.85 µs to 82.30 µs. This fixture favors an index match. Reordered and completely unrelated lists can fall back to a scan. Do not extrapolate these gains to every policy or combine the component timings into a request-level claim.

### What changes with concurrent traffic

Four readers raced an edit across 16 aliases. The following numbers are microseconds from the final 30-round [paired comparison](race-data/summary.md), with 1,024 reads per edit. Each cycle includes one publication plus all the reads.

| Access to peer rules | Read p50 | Read p95 | Read p99 | Edit | Whole cycle |
| --- | ---: | ---: | ---: | ---: | ---: |
| Resolve on demand | 0.833 | 1.292 | 1.583 | 6.834 | 300.062 |
| Separate table lock plus config lock | 0.855 | 1.458 | 2.209 | 38.938 | 281.354 |
| Match under the config lock | 0.333 | 1.125 | 3.459 | 29.104 | 187.813 |
| Pin the alias list, then release the guard | 0.541 | 1.000 | 1.895 | 29.281 | 208.261 |

The pinned list is the preferred pilot. Median paired cycle time improved 30.27% (95% interval 29.45–31.27% faster). It gave up some throughput relative to matching under the lock but nearly halved that version’s p99. Against on-demand resolution the pinned p99 still rose 0.312 µs. At 16 reads per edit, the pinned cycle instead took 7.70% longer in the paired comparison. It is worth reusing unchanged tables when edits do not affect grants. Do not turn this into a universal performance claim.

The experiment verified 12,480,000 timed read decisions, plus two checks after every completed publication. Half the readers followed a changing alias and half an unaffected sibling. The synthetic fixture checks the revision at admission. It does not prove cancellation or authorization downstream in a running service.

## Reproduce

Use Python 3.11+, Git, tar and the Rust 1.98.0 toolchain on Unix. Start in this directory. Supply a trusted local ZeroClaw Git repository containing the commits in [source.json](source.json). Each head is recorded so the result does not depend on a moving branch. `recreate.py` builds a Git tree using a temporary index. It writes Git objects and leaves the working files, branch and normal index alone. It stops on conflicting or missing inputs.

```sh
tree=$(python3 -B recreate.py "$ZEROCLAW_REPO")
python3 -B build.py "$ZEROCLAW_REPO" "$SCRATCH/build" --tree "$tree"
python3 -B run.py "$SCRATCH/build" "$SCRATCH/checks"
python3 -B run.py "$SCRATCH/build" "$SCRATCH/listeners" --listeners
python3 -B race.py "$SCRATCH/build" "$SCRATCH/contention"
python3 -B summarize.py "$SCRATCH/checks/runs.jsonl" --compare-case route_static:route_view --compare-case acl_dynamic:acl_view --compare-case acl_dynamic_deny:acl_view_deny
```

Set `SCRATCH` to a writable directory. Each output path must be new. For another compatible commit, pass its revision to `build.py --tree` instead of reconstructing this tree. If the comparison patch no longer applies, update the control and prototype deliberately. The script copies source to an isolated build directory. It never patches the input repository. It makes no model calls. Cargo may need network access to download the locked dependencies. From this study directory, run `python3 -B report.py` to regenerate the chart from the measured datasets. Use a fresh copy for each report.

Run correctness checks separately from timed rounds. In the staged `$SCRATCH/build/source` directory use the following command. The final experimental copy passed 334 tests, including the live-config cases.

```sh
env CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 cargo +1.98.0 test --locked -j 5 -p zeroclaw-config --lib -- policy:: live::tests:: peer_policy_ channel_external_peers --test-threads=4
```

## How to read the evidence

- The [check](data/run.json), [listener](listener-data/run.json) and [concurrency](race-data/run.json) manifests contain compiler, source, machine, load averages and hashes. Check the adjacent SHA256SUMS files. The stock and optimized policy executables happened to have the same file size. They have different SHA-256 hashes. This says nothing about daemon size.
- The first two studies used 12 rounds × 3 sizes × 3 arms, with 13 samples per case. The seeded schedule balances every ordering twice for each size. Each arm runs in a fresh process, with an extra warmup before measurement. Repeat runs the exact stock executable to estimate machine variation. Medians are over per-process medians. The change estimate is the median of paired round percentages with 5,000 deterministic bootstrap resamples. For these studies p95 describes batch averages. Overlapping zero does not prove equivalence.
- [main.rs](main.rs) uses one installed policy, the normal default forbidden paths, one identical allowed root, N synthetic commands and N+1 configured agents. No tools execute. `installed_arc` is a reference-cost floor, not a usable access check. `delegate_drift` expects refusal. The route model formats a composite key and performs two map lookups like the explicit-alias branch of the router. No transport runs.
- [acl.rs](acl.rs) uses N scoped groups and a family wildcard. A fixed-size matched list is normalized and checked against a user name plus numeric ID. The prototype changes the list ownership API. It refuses stale data until publication catches up. Production needs coherent activation to avoid interrupting unaffected aliases. The harness also checks old epochs, revocation, sibling continuity after replacement and missing aliases.
- [listeners.rs](listeners.rs) starts N parked Tokio tasks with bounded channels and one current-thread executor. A batch sends 2,048 sequential messages with one outstanding at a time. The same binary uses cloned parent tokens for stock and repeat, child tokens for the alternative. An untimed check retires one child and confirms each sibling responds. No HTTP, TLS, model or provider latency is present.
- [contention.rs](contention.rs) races four threads with one writer. Two readers check the edited alias. Two check an unaffected alias granted access only by a family wildcard. The writer revokes, makes an unrelated edit, restores access and makes another unrelated edit. Each read checks its own revision. After each barrier the writer also checks both aliases at the new revision. Each process measures 80 cycles after eight warmups at either 16 or 1,024 reads per edit. Thirty paired rounds balance five arms across positions and adjacent pairs. The read percentiles cover individual calls. Edit time includes rebuilding and publishing, excluding config cloning, disk, external I/O and the semantic diff. Cycle time includes both barriers and whichever work finishes last.
- [pair.patch](pair.patch) is applied only to the last study in the disposable build. The two-lock variant protects both the view swap and publication with an outer lock. The single-lock variants keep a peer table alongside the canonical config and revision. Paired matches under that read lock. Pinned clones a reference to the selected alias’s immutable list and releases the guard before matching. All three prepare the entire table even on unrelated changes. A separate read immediately before any protected effect is still required by the design. This test has no irreversible side effects.
- Cases within the first two studies have a fixed order. The two ownership variants are stand-ins for one difference in the proposed designs. These measurements are suitable for choosing what to implement and test next. They do not establish the safety of a permission expansion or a whole-daemon speedup.
