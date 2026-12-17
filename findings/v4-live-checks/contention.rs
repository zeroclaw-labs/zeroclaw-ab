//! Four readers race one serialized publication. Isolate ACL resolution and
//! view replacement. No disk, polling, network, or provider work here.
use std::collections::HashMap;
use std::sync::{Arc, Barrier, RwLock};
use std::time::Instant;
use zeroclaw_config::live::{ConfigRevision, LiveConfig};
use zeroclaw_config::multi_agent::PeerGroupConfig;
use zeroclaw_config::schema::{Config, peer_policy_admits};

type View = HashMap<String, Vec<String>>;
const READERS: usize = 4;
const CYCLES: usize = 80;
const WARMUP: usize = 8;

fn build(config: &Config, keys: &[String]) -> View {
    keys.iter()
        .map(|key| (key.clone(), config.channel_external_peers("telegram", key)))
        .collect()
}

fn allowed(peers: &[String]) -> bool {
    peer_policy_admits(peers, &["operator", "101"], |a, b| a == b)
}

fn quantile(values: &[u64], p: usize) -> u64 {
    values[(values.len() * p).div_ceil(100) - 1]
}

fn main() {
    let args: Vec<_> = std::env::args().collect();
    let n: usize = args[1].parse().unwrap();
    let calls: usize = args[2].parse().unwrap();
    let mode = args[3].as_str();
    assert!(matches!(mode, "view" | "dynamic" | "paired" | "pinned"));
    assert!(n >= 2);
    let keys: Vec<_> = (0..n).map(|i| format!("desk{i}")).collect();
    let mut original = Config::default();
    original.peer_groups.insert(
        "common".into(),
        PeerGroupConfig {
            channel: "telegram".into(),
            external_peers: vec!["*".into()],
            ..Default::default()
        },
    );
    for key in &keys {
        original.peer_groups.insert(
            key.clone(),
            PeerGroupConfig {
                channel: format!("telegram.{key}").into(),
                external_peers: vec!["101".into(), "operator".into()],
                ..Default::default()
            },
        );
    }
    // The sibling is registered but depends entirely on the family grant.
    original.peer_groups.remove(&keys[n - 1]);
    let mut denied = original.clone();
    denied
        .peer_groups
        .get_mut(&keys[0])
        .unwrap()
        .ignore
        .push("101".into());
    let store = LiveConfig::bench_new(
        original.clone(),
        matches!(mode, "paired" | "pinned").then(|| keys.clone().into()),
    );
    let handle = store.handle();
    let view: RwLock<(ConfigRevision, Arc<View>)> =
        RwLock::new((handle.revision(), Arc::new(build(&original, &keys))));
    let read = |key: &str| {
        if mode == "paired" {
            let cfg = handle.read();
            return (cfg.revision(), allowed(cfg.bench_peers(key).unwrap()));
        }
        if mode == "pinned" {
            let (rev, peers) = {
                let cfg = handle.read();
                (cfg.revision(), Arc::clone(cfg.bench_peers(key).unwrap()))
            };
            return (rev, allowed(&peers));
        }
        if mode == "view" {
            // A writer takes the same outer lock for publication AND swap.
            // Readers pin one matching table before evaluating the sender.
            let (revision, peers) = {
                let table = view.read().unwrap();
                let revision = handle.revision();
                assert_eq!(revision, table.0);
                (revision, Arc::clone(&table.1))
            };
            (revision, allowed(&peers[key]))
        } else {
            let (revision, peers) = {
                let cfg = handle.read();
                (cfg.revision(), cfg.channel_external_peers("telegram", key))
            };
            (revision, allowed(&peers))
        }
    };
    let start = Barrier::new(READERS + 1);
    let end = Barrier::new(READERS + 1);
    let mut edits = Vec::with_capacity(CYCLES);
    let mut cycles = Vec::with_capacity(CYCLES);
    let mut reads = Vec::with_capacity(CYCLES * calls * READERS);
    std::thread::scope(|scope| {
        let mut threads = Vec::new();
        for i in 0..READERS {
            let affected = i % 2 == 0;
            let key = if affected { &keys[0] } else { &keys[n - 1] };
            let (start, end, read) = (&start, &end, &read);
            threads.push(scope.spawn(move || {
                let mut times = Vec::with_capacity(CYCLES * calls);
                for round in 0..CYCLES + WARMUP {
                    start.wait();
                    for _ in 0..calls {
                        let t = Instant::now();
                        let (revision, answer) = read(key);
                        let ns = t.elapsed().as_nanos() as u64;
                        assert_eq!(
                            answer,
                            !affected || matches!(revision.sequence() % 4, 0 | 3)
                        );
                        if round >= WARMUP {
                            times.push(ns);
                        }
                    }
                    end.wait();
                }
                times
            }));
        }
        for round in 0..CYCLES + WARMUP {
            // Revoke, change an unrelated field, restore, change it back.
            let mut candidate = if round % 4 < 2 {
                denied.clone()
            } else {
                original.clone()
            };
            candidate.gateway.port = if matches!(round % 4, 1 | 2) {
                8123
            } else {
                8124
            };
            let next = store.next_revision().unwrap();
            let cycle_start = Instant::now();
            start.wait();
            let t = Instant::now();
            if mode == "view" {
                let next_view = Arc::new(build(&candidate, &keys));
                let mut guard = view.write().unwrap();
                store.publish(next, candidate).unwrap();
                *guard = (next, next_view);
            } else {
                store.publish(next, candidate).unwrap();
            }
            let edit_ns = t.elapsed().as_nanos() as u64;
            end.wait();
            let elapsed = cycle_start.elapsed().as_nanos() as u64;
            assert_eq!(read(&keys[0]), (next, round % 4 >= 2));
            assert_eq!(read(&keys[n - 1]), (next, true));
            if round >= WARMUP {
                edits.push(edit_ns);
                cycles.push(elapsed);
            }
        }
        for task in threads {
            reads.extend(task.join().unwrap());
        }
    });
    reads.sort_unstable();
    println!(
        "{}",
        serde_json::json!({"n":n,"readers":READERS,"reads_per_thread":calls,
      "read_p50_ns":quantile(&reads,50),"read_p95_ns":quantile(&reads,95),
      "read_p99_ns":quantile(&reads,99),"edit_ns":edits,"cycle_ns":cycles})
    );
}
