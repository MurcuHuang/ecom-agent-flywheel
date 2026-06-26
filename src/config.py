# -*- coding: utf-8 -*-
"""Small project-level configuration helpers.

The project intentionally avoids a hard dependency on python-dotenv.  These
helpers load a simple KEY=VALUE .env file from the repository root, while
preserving values that are already present in the process environment.
"""
from __future__ import annotations

import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_project_env(env_path: str | os.PathLike | None = None) -> bool:
    path = Path(env_path) if env_path else PROJECT_ROOT / ".env"
    if not path.exists():
        return False

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        os.environ.setdefault(key, value)
    return True


def require_env(name: str, hint: str | None = None) -> str:
    load_project_env()
    value = os.getenv(name)
    if value and value not in {"sk-xxx", "EMPTY"}:
        return value
    msg = f"Missing required environment variable: {name}"
    if hint:
        msg += f". {hint}"
    raise RuntimeError(msg)
