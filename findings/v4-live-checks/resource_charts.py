"""Cards for the release daemon and separate heap experiments."""
from resource_report import daemon_groups, rows, med, HERE
from statistics import median


def render(panel, bars):
    groups = daemon_groups(*rows(HERE/"daemon-data"))
    _, heap = rows(HERE/"heap-data")

    def physical(x):
        return f"{x / 2**20:.1f} MiB"

    def number(x):
        return f"{x:,.0f}"

    choices = [(0, "No bot"), (1, "One bot total"), (2, "One bot per agent")]

    def daemon_cards(setting):
        cells = [(f"{n} agent" + ("" if n==1 else "s"), groups[n,n if setting == 2 else setting])
                 for n in (1,16,64)]
        metrics = [
            ("Configured, no RPC sessions", "configured", "footprint", physical),
            ("After one turn per agent", "warmed", "footprint", physical),
            ("All agents streaming", "held", "footprint", physical),
            ("Peak since launch", "final", "peak_footprint", physical),
            ("Resident memory during streaming", "held", "rss", physical),
            ("Open descriptors during streaming", "held", "fds", number),
            ("OS threads during streaming", "held", "threads", number),
            ("Idle CPU after warmup", "warmed", "core_pct", lambda x:f"{x:.3f}%"),
            ("CPU during 2 s after a file edit", "file_window", "cpu_ms", lambda x:f"{x:.2f} ms"),
            ("Switch one model while all stream", "switch", "wall_ms", lambda x:f"{x:.1f} ms"),
        ]
        result = []
        for name, stage, stat, formatter in metrics:
            values = [(label,med(group,stage,stat)) for label,group in cells]
            result.append(bars(name,values,formatter))
        return "".join(result)

    def change(agents,aliases):
        def sample(mode):
            return median(row["stats"]["total_retained_bytes"] for row in heap
                          if row["agents"]==agents and row["aliases"]==aliases and row["mode"]==mode)
        return sample("paired")-sample("dynamic")

    text = """
    <p><b>Current V4 draft.</b> Real release daemon with one config observer, permission checks at protected operations and one receive task per enabled bot alias. Each process uses temporary SQLite data and local mock services.</p>
    """
    text += panel("Daemon cost by agent count",choices,daemon_cards,1)
    text += """
    <p>Three runs per configuration. Memory shows macOS physical footprint unless labeled resident. These measures overlap. CPU percentage is relative to one core. One bot total belongs to the first agent. Zero bots still includes the gateway and RPC. The counts below come from a separate allocation experiment.</p>
    """
    text += panel("Experimental peer table",[(n,f"{n} agents" if n>1 else "1 agent") for n in (1,16,64)],
                  lambda n:bars("Additional retained heap",[
                      (f"{count} aliases" if count>1 else "1 alias", change(n,count))
                      for count in (1,16,64)],lambda x:f"{x:,.0f} B"),16)
    text += """
    <p>Only the extra allocation for resolved peer lists and alias keys is shown. Both versions still verify the sender. The prototype has no extra background verifier or live provider.</p>
    """
    return text
