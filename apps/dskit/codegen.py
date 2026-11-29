"""Code shown next to each step: Python and SQL with the chosen table and column names filled in, ready to paste and run."""
from __future__ import annotations

from .clean import _q

# ───────────── 1. load ─────────────
def load(names: list[str]) -> tuple[str, str]:
    py = ["import pandas as pd", "import sqlite3", ""]
    py += [f"{n} = pd.read_csv('{n}.csv')" for n in names]
    py += ["", "# to use SQL too: put the tables in an in-memory DB", "con = sqlite3.connect(':memory:')"]
    py += [f"{n}.to_sql('{n}', con, index=False)" for n in names]
    py += ["", f"{names[0]}.head()" if names else ""]
    sql = "\n\n".join(f"SELECT * FROM {n} LIMIT 5;" for n in names)
    return "\n".join(py), sql


# ───────────── 2. inspect ─────────────
def overview(t: str, cols: list[str]) -> tuple[str, str]:
    py = f"""{t}.shape            # (rows, columns)
{t}.dtypes           # column types
{t}.isna().sum()     # blanks per column
{t}.nunique()        # distinct values
{t}.describe(include='all').T"""
    parts = ["COUNT(*) AS n_rows"] + [f"COUNT(*) - COUNT({_q(c)}) AS {_q(c + '_missing')}" for c in cols[:6]]
    parts += [f"COUNT(DISTINCT {_q(c)}) AS {_q(c + '_unique')}" for c in cols[:3]]
    sql = "-- blanks = all rows - non-null values\nSELECT\n  " + ",\n  ".join(parts) + f"\nFROM {t};"
    return py, sql


def duplicates(t: str, cols: list[str], key: str | None) -> tuple[str, str]:
    py = f"{t}.duplicated().sum()                  # exact duplicate rows\n{t}[{t}.duplicated(keep=False)]       # show them"
    all_cols = ", ".join(_q(c) for c in cols)
    sql = f"-- exact duplicate rows\nSELECT {all_cols}, COUNT(*) AS n\nFROM {t}\nGROUP BY {all_cols}\nHAVING COUNT(*) > 1;"
    if key:
        py += f"\n\n# rows sharing a key\n{t}[{t}['{key}'].duplicated(keep=False)].sort_values('{key}')"
        sql += f"\n\n-- rows sharing a key\nSELECT {_q(key)}, COUNT(*) AS n\nFROM {t}\nGROUP BY {_q(key)}\nHAVING COUNT(*) > 1\nORDER BY n DESC;"
    return py, sql


def outliers(t: str, col: str) -> tuple[str, str]:
    py = f"""q1, q3 = {t}['{col}'].quantile([.25, .75])
iqr = q3 - q1
lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
{t}[({t}['{col}'] < lo) | ({t}['{col}'] > hi)]"""
    sql = f"""-- SQLite has no quantile function, so use NTILE ranks
WITH r AS (
  SELECT {_q(col)} AS v, NTILE(4) OVER (ORDER BY {_q(col)}) AS q
  FROM {t} WHERE {_q(col)} IS NOT NULL
),
b AS (
  SELECT MAX(CASE WHEN q = 1 THEN v END) AS q1, MAX(CASE WHEN q = 3 THEN v END) AS q3 FROM r
)
SELECT t.* FROM {t} t, b
WHERE t.{_q(col)} < b.q1 - 1.5 * (b.q3 - b.q1)
   OR t.{_q(col)} > b.q3 + 1.5 * (b.q3 - b.q1);"""
    return py, sql


# ───────────── 3. clean ─────────────
def cleaning(t: str, py_lines: list[str]) -> str:
    body = "\n".join(py_lines) if py_lines else "# no cleaning steps yet"
    return f"df = {t}.copy()\n{body}\n{t}_clean = df"


# ───────────── 4. join ─────────────
def join(lt: str, rt: str, lk: str, rk: str, how: str, rel: str) -> tuple[str, str]:
    validate = {"1:1": "one_to_one", "1:N": "one_to_many", "N:1": "many_to_one"}.get(rel, "many_to_many")
    on = f"on='{lk}'" if lk == rk else f"left_on='{lk}', right_on='{rk}'"
    py = f"""merged = {lt}.merge({rt}, {on}, how='{how}',
                   validate='{validate}',   # raises if the relation differs, so rows can't multiply silently
                   indicator=True)
merged['_merge'].value_counts()   # both / left_only / right_only

# unmatched keys
merged[merged['_merge'] != 'both']"""
    kw = {"inner": "INNER JOIN", "left": "LEFT JOIN", "right": "RIGHT JOIN", "outer": "FULL OUTER JOIN"}[how]
    sql = f"""SELECT l.*, r.*
FROM {lt} l
{kw} {rt} r ON l.{_q(lk)} = r.{_q(rk)};

-- unmatched left keys (orphans)
SELECT l.{_q(lk)}
FROM {lt} l
LEFT JOIN {rt} r ON l.{_q(lk)} = r.{_q(rk)}
WHERE r.{_q(rk)} IS NULL;

-- will rows multiply? rows per key
SELECT {_q(rk)}, COUNT(*) AS n FROM {rt} GROUP BY {_q(rk)} ORDER BY n DESC LIMIT 5;"""
    return py, sql


# ───────────── 5. visualize ─────────────
def chart(t: str, kind: str, x: str, y: str | None, color: str | None, bin_w: float = 10) -> tuple[str, str]:
    col = f", color='{color}'" if color else ""
    fn = {"Histogram": f"px.histogram({t}, x='{x}'{col}, nbins=40)",
          "Box plot": f"px.box({t}, x='{color or x}', y='{y or x}')" if color else f"px.box({t}, y='{x}')",
          "Scatter": f"px.scatter({t}, x='{x}', y='{y}'{col}, trendline='ols')",
          "Bar (mean)": f"px.bar({t}.groupby('{x}', as_index=False)['{y}'].mean(), x='{x}', y='{y}')",
          "Line (time)": f"px.line({t}.groupby('{x}', as_index=False)['{y}'].sum(), x='{x}', y='{y}')",
          "Correlation heatmap": f"px.imshow({t}.select_dtypes('number').corr(), text_auto='.2f', color_continuous_scale='RdBu_r', zmin=-1, zmax=1)"}[kind]
    py = f"import plotly.express as px\n\nfig = {fn}\nfig.show()"
    if kind in ("Bar (mean)", "Line (time)") and y:
        agg = "AVG" if kind.startswith("Bar") else "SUM"
        sql = f"SELECT {_q(x)}, {agg}({_q(y)}) AS {_q(y)}\nFROM {t}\nGROUP BY {_q(x)}\nORDER BY {_q(x)};"
    elif kind == "Histogram":
        w = f"{bin_w:g}"
        sql = f"-- counts per bin of width {w}\nSELECT CAST({_q(x)} / {w} AS INT) * {w} AS bin, COUNT(*) AS n\nFROM {t}\nGROUP BY bin\nORDER BY bin;"
    else:
        cols = ", ".join(_q(c) for c in dict.fromkeys(c for c in (x, y, color) if c))
        sql = f"-- just the columns the chart needs\nSELECT {cols}\nFROM {t};"
    return py, sql


# ───────────── 6. X, Y and relations ─────────────
def relate(t: str, y: str, X: list[str], x: str | None, controls: list[str], cat: set[str]) -> tuple[str, str]:
    def term(c):
        return f"C({c})" if c in cat else c

    py = f"""y = '{y}'
X = {X!r}

# correlation of numeric Xs with Y
{t}[X + [y]].select_dtypes('number').corr()[y].sort_values(key=abs, ascending=False)

# categorical Xs: mean Y per group
for c in {sorted(cat & set(X))!r}:
    print({t}.groupby(c)[y].mean())"""
    if x:
        ctrl = " + ".join(term(c) for c in controls)
        py += f"""

# does the effect of {x} survive controls?
import statsmodels.formula.api as smf
raw = smf.ols('{y} ~ {x}', data={t}).fit()
adj = smf.ols('{y} ~ {x}{' + ' + ctrl if ctrl else ''}', data={t}).fit()
print(raw.params['{x}'], adj.params['{x}'])   # a big drop means the controls explained it"""
    first_cat = next((c for c in X if c in cat), None)
    sql = f"-- mean Y per group (categorical X)\nSELECT {_q(first_cat)}, COUNT(*) AS n, AVG({_q(y)}) AS avg_y\nFROM {t}\nGROUP BY {_q(first_cat)}\nORDER BY avg_y DESC;" if first_cat else ""
    if x:
        sql += f"""

-- correlation by hand ({x} vs {y})
SELECT (AVG({_q(x)} * {_q(y)}) - AVG({_q(x)}) * AVG({_q(y)}))
     / (SQRT(AVG({_q(x)} * {_q(x)}) - AVG({_q(x)}) * AVG({_q(x)}))
      * SQRT(AVG({_q(y)} * {_q(y)}) - AVG({_q(y)}) * AVG({_q(y)}))) AS corr
FROM {t}
WHERE {_q(x)} IS NOT NULL AND {_q(y)} IS NOT NULL;"""
    return py, sql.strip()


# ───────────── 7. model ─────────────
_EST = {
    ("classification", "baseline"): ("from sklearn.dummy import DummyClassifier", "DummyClassifier(strategy='most_frequent')"),
    ("classification", "logistic"): ("from sklearn.linear_model import LogisticRegression", "LogisticRegression(max_iter=1000)"),
    ("classification", "rf"): ("from sklearn.ensemble import RandomForestClassifier",
                               "RandomForestClassifier(n_estimators=300, min_samples_leaf=3, random_state=42)"),
    ("regression", "baseline"): ("from sklearn.dummy import DummyRegressor", "DummyRegressor()"),
    ("regression", "linear"): ("from sklearn.linear_model import LinearRegression", "LinearRegression()"),
    ("regression", "rf"): ("from sklearn.ensemble import RandomForestRegressor",
                           "RandomForestRegressor(n_estimators=300, min_samples_leaf=3, random_state=42)"),
}


def model_tab(t: str, task: str, model: str, y: str, num: list[str], cat: list[str], test_size: float) -> tuple[str, str]:
    imp, est = _EST[(task, model)]
    strat = f", stratify=df['{y}']" if task == "classification" else ""
    if task == "classification":
        score = """from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
pred = pipe.predict(X_te)
print('accuracy', accuracy_score(y_te, pred), 'F1', f1_score(y_te, pred))
print('AUC', roc_auc_score(y_te, pipe.predict_proba(X_te)[:, 1]))"""
    else:
        score = """from sklearn.metrics import mean_absolute_error, r2_score
pred = pipe.predict(X_te)
print('MAE', mean_absolute_error(y_te, pred), 'R2', r2_score(y_te, pred))"""
    py = f"""from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
{imp}

num = {num!r}
cat = {cat!r}
df = {t}.dropna(subset=['{y}'])
X_tr, X_te, y_tr, y_te = train_test_split(df[num + cat], df['{y}'], test_size={test_size}, random_state=42{strat})

prep = ColumnTransformer([
    ('num', make_pipeline(SimpleImputer(strategy='median'), StandardScaler()), num),
    ('cat', make_pipeline(SimpleImputer(strategy='most_frequent'), OneHotEncoder(handle_unknown='ignore')), cat),
])
pipe = Pipeline([('prep', prep), ('model', {est})])
pipe.fit(X_tr, y_tr)

{score}"""
    cols = ", ".join(_q(c) for c in [y] + num + cat)
    sql = f"-- training table (rows with Y only)\nSELECT {cols}\nFROM {t}\nWHERE {_q(y)} IS NOT NULL;"
    return py, sql


def model_ts(t: str, model: str, date: str, y: str, freq: str, agg: str, horizon: int) -> tuple[str, str]:
    m = {"D": 7, "W": 52, "MS": 12}[freq]
    head = f"""import numpy as np
import pandas as pd

s = ({t}.assign({date}=pd.to_datetime({t}['{date}']))
       .set_index('{date}')['{y}']
       .resample('{freq}').{agg}()
       .interpolate())
h = {horizon}
train, test = s[:-h], s[-h:]
"""
    body = {
        "naive": f"pred = np.resize(train[-{m}:].to_numpy(), h)   # repeat the last season",
        "arima": f"""from statsmodels.tsa.statespace.sarimax import SARIMAX
fit = SARIMAX(train, order=(1, 1, 1), seasonal_order=(1, 0, 1, {m})).fit(disp=False)
pred = fit.forecast(h)""",
        "prophet": f"""from prophet import Prophet
p = Prophet().fit(train.reset_index().rename(columns={{'{date}': 'ds', '{y}': 'y'}}))
future = p.make_future_dataframe(periods=h, freq='{freq}', include_history=False)
pred = p.predict(future)['yhat'].to_numpy()""",
    }[model]
    tail = "\n\nmae = np.mean(np.abs(test.to_numpy() - np.asarray(pred)))\nprint('MAE', mae)"
    fmt = {"D": "%Y-%m-%d", "W": "%Y-%W", "MS": "%Y-%m"}[freq]
    fn = "SUM" if agg == "sum" else "AVG"
    sql = f"-- aggregate into a series ({freq})\nSELECT STRFTIME('{fmt}', {_q(date)}) AS period, {fn}({_q(y)}) AS {_q(y)}\nFROM {t}\nGROUP BY period\nORDER BY period;"
    return head + "\n" + body + tail, sql
