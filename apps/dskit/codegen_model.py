"""Code shown for steps 7 and 8: training a model, and validating it (cross-validation, overfitting, diagnostics)."""
from __future__ import annotations

from . import estimators
from .clean import _q

SEASON = {"D": 7, "W": 52, "MS": 12}


# ───────────── 7. model ─────────────
def _setup(t: str, task: str, model: str, y: str, num: list[str], cat: list[str]) -> str:
    """Imports, the X/y table and the preprocessing + model pipeline (shared by steps 7 and 8)."""
    spec = estimators.CATALOG[task][model]
    return f"""from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
{spec.imports}

num = {num!r}
cat = {cat!r}
df = {t}.dropna(subset=['{y}'])
X, y = df[num + cat], df['{y}']

prep = ColumnTransformer([
    ('num', make_pipeline(SimpleImputer(strategy='median'), StandardScaler()), num),
    ('cat', make_pipeline(SimpleImputer(strategy='most_frequent'), OneHotEncoder(handle_unknown='ignore')), cat),
], sparse_threshold=0)
pipe = Pipeline([('prep', prep), ('model', {spec.code})])"""


def _training_sql(t: str, y: str, num: list[str], cat: list[str]) -> str:
    cols = ", ".join(_q(c) for c in [y] + num + cat)
    return f"-- training table (rows with Y only)\nSELECT {cols}\nFROM {t}\nWHERE {_q(y)} IS NOT NULL;"


def model_tab(t: str, task: str, model: str, y: str, num: list[str], cat: list[str], test_size: float) -> tuple[str, str]:
    strat = ", stratify=y" if task == "classification" else ""
    if task == "classification":
        score = """from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
pred = pipe.predict(X_te)
print('accuracy', accuracy_score(y_te, pred), 'F1', f1_score(y_te, pred))
print('AUC', roc_auc_score(y_te, pipe.predict_proba(X_te)[:, 1]))"""
    else:
        score = """from sklearn.metrics import mean_absolute_error, r2_score
pred = pipe.predict(X_te)
print('MAE', mean_absolute_error(y_te, pred), 'R2', r2_score(y_te, pred))"""
    py = f"""{_setup(t, task, model, y, num, cat)}

from sklearn.model_selection import train_test_split
X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size={test_size}, random_state=42{strat})
pipe.fit(X_tr, y_tr)

{score}"""
    return py, _training_sql(t, y, num, cat)


def _series(t: str, date: str, y: str, freq: str, agg: str) -> str:
    return f"""import numpy as np
import pandas as pd

s = ({t}.assign({date}=pd.to_datetime({t}['{date}']))
       .set_index('{date}')['{y}']
       .resample('{freq}').{agg}()
       .interpolate())"""


def _forecast_body(model: str, date: str, y: str, freq: str, train: str = "train") -> str:
    m = SEASON[freq]
    return {
        "naive": f"pred = np.resize({train}[-{m}:].to_numpy(), h)   # repeat the last season",
        "arima": f"""from statsmodels.tsa.statespace.sarimax import SARIMAX
fit = SARIMAX({train}, order=(1, 1, 1), seasonal_order=(1, 0, 1, {m})).fit(disp=False)
pred = fit.forecast(h)""",
        "prophet": f"""from prophet import Prophet
p = Prophet().fit({train}.reset_index().rename(columns={{'{date}': 'ds', '{y}': 'y'}}))
future = p.make_future_dataframe(periods=h, freq='{freq}', include_history=False)
pred = p.predict(future)['yhat'].to_numpy()""",
    }[model]


def _series_sql(t: str, date: str, y: str, freq: str, agg: str) -> str:
    fmt = {"D": "%Y-%m-%d", "W": "%Y-%W", "MS": "%Y-%m"}[freq]
    fn = "SUM" if agg == "sum" else "AVG"
    return (f"-- aggregate into a series ({freq})\nSELECT STRFTIME('{fmt}', {_q(date)}) AS period, {fn}({_q(y)}) AS {_q(y)}\n"
            f"FROM {t}\nGROUP BY period\nORDER BY period;")


def model_ts(t: str, model: str, date: str, y: str, freq: str, agg: str, horizon: int) -> tuple[str, str]:
    py = (f"{_series(t, date, y, freq, agg)}\nh = {horizon}\ntrain, test = s[:-h], s[-h:]\n\n"
          f"{_forecast_body(model, date, y, freq)}\n\n"
          "mae = np.mean(np.abs(test.to_numpy() - np.asarray(pred)))\nprint('MAE', mae)")
    return py, _series_sql(t, date, y, freq, agg)


# ───────────── 8. validation ─────────────
def validate_tab(t: str, task: str, model: str, y: str, num: list[str], cat: list[str], k: int) -> tuple[str, str]:
    if task == "classification":
        cv = f"StratifiedKFold(n_splits={k}, shuffle=True, random_state=42)"
        scoring, main = "['accuracy', 'roc_auc']", "roc_auc"
        diag = """from sklearn.calibration import calibration_curve
from sklearn.metrics import precision_recall_curve, roc_curve
proba = pipe.predict_proba(X_te)[:, 1]
fpr, tpr, _ = roc_curve(y_te, proba)                        # ROC curve
prec, rec, _ = precision_recall_curve(y_te, proba)          # precision-recall curve
frac_pos, mean_pred = calibration_curve(y_te, proba, n_bins=10)  # calibration"""
    else:
        cv = f"KFold(n_splits={k}, shuffle=True, random_state=42)"
        scoring, main = "['neg_mean_absolute_error', 'r2']", "r2"
        diag = """pred = pipe.predict(X_te)
resid = y_te - pred          # residuals: should look like noise around 0
print(resid.describe())"""
    split = "StratifiedKFold" if task == "classification" else "KFold"
    strat = ", stratify=y" if task == "classification" else ""
    py = f"""{_setup(t, task, model, y, num, cat)}

from sklearn.model_selection import {split}, cross_validate, learning_curve, train_test_split
cv = {cv}

# K-fold cross-validation: a score per fold, train and test
res = cross_validate(pipe, X, y, cv=cv, scoring={scoring}, return_train_score=True)
print('test ', res['test_{main}'].mean(), '+/-', res['test_{main}'].std())
print('train', res['train_{main}'].mean())   # a big gap from test = overfitting

# learning curve: does more data still help?
sizes, train_sc, val_sc = learning_curve(pipe, X, y, cv=cv, scoring='{main}', train_sizes=[.2, .4, .6, .8, 1.0])

# diagnostics on a held-out split
X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, random_state=42{strat})
pipe.fit(X_tr, y_tr)
{diag}"""
    return py, _training_sql(t, y, num, cat)


def validate_ts(t: str, model: str, date: str, y: str, freq: str, agg: str, horizon: int, folds: int) -> tuple[str, str]:
    body = _forecast_body(model, date, y, freq, train="tr").replace("\n", "\n    ")
    py = f"""{_series(t, date, y, freq, agg)}
h, folds = {horizon}, {folds}

# rolling-origin backtest: train up to a cutoff, forecast the next h points, move the cutoff forward
errors = []
for i in range(folds, 0, -1):
    tr, te = s[:-i * h], s[len(s) - i * h:len(s) - (i - 1) * h]
    {body}
    errors.append(np.mean(np.abs(te.to_numpy() - np.asarray(pred))))
print('MAE per fold', np.round(errors, 2), 'mean', np.mean(errors))"""
    return py, _series_sql(t, date, y, freq, agg)
