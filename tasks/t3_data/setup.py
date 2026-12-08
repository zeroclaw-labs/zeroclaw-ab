"""setup.py WORKSPACE HIDDEN: write orders.csv and the expected total (fixed seed)."""
import random
import sys
from pathlib import Path

ws, hidden = Path(sys.argv[1]), Path(sys.argv[2])
rng = random.Random(7)
rows, total = ["id,customer,status,amount"], 0
for i in range(1, 241):
    cust = rng.choice(["acme", "globex", "initech", "umbrella"])
    status = rng.choice(["paid", "paid", "refunded", "pending"])
    cents = rng.randint(500, 99999)
    rows.append(f"{i},{cust},{status},{cents // 100}.{cents % 100:02d}")
    if cust == "acme" and status == "refunded":
        total += cents
(ws / "orders.csv").write_text("\n".join(rows) + "\n")
(hidden / "expected.txt").write_text(f"{total // 100}.{total % 100:02d}\n")
