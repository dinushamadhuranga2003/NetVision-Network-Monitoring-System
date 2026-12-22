"""NetVision 3 | Windows 11, Python 3 and psutil. Stop with Ctrl+C."""
import sqlite3
import argparse
from pathlib import Path
from contextlib import closing
import json
import re
import socket
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

import psutil

ADAPTERS = ("Wi-Fi", "Ethernet 5")
PUBLIC = {"Google DNS": "8.8.8.8", "Cloudflare DNS": "1.1.1.1",
          "Google hostname": "google.com"}
INTERVAL = 5


def gateways():
    # Read the current IPv4 default routes without changing Windows settings.
    script = """
    $ErrorActionPreference='Stop'
    $rows = @(Get-NetRoute -AddressFamily IPv4 -DestinationPrefix '0.0.0.0/0' |
        Sort-Object RouteMetric | Select-Object InterfaceAlias,NextHop)
    ConvertTo-Json -InputObject $rows -Compress
    """
    output = subprocess.check_output(
        ["powershell.exe", "-NoProfile", "-Command", script],
        timeout=12, stderr=subprocess.STDOUT)
    found = {}
    for row in json.loads(output.decode(errors="replace")):
        if row["NextHop"] != "0.0.0.0":
            found.setdefault(row["InterfaceAlias"], row["NextHop"])
    return found


def probe(host):
    try:
        ip = socket.gethostbyname(host)
    except socket.gaierror:
        return "DNS ERROR", "-"
    try:
        reply = subprocess.run(["ping.exe", "-4", "-n", "1", "-w", "1000", ip],
                               capture_output=True, timeout=4)
    except (OSError, subprocess.TimeoutExpired):
        return "PING ERROR", "-"
    output = reply.stdout.decode(errors="replace")
    if "TTL=" not in output.upper():
        return "NO REPLY", "-"
    match = re.search(r"time\s*([=<])\s*(\d+)\s*ms", output, re.I)
    if not match:
        return "ONLINE", "-"
    return "ONLINE", ("<" if match[1] == "<" else "") + match[2] + " ms"


def record(counts, status):
    # Name lookup failures do not count as packets sent.
    if status in ("ONLINE", "NO REPLY"):
        counts[0] += 1
        counts[1] += int(status == "NO REPLY")
    return f"{100 * counts[1] / counts[0]:.1f}%" if counts[0] else "-"


def traffic(old, new, elapsed, total):
    rates = []
    for i, field in enumerate(("bytes_recv", "bytes_sent")):
        change = max(0, getattr(new, field) - getattr(old, field))
        total[i] += change
        rates.append(change * 8 / elapsed / 1_000_000)
    return rates


# SQLite stores each completed cycle in a single transaction.
DB = Path(__file__).resolve().parent / "database" / "netvision.db"


def open_database():
    DB.parent.mkdir(exist_ok=True)
    db = sqlite3.connect(DB, timeout=5)
    db.execute("""CREATE TABLE IF NOT EXISTS samples (
        id INTEGER PRIMARY KEY, recorded INTEGER NOT NULL,
        adapters TEXT NOT NULL, checks TEXT NOT NULL)""")
    db.execute("CREATE INDEX IF NOT EXISTS sample_time ON samples(recorded)")
    return db


def save(db, timestamp, adapters, checks):
    with db:
        db.execute("INSERT INTO samples(recorded, adapters, checks) VALUES(?,?,?)",
                   (timestamp, json.dumps(adapters), json.dumps(checks)))
        # Keep a rolling week of data. SQLite reuses freed pages.
        db.execute("DELETE FROM samples WHERE recorded < ?", (timestamp - 7*86400,))


def history_view(db):
    print("Saved cycles:", db.execute("SELECT COUNT(*) FROM samples").fetchone()[0])
    for stamp, adapters, checks in db.execute(
            "SELECT recorded,adapters,checks FROM samples ORDER BY id DESC LIMIT 5"):
        print("\n", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(stamp)))
        for name, data in json.loads(adapters).items():
            if "down_mbps" in data:
                print(f"  {name}: down {data['down_mbps']:.2f}, up {data['up_mbps']:.2f} Mbps")
            else:
                print(" ", name, data["state"])
        for name, data in json.loads(checks).items():
            print(f"  {name}: {data['status']}  {data['latency']}  session loss {data['loss']}")


def main(db):
    totals = {name: [0, 0] for name in ADAPTERS}
    history, previous = {}, {}
    routes = {}
    refresh = 0
    with ThreadPoolExecutor(max_workers=5) as pool:
        while True:
            start = time.monotonic()
            if start >= refresh:
                try:
                    routes = gateways()
                except (OSError, subprocess.SubprocessError, ValueError):
                    print("Gateway lookup failed. Retrying in 30 seconds.")
                    routes = {}
                refresh = time.monotonic() + 30
            stats = psutil.net_if_stats()
            addresses = psutil.net_if_addrs()
            counters = psutil.net_io_counters(pernic=True, nowrap=False)
            now = time.monotonic()
            timestamp = int(time.time())
            adapters, checks, targets = {}, {}, {}

            print("\nNETVISION 3   ", time.strftime("%H:%M:%S"))
            for name in ADAPTERS:
                data = adapters[name] = {"state": "unavailable"}
                if name not in stats or not stats[name].isup or name not in counters:
                    print(name, "| disconnected or unavailable")
                    previous.pop(name, None)
                    continue
                ip = next((a.address for a in addresses.get(name, [])
                           if a.family == socket.AF_INET), "no IPv4")
                gateway = routes.get(name)
                print(f"{name} | IP {ip} | Gateway {gateway or 'unavailable'}")
                data.update(state="first sample", ip=ip, gateway=gateway)
                if gateway:
                    targets[name + " gateway"] = gateway
                if name in previous:
                    then, old = previous[name]
                    down, up = traffic(old, counters[name], now - then, totals[name])
                    rx, tx = totals[name]
                    data.update(state="up", down_mbps=down, up_mbps=up,
                                received_bytes=rx, sent_bytes=tx)
                    print(f"  Down {down:.2f} Mbps | Up {up:.2f} Mbps | "
                          f"Session received {rx/1e6:.2f} MB, sent {tx/1e6:.2f} MB")
                else:
                    print("  Measuring traffic... rates appear on the next check.")
                previous[name] = now, counters[name]
            targets.update(PUBLIC)  # Windows chooses the route for public targets.
            print(f"{'Target':<22}{'Status':<14}{'Latency':<12}Ping loss")
            for (name, host), (status, latency) in zip(
                    targets.items(), pool.map(probe, targets.values())):
                loss = record(history.setdefault((name, host), [0, 0]), status)
                checks[name] = dict(host=host, status=status, latency=latency, loss=loss)
                print(f"{name:<22}{status:<14}{latency:<12}{loss}")
            save(db, timestamp, adapters, checks)
            print("Cycle saved to SQLite.")
            time.sleep(max(0, INTERVAL - (time.monotonic() - start)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NetVision 3 for Windows")
    parser.add_argument("--history", action="store_true", help="Show the latest five saved cycles")
    args = parser.parse_args()
    try:
        print("Local database:", DB)
        with closing(open_database()) as db:
            if args.history:
                history_view(db)
            else:
                main(db)
    except KeyboardInterrupt:
        print("\nMonitoring stopped.")
    except (OSError, sqlite3.Error) as error:
        raise SystemExit(f"NetVision stopped: {error}")
