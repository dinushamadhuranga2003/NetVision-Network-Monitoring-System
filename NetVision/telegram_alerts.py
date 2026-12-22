"""NetVision Telegram alerts. Run in a separate terminal beside monitor_v3.py."""
import getpass
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import sys
import time
from urllib.parse import urlencode

SOURCE = Path(__file__).resolve().parent / "database" / "netvision.db"
PUBLIC = ("Google DNS", "Cloudflare DNS", "Google hostname")
HIGH_MS = 250
LIMIT = 3


class TelegramError(Exception):
    def __init__(self, code, delay=15):
        self.code, self.delay = code, delay


def api(token, method, **params):
    # No tokens in command history, logs or configuration files.
    conn = http.client.HTTPSConnection("api.telegram.org", timeout=12)
    try:
        conn.request("POST", "/bot" + token + "/" + method, urlencode(params),
                     {"Content-Type": "application/x-www-form-urlencoded"})
        response = conn.getresponse()
        data = json.loads(response.read())
        if not data.get("ok"):
            raise TelegramError(response.status, data.get("parameters", {}).get("retry_after", 15))
        return data["result"]
    except (OSError, http.client.HTTPException, ValueError, KeyError):
        raise TelegramError("connection") from None
    finally:
        conn.close()


def pair(token):
    bot = api(token, "getMe")
    code = "pair " + secrets.token_hex(5)
    print(f"Send this exact message in a PRIVATE chat with @{bot['username']} within 3 minutes:")
    print(code, flush=True)
    offset = 0
    end = time.monotonic() + 180
    while time.monotonic() < end:
        for item in api(token, "getUpdates", offset=offset, timeout=5, allowed_updates='["message"]'):
            offset = item["update_id"] + 1
            msg = item.get("message", {})
            chat = msg.get("chat", {})
            if chat.get("type") == "private" and msg.get("text", "").strip() == code:
                return bot["id"], chat["id"]
        time.sleep(0.3)
    raise SystemExit("Pairing timed out. Run the program again for a new code.")


def conditions(adapters, checks):
    wifi = checks.get("Wi-Fi gateway", {}).get("status")
    if adapters.get("Wi-Fi", {}).get("state") == "unavailable":
        wifi = "NO REPLY"
    results = [checks.get(name, {}) for name in PUBLIC]
    statuses = [r.get("status") for r in results]
    public = False if "ONLINE" in statuses else (
        True if all(s in ("NO REPLY", "DNS ERROR") for s in statuses) else None)
    times = [int(r["latency"].lstrip("<").split()[0]) for r in results
             if r.get("status") == "ONLINE" and re.fullmatch(r"<?[0-9]+ ms", r.get("latency", ""))]
    slow = sum(v >= HIGH_MS for v in times) >= 2
    normal = sum(v < HIGH_MS for v in times) >= 2
    return {
        "Wi-Fi gateway": {"NO REPLY": True, "ONLINE": False}.get(wifi),
        "Public targets": public,
        "High latency": True if slow else False if normal else None,
    }


def evaluate(states, timestamp, adapters, checks):
    messages = []
    details = {"Wi-Fi gateway": "Wi-Fi unavailable or gateway did not reply.",
               "Public targets": "No public ping target replied.",
               "High latency": f"At least two public targets reached {HIGH_MS} ms or higher."}
    for name, bad in conditions(adapters, checks).items():
        s = states.setdefault(name, {"count": 0, "active": False})
        if timestamp - s.get("last", timestamp) > 20:
            s["count"] = 0
        s["last"] = timestamp
        if bad is None or bad == s["active"]:
            s["count"] = 0
            continue
        s["count"] += 1
        if s["count"] < (LIMIT if bad else 2):
            continue
        s.update(count=0, active=bad)
        stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(timestamp))
        text = "WARNING - " + details[name] if bad else "RECOVERED - two healthy checks."
        messages.append(f"NetVision | {name}\n{text}\n{stamp} (PC time)")
    return messages


def watch(token, bot, chat):
    folder = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "NetVision"
    folder.mkdir(exist_ok=True)
    queue = sqlite3.connect(folder / f"alerts-{bot}-{chat}.db")
    queue.execute("CREATE TABLE IF NOT EXISTS pending(id INTEGER PRIMARY KEY, message TEXT)")
    cursor, states, retry, waiting = 0, {}, 0, False
    started = int(time.time())
    print("Watching new samples. Leave this terminal open. Ctrl+C stops alerts.")
    while True:
        latest = None
        if SOURCE.is_file():
            src = sqlite3.connect(SOURCE.as_uri() + "?mode=ro", uri=True)
            try:
                rows = src.execute("SELECT id, recorded, adapters, checks FROM samples "
                                   "WHERE id>? AND recorded>=? ORDER BY id", (cursor, started)).fetchall()
                latest = src.execute("SELECT MAX(recorded) FROM samples").fetchone()[0]
            finally:
                src.close()
            for row_id, stamp, adapters, checks in rows:
                messages = evaluate(states, stamp, json.loads(adapters), json.loads(checks))
                with queue:
                    for message in messages:
                        print(message)
                        queue.execute("INSERT INTO pending(message) VALUES(?)", (message,))
                cursor = row_id
        stale = latest is None or time.time() - latest > 25
        if stale != waiting:
            print("Waiting for monitor_v3.py. No recent samples." if stale else "Receiving samples.")
            waiting = stale
        if time.monotonic() >= retry:
            first = queue.execute("SELECT id,message FROM pending ORDER BY id LIMIT 1").fetchone()
            if first:
                try:
                    api(token, "sendMessage", chat_id=chat, text=first[1])
                except TelegramError as err:
                    print("Delivery pending. Telegram:", err.code, "Retrying automatically.")
                    retry = time.monotonic() + max(15, err.delay)
                else:
                    with queue:
                        queue.execute("DELETE FROM pending WHERE id=?", (first[0],))
                    print("Alert delivered.")
        time.sleep(2)


def main():
    if not sys.stdin.isatty():
        raise SystemExit("Use a VS Code PowerShell terminal for hidden input.")
    token = getpass.getpass("Paste BotFather token (hidden), then press Enter: ").strip()
    if not re.fullmatch(r"[0-9]+:[a-zA-Z0-9_-]+", token):
        raise SystemExit("Invalid token format. Copy only the token from BotFather.")
    bot, chat = pair(token)
    api(token, "sendMessage", chat_id=chat, text="NetVision test successful. Your private chat is paired.")
    print("Test sent. Check Telegram.")
    watch(token, bot, chat)


if __name__ == "__main__":
    try:
        main()
    except TelegramError as err:
        print("Telegram setup failed:", err.code)
        print("Check your connection and token. For error 409, use a dedicated bot with no other polling app or webhook.")
    except sqlite3.Error as error:
        print("Database error:", error, "Check that monitor_v3.py is running.")
    except (KeyboardInterrupt, EOFError):
        print("Alerts stopped.")
