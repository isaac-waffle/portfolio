"""Pick X and Y, find relations: correlation ranking, leakage flags, overlapping Xs, and whether a relation survives controls."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .i18n import tr
from .profile import CAT, DATE, NUM, kind

TASKS = {"classification": "Classification (predict a 0/1)", "regression": "Regression (predict a number)",
         "timeseries": "Time series (forecast ahead)"}


def date_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if kind(df[c]) == DATE]


def task_options(df: pd.DataFrame, y: str) -> list[str]:
    """Problem types that fit Y; the first one is the recommendation."""
    s, k = df[y], kind(df[y])
    if k == CAT:
        return ["classification"] if s.nunique(dropna=True) == 2 else []
    if k != NUM:
        return []
    dates = date_columns(df)
    if dates and df[dates[0]].nunique() >= 0.9 * len(df):
        return ["timeseries", "regression"]
    return ["regression", "timeseries"] if dates else ["regression"]


def usable_features(df: pd.DataFrame, y: str) -> list[str]:
    return [c for c in df.columns if c != y and kind(df[c]) in (NUM, CAT)]


def _as_number(s: pd.Series) -> pd.Series:
    if s.dtype.kind in "biuf":
        return s.astype(float)
    codes = pd.Series(pd.factorize(s)[0], index=s.index).astype(float)
    return codes.where(s.notna())


def _eta(cat: pd.Series, y: pd.Series) -> float:
    """Strength of a categorical X vs numeric Y (correlation ratio, 0–1)."""
    d = pd.DataFrame({"x": cat.astype(str), "y": y}).dropna()
    if d.empty or d["y"].var() == 0:
        return 0.0
    means = d.groupby("x")["y"].transform("mean")
    return float(np.sqrt(((means - d["y"].mean()) ** 2).sum() / ((d["y"] - d["y"].mean()) ** 2).sum()))


def ranking(df: pd.DataFrame, y: str, features: list[str]) -> pd.DataFrame:
    yv = _as_number(df[y])
    rows = []
    for c in features:
        k = kind(df[c])
        if k == NUM:
            r = df[c].astype(float).corr(yv)
            strength, how = (abs(r), tr("corr {r:+.2f}", r=r)) if pd.notna(r) else (0.0, tr("n/a"))
        else:
            strength = _eta(df[c], yv)
            how = tr("group gap {s:.2f}", s=strength)
        flag = tr("possible leak: known only after Y?") if strength > 0.95 else ""
        rows.append({"X": c, "kind": k, "strength": round(strength, 3), "relation": how, "warning": flag})
    out = pd.DataFrame(rows, columns=["X", "kind", "strength", "relation", "warning"])
    return out.sort_values("strength", ascending=False).reset_index(drop=True)


def collinear(df: pd.DataFrame, features: list[str], cut: float = 0.85) -> pd.DataFrame:
    nums = [c for c in features if kind(df[c]) == NUM]
    if len(nums) < 2:
        return pd.DataFrame(columns=["X1", "X2", "corr"])
    cm = df[nums].astype(float).corr()
    rows = [{"X1": a, "X2": b, "corr": round(float(cm.loc[a, b]), 2)}
            for i, a in enumerate(nums) for b in nums[i + 1:] if abs(cm.loc[a, b]) >= cut]
    return pd.DataFrame(rows, columns=["X1", "X2", "corr"])


def _design(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    parts = []
    for c in cols:
        if kind(df[c]) == NUM:
            parts.append(df[[c]].astype(float))
        else:
            parts.append(pd.get_dummies(df[c].astype(str), prefix=c, drop_first=True, dtype=float))
    return pd.concat(parts, axis=1)


def _ols_coef(y: pd.Series, X: pd.DataFrame, name: str) -> float:
    A = np.c_[np.ones(len(X)), X.to_numpy()]
    beta, *_ = np.linalg.lstsq(A, y.to_numpy(), rcond=None)
    return float(beta[1 + list(X.columns).index(name)])


def control_check(df: pd.DataFrame, y: str, x: str, controls: list[str]) -> dict:
    """Slope of x on y without vs with controls. A big drop means the controls explained it."""
    cols = [x] + [c for c in controls if c not in (x, y)]
    d = df[[y] + cols].dropna()
    if len(d) < 20 or kind(d[x]) != NUM:
        return {"ok": False, "msg": tr("needs a numeric X and at least 20 rows")}
    yv = _as_number(d[y])
    raw = _ols_coef(yv, d[[x]].astype(float), x)
    adj = _ols_coef(yv, _design(d, cols), x) if len(cols) > 1 else raw
    change = (adj - raw) / abs(raw) if raw else 0.0
    if raw and np.sign(adj) != np.sign(raw):
        verdict = tr("Sign flipped. A control may be the real driver (Simpson's paradox).")
    elif change < -0.5:
        verdict = tr("Shrank by more than half. The controls explain much of it.")
    elif abs(change) <= 0.2:
        verdict = tr("Barely moved. The relation survives controls, which still is not proof of causation.")
    else:
        verdict = tr("Moved somewhat. The controls explain part of it.")
    return {"ok": True, "raw": raw, "adj": adj, "change": change, "n": len(d), "verdict": verdict}
