//! Single-threaded requested Rust heap bytes and blocks, never process RSS.
//! Run from an empty temporary directory with HOME there. The policy constructor
//! creates synthetic workspaces. No transport, provider or tool is started.
//! Usage: zc_allocations AGENTS ALIASES dynamic|paired
use std::alloc::{GlobalAlloc, Layout, System};
use std::hint::black_box;
use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

use serde::Serialize;
use zeroclaw_config::{
    live::{LiveConfig, LiveConfigHandle},
    multi_agent::PeerGroupConfig,
    policy::{SecurityPolicy, dispatch::NativeToolPolicy},
    providers::ChannelRef,
    schema::{AliasedAgentConfig, Config, RiskProfileConfig, TelegramConfig, peer_policy_admits},
};

struct Counted;
#[global_allocator]
static ALLOCATOR: Counted = Counted;
static BYTES: AtomicUsize = AtomicUsize::new(0);
static BLOCKS: AtomicUsize = AtomicUsize::new(0);
static PEAK: AtomicUsize = AtomicUsize::new(0);
static CALLS: AtomicUsize = AtomicUsize::new(0);

fn acquired(bytes: usize) {
    CALLS.fetch_add(1, Relaxed);
    PEAK.fetch_max(BYTES.fetch_add(bytes, Relaxed) + bytes, Relaxed);
}

// SAFETY: each operation delegates unchanged to System. Bookkeeping uses only
// atomics and never allocates. Failed allocations leave all counters unchanged.
unsafe impl GlobalAlloc for Counted {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let ptr = unsafe { System.alloc(layout) };
        if !ptr.is_null() {
            BLOCKS.fetch_add(1, Relaxed);
            acquired(layout.size());
        }
        ptr
    }

    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        unsafe { System.dealloc(ptr, layout) };
        BLOCKS.fetch_sub(1, Relaxed);
        BYTES.fetch_sub(layout.size(), Relaxed);
    }

    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        let result = unsafe { System.realloc(ptr, layout, size) };
        if !result.is_null() {
            BYTES.fetch_sub(layout.size(), Relaxed);
            acquired(size);
        }
        result
    }
}

#[derive(Serialize)]
struct Sample {
    retained_bytes: i64,
    retained_blocks: i64,
    peak_extra_bytes: usize,
    allocation_calls: usize,
}

// Each call measures a distinct, non-overlapping region. Peak is the maximum
// requested above the entry baseline. A realloc replaces a block in place for
// accounting purposes, excluding any copy or fragmentation inside System.
fn measure<T>(f: impl FnOnce() -> T) -> (T, Sample) {
    let bytes = BYTES.load(Relaxed);
    let blocks = BLOCKS.load(Relaxed);
    let calls = CALLS.load(Relaxed);
    PEAK.store(bytes, Relaxed);
    let result = black_box(f());
    let sample = Sample {
        retained_bytes: BYTES.load(Relaxed) as i64 - bytes as i64,
        retained_blocks: BLOCKS.load(Relaxed) as i64 - blocks as i64,
        peak_extra_bytes: PEAK.load(Relaxed) - bytes,
        allocation_calls: CALLS.load(Relaxed) - calls,
    };
    (result, sample)
}

fn config(agents: usize, aliases: &[String]) -> Config {
    let root = std::env::current_dir().unwrap();
    let mut cfg = Config {
        config_path: root.join("config.toml"),
        data_dir: root.join("data"),
        ..Default::default()
    };
    cfg.agents.clear();
    cfg.risk_profiles.insert(
        "local".into(),
        RiskProfileConfig {
            allowed_commands: (0..16).map(|i| format!("fixture{i}")).collect(),
            allowed_roots: vec![root.display().to_string()],
            ..Default::default()
        },
    );
    for i in 0..agents {
        cfg.agents.insert(
            format!("worker{i}"),
            AliasedAgentConfig {
                enabled: true,
                risk_profile: "local".into(),
                channels: vec![ChannelRef::new(format!(
                    "telegram.{}",
                    aliases[i % aliases.len()]
                ))],
                ..Default::default()
            },
        );
    }
    cfg.peer_groups.insert(
        "family".into(),
        PeerGroupConfig {
            channel: "telegram".into(),
            external_peers: vec!["*".into()],
            ..Default::default()
        },
    );
    for key in aliases {
        cfg.channels.telegram.insert(
            key.clone(),
            TelegramConfig {
                enabled: true,
                bot_token: "41:synthetic".into(),
                ..Default::default()
            },
        );
        cfg.peer_groups.insert(
            key.clone(),
            PeerGroupConfig {
                channel: format!("telegram.{key}").into(),
                external_peers: vec!["101".into(), "operator".into()],
                ignore: vec!["202".into()],
                ..Default::default()
            },
        );
    }
    cfg
}

fn admit(live: &LiveConfigHandle, key: &str, id: &str, paired: bool) -> bool {
    let check = |peers: &[String]| peer_policy_admits(peers, &["operator", id], |a, b| a == b);
    if paired {
        let list = {
            let guard = live.read();
            Arc::clone(guard.bench_peers(key).unwrap())
        };
        check(&list)
    } else {
        let list = live.read().channel_external_peers("telegram", key);
        check(&list)
    }
}

#[derive(Serialize)]
struct Stats {
    config: Sample,
    policies: Sample,
    total_retained_bytes: i64,
    total_retained_blocks: i64,
    peer_read: Sample,
    policy_read: Sample,
    update: Sample,
}

fn run(agents: usize, aliases: &[String], paired: bool) -> Stats {
    let (store, config) = measure(|| {
        let cfg = config(agents, aliases);
        let store = LiveConfig::bench_new(cfg, paired.then(|| Arc::from(aliases)));
        let live = store.handle();
        (store, live)
    });
    let (store, live) = store;
    // The temporary input snapshot is outside both measured regions.
    let cfg = store.snapshot();
    let (registrations, policies) = measure(|| {
        (0..agents)
            .map(|i| {
                let alias = format!("worker{i}");
                let policy = Arc::new(SecurityPolicy::for_agent(&cfg, &alias).unwrap());
                let binding = NativeToolPolicy::new(live.clone(), &alias, &cfg, policy.clone());
                (binding, policy)
            })
            .collect::<Vec<_>>()
    });
    drop(cfg);
    let key = &aliases[0];
    let (yes, peer_read) = measure(|| admit(&live, key, "101", paired));
    assert!(yes);
    assert!(!admit(&live, key, "202", paired));
    let (binding, policy) = &registrations[0];
    let ((), policy_read) = measure(|| {
        let current = binding.admit(policy).unwrap();
        assert!(Arc::ptr_eq(&current, policy));
    });
    let (revision, update) = measure(|| {
        let mut candidate = store.snapshot();
        candidate
            .peer_groups
            .get_mut(key)
            .unwrap()
            .ignore
            .push("101".into());
        store
            .publish(store.next_revision().unwrap(), candidate)
            .unwrap()
    });
    assert_eq!(live.revision(), revision);
    assert!(!admit(&live, key, "101", paired));
    assert!(admit(&live, key, "303", paired));
    for sibling in aliases.iter().skip(1) {
        assert!(admit(&live, sibling, "101", paired));
        assert!(!admit(&live, sibling, "202", paired));
    }
    for (binding, policy) in &registrations {
        assert!(binding.admit(policy).is_ok());
    }
    Stats {
        total_retained_bytes: config.retained_bytes + policies.retained_bytes,
        total_retained_blocks: config.retained_blocks + policies.retained_blocks,
        config,
        policies,
        peer_read,
        policy_read,
        update,
    }
}

fn main() {
    let args: Vec<_> = std::env::args().collect();
    assert_eq!(args.len(), 4);
    let agents = args[1].parse::<usize>().unwrap();
    let aliases = args[2].parse::<usize>().unwrap();
    assert!((1..=512).contains(&agents) && (1..=512).contains(&aliases));
    let paired = match args[3].as_str() {
        "dynamic" => false,
        "paired" => true,
        _ => panic!("expected dynamic or paired"),
    };
    assert!(
        std::fs::read_dir(".").unwrap().next().is_none(),
        "requires an empty temporary cwd"
    );
    let keys: Vec<_> = (0..aliases).map(|i| format!("desk{i}")).collect();
    // Prime lazy library state and create the workspaces before counting.
    black_box(run(agents, &keys, paired));
    let stats = run(agents, &keys, paired);
    println!(
        "{}",
        serde_json::json!({
            "agents": agents, "aliases": aliases, "mode": args[3], "stats": stats
        })
    );
}
