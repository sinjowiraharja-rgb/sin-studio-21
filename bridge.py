"""Send minimal editorial task state to the local Agent Office event API."""
import json
import os
import time
import urllib.request
from pathlib import Path

NAMES = ("Alya", "Nara", "Citra", "Bima", "Laras", "Sari")
ROLES = ("CEO", "Manajer Media Sosial", "Admin Kantor", "Analis Data", "Eksekutif Pemasaran", "Asisten Riset")
SOURCE = "sin-studio-21"


def config():
    base = Path(os.environ.get("AGENT_OFFICE_DIR", Path.home() / ".local" / "share" / "agent-office"))
    try:
        data = json.loads((base / "config.json").read_text(encoding="utf-8"))
        port = int(data["port"])
        token = data["token"]
        if not 1 <= port <= 65535 or not isinstance(token, str) or not token:
            return None
        return port, token
    except (OSError, KeyError, ValueError, TypeError):
        return None


def send(events):
    cfg = config()
    if not cfg:
        return False
    port, token = cfg
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/events",
        json.dumps(events, ensure_ascii=False).encode(),
        {"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
        method="POST",
    )
    try:
        urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=0.8).close()
        return True
    except (OSError, ValueError):
        return False


def snapshot(work):
    timestamp = int(time.time() * 1000)
    common = {"source": SOURCE, "project": "Sin Studio 21", "ts": timestamp}
    events = []
    for i, (name, role) in enumerate(zip(NAMES, ROLES)):
        base = dict(common, agent=f"sin-studio-21-{i}", name=name, role=role)
        events.append(dict(base, type="agent.arrive"))
        events.append(dict(base, type="turn.end", text="Menunggu tugas editorial"))
    nara = dict(common, agent="sin-studio-21-1", name="Nara", role=ROLES[1])
    text = f"{work['code']} v{work['current_version']}"
    if work["stage"] == "review":
        events.append(dict(nara, type="input.needed", text=text + " menunggu tinjauan naskah"))
    elif work["stage"] == "revision":
        events.append(dict(nara, type="input.cleared", text=text + " perlu revisi"))
        events.append(dict(nara, type="turn.end", text=text + " perlu revisi"))
    else:
        events.append(dict(nara, type="input.cleared", text=text + " disetujui"))
        events.append(dict(nara, type="turn.end", text=text + " disetujui"))
    return events

