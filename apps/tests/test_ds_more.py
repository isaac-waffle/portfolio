"""DS Template additions: more models, validation, multi-table joins, issue details, cleaning previews, save/open."""
import io
import json
import sqlite3
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dskit import clean, codegen, codegen_model, estimators, models, profile, project, samples, validate  # noqa: E402


@pytest.fixture(scope="module")
def data():
    t = samples.all_samples()
    return {**t, "customers": clean.apply_steps(t["customers"], [{"op": "dedupe"}])[0]}


def _con(tables):
    con = sqlite3.connect(":memory:")
    for n, df in tables.items():
        df.to_sql(n, con, index=False)
    return con


# ───────────── models ─────────────
@pytest.mark.parametrize("model", list(estimators.CLASSIFIERS))
def test_every_classifier_trains(data, model):
    df = data["customers"]
    r = models.fit_tabular(df, "churned", ["age", "plan", "support_calls", "tenure_months"], "classification", model)
    assert r["ok"], r.get("msg")
    assert 0.4 <= r["metrics"]["AUC"] <= 1
    if model != "baseline":
        assert r["metrics"]["AUC"] > 0.6 and not r["importance"].empty


@pytest.mark.parametrize("model", list(estimators.REGRESSORS))
def test_every_regressor_trains(data, model):
    r = models.fit_tabular(data["customers"], "monthly_fee", ["plan", "age"], "regression", model)
    assert r["ok"], r.get("msg")
    if model != "baseline":
        assert r["metrics"]["R2"] > 0.8


def test_defaults_are_a_subset():
    for task in estimators.CATALOG:
        d = estimators.defaults(task)
        assert "baseline" in d and set(d) <= set(estimators.CATALOG[task])


# ───────────── validation ─────────────
def test_cross_validation_and_overfit_flag(data):
    df = data["customers"]
    X = ["age", "plan", "support_calls", "tenure_months", "monthly_fee"]
    lr = validate.cross_val(df, "churned", X, "classification", "logistic", k=5)
    assert lr["ok"] and len(lr["folds"]) == 5 and lr["main"] == "AUC"
    assert 0.7 < lr["folds"]["test AUC"].mean() < 0.95 and not lr["overfit"]
    rng = np.random.default_rng(0)
    noise = pd.DataFrame({"y": rng.integers(0, 2, 300), "a": rng.normal(size=300), "b": rng.normal(size=300)})
    rf = validate.cross_val(noise, "y", ["a", "b"], "classification", "rf", k=5)
    assert rf["overfit"]  # a forest memorises pure noise
    table = validate.summary({"logistic": lr, "rf": rf}, {"logistic": "L", "rf": "R"})
    assert list(table["model"]) == ["L", "R"] and "AUC" in table.columns


def test_regression_cv_reports_positive_mae(data):
    r = validate.cross_val(data["customers"], "monthly_fee", ["plan"], "regression", "linear", k=3)
    assert r["ok"] and (r["folds"]["test MAE"] > 0).all() and r["main"] == "R2"


def test_learning_curve_and_diagnostics(data):
    df, X = data["customers"], ["age", "plan", "support_calls"]
    lc = validate.learning(df, "churned", X, "classification", "logistic")
    assert lc["ok"] and list(lc["curve"].columns) == ["rows", "train", "validation"] and len(lc["curve"]) == 5
    d = validate.diagnostics(df, "churned", X, "classification", "logistic")
    assert d["ok"] and d["auc"] > 0.6 and d["roc"]["tpr"].iloc[-1] == 1 and 0 < d["base_rate"] < 1
    r = validate.diagnostics(df, "monthly_fee", ["plan"], "regression", "linear")
    assert r["ok"] and abs(r["resid"]["residual"].mean()) < 1


def test_backtest(data):
    s = models.to_series(data["daily_sales"], "date", "sales")
    r = validate.backtest(s, "naive", 30, folds=4)
    assert r["ok"] and len(r["folds"]) == 4 and len(r["errors"]) == 120
    assert r["folds"]["cutoff"].is_monotonic_increasing
    assert not validate.backtest(s.head(50), "naive", 30, folds=4)["ok"]


def test_too_few_rows():
    df = pd.DataFrame({"y": [0, 1] * 5, "x": range(10)})
    assert not validate.cross_val(df, "y", ["x"], "classification", "logistic")["ok"]


# ───────────── joins ─────────────
def test_join_chain_three_tables(data):
    cats = pd.DataFrame({"category": ["food", "tech", "home", "toys"], "margin": [0.2, 0.1, 0.3, 0.4]})
    out, stats = profile.join_chain(data["orders"], [(data["customers"], "customer_id", "customer_id", "left"),
                                                    (cats, "category", "category", "left")])
    assert len(stats) == 2 and "margin" in out.columns and "plan" in out.columns
    assert len(out) == len(data["orders"])  # every join is N:1, so no row growth
    py, sql = codegen.join_chain("orders", list(data["orders"].columns), [
        {"table": "customers", "lk": "customer_id", "rk": "customer_id", "how": "left", "cols": list(data["customers"].columns)},
        {"table": "cats", "lk": "category", "rk": "category", "how": "left", "cols": list(cats.columns)}])
    ns = {"orders": data["orders"], "customers": data["customers"], "cats": cats}
    exec(py, ns)
    assert len(ns["merged"]) == len(out)
    got = pd.read_sql_query(sql.rstrip(";"), _con({k: ns[k] for k in ("orders", "customers", "cats")}))
    assert len(got) == len(out)


def test_join_chain_key_from_second_table():
    a = pd.DataFrame({"id": [1, 2], "region_id": [10, 20]})
    b = pd.DataFrame({"id": [1, 2], "x": [5, 6]})
    r = pd.DataFrame({"region_id": [10, 20], "name": ["n", "s"]})
    py, sql = codegen.join_chain("a", ["id", "region_id"], [
        {"table": "b", "lk": "id", "rk": "id", "how": "inner", "cols": ["id", "x"]},
        {"table": "r", "lk": "region_id", "rk": "region_id", "how": "left", "cols": ["region_id", "name"]}])
    assert 't0."region_id" = t2."region_id"' in sql
    assert len(pd.read_sql_query(sql.rstrip(";"), _con({"a": a, "b": b, "r": r}))) == 2


# ───────────── issue details and cleaning previews ─────────────
@pytest.mark.parametrize("typ,col,expect", [("dup_rows", None, 16), ("missing", "age", 25), ("outliers", "age", 4)])
def test_affected_rows(typ, col, expect):
    raw = samples.customers()
    assert len(profile.affected_rows(raw, typ, col)) == expect


def test_every_issue_has_runnable_detection_code():
    raw = samples.customers()
    iss = profile.issues(raw, "customer_id")
    con = _con({"customers": raw})
    for _, r in iss.iterrows():
        col = r["column"] if r["column"] != "(all rows)" else ""
        py, sql = codegen.detect("customers", r["type"], col, list(raw.columns))
        for stmt in [s for s in sql.split(";") if "SELECT" in s]:
            pd.read_sql_query(stmt, con)
        exec(py.split("\n\n")[0], {"customers": raw, "pd": pd})
        step = clean.step_for_fix(r["fix"], col)
        assert step is None or step["op"] in clean.OPS


def test_changed_rows_preview():
    raw = samples.customers()
    r = clean.apply_step(raw, {"op": "fill_median", "col": "age"})
    ch = clean.changed_rows(raw, r.df, {"op": "fill_median", "col": "age"})
    assert list(ch.columns) == ["age (before)", "age (after)"] and ch["age (before)"].isna().all()
    d = clean.apply_step(raw, {"op": "dedupe"})
    assert len(clean.changed_rows(raw, d.df, {"op": "dedupe"})) == 8


# ───────────── save / open ─────────────
def test_project_round_trip(data):
    steps = {"customers": [{"op": "dedupe"}, {"op": "fill_median", "col": "age"}], "orders": []}
    derived = {"joined": {"df": data["orders"].head(5), "py": "x = 1", "sql": "SELECT 1"}}
    blob = project.dump({"customers": samples.customers(), "orders": data["orders"]}, steps, derived,
                        {"y": "churned", "X": ["age"], "task": "classification", "active": "customers"})
    st = project.load(blob)
    assert st["steps"] == steps and st["y"] == "churned" and st["task"] == "classification"
    assert len(st["raw"]["customers"]) == 608 and len(st["derived"]["joined"]["df"]) == 5


def _zip(state: dict, files: dict | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("state.json", json.dumps(state))
        for k, v in (files or {}).items():
            z.writestr(k, v)
    return buf.getvalue()


@pytest.mark.parametrize("blob", [
    b"not a zip",
    _zip({"version": 99}),
    _zip({"version": 1, "raw": ["../../etc/passwd"]}),
    _zip({"version": 1, "raw": ["t"], "steps": {"t": [{"op": "rm -rf"}]}}, {"raw/t.csv": "a\n1\n"}),
    _zip({"version": 1, "raw": [], "X": "notalist"}),
])
def test_project_rejects_bad_files(blob):
    with pytest.raises(ValueError):
        project.load(blob)


# ───────────── generated validation code runs ─────────────
def test_generated_validation_code_runs(data):
    py, _ = codegen_model.validate_tab("customers", "classification", "logistic", "churned", ["age", "support_calls"],
                                       ["plan"], 3)
    ns = {"customers": data["customers"], "print": lambda *a: None}
    exec(py, ns)
    assert len(ns["fpr"]) > 2
    py, _ = codegen_model.validate_ts("daily_sales", "naive", "date", "sales", "D", "sum", 30, 3)
    ns = {"daily_sales": data["daily_sales"], "print": lambda *a: None}
    exec(py, ns)
    assert len(ns["errors"]) == 3


def test_generated_code_for_every_model_runs(data):
    for task, y, num, cat in [("classification", "churned", ["age"], ["plan"]), ("regression", "monthly_fee", ["age"], ["plan"])]:
        for m in estimators.CATALOG[task]:
            py, _ = codegen_model.model_tab("customers", task, m, y, num, cat, 0.25)
            exec(py, {"customers": data["customers"], "print": lambda *a: None})


def test_join_with_number_and_text_keys():
    a = pd.DataFrame({"customer_id": [1001, 1002, 1003], "x": [1, 2, 3]})
    b = pd.DataFrame({"customer_id": ["1001", "1003", "9999"], "y": ["p", "q", "r"]})
    out, s = profile.join(a, b, "customer_id", "customer_id", "left")
    assert s["cast"] and s["matched"] == 2 and s["unmatched left"] == 1 and len(out) == 3


def test_suggests_name_inside_name(data):
    sugg = profile.suggest_keys(data["orders"], data["daily_sales"])
    assert ("order_date", "date") in list(zip(sugg["left key"], sugg["right key"]))
