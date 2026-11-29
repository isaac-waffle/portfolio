"""Data-analysis template (dskit) — profiling, cleaning, joins, relations, models, and that generated code runs.

  .venv/bin/python -m pytest apps/tests/test_dskit.py -q
"""
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dskit import clean, codegen, models, profile, relate, samples  # noqa: E402


@pytest.fixture(scope="module")
def data():
    return samples.all_samples()


def _sqlite(tables: dict) -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    for n, df in tables.items():
        df.to_sql(n, con, index=False)
    return con


# ───────────── profile ─────────────
def test_kind_detection(data):
    c = data["customers"]
    got = {col: profile.kind(c[col]) for col in c.columns}
    assert got["customer_id"] == profile.ID
    assert got["signup_date"] == profile.DATE
    assert got["plan"] == profile.CAT and got["churned"] == profile.CAT
    assert got["age"] == profile.NUM
    assert profile.kind(data["orders"]["customer_id"]) == profile.ID  # foreign key, not unique


def test_issues_find_planted_problems(data):
    iss = profile.issues(data["customers"], "customer_id")
    text = " ".join(iss["issue"])
    assert "8 exact duplicate rows" in text
    assert "missing" in text and "outliers" in text
    assert iss.iloc[0]["severity"] == "high"
    assert "negative" in " ".join(profile.issues(data["orders"])["issue"])


def test_issues_on_clean_frame_are_empty():
    df = pd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0], "b": ["x", "y", "x", "y"]})
    assert profile.issues(df).empty


def test_input_is_not_mutated(data):
    c = data["customers"]
    before = c.copy()
    profile.issues(c)
    clean.apply_steps(c, [{"op": "dedupe"}, {"op": "fill_median", "col": "age"}])
    pd.testing.assert_frame_equal(c, before)


def test_suggest_keys_and_join(data):
    c = data["customers"].drop_duplicates()
    o = data["orders"]
    sugg = profile.suggest_keys(c, o)
    assert sugg.iloc[0][["left key", "right key", "relation"]].tolist() == ["customer_id", "customer_id", "1:N"]
    merged, s = profile.join(c, o, "customer_id", "customer_id", "inner")
    assert s["unmatched left"] == 0 and s["result rows"] == len(merged) == s["matched"]
    _, s_left = profile.join(o, c, "customer_id", "customer_id", "left")
    assert s_left["unmatched left"] == 20  # planted orphan keys


def test_join_with_different_key_names():
    a = pd.DataFrame({"id": [1, 2, 3], "x": [1, 2, 3]})
    b = pd.DataFrame({"user_id": [1, 1, 2], "y": [5, 6, 7]})
    out, s = profile.join(a, b, "id", "user_id", "left")
    assert "user_id" not in out.columns and len(out) == 4 and s["unmatched left"] == 1


# ───────────── clean: pandas and SQL agree ─────────────
ALL_STEPS = [{"op": "dedupe"}, {"op": "drop_negative", "col": "age"}, {"op": "clip_iqr", "col": "age"},
             {"op": "fill_median", "col": "age"}, {"op": "fill_mode", "col": "region"},
             {"op": "dedupe_key", "col": "customer_id"}, {"op": "drop_na", "col": "plan"},
             {"op": "to_date", "col": "signup_date"}, {"op": "drop_col", "col": "monthly_fee"}]


def test_cleaning_sql_matches_pandas(data):
    raw = data["customers"]
    out, results, sql = clean.apply_steps(raw, ALL_STEPS, "customers")
    assert len(results) == len(ALL_STEPS)
    got = pd.read_sql_query(sql.rstrip(";"), _sqlite({"customers": raw}))
    assert len(got) == len(out) == 600
    assert list(got.columns) == list(out.columns)
    assert got["age"].isna().sum() == 0 and out["age"].isna().sum() == 0
    np.testing.assert_allclose(got["age"].sort_values().to_numpy(), out["age"].sort_values().to_numpy())


def test_generated_cleaning_python_runs(data):
    raw = data["customers"]
    out, results, _ = clean.apply_steps(raw, ALL_STEPS, "customers")
    ns = {"pd": pd, "customers": raw}
    exec(codegen.cleaning("customers", [r.python for r in results]), ns)
    pd.testing.assert_frame_equal(ns["customers_clean"].reset_index(drop=True), out.reset_index(drop=True))


def test_missing_column_step_is_skipped(data):
    out, results, _ = clean.apply_steps(data["customers"], [{"op": "drop_col", "col": "nope"}])
    assert len(out) == len(data["customers"]) and "skipped" in results[0].note


def test_suggested_steps_order(data):
    steps = clean.suggest_steps(profile.issues(data["customers"], "customer_id"))
    ops = [s["op"] for s in steps]
    assert ops[0] == "dedupe" and ops.index("clip_iqr") < ops.index("fill_median")


# ───────────── relate ─────────────
def test_task_options(data):
    c = data["customers"]
    assert relate.task_options(c, "churned") == ["classification"]
    assert relate.task_options(c, "age")[0] == "regression"
    assert relate.task_options(data["daily_sales"], "sales")[0] == "timeseries"
    assert relate.task_options(c, "region") == []


def test_ranking_and_leak():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 300)
    df = pd.DataFrame({"y": y, "leak": y * 10.0 + 0.01 * rng.random(300), "noise": rng.normal(size=300),
                       "grp": np.where(y == 1, "a", "b")})
    r = relate.ranking(df, "y", ["noise", "leak", "grp"])
    assert r.iloc[-1]["X"] == "noise"
    assert r.set_index("X").loc["leak", "warning"] != ""


def test_control_check_detects_confounder():
    rng = np.random.default_rng(1)
    z = rng.normal(size=500)
    x = z + 0.3 * rng.normal(size=500)
    y = 2 * z + 0.3 * rng.normal(size=500)  # x has no effect of its own
    res = relate.control_check(pd.DataFrame({"x": x, "y": y, "z": z}), "y", "x", ["z"])
    assert res["ok"] and res["change"] < -0.5
    direct = relate.control_check(pd.DataFrame({"x": x, "y": 2 * x + rng.normal(size=500), "z": z}), "y", "x", ["z"])
    assert "survives" in direct["verdict"] or "somewhat" in direct["verdict"]


def test_collinear():
    a = np.arange(50.0)
    df = pd.DataFrame({"a": a, "b": a * 2 + 1, "c": np.sin(a)})
    assert relate.collinear(df, ["a", "b", "c"])[["X1", "X2"]].values.tolist() == [["a", "b"]]


# ───────────── models ─────────────
def test_classification_beats_baseline(data):
    df = clean.apply_steps(data["customers"], [{"op": "dedupe"}])[0]
    X = relate.usable_features(df, "churned")
    base = models.fit_tabular(df, "churned", X, "classification", "baseline")
    logit = models.fit_tabular(df, "churned", X, "classification", "logistic")
    assert logit["ok"] and logit["metrics"]["AUC"] > base["metrics"]["AUC"] + 0.2
    assert set(logit["importance"]["X"]) == set(X)


def test_regression_and_errors(data):
    df = data["customers"]
    r = models.fit_tabular(df, "monthly_fee", ["plan", "age"], "regression", "linear")
    assert r["ok"] and r["metrics"]["R2"] > 0.9
    assert not models.fit_tabular(df, "monthly_fee", [], "regression", "rf")["ok"]
    assert not models.fit_tabular(df.head(10), "monthly_fee", ["age"], "regression", "rf")["ok"]


@pytest.mark.parametrize("model", ["naive", "arima"])
def test_timeseries(data, model):
    s = models.to_series(data["daily_sales"], "date", "sales")
    r = models.fit_timeseries(s, model, 30)
    assert r["ok"] and len(r["future"]) == 30 and r["metrics"]["MAPE"] < 0.15
    assert r["future"].index[0] > s.index[-1]


def test_timeseries_too_short():
    s = pd.Series(range(20), index=pd.date_range("2025-01-01", periods=20), dtype=float)
    assert not models.fit_timeseries(s, "naive", 30)["ok"]


def test_to_series_aggregates_orders(data):
    s = models.to_series(data["orders"], "order_date", "amount", "W", "sum")
    assert s.index.freqstr.startswith("W") and s.notna().all()


# ───────────── generated code runs ─────────────
def test_generated_model_code_runs(data):
    df = clean.apply_steps(data["customers"], [{"op": "dedupe"}])[0]
    py, sql = codegen.model_tab("customers", "classification", "logistic", "churned",
                                ["age", "support_calls"], ["plan"], 0.25)
    exec(py, {"customers": df})
    assert len(pd.read_sql_query(sql.rstrip(";"), _sqlite({"customers": df}))) == len(df)


def test_generated_ts_code_runs(data):
    py, sql = codegen.model_ts("daily_sales", "naive", "date", "sales", "D", "sum", 30)
    exec(py, {"daily_sales": data["daily_sales"]})
    assert len(pd.read_sql_query(sql.rstrip(";"), _sqlite(data))) == 730


def test_generated_sql_runs(data):
    con = _sqlite({"customers": data["customers"], "orders": data["orders"]})
    cols = list(data["customers"].columns)
    for q in [codegen.load(["customers"])[1], codegen.overview("customers", cols)[1],
              codegen.duplicates("customers", cols, "customer_id")[1], codegen.outliers("customers", "age")[1],
              codegen.join("customers", "orders", "customer_id", "customer_id", "left", "1:N")[1],
              codegen.chart("customers", "Bar (mean)", "plan", "age", None)[1],
              codegen.chart("customers", "Histogram", "age", None, None, 5)[1],
              codegen.relate("customers", "churned", ["plan", "age"], "age", ["plan"], {"plan"})[1]]:
        for stmt in [s for s in q.split(";") if s.strip() and not s.strip().startswith("--") or "SELECT" in s]:
            pd.read_sql_query(stmt, con)


def test_generated_relate_python_runs(data):
    df = data["customers"].drop_duplicates()
    py, _ = codegen.relate("customers", "churned", ["plan", "age", "support_calls"], "support_calls",
                           ["plan", "age"], {"plan"})
    exec(py, {"customers": df, "print": lambda *a: None})
