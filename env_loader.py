"""Lightweight loader for optional local .env configuration files."""
import os
from pathlib import Path


def load_local_env(root):
    """Read KEY=VALUE pairs from root/.env without overriding existing env vars."""
    env_file = Path(root) / ".env"
    if not env_file.is_file():
        return False
    try:
        content = env_file.read_text(encoding="utf-8")
    except OSError:
        return False
    loaded = False
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        key, value = line.split("=", 1)
        key = key.strip()
        if not key or not key.replace("_", "").isalnum():
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        os.environ.setdefault(key, value)
        loaded = True
    return loaded
