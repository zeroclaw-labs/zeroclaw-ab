//! A transport-free proxy for ownership overhead. No network or provider.
use std::time::Instant;
use tokio::sync::{mpsc, oneshot};
use tokio_util::sync::CancellationToken;

const MESSAGES: usize = 2048;

#[tokio::main(flavor = "current_thread")]
async fn main() {
    let args: Vec<_> = std::env::args().collect();
    let count: usize = args[1].parse().unwrap();
    let batches: usize = args[2].parse().unwrap();
    let split = match args[3].as_str() {
        "shared" => false,
        "child" => true,
        _ => panic!("expected shared or child"),
    };
    let mut setup = Vec::new();
    let mut transfer = Vec::new();
    let mut drain = Vec::new();
    for batch in 0..=batches {
        let start = Instant::now();
        let root = CancellationToken::new();
        let (tx, mut rx) = mpsc::channel::<(usize, usize)>(count);
        let mut workers = Vec::with_capacity(count);
        let mut inputs = Vec::with_capacity(count);
        let mut ready = Vec::with_capacity(count);
        let mut tokens = Vec::with_capacity(count);
        for i in 0..count {
            let token = if split {
                root.child_token()
            } else {
                root.clone()
            };
            tokens.push(token.clone());
            let (send, mut input) = mpsc::channel::<usize>(1);
            let (started, wait) = oneshot::channel();
            inputs.push(send);
            ready.push(wait);
            let tx = tx.clone();
            workers.push(tokio::spawn(async move {
                started.send(()).unwrap();
                loop {
                    tokio::select! {
                        biased;
                        () = token.cancelled() => return,
                        message = input.recv() => {
                            tx.send((i, message.unwrap())).await.unwrap();
                        }
                    }
                }
            }));
        }
        for r in ready {
            r.await.unwrap();
        }
        let boot = start.elapsed().as_nanos();
        let started = Instant::now();
        for seq in 0..MESSAGES {
            let i = seq % count;
            inputs[i].send(seq).await.unwrap();
            assert_eq!(rx.recv().await, Some((i, seq)));
        }
        let per_msg = started.elapsed().as_nanos() as f64 / MESSAGES as f64;
        // A separate, untimed isolation check. No real adapters are involved.
        if batch == 0 && split && count > 1 {
            tokens[0].cancel();
            workers.remove(0).await.unwrap();
            assert!(tokens[0].is_cancelled());
            assert!(!root.is_cancelled());
            for i in 1..count {
                inputs[i].send(MESSAGES).await.unwrap();
                assert_eq!(rx.recv().await, Some((i, MESSAGES)));
            }
        }
        let started = Instant::now();
        root.cancel();
        for worker in workers {
            worker.await.unwrap();
        }
        let stop = started.elapsed().as_nanos();
        assert!(tokens.iter().all(CancellationToken::is_cancelled));
        if batch > 0 {
            setup.push(boot as f64);
            transfer.push(per_msg);
            drain.push(stop as f64);
        }
    }
    for (name, ns, iters) in [
        ("listener_setup", setup, 1),
        ("message_roundtrip", transfer, MESSAGES),
        ("listener_drain", drain, 1),
    ] {
        println!(
            "{}",
            serde_json::json!({"case":name,"n":count,"ns":ns,"iters":iters})
        );
    }
}
