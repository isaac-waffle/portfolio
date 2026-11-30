"""Save and open a whole analysis as one .dsproj file: a zip of CSV tables plus a JSON state.

No pickle: opening a file someone sent you can't run code. Names, sizes and types are checked on load.
"""
from __future__ import annotations

import io
import json
import re
import zipfile

import pandas as pd

from .clean import OPS

VERSION = 1
NAME_OK = re.compile(r"^[a-z_][a-z0-9_]{0,63}$")
MAX_BYTES = 300 * 1024 * 1024  # uncompressed total
STATE_KEYS = ("y", "X", "task", "active")


def dump(raw: dict, steps: dict, derived: dict, extra: dict) -> bytes:
    state = {"version": VERSION, "raw": list(raw), "steps": steps,
             "derived": {n: {"py": d["py"], "sql": d["sql"]} for n, d in derived.items()},
             **{k: extra.get(k) for k in STATE_KEYS}}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("state.json", json.dumps(state, ensure_ascii=False, indent=1))
        for n, df in raw.items():
            z.writestr(f"raw/{n}.csv", df.to_csv(index=False))
        for n, d in derived.items():
            z.writestr(f"derived/{n}.csv", d["df"].to_csv(index=False))
    return buf.getvalue()


def _name(n) -> str:
    if not isinstance(n, str) or not NAME_OK.match(n):
        raise ValueError(f"bad table name: {n!r}")
    return n


def _steps(name: str, steps) -> list[dict]:
    if not isinstance(steps, list):
        raise ValueError(f"bad steps for {name}")
    out = []
    for s in steps:
        if not isinstance(s, dict) or s.get("op") not in OPS or not isinstance(s.get("col", ""), str):
            raise ValueError(f"bad cleaning step in {name}: {s!r}")
        out.append({"op": s["op"], **({"col": s["col"]} if "col" in s else {})})
    return out


def load(data: bytes) -> dict:
    """Returns {"raw", "steps", "derived", "y", "X", "task", "active"}; raises ValueError on anything odd."""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise ValueError("not a .dsproj file") from e
    with z:
        if sum(i.file_size for i in z.infolist()) > MAX_BYTES:
            raise ValueError("file is too large once unpacked")
        try:
            state = json.loads(z.read("state.json"))
        except KeyError as e:
            raise ValueError("state.json is missing") from e
        if state.get("version") != VERSION:
            raise ValueError("unsupported file version")

        def table(path: str) -> pd.DataFrame:
            return pd.read_csv(io.BytesIO(z.read(path)))

        raw = {_name(n): table(f"raw/{n}.csv") for n in state.get("raw", [])}
        steps = {n: _steps(n, state.get("steps", {}).get(n, [])) for n in raw}
        derived = {}
        for n, d in (state.get("derived") or {}).items():
            if not isinstance(d, dict):
                raise ValueError(f"bad joined table {n!r}")
            derived[_name(n)] = {"df": table(f"derived/{n}.csv"), "py": str(d.get("py", "")), "sql": str(d.get("sql", ""))}
    X = state.get("X") or []
    if not isinstance(X, list) or not all(isinstance(c, str) for c in X):
        raise ValueError("bad X list")
    names = set(raw) | set(derived)
    active = state.get("active") if state.get("active") in names else next(iter(names), None)
    task = state.get("task") if state.get("task") in ("classification", "regression", "timeseries") else None
    y = state.get("y") if isinstance(state.get("y"), str) else None
    return {"raw": raw, "steps": steps, "derived": derived, "y": y, "X": X, "task": task, "active": active}
