//! Model-free V4 hot-path probes. Built inside the staged config crate.
mod acl;
use std::collections::HashMap;
use std::hint::black_box;
use std::sync::{Arc, RwLock};
use std::time::Instant;
use zeroclaw_config::{
    live::{ConfigRevision, LiveConfig, LiveConfigHandle},
    policy::{SecurityPolicy, dispatch::NativeToolPolicy},
    schema::{AliasedAgentConfig, Config, RiskProfileConfig},
};

struct Bench {
    n: usize,
    batches: usize,
    target_ns: u128,
}

impl Bench {
    fn case<T>(&mut self, name: &str, mut op: impl FnMut() -> T) {
        // Adapt once, then keep batch lengths fixed within the process.
        let mut sample = |iters: u64| {
            let start = Instant::now();
            for _ in 0..iters {
                black_box(op());
            }
            start.elapsed().as_nanos()
        };
        let mut iters = 1;
        black_box(sample(1));
        loop {
            let ns = sample(iters).max(1);
            if ns >= self.target_ns / 4 {
                iters = (iters as u128 * self.target_ns / ns).clamp(1, 8_000_000) as u64;
                break;
            }
            iters *= 4;
        }
        black_box(sample(iters));
        let ns: Vec<_> = (0..self.batches)
            .map(|_| sample(iters) as f64 / iters as f64)
            .collect();
        println!(
            "{}",
            serde_json::json!({"case":name,"n":self.n,"ns":ns,"iters":iters})
        );
    }
}

fn policy(b: &mut Bench) {
    let root = std::env::current_dir().unwrap();
    let mut cfg = Config {
        config_path: root.join("config.toml"),
        data_dir: root.join("data"),
        ..Default::default()
    };
    // Inert names only. We never execute a command or change a real grant.
    for i in 0..=b.n {
        cfg.agents.insert(
            format!("worker{i}"),
            AliasedAgentConfig {
                enabled: true,
                risk_profile: "local".into(),
                ..Default::default()
            },
        );
    }
    cfg.risk_profiles.insert(
        "local".into(),
        RiskProfileConfig {
            allowed_commands: (0..b.n).map(|i| format!("fixture{i}")).collect(),
            allowed_roots: vec![root.display().to_string()],
            ..Default::default()
        },
    );
    let agent = "worker0";
    let installed = Arc::new(SecurityPolicy::for_agent(&cfg, agent).unwrap());
    assert_eq!(installed.allowed_commands.len(), b.n);
    assert!(!installed.allowed_roots.is_empty());
    let owner = LiveConfig::new(cfg.clone());
    let live = owner.handle();
    let binding = NativeToolPolicy::new(live.clone(), agent, &cfg, installed.clone());
    let admitted = binding.admit(&installed).unwrap();
    assert!(Arc::ptr_eq(&installed, &admitted));
    assert!(binding.admit(&Arc::new((*installed).clone())).is_err());
    let rev = live.revision();
    b.case("revision_read", || {
        black_box(&live).revision() == black_box(rev)
    });
    b.case("installed_arc", || Arc::clone(black_box(&installed)));
    b.case("policy_admit", || {
        binding.admit(black_box(&installed)).unwrap()
    });
    b.case("delegate", || {
        binding
            .require_delegate(&live, &cfg, agent, black_box("worker1"))
            .unwrap()
    });

    let mut next = cfg.clone();
    let risk = next.risk_profiles.get_mut("local").unwrap();
    risk.allowed_commands.pop();
    risk.forbidden_paths
        .push(root.join("restricted").display().to_string());
    let changed = Config::semantic_changed_paths(&cfg, &next).unwrap();
    assert_eq!(changed.len(), 2);
    b.case("semantic_diff", || {
        Config::semantic_changed_paths(black_box(&cfg), black_box(&next)).unwrap()
    });
    owner
        .publish(owner.next_revision().unwrap(), next.clone())
        .unwrap();
    assert_ne!(live.revision(), rev);
    let narrowed = binding.admit(&installed).unwrap();
    assert_eq!(narrowed.allowed_commands.len(), b.n - 1);
    assert_eq!(
        narrowed.forbidden_paths.len(),
        installed.forbidden_paths.len() + 1
    );
    assert!(
        binding
            .require_delegate(&live, &cfg, agent, "worker1")
            .is_err()
    );
    b.case("policy_narrow", || {
        binding.admit(black_box(&installed)).unwrap()
    });
    b.case("delegate_drift", || {
        binding
            .require_delegate(&live, &cfg, agent, black_box("worker1"))
            .unwrap_err()
    });
    next.agents.get_mut(agent).unwrap().enabled = false;
    owner.publish(owner.next_revision().unwrap(), next).unwrap();
    assert!(binding.admit(&installed).is_err());

    // Exercise the matching fallback in both binaries, including denied changes.
    let mut child = (*installed).clone();
    child.allowed_commands.reverse();
    assert!(child.ensure_no_escalation_beyond(&installed).is_ok());
    child.allowed_commands.push("not_registered".into());
    assert!(child.ensure_no_escalation_beyond(&installed).is_err());
    child = (*installed).clone();
    child.forbidden_paths.clear();
    assert!(!installed.forbidden_paths.is_empty());
    assert!(child.ensure_no_escalation_beyond(&installed).is_err());
    child = (*installed).clone();
    child.allowed_roots = vec![root.join("nested")];
    assert!(child.ensure_no_escalation_beyond(&installed).is_ok());
    child.allowed_roots = vec![root.parent().unwrap().to_path_buf()];
    assert!(child.ensure_no_escalation_beyond(&installed).is_err());
}

// Structural model of the two indexed lookups in AgentRouter::resolve for
// an explicit alias. These are not real channels, pollers or network calls.
struct Routes {
    revision: ConfigRevision,
    owners: HashMap<String, String>,
    targets: HashMap<String, Arc<u64>>,
}

impl Routes {
    fn new(revision: ConfigRevision, n: usize) -> Self {
        Self {
            revision,
            owners: (0..n)
                .map(|i| (format!("telegram.desk{i}"), format!("worker{i}")))
                .collect(),
            targets: (0..n)
                .map(|i| (format!("worker{i}"), Arc::new(i as u64)))
                .collect(),
        }
    }

    fn get(&self, alias: &str) -> Option<Arc<u64>> {
        let owner = self.owners.get(&format!("telegram.{alias}"))?;
        self.targets.get(owner).cloned()
    }
}

fn lookup(handle: &LiveConfigHandle, view: &RwLock<Arc<Routes>>, alias: &str) -> Option<Arc<u64>> {
    let table = Arc::clone(&view.read().unwrap());
    let config = handle.read();
    if table.revision != config.revision() {
        return None;
    }
    table.get(alias)
}

fn routes(b: &mut Bench) {
    let owner = LiveConfig::new(Config::default());
    let handle = owner.handle();
    let revision = handle.revision();
    let table = Arc::new(Routes::new(revision, b.n));
    let view = RwLock::new(Arc::clone(&table));
    let key = format!("desk{}", b.n - 1);
    assert_eq!(table.get(&key), lookup(&handle, &view, &key));
    assert!(lookup(&handle, &view, "missing").is_none());
    b.case("route_static", || {
        black_box(&table).get(black_box(&key)).unwrap()
    });
    b.case("route_view", || {
        lookup(&handle, &view, black_box(&key)).unwrap()
    });
    let n = b.n;
    b.case("route_build", || Routes::new(revision, black_box(n)));
    owner
        .publish(owner.next_revision().unwrap(), Config::default())
        .unwrap();
    assert!(lookup(&handle, &view, &key).is_none());
}

fn main() {
    let mut args = std::env::args().skip(1);
    let n = args.next().unwrap().parse().unwrap();
    let batches = args.next().unwrap().parse().unwrap();
    let target_ns = args.next().unwrap().parse().unwrap();
    assert!(
        matches!(n, 1 | 16 | 64) && batches > 0 && (100_000..=100_000_000).contains(&target_ns)
    );
    let mut bench = Bench {
        n,
        batches,
        target_ns,
    };
    routes(&mut bench);
    acl::run(n, &mut bench);
    policy(&mut bench);
}
