"""NetVision single-console launcher. Run via NetVision_Plus.cmd."""
from pathlib import Path
import contextlib
import importlib.util
import os
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
URL = "http://127.0.0.1:8766/"
FILES = ["monitor_v3.py", "dashboard.py", "topology.py", "dashboard_plus.py", "telegram_alerts.py", "netvision_report.py"]


def check():
    missing = [f for f in FILES if not (ROOT / f).is_file()]
    if missing:
        raise SystemExit("Missing files in NetVision folder: " + ", ".join(missing))
    deps = [name for name in ("psutil", "reportlab") if importlib.util.find_spec(name) is None]
    if deps:
        raise SystemExit('Run in the project terminal: .\\venv\\Scripts\\python.exe -m pip install ' + ' '.join(deps))


@contextlib.contextmanager
def single_instance():
    # Hold this lock throughout startup as well as normal operation.
    with socket.socket() as guard:
        if os.name == "nt":
            guard.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            guard.bind(("127.0.0.1", 18766))
        except OSError:
            raise SystemExit("NetVision launcher is already running or local port 18766 is busy.")
        with socket.socket() as test:
            try:
                test.bind(("127.0.0.1", 8766))
            except OSError:
                raise SystemExit("Port 8766 is busy. Stop the old topology dashboard before starting.")
        yield


def check_manual():
    import psutil
    for proc in psutil.process_iter():
        try:
            if not proc.name().lower().startswith("python"):
                continue
            for arg in proc.cmdline()[1:]:
                if Path(arg).name.lower() in FILES:
                    if (Path(proc.cwd()) / arg).resolve().parent == ROOT:
                        raise SystemExit(f"Already running: {arg}. Stop that NetVision program first with Ctrl+C.")
        except (psutil.Error, OSError, ValueError):
            continue


def run():
    children = {}
    logs = ROOT / "logs"
    logs.mkdir(exist_ok=True)

    def start(name, *args, interactive=False):
        # Console input is reserved for Telegram. Never log token or chat pairing.
        command = [sys.executable, "-u", name, *args]
        if interactive:
            p = subprocess.Popen(command, cwd=ROOT)
        else:
            path = logs / (Path(name).stem + ".log")
            # Background output is discarded except for errors to conserve disk space.
            with path.open("wb") as errors:
                p = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                                     stdout=errors if name == "netvision_report.py" else subprocess.DEVNULL, stderr=errors)
        children[name] = p
        return p

    def verify():
        for name, p in list(children.items()):
            if p.poll() is not None:
                if name == "telegram_alerts.py":
                    del children[name]
                    print("Telegram is off. Monitoring, dashboard and reports remain active.")
                else:
                    raise RuntimeError(f"{name} exited. Check logs/{Path(name).stem}.log and the program dependencies.")

    try:
        print("NETVISION   |   Local control center")
        print("Dashboard:", URL, "   Stop everything: Ctrl+C")
        start("monitor_v3.py")
        start("dashboard_plus.py")
        for _ in range(60):
            verify()
            try:
                with socket.create_connection(("127.0.0.1", 8766), timeout=.25):
                    break
            except OSError:
                time.sleep(.25)
        else:
            raise RuntimeError("Dashboard startup timed out. Check logs/dashboard_plus.log.")
        start("netvision_report.py", "--daily")
        time.sleep(.5)
        verify()
        print("Monitoring and daily reports started. PDFs are in the reports folder.")
        print("Telegram: enter your token and pair as usual. Press Enter on a blank line to skip.")
        start("telegram_alerts.py", interactive=True)
        while True:
            time.sleep(1)
            verify()
    finally:
        print("Stopping NetVision...")
        # A console Ctrl+C also reaches Windows children. Allow them to exit cleanly.
        deadline = time.monotonic() + 3
        for p in reversed(list(children.values())):
            if p.poll() is None:
                try:
                    p.wait(timeout=max(0, deadline - time.monotonic()))
                except subprocess.TimeoutExpired:
                    p.terminate()
                    p.wait(timeout=5)
        print("Stopped.")


if __name__ == "__main__":
    try:
        check()
        with single_instance():
            check_manual()
            run()
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        raise SystemExit(str(exc))
