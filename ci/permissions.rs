//! Model-free native permission checks for the hosted comparison.
//! Compile this file unchanged as a binary in each revision's config crate.
use std::hint::black_box;
use std::sync::Arc;
use std::time::Instant;
use zeroclaw_config::{
    live::{LiveConfig, LiveConfigHandle},
    policy::{
        SecurityPolicy,
        dispatch::{DispatchPolicyError, NativeToolPolicy},
    },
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

// The target in this fixture already exists in the installed configuration.
// Newer revisions also accept a later admission for a newly added target.
// Pass no later admission so the measured check is identical on both sides.
struct Delegation<'a> {
    policy: &'a NativeToolPolicy,
    live: &'a LiveConfigHandle,
    original: &'a Config,
    caller: &'a str,
}

trait DelegateProbe<Extra> {
    fn check(&self, ctx: &Delegation<'_>, target: &str) -> Result<(), DispatchPolicyError>;
}

impl<F> DelegateProbe<()> for F
where
    F: Fn(
        &NativeToolPolicy,
        &LiveConfigHandle,
        &Config,
        &str,
        &str,
    ) -> Result<(), DispatchPolicyError>,
{
    fn check(&self, ctx: &Delegation<'_>, target: &str) -> Result<(), DispatchPolicyError> {
        self(ctx.policy, ctx.live, ctx.original, ctx.caller, target)
    }
}

impl<F> DelegateProbe<Option<&Config>> for F
where
    F: Fn(
        &NativeToolPolicy,
        &LiveConfigHandle,
        &Config,
        &str,
        &str,
        Option<&Config>,
    ) -> Result<(), DispatchPolicyError>,
{
    fn check(&self, ctx: &Delegation<'_>, target: &str) -> Result<(), DispatchPolicyError> {
        self(ctx.policy, ctx.live, ctx.original, ctx.caller, target, None)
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
    b.case("policy_admit", || {
        binding.admit(black_box(&installed)).unwrap()
    });
    let existing = Delegation {
        policy: &binding,
        live: &live,
        original: &cfg,
        caller: agent,
    };
    assert!(cfg.agents.contains_key("worker1"));
    let delegate = |target: &str| NativeToolPolicy::require_delegate.check(&existing, target);
    delegate("worker1").unwrap();
    b.case("delegate", || delegate(black_box("worker1")).unwrap());

    let mut next = cfg.clone();
    let risk = next.risk_profiles.get_mut("local").unwrap();
    risk.allowed_commands.pop();
    risk.forbidden_paths
        .push(root.join("restricted").display().to_string());
    let changed = Config::semantic_changed_paths(&cfg, &next).unwrap();
    assert_eq!(changed.len(), 2);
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
    assert!(delegate("worker1").is_err());
    b.case("policy_narrow", || {
        binding.admit(black_box(&installed)).unwrap()
    });
    b.case("delegate_drift", || {
        delegate(black_box("worker1")).unwrap_err()
    });
    next.agents.get_mut(agent).unwrap().enabled = false;
    owner.publish(owner.next_revision().unwrap(), next).unwrap();
    assert!(binding.admit(&installed).is_err());
}

fn main() {
    let mut args = std::env::args().skip(1);
    let n = args.next().unwrap().parse().unwrap();
    let batches = args.next().unwrap().parse().unwrap();
    let target_ns = args.next().unwrap().parse().unwrap();
    assert!(
        matches!(n, 1 | 16 | 64) && batches > 0 && (100_000..=100_000_000).contains(&target_ns)
    );
    assert!(args.next().is_none());
    let mut bench = Bench {
        n,
        batches,
        target_ns,
    };
    policy(&mut bench);
}
