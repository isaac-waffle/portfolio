"""Light models: tabular (classification, regression) and time series. Always shown next to a baseline so a win is obvious."""
from __future__ import annotations

import logging
import warnings

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.metrics import (accuracy_score, f1_score, mean_absolute_error, mean_squared_error, r2_score,
                             roc_auc_score)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from . import estimators
from .i18n import tr
from .profile import NUM, kind

TAB_MODELS = {task: estimators.labels(task) for task in estimators.CATALOG}
TS_MODELS = {"naive": "Baseline (repeat last season)", "arima": "ARIMA", "prophet": "Prophet"}
SEASON = {"D": 7, "W": 52, "MS": 12}
SEED = 42


def has_prophet() -> bool:
    try:
        import prophet  # noqa: F401
        return True
    except ImportError:
        return False


# ───────────── tabular ─────────────
def split_columns(df: pd.DataFrame, X: list[str]) -> tuple[list[str], list[str]]:
    num = [c for c in X if kind(df[c]) == NUM]
    return num, [c for c in X if c not in num]


def pipeline(df: pd.DataFrame, X: list[str], task: str, model: str) -> tuple[Pipeline, list[str], list[str]]:
    """Impute + scale numbers, impute + one-hot categories, then the model. Dense output so every model accepts it."""
    num = [c for c in X if kind(df[c]) == NUM]
    cat = [c for c in X if c not in num]
    prep = ColumnTransformer([
        ("num", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), num),
        ("cat", make_pipeline(SimpleImputer(strategy="most_frequent"), OneHotEncoder(handle_unknown="ignore")), cat),
    ], sparse_threshold=0)
    return Pipeline([("prep", prep), ("model", estimators.build(task, model))]), num, cat


def _importance(pipe: Pipeline, num: list[str], cat: list[str], Xte: pd.DataFrame, yte: pd.Series) -> pd.DataFrame:
    """Built-in importances or coefficients; otherwise permutation importance on the test set."""
    est = pipe.named_steps["model"]
    names = list(pipe.named_steps["prep"].get_feature_names_out())
    if hasattr(est, "feature_importances_"):
        w = est.feature_importances_
    elif hasattr(est, "coef_"):
        w = np.abs(np.ravel(est.coef_) if est.coef_.ndim == 1 else est.coef_[0])
    elif type(est).__name__.startswith("Dummy"):
        return pd.DataFrame(columns=["X", "importance"])
    else:
        perm = permutation_importance(pipe, Xte, yte, n_repeats=5, random_state=SEED)
        imp = pd.DataFrame({"X": list(Xte.columns), "importance": np.clip(perm.importances_mean, 0, None)})
        imp = imp.assign(importance=imp["importance"] / max(imp["importance"].sum(), 1e-12))
        return imp.sort_values("importance", ascending=False).reset_index(drop=True)

    def orig(n: str) -> str:
        body = n.split("__", 1)[1]
        if n.startswith("num__"):
            return body
        return next((c for c in sorted(cat, key=len, reverse=True) if body.startswith(c + "_")), body)

    imp = pd.DataFrame({"X": [orig(n) for n in names], "importance": w}).groupby("X", as_index=False)["importance"].sum()
    imp = imp.assign(importance=imp["importance"] / max(imp["importance"].sum(), 1e-12))
    return imp.sort_values("importance", ascending=False).reset_index(drop=True)


def _class_metrics(pipe, Xte, yte) -> dict:
    pred = pipe.predict(Xte)
    out = {"accuracy": accuracy_score(yte, pred), "F1": f1_score(yte, pred, pos_label=pipe.classes_[-1], zero_division=0)}
    if len(pipe.classes_) == 2:
        out["AUC"] = roc_auc_score(yte == pipe.classes_[1], pipe.predict_proba(Xte)[:, 1])
    return out


def _reg_metrics(pipe, Xte, yte) -> dict:
    pred = pipe.predict(Xte)
    return {"MAE": mean_absolute_error(yte, pred), "RMSE": float(np.sqrt(mean_squared_error(yte, pred))),
            "R2": r2_score(yte, pred)}


def fit_tabular(df: pd.DataFrame, y: str, X: list[str], task: str, model: str, test_size: float = 0.25) -> dict:
    if not X:
        return {"ok": False, "msg": tr("pick at least one X")}
    d = df[[y] + X].dropna(subset=[y])
    if len(d) < 30:
        return {"ok": False, "msg": tr("only {n} rows, need at least 30", n=len(d))}
    strat = d[y] if task == "classification" and d[y].value_counts().min() >= 2 else None
    Xtr, Xte, ytr, yte = train_test_split(d[X], d[y], test_size=test_size, random_state=SEED, stratify=strat)
    try:
        pipe, num, cat = pipeline(d, X, task, model)
        pipe.fit(Xtr, ytr)
    except Exception as e:  # user data can be anything; show the reason on screen
        return {"ok": False, "msg": tr("training failed: {e}", e=e)}
    metrics = _class_metrics(pipe, Xte, yte) if task == "classification" else _reg_metrics(pipe, Xte, yte)
    pred = pd.DataFrame({"actual": yte.to_numpy(), "predicted": pipe.predict(Xte)})
    return {"ok": True, "metrics": metrics, "importance": _importance(pipe, num, cat, Xte, yte), "pred": pred,
            "n_train": len(Xtr), "n_test": len(Xte)}


# ───────────── time series ─────────────
def to_series(df: pd.DataFrame, date: str, y: str, freq: str = "D", agg: str = "sum") -> pd.Series:
    d = pd.DataFrame({"ds": pd.to_datetime(df[date], errors="coerce"), "y": pd.to_numeric(df[y], errors="coerce")})
    d = d.dropna(subset=["ds"]).set_index("ds")["y"]
    s = d.resample(freq).sum(min_count=1) if agg == "sum" else d.resample(freq).mean()
    return s.interpolate(limit_direction="both").rename(y)


def forecast(train: pd.Series, steps: int, model: str, freq: str) -> np.ndarray:
    m = SEASON.get(freq, 7)
    if model == "naive":
        last = train.iloc[-m:].to_numpy() if len(train) >= m else train.iloc[-1:].to_numpy()
        return np.resize(last, steps)
    if model == "arima":
        from statsmodels.tsa.statespace.sarimax import SARIMAX
        seasonal = (1, 0, 1, m) if len(train) >= 3 * m and m <= 12 else (0, 0, 0, 0)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = SARIMAX(train.to_numpy(), order=(1, 1, 1), seasonal_order=seasonal).fit(disp=False)
        return np.asarray(fit.forecast(steps))
    if model == "prophet":
        from prophet import Prophet
        logging.getLogger("cmdstanpy").setLevel(logging.WARNING)
        p = Prophet(weekly_seasonality=freq == "D", yearly_seasonality=len(train) > 2 * {"D": 365, "W": 52}.get(freq, 12))
        p.fit(pd.DataFrame({"ds": train.index, "y": train.to_numpy()}))
        fut = p.make_future_dataframe(periods=steps, freq=freq, include_history=False)
        return p.predict(fut)["yhat"].to_numpy()
    raise ValueError(f"unknown time-series model: {model}")


def fit_timeseries(s: pd.Series, model: str, horizon: int, freq: str = "D") -> dict:
    if len(s) < 2 * horizon + 10:
        return {"ok": False, "msg": tr("only {n} points, need more than twice the horizon ({h})", n=len(s), h=horizon)}
    train, test = s.iloc[:-horizon], s.iloc[-horizon:]
    try:
        back = forecast(train, horizon, model, freq)
        ahead = forecast(s, horizon, model, freq)
    except Exception as e:  # e.g. the model fails to converge; show the reason on screen
        return {"ok": False, "msg": tr("training failed: {e}", e=e)}
    mae = float(np.mean(np.abs(test.to_numpy() - back)))
    nz = test.to_numpy() != 0
    mape = float(np.mean(np.abs((test.to_numpy()[nz] - back[nz]) / test.to_numpy()[nz]))) if nz.any() else float("nan")
    future_idx = pd.date_range(s.index[-1], periods=horizon + 1, freq=freq)[1:]
    return {"ok": True, "metrics": {"MAE": mae, "MAPE": mape},
            "history": s, "backtest": pd.Series(back, index=test.index), "future": pd.Series(ahead, index=future_idx)}
