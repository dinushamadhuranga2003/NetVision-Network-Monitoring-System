# NetVision | Network monitoring for Windows

NetVision helps answer a common troubleshooting question. When a website stops loading, can the laptop still reach its local gateway? The dashboard compares gateway replies with public ping results, shows traffic on each adapter and records incidents for later review.

**Windows 11 · Python 3.13 · SQLite · JavaScript · Telegram Bot API · ReportLab**

## Quick start

Extract or clone the project into a writable folder. Open PowerShell there with Python 3.13 installed.

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\NetVision_Plus.cmd
```

The launcher opens [NetVision Plus](http://127.0.0.1:8766/) on this PC. Allow a few cycles for the charts to populate. Press Enter at the token prompt to skip alerts. Keep the console open and press Ctrl+C to stop. For later runs, double-click `NetVision_Plus.cmd`.

## What to look for

| View | What it shows |
| --- | --- |
| Overview | Per-adapter download and upload rates, gateway latency and a public reachability timeline over 5, 15 or 60 minutes |
| Topology | Logical groups for the laptop, gateways and monitored targets. Select a ping target to open its chart. |
| Incidents | Repeated failures, the first observed failure time and the next observed reply when available |

## Data flow

```mermaid
flowchart TD
    A[Windows adapters and ping checks] --> B[Python monitor]
    B --> C[(Local SQLite history)]
    C --> D[Browser dashboard]
    C --> E[PDF reports]
    C --> F[Alert rules]
    F --> G[Telegram private chat]
```

- **Collection.** `monitor_v3.py` uses Windows PowerShell to read gateways, Windows ping for IPv4 probes and psutil for byte counters. It aims for one cycle every five seconds. Slow DNS lookups or system delays can lengthen a cycle.
- **Storage.** Completed cycles go to `database/netvision.db`. The monitor removes records older than seven days as new samples arrive. The dashboard reads up to 721 recent cycles.
- **Reporting.** The launcher starts a rolling 24-hour PDF and generates a report for the previous local day shortly after midnight while running. PDFs remain under `reports` until removed. For a separate snapshot run `venv\Scripts\python.exe netvision_report.py`.
- **Alerts.** The optional Telegram worker reads new samples, sends warnings after three consecutive bad checks and sends recovery after two healthy checks. Delivery retries while offline. Pending alerts are stored under the Windows user’s local application data folder.

## Reading the numbers

Public reachability is the fraction of usable cycles with at least one reply from the three public targets. Missing cycles are excluded. A saved cycle with three missed probes is different from a period when the laptop was off.

The ping table shows cumulative loss since the monitor started. DNS lookup failures are counted separately from unanswered pings. A target can filter ICMP, so a missed ping alone does not prove an outage. Pinging a DNS server tests IP reachability, not its ability to answer DNS queries. A hostname ping does not test HTTPS.

Traffic is the change in adapter byte counters divided by elapsed time, expressed in Mbps. Selecting an adapter changes its traffic and gateway readings. Windows selects the route for public probes. The map represents monitored relationships, not a discovered physical network.

The incident view and report record the first reply following three or more consecutive failures. A gap over 15 seconds interrupts the sequence. Alerts wait for two healthy checks to reduce repeated notifications. The high-latency alert uses a 250 ms threshold on at least two public targets.

## Configure your lab

The default adapter labels are `Wi-Fi` and `Ethernet 5`. Check your labels with `Get-NetAdapter`. For different adapters, update the names consistently in the monitor, dashboard selector, alert rules and report. A missing secondary adapter is expected on many laptops.

For an optional private device you own or have permission to monitor, stop the launcher and use two PowerShell terminals. Substitute its actual private address for the example.

```powershell
# Terminal 1
.\venv\Scripts\python.exe topology.py --device "Lab phone" 192.168.1.105
# Terminal 2
.\venv\Scripts\python.exe dashboard_plus.py
```

Custom devices appear in the ping results. Default alert and report rules cover the original targets only. The original dashboard modules are included for compatibility with the optional device command.

## Optional Telegram setup

Use a dedicated bot created through [BotFather](https://t.me/BotFather). Open the bot’s private chat and press Start. Enter the token only at the launcher's hidden prompt, then send the displayed pairing code to your bot within three minutes. A test message confirms delivery. Repeat pairing after restarting. The program does not save the bot token.

## Tests and troubleshooting

```powershell
.\venv\Scripts\python.exe -m unittest -v test_netvision
```

Tests use synthetic readings and a temporary database. They send no Telegram messages. See the [demo checklist](DEMO.md) for live checks.

- If startup reports a duplicate process, close the earlier NetVision session with Ctrl+C. The dashboard needs local port 8766 and the launcher reserves port 18766.
- If the dashboard shows saved history, check that the monitor is running. Review the local logs for startup errors. On a fresh installation the report worker may need a retry while the first database is created.
- Before publishing, review tracked files and remove local addresses, tokens and chat details from screenshots. Keep local databases, PDFs, pairing codes and logs private.
