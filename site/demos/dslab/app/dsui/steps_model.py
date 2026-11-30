"""Steps 5 to 8: visualize, X/Y and relations, model, export code."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dskit import codegen, estimators, i18n, models, profile, relate
from dskit.i18n import tr
from dskit.profile import CAT, DATE, NUM

from . import common as C

LEFT, RIGHT = 3, 2
CHARTS = ["Histogram", "Box plot", "Scatter", "Bar (mean)", "Line (time)", "Correlation heatmap"]
NEEDS_Y = ("Scatter", "Bar (mean)", "Line (time)")
FREQ = {"D": "day", "W": "week", "MS": "month"}


@st.cache_data(show_spinner=False, max_entries=64)
def _fit_tab(df, y, X, task, model, test, lang):
    i18n.set_lang(lang)  # error messages come back in the viewer's language; lang is part of the cache key
    return models.fit_tabular(df, y, X, task, model, test)


@st.cache_data(show_spinner=False, max_entries=64)
def _fit_ts(s, model, horizon, freq, lang):
    i18n.set_lang(lang)
    return models.fit_timeseries(s, model, horizon, freq)


def _cols(df: pd.DataFrame, *kinds: str) -> list[str]:
    return [c for c in df.columns if profile.kind(df[c]) in kinds]


def _figure(df: pd.DataFrame, kind: str, x: str, y: str | None, color: str | None):
    if kind == "Histogram":
        return px.histogram(df, x=x, color=color, nbins=40)
    if kind == "Box plot":
        return px.box(df, x=color, y=x) if color else px.box(df, y=x)
    if kind == "Scatter":
        return px.scatter(df, x=x, y=y, color=color, opacity=0.6)
    if kind == "Bar (mean)":
        return px.bar(df.groupby(x, as_index=False)[y].mean(), x=x, y=y)
    if kind == "Line (time)":
        d = df.assign(**{x: pd.to_datetime(df[x], errors="coerce")}).groupby(x, as_index=False)[y].sum()
        return px.line(d, x=x, y=y)
    num = df[_cols(df, NUM, CAT)].select_dtypes("number")
    return px.imshow(num.corr(), text_auto=".2f", color_continuous_scale="RdBu_r", zmin=-1, zmax=1)


def _bin_width(df: pd.DataFrame, x: str | None) -> float:
    s = pd.to_numeric(df[x], errors="coerce").dropna() if x else pd.Series(dtype=float)
    if s.empty or s.max() == s.min():
        return 1.0
    raw = (s.max() - s.min()) / 20
    mag = 10 ** int(np.floor(np.log10(raw)))
    return float(min((1, 2, 5, 10), key=lambda m: abs(m * mag - raw)) * mag)


def visualize():
    t = C.need_table()
    if not t:
        return
    st.header(tr("Visualize"))
    df = C.table(t)
    nums, cats, dates = _cols(df, NUM), _cols(df, CAT), _cols(df, DATE)
    left, right = st.columns([LEFT, RIGHT], gap="large")
    with left:
        kind = st.radio(tr("Chart"), CHARTS, horizontal=True, format_func=tr)
        c1, c2, c3 = st.columns(3)
        x_opts = {"Bar (mean)": cats, "Line (time)": dates}.get(kind, nums)
        if kind == "Correlation heatmap":
            x, y, color = (nums or [None])[0], None, None
        elif not x_opts:
            st.info(tr("No column fits this chart."))
            return
        else:
            x = c1.selectbox("X", x_opts)
            y = c2.selectbox("Y", nums) if kind in NEEDS_Y else None
            color = c3.selectbox(tr("Split by color"), [None] + cats) if kind in ("Histogram", "Box plot", "Scatter") else None
        if not x or (kind in NEEDS_Y and not y):
            st.info(tr("Needs a numeric column."))
            return
        st.plotly_chart(_figure(df, kind, x, y, color), use_container_width=True)
        st.caption(tr("Scatter with a color split shows whether the relation differs by group."))
    with right:
        C.code_panel("5_viz", *codegen.chart(C.code_name(t), kind, x, y, color, _bin_width(df, x)))


def _control_section(df: pd.DataFrame, y: str, X: list[str], rank: pd.DataFrame) -> tuple:
    st.subheader(tr("Does it survive controls?"))
    nx = [c for c in rank["X"] if profile.kind(df[c]) == NUM]  # strongest first
    if not nx:
        st.caption(tr("Needs a numeric X."))
        return None, []
    c1, c2 = st.columns([1, 2])
    x = c1.selectbox(tr("Is this X a cause?"), nx)
    others = [c for c in X if c != x]
    ctrl = c2.multiselect(tr("Control for"), others, default=others[:2])
    res = relate.control_check(df, y, x, ctrl)
    if res["ok"]:
        C.kpis([(tr("Slope before"), f"{res['raw']:+.4f}"), (tr("After controls"), f"{res['adj']:+.4f}"),
                (tr("Change"), f"{res['change']:+.0%}")])
        st.info(res["verdict"])
        st.caption(tr("Correlation is not causation. This screens out confounders; a causal claim still needs "
                      "an experiment (A/B) or a natural experiment."))
    else:
        st.caption(res["msg"])
    return x, ctrl


def _ranking_chart(rank: pd.DataFrame):
    st.subheader(tr("How strongly each X moves with Y"))
    fig = px.bar(rank, x="strength", y="X", orientation="h", height=60 + 28 * len(rank), text="relation",
                 labels={"strength": tr("strength")})
    st.plotly_chart(fig.update_layout(yaxis={"autorange": "reversed"}, margin=dict(l=0, r=0, t=0, b=0)),
                    use_container_width=True)


def relations():
    t = C.need_table()
    if not t:
        return
    st.header(tr("X and Y"))
    ss, df = st.session_state, C.table(t)
    cands = [c for c in df.columns if relate.task_options(df, c)]
    if not cands:
        st.warning(tr("No numeric or 0/1 column to use as Y."))
        return
    left, right = st.columns([LEFT, RIGHT], gap="large")
    with left:
        c1, c2 = st.columns(2)
        y = c1.selectbox(tr("Y (what to predict)"), cands, index=cands.index(ss.y) if ss.y in cands else len(cands) - 1)
        task = c2.selectbox(tr("Problem type"), relate.task_options(df, y), format_func=lambda k: tr(relate.TASKS[k]))
        feats = relate.usable_features(df, y)
        X = st.multiselect(tr("X (inputs). IDs, dates and free text are left out."), feats,
                           default=[c for c in ss.X if c in feats] or feats)
        ss.y, ss.task, ss.X = y, task, X
        if not X:
            return
        rank = relate.ranking(df, y, X)
        _ranking_chart(rank)
        leak = rank[rank["warning"] != ""]
        if not leak.empty:
            st.error(tr("Possible leak: {cols}. Is this value only known after Y happens?", cols=", ".join(leak["X"])))
        col = relate.collinear(df, X)
        if not col.empty:
            pairs = ", ".join(f"{a}~{b} ({r})" for a, b, r in col.itertuples(index=False))
            st.warning(tr("Xs that look alike: {pairs}. One of each pair is enough.", pairs=pairs))
        x, ctrl = _control_section(df, y, X, rank)
    with right:
        cat = {c for c in X if profile.kind(df[c]) != NUM}
        C.code_panel("6_relate", *codegen.relate(C.code_name(t), y, X, x, ctrl, cat))


def _best_charts(r: dict, task: str):
    c1, c2 = st.columns(2)
    imp = r["importance"].head(10)
    c1.plotly_chart(px.bar(imp, x="importance", y="X", orientation="h", height=280, title=tr("What mattered"),
                           labels={"importance": tr("importance")})
                    .update_layout(yaxis={"autorange": "reversed"}), use_container_width=True)
    lab = {"actual": tr("actual"), "predicted": tr("predicted")}
    if task == "regression":
        c2.plotly_chart(px.scatter(r["pred"], x="actual", y="predicted", opacity=0.5, height=280,
                                   title=tr("Actual vs predicted"), labels=lab), use_container_width=True)
        return
    cm = pd.crosstab(r["pred"]["actual"].astype(str), r["pred"]["predicted"].astype(str))
    fig = px.imshow(cm, text_auto=True, height=280, title=tr("Confusion matrix (rows = actual)"),
                    color_continuous_scale="Blues", labels={"x": lab["predicted"], "y": lab["actual"]})
    c2.plotly_chart(fig.update_xaxes(type="category").update_yaxes(type="category"), use_container_width=True)


def _scoreboard(good: dict, names: dict, task: str) -> str | None:
    board = pd.DataFrame([{"model": tr(names[m]), **{k: round(v, 3) for k, v in r["metrics"].items()}}
                          for m, r in good.items()])
    main = ("AUC" if "AUC" in board else "accuracy") if task == "classification" else "R2"
    best = max((m for m in good if m != "baseline"), key=lambda m: good[m]["metrics"][main], default=None)
    C.show(board)
    if best:
        base = good["baseline"]["metrics"][main] if "baseline" in good else 0.0
        score = good[best]["metrics"][main]
        st.success(tr("Best: {name}, {metric} {score:.3f} ({gain:+.3f} vs baseline)",
                      name=tr(names[best]), metric=tr(main), score=score, gain=score - base))
        _best_charts(good[best], task)
    return best


def _tab_models(t: str, df: pd.DataFrame, y: str, X: list[str], task: str):
    names = models.TAB_MODELS[task]
    best = None
    left, right = st.columns([LEFT, RIGHT], gap="large")
    with left:
        prev = st.session_state.models.get(task) or estimators.defaults(task)
        picks = st.multiselect(tr("Models to compare"), list(names), default=[m for m in prev if m in names],
                               format_func=lambda m: tr(names[m]))
        st.session_state.models = {**st.session_state.models, task: picks}
        test = st.slider(tr("Test share"), 0.1, 0.5, 0.25, 0.05)
        with st.spinner(tr("Training…")):
            runs = {m: _fit_tab(df, y, X, task, m, test, i18n.get_lang()) for m in picks}
        for m, r in runs.items():
            if not r["ok"]:
                st.error(f"{tr(names[m])}: {r['msg']}")
        good = {m: r for m, r in runs.items() if r["ok"]}
        if good:
            best = _scoreboard(good, names, task)
            first = next(iter(good.values()))
            st.caption(tr("Train {a} rows / test {b} rows. If the linear model is about as good as the forest, "
                          "use the linear one. It's easier to explain.", a=first["n_train"], b=first["n_test"]))
    with right:
        opts = picks or list(names)
        show = st.selectbox(tr("Show code for"), opts, format_func=lambda m: tr(names[m]),
                            index=opts.index(best) if best in opts else 0)
        num = [c for c in X if profile.kind(df[c]) == NUM]
        C.code_panel("7_model", *codegen.model_tab(C.code_name(t), task, show, y, num, [c for c in X if c not in num], test))


def _ts_chart(s: pd.Series, good: dict, names: dict, best: str, horizon: int):
    tail = s.iloc[-6 * horizon:]
    fig = go.Figure([go.Scatter(x=tail.index, y=tail, name=tr("actual"), line=dict(color="#888"))])
    for m, r in good.items():
        fig.add_scatter(x=r["backtest"].index, y=r["backtest"], name=f"{tr(names[m])} {tr('(backtest)')}", line=dict(dash="dot"))
    fig.add_scatter(x=good[best]["future"].index, y=good[best]["future"], name=f"{tr(names[best])} {tr('forecast')}",
                    line=dict(width=3))
    fig.update_layout(height=360, margin=dict(l=0, r=0, t=10, b=0), legend=dict(orientation="h"))
    st.plotly_chart(fig, use_container_width=True)


def _ts_models(t: str, df: pd.DataFrame, y: str):
    dates = relate.date_columns(df)
    left, right = st.columns([LEFT, RIGHT], gap="large")
    with left:
        c1, c2, c3, c4 = st.columns(4)
        date = c1.selectbox(tr("Date column"), dates)
        freq = c2.selectbox(tr("Frequency"), list(FREQ), format_func=lambda f: tr(FREQ[f]))
        agg = c3.selectbox(tr("Aggregate"), ["sum", "mean"], format_func=tr)
        horizon = int(c4.number_input(tr("Horizon"), 3, 365, {"D": 30, "W": 8, "MS": 3}[freq]))
        names = {k: v for k, v in models.TS_MODELS.items() if k != "prophet" or models.has_prophet()}
        picks = st.multiselect(tr("Models to compare"), list(names), default=list(names), format_func=lambda m: tr(names[m]))
        s = models.to_series(df, date, y, freq, agg)
        with st.spinner(tr("Training…")):
            runs = {m: _fit_ts(s, m, horizon, freq, i18n.get_lang()) for m in picks}
        for m, r in runs.items():
            if not r["ok"]:
                st.error(f"{tr(names[m])}: {r['msg']}")
        good = {m: r for m, r in runs.items() if r["ok"]}
        if good:
            C.show(pd.DataFrame([{"model": tr(names[m]), "MAE": round(r["metrics"]["MAE"], 2),
                                  "MAPE": f"{r['metrics']['MAPE']:.1%}"} for m, r in good.items()]))
            best = min(good, key=lambda m: good[m]["metrics"]["MAE"])
            msg = tr("Best: {name}, off by {mae:,.2f} on average", name=tr(names[best]), mae=good[best]["metrics"]["MAE"])
            st.success(msg + (tr(". The baseline won, so the models found no extra pattern.") if best == "naive" else ""))
            _ts_chart(s, good, names, best, horizon)
            st.caption(tr("Backtest = hide the last stretch and predict it. Forecast = refit on everything and look ahead."))
    with right:
        show = st.selectbox(tr("Show code for"), picks or ["naive"], format_func=lambda m: tr(models.TS_MODELS[m]))
        C.code_panel("7_model", *codegen.model_ts(C.code_name(t), show, date, y, freq, agg, horizon))


def model():
    t = C.need_table()
    if not t:
        return
    st.header(tr("Model"))
    ss, df = st.session_state, C.table(t)
    if not ss.y or ss.y not in df.columns or not ss.task:
        st.info(tr("Pick Y in step 6 first."))
        return
    st.caption(tr("Y = **{y}** · {task} · compare against the baseline; a model that can't beat it adds nothing.",
                  y=ss.y, task=tr(relate.TASKS[ss.task])))
    if ss.task == "timeseries":
        _ts_models(t, df, ss.y)
    else:
        _tab_models(t, df, ss.y, [c for c in ss.X if c in df.columns], ss.task)


def export():
    st.header(tr("Export code"))
    code = st.session_state.code
    if not code:
        st.info(tr("Code collects here as you go through the steps."))
        return
    order = sorted(code)
    py = "\n\n".join(f"# %% {k.split('_', 1)[1]}\n{code[k][0]}" for k in order)
    sql = "\n\n".join(f"-- ===== {k.split('_', 1)[1]} =====\n{code[k][1]}" for k in order if code[k][1])
    c1, c2 = st.columns(2)
    c1.download_button("analysis.py", py, "analysis.py", use_container_width=True, type="primary")
    c2.download_button("analysis.sql", sql, "analysis.sql", use_container_width=True)
    st.caption(tr("`# %%` cells run one by one in VS Code or Jupyter. Reflects the last screen of each step."))
    tp, ts = st.tabs(["Python", "SQL"])
    tp.code(py, language="python", line_numbers=True, wrap_lines=True)
    ts.code(sql, language="sql", line_numbers=True, wrap_lines=True)
