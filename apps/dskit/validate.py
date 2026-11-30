"""Step 8: is the model really good? K-fold cross-validation, overfitting check, learning curve, diagnostic curves."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.metrics import precision_recall_curve, roc_auc_score, roc_curve
from sklearn.model_selection import KFold, StratifiedKFold, cross_validate, learning_curve, train_test_split

from . import models
from .i18n import tr

SEED = 42
SCORING = {"classification": {"accuracy": "accuracy", "AUC": "roc_auc"},
           "regression": {"MAE": "neg_mean_absolute_error", "R2": "r2"}}
MAIN = {"classification": "AUC", "regression": "R2"}
GAP_WARN = 0.10  # train beats test by more than this on the main metric → overfitting


def _data(df: pd.DataFrame, y: str, X: list[str]) -> tuple[pd.DataFrame, pd.Series] | None:
    d = df[[y] + X].dropna(subset=[y])
    return (d[X], d[y]) if len(d) >= 30 and X else None


def _cv(task: str, y: pd.Series, k: int):
    if task == "classification" and y.value_counts().min() >= k:
        return StratifiedKFold(n_splits=k, shuffle=True, random_state=SEED)
    return KFold(n_splits=k, shuffle=True, random_state=SEED)


def _scoring(task: str, y: pd.Series) -> dict[str, str]:
    sc = dict(SCORING[task])
    if task == "classification" and y.nunique() != 2:
        sc.pop("AUC")
    return sc


def cross_val(df: pd.DataFrame, y: str, X: list[str], task: str, model: str, k: int = 5) -> dict:
    """Per-fold train and test scores. MAE is reported as a positive number."""
    data = _data(df, y, X)
    if data is None:
        return {"ok": False, "msg": tr("only {n} rows, need at least 30", n=len(df))}
    Xd, yd = data
    pipe, _, _ = models.pipeline(df, X, task, model)
    sc = _scoring(task, yd)
    try:
        res = cross_validate(pipe, Xd, yd, cv=_cv(task, yd, k), scoring=sc, return_train_score=True)
    except Exception as e:  # e.g. a fold with one class only; show why
        return {"ok": False, "msg": tr("training failed: {e}", e=e)}
    sign = {name: (-1 if s.startswith("neg_") else 1) for name, s in sc.items()}
    folds = pd.DataFrame({f"{part} {name}": sign[name] * res[f"{part}_{name}"] for name in sc for part in ("train", "test")})
    main = MAIN[task] if MAIN[task] in sc else "accuracy"
    gap = float(folds[f"train {main}"].mean() - folds[f"test {main}"].mean())
    return {"ok": True, "folds": folds.assign(fold=range(1, len(folds) + 1)), "main": main, "gap": gap,
            "overfit": gap > GAP_WARN}


def summary(results: dict[str, dict], names: dict[str, str]) -> pd.DataFrame:
    """One row per model: test mean ± sd and train mean for each metric."""
    rows = []
    for m, r in results.items():
        if not r["ok"]:
            continue
        f, row = r["folds"], {"model": names[m]}
        for col in [c for c in f.columns if c.startswith("test ")]:
            name = col[5:]
            row[name] = f"{f[col].mean():.3f} ± {f[col].std():.3f}"
            row[f"train {name}"] = round(float(f[f"train {name}"].mean()), 3)
        row["gap"] = round(r["gap"], 3)
        rows.append(row)
    return pd.DataFrame(rows)


def learning(df: pd.DataFrame, y: str, X: list[str], task: str, model: str, k: int = 5) -> dict:
    data = _data(df, y, X)
    if data is None:
        return {"ok": False, "msg": tr("only {n} rows, need at least 30", n=len(df))}
    Xd, yd = data
    pipe, _, _ = models.pipeline(df, X, task, model)
    metric = "roc_auc" if task == "classification" and yd.nunique() == 2 else ("accuracy" if task == "classification" else "r2")
    try:
        sizes, tr_sc, va_sc = learning_curve(pipe, Xd, yd, cv=_cv(task, yd, k), scoring=metric,
                                             train_sizes=[0.2, 0.4, 0.6, 0.8, 1.0])
    except Exception as e:  # tiny folds etc.
        return {"ok": False, "msg": tr("training failed: {e}", e=e)}
    curve = pd.DataFrame({"rows": sizes, "train": tr_sc.mean(axis=1), "validation": va_sc.mean(axis=1)})
    return {"ok": True, "curve": curve, "metric": metric}


def diagnostics(df: pd.DataFrame, y: str, X: list[str], task: str, model: str) -> dict:
    """Classification: ROC, precision-recall and calibration. Regression: residuals vs predictions."""
    data = _data(df, y, X)
    if data is None:
        return {"ok": False, "msg": tr("only {n} rows, need at least 30", n=len(df))}
    Xd, yd = data
    strat = yd if task == "classification" and yd.value_counts().min() >= 2 else None
    Xtr, Xte, ytr, yte = train_test_split(Xd, yd, test_size=0.25, random_state=SEED, stratify=strat)
    pipe, _, _ = models.pipeline(df, X, task, model)
    try:
        pipe.fit(Xtr, ytr)
    except Exception as e:  # show why
        return {"ok": False, "msg": tr("training failed: {e}", e=e)}
    if task == "regression":
        pred = pipe.predict(Xte)
        return {"ok": True, "resid": pd.DataFrame({"predicted": pred, "residual": yte.to_numpy() - pred})}
    if yd.nunique() != 2 or not hasattr(pipe, "predict_proba"):
        return {"ok": False, "msg": tr("needs a 0/1 Y and a model that gives probabilities")}
    pos = pipe.classes_[1]
    proba, truth = pipe.predict_proba(Xte)[:, 1], (yte == pos).to_numpy()
    fpr, tpr, _ = roc_curve(truth, proba)
    prec, rec, _ = precision_recall_curve(truth, proba)
    frac, mean_pred = calibration_curve(truth, proba, n_bins=10, strategy="quantile")
    return {"ok": True, "auc": float(roc_auc_score(truth, proba)), "base_rate": float(truth.mean()),
            "roc": pd.DataFrame({"fpr": fpr, "tpr": tpr}), "pr": pd.DataFrame({"recall": rec, "precision": prec}),
            "calib": pd.DataFrame({"predicted": mean_pred, "observed": frac})}


def backtest(s: pd.Series, model: str, horizon: int, folds: int = 4, freq: str = "D") -> dict:
    """Rolling-origin backtest: train up to a cutoff, forecast the next horizon, move the cutoff forward."""
    if len(s) < (folds + 1) * horizon + 10:
        return {"ok": False, "msg": tr("only {n} points, need more than twice the horizon ({h})", n=len(s), h=horizon)}
    rows, errs = [], []
    for i in range(folds, 0, -1):
        train, test = s.iloc[: len(s) - i * horizon], s.iloc[len(s) - i * horizon: len(s) - (i - 1) * horizon]
        try:
            pred = models.forecast(train, len(test), model, freq)
        except Exception as e:  # e.g. ARIMA does not converge
            return {"ok": False, "msg": tr("training failed: {e}", e=e)}
        err = test.to_numpy() - pred
        rows.append({"fold": folds - i + 1, "cutoff": train.index[-1].date().isoformat(),
                     "MAE": float(np.mean(np.abs(err)))})
        errs.append(pd.Series(err, index=test.index))
    return {"ok": True, "folds": pd.DataFrame(rows), "errors": pd.concat(errs)}
