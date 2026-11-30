"""Step 8: validation. K-fold cross-validation, overfitting check, learning curve and diagnostic charts."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dskit import codegen_model, i18n, models, profile, relate, validate
from dskit.i18n import tr
from dskit.profile import NUM

from . import common as C

LEFT, RIGHT = 3, 2


@st.cache_data(show_spinner=False, max_entries=64)
def _cv(df, y, X, task, model, k, lang):
    i18n.set_lang(lang)
    return validate.cross_val(df, y, X, task, model, k)


@st.cache_data(show_spinner=False, max_entries=32)
def _learning(df, y, X, task, model, k, lang):
    i18n.set_lang(lang)
    return validate.learning(df, y, X, task, model, k)


@st.cache_data(show_spinner=False, max_entries=32)
def _diag(df, y, X, task, model, lang):
    i18n.set_lang(lang)
    return validate.diagnostics(df, y, X, task, model)


@st.cache_data(show_spinner=False, max_entries=32)
def _backtest(s, model, horizon, folds, freq, lang):
    i18n.set_lang(lang)
    return validate.backtest(s, model, horizon, folds, freq)


def _cv_chart(res: dict, names: dict, main: str):
    rows = [{"model": tr(names[m]), "part": tr(part), "score": r["folds"][f"{part} {main}"].mean(),
             "sd": r["folds"][f"{part} {main}"].std()} for m, r in res.items() if r["ok"] for part in ("train", "test")]
    fig = px.bar(pd.DataFrame(rows), x="model", y="score", color="part", barmode="group", error_y="sd", height=320,
                 labels={"score": tr(main), "model": "", "part": ""})
    st.plotly_chart(fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), legend=dict(orientation="h")),
                    use_container_width=True)


def _learning_chart(lc: dict):
    curve = lc["curve"].melt(id_vars="rows", var_name="part", value_name="score")
    curve = curve.assign(part=curve["part"].map(tr))
    fig = px.line(curve, x="rows", y="score", color="part", markers=True, height=280, title=tr("Learning curve"),
                  labels={"rows": tr("training rows"), "score": lc["metric"], "part": ""})
    st.plotly_chart(fig, use_container_width=True)
    st.caption(tr("Lines still far apart at the right: more data or a simpler model would help. "
                  "Close together but low: the model is too simple or the Xs carry little signal."))


def _diag_charts(d: dict, task: str):
    if task == "regression":
        c1, c2 = st.columns(2)
        c1.plotly_chart(px.scatter(d["resid"], x="predicted", y="residual", opacity=0.5, height=280, title=tr("Residuals"),
                                   labels={"predicted": tr("predicted"), "residual": tr("residual")})
                        .add_hline(y=0, line_dash="dot"), use_container_width=True)
        c2.plotly_chart(px.histogram(d["resid"], x="residual", nbins=40, height=280, title=tr("Residual spread"),
                                     labels={"residual": tr("residual")}), use_container_width=True)
        st.caption(tr("Good residuals look like noise around 0. A curve or a funnel shape means the model misses a pattern."))
        return
    c1, c2, c3 = st.columns(3)
    roc = go.Figure([go.Scatter(x=d["roc"]["fpr"], y=d["roc"]["tpr"], name="ROC"),
                     go.Scatter(x=[0, 1], y=[0, 1], line=dict(dash="dot", color="#999"), name=tr("coin flip"))])
    c1.plotly_chart(roc.update_layout(title=f"ROC (AUC {d['auc']:.3f})", height=300, showlegend=False,
                                      xaxis_title=tr("false positive rate"), yaxis_title=tr("true positive rate")),
                    use_container_width=True)
    pr = go.Figure([go.Scatter(x=d["pr"]["recall"], y=d["pr"]["precision"]),
                    go.Scatter(x=[0, 1], y=[d["base_rate"]] * 2, line=dict(dash="dot", color="#999"))])
    c2.plotly_chart(pr.update_layout(title=tr("Precision-recall"), height=300, showlegend=False,
                                     xaxis_title=tr("recall"), yaxis_title=tr("precision")), use_container_width=True)
    cal = go.Figure([go.Scatter(x=d["calib"]["predicted"], y=d["calib"]["observed"], mode="lines+markers"),
                     go.Scatter(x=[0, 1], y=[0, 1], line=dict(dash="dot", color="#999"))])
    c3.plotly_chart(cal.update_layout(title=tr("Calibration"), height=300, showlegend=False,
                                      xaxis_title=tr("predicted probability"), yaxis_title=tr("actual share")),
                    use_container_width=True)
    st.caption(tr("Calibration: points on the dotted line mean a predicted 30% really happens about 30% of the time."))


def _tab(t: str, df: pd.DataFrame, y: str, X: list[str], task: str):
    names = models.TAB_MODELS[task]
    left, right = st.columns([LEFT, RIGHT], gap="large")
    with left:
        prev = st.session_state.models.get(task) or list(names)[:3]
        picks = st.multiselect(tr("Models to validate"), list(names), default=[m for m in prev if m in names],
                               format_func=lambda m: tr(names[m]))
        k = st.slider(tr("Folds (K)"), 3, 10, 5)
        if not picks:
            return
        with st.spinner(tr("Training…")):
            res = {m: _cv(df, y, X, task, m, k, i18n.get_lang()) for m in picks}
        for m, r in res.items():
            if not r["ok"]:
                st.error(f"{tr(names[m])}: {r['msg']}")
        good = {m: r for m, r in res.items() if r["ok"]}
        if not good:
            return
        main = next(iter(good.values()))["main"]
        st.subheader(tr("K-fold cross-validation"))
        table = validate.summary(good, {m: tr(names[m]) for m in good})
        C.show(table.rename(columns=lambda c: f"{tr('train')} {tr(c[6:])}" if c.startswith("train ") else c))
        _cv_chart(good, names, main)
        over = [tr(names[m]) for m, r in good.items() if r["overfit"]]
        if over:
            st.warning(tr("Overfitting: {models} score much better on training data than on unseen folds.",
                          models=", ".join(over)))
        else:
            st.success(tr("No model scores much better on training data than on unseen folds."))
        best = max((m for m in good if m != "baseline"), key=lambda m: good[m]["folds"][f"test {main}"].mean(),
                   default=next(iter(good)))
        focus = st.selectbox(tr("Look closer at"), list(good), index=list(good).index(best), format_func=lambda m: tr(names[m]))
        with st.spinner(tr("Training…")):
            lc = _learning(df, y, X, task, focus, k, i18n.get_lang())
            dg = _diag(df, y, X, task, focus, i18n.get_lang())
        st.subheader(tr("Overfitting check"))
        _learning_chart(lc) if lc["ok"] else st.caption(lc["msg"])
        st.subheader(tr("Diagnostics"))
        _diag_charts(dg, task) if dg["ok"] else st.caption(dg["msg"])
    with right:
        num = [c for c in X if profile.kind(df[c]) == NUM]
        C.code_panel("8_validate", *codegen_model.validate_tab(C.code_name(t), task, focus, y, num,
                                                                [c for c in X if c not in num], k))


def _ts(t: str, df: pd.DataFrame, y: str):
    dates = relate.date_columns(df)
    names = {k: v for k, v in models.TS_MODELS.items() if k != "prophet" or models.has_prophet()}
    left, right = st.columns([LEFT, RIGHT], gap="large")
    with left:
        c1, c2, c3, c4 = st.columns(4)
        date = c1.selectbox(tr("Date column"), dates)
        freq = c2.selectbox(tr("Frequency"), ["D", "W", "MS"], format_func=lambda f: tr({"D": "day", "W": "week", "MS": "month"}[f]))
        horizon = int(c3.number_input(tr("Horizon"), 3, 365, {"D": 30, "W": 8, "MS": 3}[freq]))
        folds = int(c4.number_input(tr("Folds"), 2, 8, 4))
        picks = st.multiselect(tr("Models to validate"), list(names), default=list(names), format_func=lambda m: tr(names[m]))
        s = models.to_series(df, date, y, freq, "sum")
        with st.spinner(tr("Training…")):
            res = {m: _backtest(s, m, horizon, folds, freq, i18n.get_lang()) for m in picks}
        good = {m: r for m, r in res.items() if r["ok"]}
        for m, r in res.items():
            if not r["ok"]:
                st.error(f"{tr(names[m])}: {r['msg']}")
        if good:
            st.subheader(tr("Rolling backtest"))
            table = pd.DataFrame({tr(names[m]): r["folds"].set_index("cutoff")["MAE"] for m, r in good.items()})
            st.dataframe(table.round(2), use_container_width=True)
            mean = {m: r["folds"]["MAE"].mean() for m, r in good.items()}
            best = min(mean, key=mean.get)
            st.success(tr("Steadiest: {name}, MAE {mae:,.2f} averaged over {k} cutoffs", name=tr(names[best]),
                          mae=mean[best], k=folds))
            err = good[best]["errors"]
            fig = px.bar(x=err.index, y=err.to_numpy(), height=280, title=tr("Forecast error over time"),
                         labels={"x": "", "y": tr("actual - forecast")})
            st.plotly_chart(fig, use_container_width=True)
            st.caption(tr("Errors that stay on one side of 0 mean the forecast is biased; growing errors mean it drifts."))
    with right:
        show = st.selectbox(tr("Show code for"), picks or ["naive"], format_func=lambda m: tr(models.TS_MODELS[m]))
        C.code_panel("8_validate", *codegen_model.validate_ts(C.code_name(t), show, date, y, freq, "sum", horizon, folds))


def validation():
    t = C.need_table()
    if not t:
        return
    st.header(tr("Validation"))
    ss, df = st.session_state, C.table(t)
    if not ss.y or ss.y not in df.columns or not ss.task:
        st.info(tr("Pick Y in step 6 first."))
        return
    st.caption(tr("Step 7 scores one split. Here every model is tested on several splits, so you can see how much "
                  "the score moves and whether it only works on data it has seen."))
    if ss.task == "timeseries":
        _ts(t, df, ss.y)
    else:
        _tab(t, df, ss.y, [c for c in ss.X if c in df.columns], ss.task)
