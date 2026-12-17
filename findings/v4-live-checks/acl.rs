//! Telegram-style admission after the sender's two identifiers are normalized.
//! One family wildcard plus one group per alias. The matched list stays the
//! same size as unrelated aliases grow. Only resolution moves to the writer.

use std::collections::HashMap;
use std::hint::black_box;
use std::sync::{Arc, RwLock};
use zeroclaw_config::{
    live::{ConfigRevision, LiveConfig, LiveConfigHandle},
    multi_agent::PeerGroupConfig,
    schema::{Config, peer_policy_admits},
};

type Sender = [&'static str; 2];
const ALLOWED: Sender = ["operator", "101"];
const BLOCKED: Sender = ["operator", "202"];

fn fixture(aliases: &[String]) -> Config {
    let mut cfg = Config::default();
    cfg.peer_groups.insert(
        "family".into(),
        PeerGroupConfig {
            channel: "telegram".into(),
            external_peers: vec!["*".into()],
            ..Default::default()
        },
    );
    for alias in aliases {
        cfg.peer_groups.insert(
            alias.clone(),
            PeerGroupConfig {
                channel: format!("telegram.{alias}").into(),
                external_peers: vec!["@operator".into(), "101".into(), "202".into()],
                ignore: vec!["202".into(), "blocked".into()],
                ..Default::default()
            },
        );
    }
    cfg
}

// Match TelegramChannel::normalized_peer_set, then the case-sensitive
// peer_policy_admits path used by zeroclaw-channels::allowlist.
fn normalize(peers: Vec<String>) -> Vec<String> {
    peers
        .into_iter()
        .map(|peer| peer.trim().trim_start_matches('@').to_owned())
        .filter(|peer| !peer.is_empty())
        .collect()
}

fn admits(peers: &[String], sender: &Sender) -> bool {
    peer_policy_admits(peers, sender, |entry, user| entry == user)
}

fn dynamic(live: &LiveConfigHandle, alias: &str, sender: &Sender) -> bool {
    let peers = live.read().channel_external_peers("telegram", alias);
    admits(&normalize(peers), sender)
}

struct View {
    revision: ConfigRevision,
    peers: HashMap<String, Vec<String>>,
}

fn build(cfg: &Config, revision: ConfigRevision, aliases: &[String]) -> Arc<View> {
    let peers = aliases
        .iter()
        .map(|alias| {
            let peers = normalize(cfg.channel_external_peers("telegram", alias));
            (alias.clone(), peers)
        })
        .collect();
    Arc::new(View { revision, peers })
}

// Keep both the view acquisition and the live revision check inside the
// timing window. Unknown aliases and stale views cannot use the wildcard.
fn prepared(
    live: &LiveConfigHandle,
    slot: &RwLock<Arc<View>>,
    alias: &str,
    sender: &Sender,
) -> bool {
    let view = Arc::clone(&slot.read().unwrap());
    let current = live.read();
    current.revision() == view.revision
        && view
            .peers
            .get(alias)
            .is_some_and(|peers| admits(peers, sender))
}

pub fn run(n: usize, b: &mut crate::Bench) {
    let aliases: Vec<_> = (0..n).map(|i| format!("desk{i}")).collect();
    let alias = aliases[0].as_str();
    let cfg = fixture(&aliases);
    let owner = LiveConfig::new(cfg.clone());
    let live = owner.handle();
    let revision = live.revision();
    let slot = RwLock::new(build(&cfg, revision, &aliases));
    let verify = |alias: &str, sender: Sender, expected| {
        assert_eq!(dynamic(&live, alias, &sender), expected);
        assert_eq!(prepared(&live, &slot, alias, &sender), expected);
    };
    for key in &aliases {
        verify(key, ALLOWED, true);
        verify(key, BLOCKED, false);
        verify(key, ["blocked", "101"], false);
        verify(key, ["visitor", "303"], true);
        verify(key, ["", ""], false);
    }
    assert!(!prepared(&live, &slot, "missing", &ALLOWED));
    let other = LiveConfig::new(cfg.clone());
    assert!(!prepared(&other.handle(), &slot, alias, &ALLOWED));

    b.case("acl_dynamic", || {
        dynamic(&live, black_box(alias), black_box(&ALLOWED))
    });
    b.case("acl_view", || {
        prepared(&live, &slot, black_box(alias), black_box(&ALLOWED))
    });
    b.case("acl_dynamic_deny", || {
        dynamic(&live, black_box(alias), black_box(&BLOCKED))
    });
    b.case("acl_view_deny", || {
        prepared(&live, &slot, black_box(alias), black_box(&BLOCKED))
    });
    // Construct and drop the complete view. No disk write or config clone.
    b.case("acl_view_build", || {
        build(black_box(&cfg), revision, &aliases)
    });

    // Revoke a queued sender. A publication invalidates the entire old
    // view until a matching replacement arrives, even for unchanged peers.
    let mut update = cfg;
    update
        .peer_groups
        .get_mut(alias)
        .unwrap()
        .ignore
        .push("101".into());
    let next = owner.next_revision().unwrap();
    let replacement = build(&update, next, &aliases);
    owner.publish(next, update).unwrap();
    assert!(!prepared(&live, &slot, alias, &ALLOWED));
    assert!(!prepared(&live, &slot, alias, &["visitor", "303"]));
    *slot.write().unwrap() = replacement;
    verify(alias, ALLOWED, false);
    verify(alias, BLOCKED, false);
    verify(alias, ["visitor", "303"], true);
    for key in &aliases[1..] {
        verify(key, ALLOWED, true);
    }
}
