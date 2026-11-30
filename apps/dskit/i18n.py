"""Korean / English for DS Template. The English text is the key, so code stays readable.

tr("{n} exact duplicate rows", n=3) -> Korean or English depending on set_lang().
Data keys (column names like "fix", metric names) stay English; screens translate them only when showing.
code_comments() translates the comments inside generated Python/SQL.
"""
from __future__ import annotations

import re

LANGS = {"en": "English", "ko": "한국어"}  # shown in this order
_state = {"lang": "en"}


def set_lang(lang: str):
    _state["lang"] = lang if lang in LANGS else "en"


def get_lang() -> str:
    return _state["lang"]


def tr(text: str, **kw) -> str:
    tmpl = KO.get(text, text) if _state["lang"] == "ko" else text
    return tmpl.format(**kw) if kw else tmpl


def code_comments(code: str) -> str:
    if _state["lang"] != "ko":
        return code
    for pat, rep in CODE_KO:
        code = re.sub(pat, rep, code)
    return code


KO = {
    # ── navigation, common ──
    "1. Load": "1. 불러오기", "2. Inspect": "2. 훑어보기", "3. Clean": "3. 정리", "4. Join": "4. 연결",
    "5. Visualize": "5. 시각화", "6. X and Y": "6. X와 Y", "7. Model": "7. 모델", "8. Validation": "8. 검증", "9. Export code": "9. 코드 내보내기",
    "DS Template": "데이터 분석 템플릿", "Language": "언어", "Working table": "지금 보는 표",
    "{rows:,} rows · {cols} columns · {steps} cleaning steps": "{rows:,}줄 · {cols}열 · 정리 {steps}단계",
    "Y = {y} · {n} Xs": "Y = {y} · X {n}개",
    "Code": "코드", "Run this SQL": "이 SQL 실행", "Python fits this step better than SQL.": "이 단계는 SQL보다 Python이 맞아요.",
    "Ran the first statement only.": "여러 문장 중 첫 번째만 실행했어요.", "SQL error: {e}": "SQL 오류: {e}",
    "Load a file or the practice data in step 1 first.": "먼저 1단계에서 파일이나 연습 데이터를 불러오세요.",
    # ── 1. load ──
    "Load data": "데이터 불러오기",
    "CSV, Excel or parquet, several at once. No data handy? Use the practice set (customers, orders, daily sales).":
        "CSV·엑셀·parquet를 여러 개 한 번에. 데이터가 없으면 연습 데이터(고객·주문·일별 매출)로 해 보세요.",
    "Load practice data": "연습 데이터 불러오기", "Your files": "내 파일", "Could not read {name}: {e}": "{name} 읽기 실패: {e}",
    "table": "표", "rows": "줄", "columns": "열", "cleaning steps": "정리 단계", "type": "종류", "joined": "연결", "raw": "원본",
    "**{t}**, first 10 rows": "**{t}** 처음 10줄",
    "Query with SQL (optionally save the result as a new table)": "SQL로 직접 찾아보기 (결과를 새 표로 저장 가능)",
    "New table name (leave empty to not save)": "새 표 이름 (비우면 저장 안 함)", "Run": "실행", "Saved as '{nm}'": "'{nm}' 표로 저장했어요",
    # ── 2. inspect ──
    "Inspect": "훑어보기", "Rows": "줄", "Columns": "열", "Duplicate rows": "중복 줄", "Blank cells": "빈칸",
    "Problems": "문제 목록", "Nothing stands out": "눈에 띄는 문제가 없어요",
    "Step 3 can fix these in one click with 'Add suggested steps'.": "3단계에서 '추천 단계 담기'로 한 번에 고칠 수 있어요.",
    "Column by column": "열 하나씩", "Distribution of": "분포 볼 열",
    "severity": "심각도", "column": "열", "issue": "문제", "fix": "추천",
    "high": "높음", "medium": "중간", "low": "낮음", "(all rows)": "(전체 줄)",
    "kind": "성격", "dtype": "타입", "missing": "빈칸", "missing %": "빈칸 %", "unique": "고유값", "examples": "예시",
    "numeric": "숫자", "category": "범주", "date": "날짜", "id": "ID", "text": "글",
    "drop duplicates": "중복 줄 지우기", "dedupe by key": "키 기준 중복 확인", "fill median": "중앙값으로 채우기",
    "fill mode": "최빈값으로 채우기", "drop column": "열 버리기", "clip to IQR": "IQR로 자르기", "check a chart": "그래프로 확인",
    "drop negative rows": "음수 줄 지우기", "convert to date": "날짜로 바꾸기",
    "{n} exact duplicate rows": "완전히 같은 줄 {n}개",
    "{n} rows share a key (with different content)": "키가 겹치는 줄 {n}개 (내용은 다름)",
    "{p:.1%} missing": "빈칸 {p:.1%}", "only one value, carries no information": "값이 하나뿐이라 정보가 없음",
    "{n} outliers (outside {lo:,.1f} – {hi:,.1f})": "이상값 {n}개 ({lo:,.1f} ~ {hi:,.1f} 밖)",
    "{p:.0%} outside IQR, likely several clusters rather than outliers": "IQR 밖이 {p:.0%}, 이상값보다는 여러 덩어리일 가능성",
    "{n} negative values in a mostly positive column": "대부분 양수인 열에 음수 {n}개",
    "dates stored as text": "날짜가 글자로 저장됨",
    "almost every value is different, hard to use in a model": "거의 모든 값이 달라서 모델에 쓰기 어려움",
    # ── 3. clean ──
    "Clean": "정리하기", "This is a joined table. Clean the raw tables, then join again.":
        "연결해서 만든 표예요. 원본 표를 정리한 뒤 다시 연결하세요.",
    "Add suggested steps": "추천 단계 담기", "Start over": "처음으로", "Action": "할 일", "Column": "열", "Add": "추가",
    "Remove": "빼기", "No steps yet. Add the suggestions or pick your own.": "아직 단계가 없어요. 추천을 담거나 직접 고르세요.",
    "was {a:,} ({d:+,})": "원래 {a:,} ({d:+,})",
    "Drop duplicate rows": "중복 줄 지우기", "Dedupe by key (keep first)": "키 기준 중복 지우기 (첫 줄만 남김)",
    "Fill blanks with median": "빈칸을 중앙값으로", "Fill blanks with mode": "빈칸을 최빈값으로",
    "Drop rows with blanks": "빈칸 있는 줄 지우기", "Clip outliers to IQR": "이상값을 IQR 범위로 자르기",
    "Drop negative rows": "음수 줄 지우기", "Convert to date": "날짜로 바꾸기", "Drop column": "열 버리기",
    "removed {n} rows": "{n}줄 지움", "{n} blanks filled with {v}": "빈칸 {n}개를 {v}(으)로 채움",
    "{n} values clipped into {lo} – {hi}": "값 {n}개를 {lo} ~ {hi} 안으로", "now a date column": "날짜 타입으로 바꿈",
    "dropped '{c}'": "'{c}' 버림", "no column '{c}', skipped": "'{c}' 열이 없어서 건너뜀",
    # ── 4. join ──
    "Join tables": "테이블 연결", "You need at least two tables to join.": "표가 2개 이상 있어야 연결할 수 있어요.",
    "Left table": "왼쪽 표", "Right table": "오른쪽 표", "Left key": "왼쪽 키", "Right key": "오른쪽 키", "How": "방식",
    "left key": "왼쪽 키", "right key": "오른쪽 키", "overlap %": "겹침 %", "relation": "관계",
    "No key with matching names or values found. Pick one yourself.": "이름이나 값이 겹치는 키를 못 찾았어요. 직접 고르세요.",
    "LEFT (keep all left rows)": "LEFT (왼쪽 다 남김)", "INNER (matches only)": "INNER (짝 있는 것만)",
    "FULL (keep both)": "FULL (둘 다 남김)", "RIGHT": "RIGHT",
    "Join failed: {e}": "연결 실패: {e}", "Relation": "관계", "Result rows": "결과 줄",
    "Unmatched left": "짝 없는 왼쪽", "Unmatched right": "짝 없는 오른쪽",
    "Keys repeat on both sides (N:M), so rows multiply silently. Dedupe one side in step 3 first.":
        "양쪽 다 키가 겹쳐서(N:M) 줄이 몰래 불어나요. 3단계에서 한쪽 중복부터 정리하세요.",
    "{a:,} left rows became {b:,}. It's 1:N, so check that the growth is expected.":
        "왼쪽 {a:,}줄이 {b:,}줄이 됐어요. 1:N이라 늘어난 게 맞는지 확인하세요.",
    "Unmatched keys = IDs that exist on one side only. Missing input or deleted records?":
        "짝 없는 키는 한쪽에만 있는 ID예요. 입력이 빠졌거나 지워진 데이터일 수 있어요.",
    "New table name": "새 표 이름", "Save as new table": "새 표로 저장",
    "Saved '{nm}'. Pick it in the sidebar for the next steps.": "'{nm}' 저장했어요. 다음 단계는 사이드바에서 골라 쓰세요.",
    # ── 5. visualize ──
    "Visualize": "시각화", "Chart": "그래프", "Histogram": "히스토그램", "Box plot": "상자 그림", "Scatter": "산점도",
    "Bar (mean)": "막대 (평균)", "Line (time)": "선 (시간)", "Correlation heatmap": "상관 히트맵",
    "Split by color": "색으로 나누기", "No column fits this chart.": "이 그래프에 맞는 열이 없어요.",
    "Needs a numeric column.": "숫자 열이 필요해요.",
    "Scatter with a color split shows whether the relation differs by group.": "산점도를 색으로 나누면 그룹마다 관계가 다른지 보여요.",
    # ── 6. X and Y ──
    "X and Y": "X와 Y", "No numeric or 0/1 column to use as Y.": "Y로 쓸 숫자 열이나 0/1 열이 없어요.",
    "Y (what to predict)": "Y (맞힐 것)", "Problem type": "문제 종류",
    "X (inputs). IDs, dates and free text are left out.": "X (힌트로 쓸 열). ID·날짜·글은 뺐어요.",
    "How strongly each X moves with Y": "X마다 Y와 얼마나 같이 움직이나", "strength": "세기", "warning": "주의",
    "Possible leak: {cols}. Is this value only known after Y happens?": "누수 의심: {cols}. Y가 일어난 뒤에야 아는 값인지 확인하세요.",
    "Xs that look alike: {pairs}. One of each pair is enough.": "서로 너무 닮은 X: {pairs}. 한 쌍에서 하나만 써도 돼요.",
    "Does it survive controls?": "통제해도 관계가 남나?", "Needs a numeric X.": "숫자 X가 필요해요.",
    "Is this X a cause?": "이 X가 원인일까?", "Control for": "통제할 변수",
    "Slope before": "통제 전 기울기", "After controls": "통제 후", "Change": "변화",
    "Correlation is not causation. This screens out confounders; a causal claim still needs an experiment (A/B) or a natural experiment.":
        "상관은 인과가 아니에요. 여기선 혼란 변수를 걸러낼 뿐이고, 인과를 말하려면 실험(A/B)이나 자연 실험이 필요해요.",
    "Classification (predict a 0/1)": "분류 (0/1 맞히기)", "Regression (predict a number)": "회귀 (숫자 맞히기)",
    "Time series (forecast ahead)": "시계열 (앞날 예측)",
    "corr {r:+.2f}": "상관 {r:+.2f}", "group gap {s:.2f}": "그룹 차이 {s:.2f}", "n/a": "계산 불가",
    "possible leak: known only after Y?": "누수 의심: Y 뒤에야 아는 값?",
    "needs a numeric X and at least 20 rows": "숫자 X와 20줄 이상이 필요해요",
    "Sign flipped. A control may be the real driver (Simpson's paradox).": "부호가 뒤집혔어요. 통제 변수가 진짜 원인일 수 있어요 (심슨의 역설).",
    "Shrank by more than half. The controls explain much of it.": "절반 넘게 줄었어요. 관계의 상당 부분은 통제 변수 몫이에요.",
    "Barely moved. The relation survives controls, which still is not proof of causation.":
        "거의 그대로예요. 통제해도 관계가 남지만, 그래도 인과의 증거는 아니에요.",
    "Moved somewhat. The controls explain part of it.": "조금 바뀌었어요. 일부는 통제 변수 몫이에요.",
    # ── 7. model ──
    "Model": "모델", "Pick Y in step 6 first.": "6단계에서 Y를 먼저 고르세요.",
    "Y = **{y}** · {task} · compare against the baseline; a model that can't beat it adds nothing.":
        "Y = **{y}** · {task} · 늘 기준선과 비교하세요. 기준선을 못 이기면 쓸모없는 모델이에요.",
    "Models to compare": "비교할 모델", "Test share": "테스트 비율", "model": "모델", "accuracy": "정확도",
    "Best: {name}, {metric} {score:.3f} ({gain:+.3f} vs baseline)": "1위: {name}, {metric} {score:.3f} (기준선보다 {gain:+.3f})",
    "What mattered": "무엇이 중요했나", "importance": "중요도", "Actual vs predicted": "실제 vs 예측",
    "actual": "실제", "predicted": "예측", "Confusion matrix (rows = actual)": "맞힌 표 (행 = 실제)",
    "Train {a} rows / test {b} rows. If the linear model is about as good as the forest, use the linear one. It's easier to explain.":
        "학습 {a}줄 / 테스트 {b}줄. 선형 모델이 랜덤포레스트만큼 좋으면 선형을 쓰세요. 설명하기 쉬워요.",
    "Show code for": "코드 볼 모델", "Date column": "날짜 열", "Frequency": "단위", "Aggregate": "모으기", "Horizon": "예측 길이",
    "day": "일", "week": "주", "month": "월", "sum": "합계", "mean": "평균",
    "Best: {name}, off by {mae:,.2f} on average": "1위: {name}, 평균 {mae:,.2f} 틀림",
    ". The baseline won, so the models found no extra pattern.": ". 기준선이 이겼어요. 모델이 더 찾은 패턴이 없다는 뜻이에요.",
    "(backtest)": "(검증)", "forecast": "앞날",
    "Backtest = hide the last stretch and predict it. Forecast = refit on everything and look ahead.":
        "검증은 마지막 구간을 가려 놓고 맞혀 본 것, 앞날은 전체로 다시 학습해서 내다본 것이에요.",
    "Training…": "학습 중…",
    "Baseline (most frequent)": "기준선 (가장 흔한 답)", "Logistic regression": "로지스틱 회귀", "Random forest": "랜덤포레스트",
    "ARIMA": "ARIMA", "Prophet": "Prophet", "Baseline (mean)": "기준선 (평균)", "Linear regression": "선형 회귀", "Baseline (repeat last season)": "기준선 (지난 주기 반복)",
    "pick at least one X": "X를 하나 이상 고르세요", "only {n} rows, need at least 30": "줄이 {n}개뿐이에요. 30줄 이상 필요해요",
    "training failed: {e}": "학습 실패: {e}",
    "only {n} points, need more than twice the horizon ({h})": "점이 {n}개뿐이에요. 예측 길이({h})의 2배보다 많아야 해요",
    # ── 8. export ──
    "Export code": "코드 내보내기", "Code collects here as you go through the steps.": "단계를 지나가면 코드가 여기에 모여요.",
    "`# %%` cells run one by one in VS Code or Jupyter. Reflects the last screen of each step.":
        "`# %%`로 칸이 나뉘어 VS Code·Jupyter에서 칸마다 실행할 수 있어요. 단계마다 마지막으로 본 화면 기준이에요.",
    # ── added: load/inspect/clean details ──
    "Examples": "예시", "{n} rows": "{n}줄", "How it was found": "찾아낸 코드", "How to fix it": "고치는 방법",
    "Problem details": "문제 자세히 보기",
    "Click a row to see examples, the code that found it and the code that fixes it.":
        "줄을 누르면 예시, 찾아낸 코드, 고치는 코드가 나와요.",
    "Look at it before changing anything: a histogram shows whether these are separate groups.":
        "바꾸기 전에 먼저 보세요. 히스토그램으로 따로 떨어진 그룹인지 확인할 수 있어요.",
    "Explain": "설명", "(before)": "(전)", "(after)": "(후)", "Rows it changed": "바뀐 줄", "Delete": "삭제", "Open": "열기",
    "Keeps the first of every group of identical rows.": "완전히 같은 줄 묶음마다 첫 줄만 남겨요.",
    "Keeps the first row for each key value, even if other columns differ.": "다른 열이 달라도 키 값마다 첫 줄만 남겨요.",
    "Replaces blanks with the column's median, which outliers barely move.": "빈칸을 중앙값으로 채워요. 중앙값은 이상값에 거의 흔들리지 않아요.",
    "Replaces blanks with the most common value.": "빈칸을 가장 흔한 값으로 채워요.",
    "Removes every row where this column is blank.": "이 열이 빈 줄을 모두 지워요.",
    "Values below Q1 - 1.5 IQR or above Q3 + 1.5 IQR are set to those limits; rows are kept.":
        "Q1 - 1.5 IQR보다 작거나 Q3 + 1.5 IQR보다 큰 값을 그 경계값으로 바꿔요. 줄은 그대로 남아요.",
    "Removes rows where this column is below zero.": "이 열이 0보다 작은 줄을 지워요.",
    "Parses the text as dates; text that is not a date becomes blank.": "글자를 날짜로 읽어요. 날짜가 아닌 글자는 빈칸이 돼요.",
    "Removes the column from the table.": "표에서 이 열을 빼요.",
    # ── added: join chain ──
    "The two keys had different types, so they were compared as text.": "두 키의 타입이 달라서 글자로 맞춰 연결했어요.",
    "Base table": "기준 표", "Join table": "붙일 표", "Add a join": "표 하나 더 붙이기", "Joins": "연결 수",
    "Start from a base table and add as many joins as you need. Each join can use any column joined before it.":
        "기준 표에서 시작해 필요한 만큼 표를 붙이세요. 앞에서 붙인 표의 열도 키로 쓸 수 있어요.",
    "{rel} · {rows:,} rows · {ul:,} unmatched left · {ur:,} unmatched right":
        "{rel} · {rows:,}줄 · 짝 없는 왼쪽 {ul:,} · 짝 없는 오른쪽 {ur:,}",
    # ── added: models ──
    "Lasso logistic (L1)": "라쏘 로지스틱 (L1)", "K-nearest neighbors": "K-최근접 이웃", "Naive Bayes": "나이브 베이즈",
    "Decision tree": "결정 트리", "Gradient boosting": "그래디언트 부스팅", "Ridge": "릿지", "Lasso": "라쏘",
    # ── added: validation ──
    "Validation": "검증", "Models to validate": "검증할 모델", "Folds (K)": "나누는 수 (K)", "Folds": "구간 수",
    "Step 7 scores one split. Here every model is tested on several splits, so you can see how much the score moves and whether it only works on data it has seen.":
        "7단계는 한 번 나눈 결과예요. 여기선 여러 번 나눠 시험해서 점수가 얼마나 흔들리는지, 본 데이터에서만 잘하는지 확인해요.",
    "K-fold cross-validation": "K-fold 교차검증", "train": "학습", "test": "테스트", "validation": "검증", "gap": "차이",
    "Overfitting: {models} score much better on training data than on unseen folds.":
        "과적합: {models}은(는) 학습 데이터에서 처음 보는 데이터보다 훨씬 잘해요.",
    "No model scores much better on training data than on unseen folds.": "학습 데이터에서만 유독 잘하는 모델은 없어요.",
    "Look closer at": "자세히 볼 모델", "Overfitting check": "과적합 체크", "Learning curve": "학습 곡선", "training rows": "학습 줄 수",
    "Lines still far apart at the right: more data or a simpler model would help. Close together but low: the model is too simple or the Xs carry little signal.":
        "오른쪽 끝에서도 두 선이 멀면 데이터를 늘리거나 더 단순한 모델이 좋아요. 붙어 있는데 낮으면 모델이 너무 단순하거나 X에 신호가 적은 거예요.",
    "Diagnostics": "진단 그래프", "Residuals": "잔차", "Residual spread": "잔차 분포", "residual": "잔차",
    "Good residuals look like noise around 0. A curve or a funnel shape means the model misses a pattern.":
        "좋은 잔차는 0 주변의 잡음처럼 보여요. 휘거나 깔때기 모양이면 모델이 패턴을 놓친 거예요.",
    "coin flip": "동전 던지기", "false positive rate": "거짓 양성 비율", "true positive rate": "참 양성 비율",
    "Precision-recall": "정밀도-재현율", "precision": "정밀도", "recall": "재현율", "Calibration": "확률 보정",
    "predicted probability": "예측 확률", "actual share": "실제 비율",
    "Calibration: points on the dotted line mean a predicted 30% really happens about 30% of the time.":
        "확률 보정: 점이 점선 위에 있으면 30%라고 예측한 일이 실제로도 30% 정도 일어난다는 뜻이에요.",
    "needs a 0/1 Y and a model that gives probabilities": "0/1 Y와 확률을 내는 모델이 필요해요",
    "Rolling backtest": "구간 이동 검증 (rolling backtest)",
    "Steadiest: {name}, MAE {mae:,.2f} averaged over {k} cutoffs": "가장 꾸준함: {name}, 기준 시점 {k}개 평균 MAE {mae:,.2f}",
    "Forecast error over time": "시간에 따른 예측 오차", "actual - forecast": "실제 - 예측",
    "Errors that stay on one side of 0 mean the forecast is biased; growing errors mean it drifts.":
        "오차가 0의 한쪽에만 몰리면 예측이 한쪽으로 치우친 거고, 점점 커지면 예측이 어긋나기 시작한 거예요.",
    # ── added: save / open ──
    "Save / open": "저장 / 열기", "Project name": "작업 이름", "Save on this computer": "이 컴퓨터에 저장",
    "Saved '{nm}'": "'{nm}' 저장했어요", "Saved on this computer": "이 컴퓨터에 저장된 작업", "Download .dsproj": ".dsproj 내려받기",
    "Open a .dsproj file": ".dsproj 파일 열기", "Could not open {name}: {e}": "{name} 열기 실패: {e}",
}

CODE_KO = [
    (r"# to use SQL too: put the tables in an in-memory DB", "# SQL도 쓰려면: 표를 메모리 DB에 올림"),
    (r"# \(rows, columns\)", "# (줄, 열)"), (r"# column types", "# 열 타입"), (r"# blanks per column", "# 열마다 빈칸 수"),
    (r"# distinct values", "# 고유값 수"), (r"-- blanks = all rows - non-null values", "-- 빈칸 = 전체 줄 - 값 있는 칸"),
    (r"exact duplicate rows", "완전히 같은 줄"), (r"# show them", "# 그 줄들 보기"), (r"rows sharing a key", "키가 겹치는 줄"),
    (r"-- SQLite has no quantile function, so use NTILE ranks", "-- SQLite엔 사분위 함수가 없어서 NTILE 순위로 계산"),
    (r"outliers \(IQR\)", "이상값 (IQR)"), (r"# no cleaning steps yet", "# 아직 정리 단계 없음"),
    (r"# raises if the relation differs, so rows can't multiply silently", "# 관계가 다르면 에러, 줄이 몰래 불어나는 걸 막음"),
    (r"# unmatched keys", "# 짝 없는 키"), (r"-- unmatched left keys \(orphans\)", "-- 짝 없는 왼쪽 키 (고아)"),
    (r"-- will rows multiply\? rows per key", "-- 줄이 불어날까? 키 하나에 몇 줄씩"),
    (r"-- counts per bin of width ([\d.e+-]+)", r"-- 폭 \1짜리 구간별 개수"), (r"-- just the columns the chart needs", "-- 그래프에 쓸 열만"),
    (r"# correlation of numeric Xs with Y", "# 숫자 X와 Y의 상관"), (r"# categorical Xs: mean Y per group", "# 범주 X: 그룹별 Y 평균"),
    (r"# does the effect of (\w+) survive controls\?", r"# 통제 변수를 넣어도 \1의 효과가 남나?"),
    (r"# a big drop means the controls explained it", "# 크게 줄면 통제 변수가 설명하던 것"),
    (r"-- mean Y per group \(categorical X\)", "-- 그룹별 Y 평균 (범주 X)"), (r"-- correlation by hand", "-- 상관계수 직접 계산"),
    (r"-- training table \(rows with Y only\)", "-- 학습용 표 (Y가 있는 줄만)"), (r"# repeat the last season", "# 지난 주기를 그대로 반복"),
    (r"-- aggregate into a series", "-- 시계열로 모으기"),
    (r"# K-fold cross-validation: a score per fold, train and test", "# K-fold 교차검증: 구간마다 학습·테스트 점수"),
    (r"# a big gap from test = overfitting", "# 테스트와 차이가 크면 과적합"),
    (r"# learning curve: does more data still help\?", "# 학습 곡선: 데이터를 늘리면 더 좋아질까?"),
    (r"# diagnostics on a held-out split", "# 따로 떼어 둔 데이터로 진단"),
    (r"# ROC curve", "# ROC 곡선"), (r"# precision-recall curve", "# 정밀도-재현율 곡선"), (r"# calibration", "# 확률 보정"),
    (r"# residuals: should look like noise around 0", "# 잔차: 0 주변 잡음처럼 보여야 함"),
    (r"# rolling-origin backtest: train up to a cutoff, forecast the next h points, move the cutoff forward",
     "# 구간 이동 검증: 기준 시점까지 학습, 다음 h개 예측, 기준 시점을 앞으로"),
    (r"# check the row count after every join", "# 붙일 때마다 줄 수 확인"),
    (r"# rows that are not dates", "# 날짜가 아닌 줄"), (r"# object/str = text", "# object/str이면 글자"),
]
