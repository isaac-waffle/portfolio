"""Practice data with deliberate problems (duplicates, blanks, outliers, orphan keys)."""
from __future__ import annotations

import numpy as np
import pandas as pd

SEED = 7


def customers(n: int = 600, seed: int = SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    plan = rng.choice(["basic", "plus", "pro"], n, p=[0.5, 0.3, 0.2])
    fee = pd.Series(plan).map({"basic": 9.0, "plus": 19.0, "pro": 39.0}).to_numpy() + rng.normal(0, 1, n).round(2)
    age = rng.normal(38, 11, n).clip(18, 80).round()
    tenure = rng.integers(1, 48, n)
    calls = rng.poisson(np.where(plan == "basic", 2.5, 1.2))
    logit = -1.2 + 0.45 * calls - 0.05 * tenure + np.where(plan == "pro", -0.6, 0)
    churned = (rng.random(n) < 1 / (1 + np.exp(-logit))).astype(int)
    df = pd.DataFrame({
        "customer_id": np.arange(1001, 1001 + n),
        "signup_date": (pd.Timestamp("2024-01-01") + pd.to_timedelta(rng.integers(0, 600, n), "D")).strftime("%Y-%m-%d"),
        "region": rng.choice(["north", "south", "east", "west"], n),
        "age": age,
        "plan": plan,
        "monthly_fee": fee,
        "tenure_months": tenure,
        "support_calls": calls,
        "churned": churned,
    })
    df.loc[rng.choice(n, 25, replace=False), "age"] = np.nan          # blanks
    df.loc[rng.choice(n, 3, replace=False), "age"] = 999               # typos
    dupes = df.sample(8, random_state=seed)                            # exact duplicate rows
    return pd.concat([df, dupes], ignore_index=True)


def orders(cust: pd.DataFrame, n: int = 2500, seed: int = SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed + 1)
    ids = cust["customer_id"].drop_duplicates().to_numpy()
    cid = rng.choice(ids, n)
    cid[rng.choice(n, 20, replace=False)] = rng.integers(9000, 9100, 20)  # keys missing from customers
    df = pd.DataFrame({
        "order_id": np.arange(50001, 50001 + n),
        "customer_id": cid,
        "order_date": (pd.Timestamp("2024-03-01") + pd.to_timedelta(rng.integers(0, 550, n), "D")).strftime("%Y-%m-%d"),
        "category": rng.choice(["food", "tech", "home", "toys"], n, p=[0.4, 0.2, 0.3, 0.1]),
        "amount": rng.gamma(2.0, 25.0, n).round(2),
    })
    neg = rng.choice(n, 4, replace=False)
    df.loc[neg, "amount"] = -df.loc[neg, "amount"]                     # negative amounts
    return pd.concat([df, df.sample(12, random_state=seed)], ignore_index=True)


def daily_sales(days: int = 730, seed: int = SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed + 2)
    date = pd.date_range("2024-01-01", periods=days, freq="D")
    t = np.arange(days)
    weekly = np.array([0.9, 0.95, 1.0, 1.0, 1.1, 1.35, 1.2])[date.day_of_week]
    yearly = 1 + 0.15 * np.sin(2 * np.pi * (t - 80) / 365.25)
    sales = (200 + 0.15 * t) * weekly * yearly + rng.normal(0, 12, days)
    return pd.DataFrame({"date": date.strftime("%Y-%m-%d"), "sales": sales.round(1)})


def all_samples() -> dict[str, pd.DataFrame]:
    cust = customers()
    return {"customers": cust, "orders": orders(cust), "daily_sales": daily_sales()}
