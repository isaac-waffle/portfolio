"""The tabular model catalog: one place for each model's label, how to build it, and the code shown for it."""
from __future__ import annotations

from dataclasses import dataclass

import sklearn
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import (HistGradientBoostingClassifier, HistGradientBoostingRegressor, RandomForestClassifier,
                              RandomForestRegressor)
from sklearn.linear_model import LassoCV, LinearRegression, LogisticRegression, RidgeCV
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

SEED = 42
_NEW_L1 = tuple(int(x) for x in sklearn.__version__.split(".")[:2]) >= (1, 8)  # 'penalty' deprecated from 1.8


@dataclass(frozen=True)
class Spec:
    label: str
    build: object          # () -> estimator
    imports: str           # import line for the code panel
    code: str              # constructor as written in the code panel
    default: bool = False  # picked by default in step 7


def _l1_logit():
    if _NEW_L1:
        return LogisticRegression(l1_ratio=1.0, solver="saga", max_iter=5000)
    return LogisticRegression(penalty="l1", solver="saga", max_iter=5000)


CLASSIFIERS = {
    "baseline": Spec("Baseline (most frequent)", lambda: DummyClassifier(strategy="most_frequent"),
                     "from sklearn.dummy import DummyClassifier", "DummyClassifier(strategy='most_frequent')", True),
    "logistic": Spec("Logistic regression", lambda: LogisticRegression(max_iter=1000),
                     "from sklearn.linear_model import LogisticRegression", "LogisticRegression(max_iter=1000)", True),
    "lasso": Spec("Lasso logistic (L1)", _l1_logit, "from sklearn.linear_model import LogisticRegression",
                  "LogisticRegression(l1_ratio=1.0, solver='saga', max_iter=5000)"),
    "knn": Spec("K-nearest neighbors", lambda: KNeighborsClassifier(n_neighbors=15),
                "from sklearn.neighbors import KNeighborsClassifier", "KNeighborsClassifier(n_neighbors=15)"),
    "nb": Spec("Naive Bayes", GaussianNB, "from sklearn.naive_bayes import GaussianNB", "GaussianNB()"),
    "tree": Spec("Decision tree", lambda: DecisionTreeClassifier(max_depth=5, min_samples_leaf=10, random_state=SEED),
                 "from sklearn.tree import DecisionTreeClassifier",
                 "DecisionTreeClassifier(max_depth=5, min_samples_leaf=10, random_state=42)", True),
    "rf": Spec("Random forest", lambda: RandomForestClassifier(n_estimators=300, min_samples_leaf=3, random_state=SEED),
               "from sklearn.ensemble import RandomForestClassifier",
               "RandomForestClassifier(n_estimators=300, min_samples_leaf=3, random_state=42)", True),
    "hgb": Spec("Gradient boosting", lambda: HistGradientBoostingClassifier(max_iter=200, random_state=SEED),
                "from sklearn.ensemble import HistGradientBoostingClassifier",
                "HistGradientBoostingClassifier(max_iter=200, random_state=42)", True),
}

REGRESSORS = {
    "baseline": Spec("Baseline (mean)", DummyRegressor, "from sklearn.dummy import DummyRegressor", "DummyRegressor()", True),
    "linear": Spec("Linear regression", LinearRegression, "from sklearn.linear_model import LinearRegression",
                   "LinearRegression()", True),
    "ridge": Spec("Ridge", lambda: RidgeCV(alphas=(0.1, 1.0, 10.0, 100.0)), "from sklearn.linear_model import RidgeCV",
                  "RidgeCV(alphas=(0.1, 1.0, 10.0, 100.0))"),
    "lasso": Spec("Lasso", lambda: LassoCV(cv=5, random_state=SEED), "from sklearn.linear_model import LassoCV",
                  "LassoCV(cv=5, random_state=42)"),
    "knn": Spec("K-nearest neighbors", lambda: KNeighborsRegressor(n_neighbors=15),
                "from sklearn.neighbors import KNeighborsRegressor", "KNeighborsRegressor(n_neighbors=15)"),
    "tree": Spec("Decision tree", lambda: DecisionTreeRegressor(max_depth=5, min_samples_leaf=10, random_state=SEED),
                 "from sklearn.tree import DecisionTreeRegressor",
                 "DecisionTreeRegressor(max_depth=5, min_samples_leaf=10, random_state=42)", True),
    "rf": Spec("Random forest", lambda: RandomForestRegressor(n_estimators=300, min_samples_leaf=3, random_state=SEED),
               "from sklearn.ensemble import RandomForestRegressor",
               "RandomForestRegressor(n_estimators=300, min_samples_leaf=3, random_state=42)", True),
    "hgb": Spec("Gradient boosting", lambda: HistGradientBoostingRegressor(max_iter=200, random_state=SEED),
                "from sklearn.ensemble import HistGradientBoostingRegressor",
                "HistGradientBoostingRegressor(max_iter=200, random_state=42)", True),
}

CATALOG = {"classification": CLASSIFIERS, "regression": REGRESSORS}


def labels(task: str) -> dict[str, str]:
    return {k: s.label for k, s in CATALOG[task].items()}


def defaults(task: str) -> list[str]:
    return [k for k, s in CATALOG[task].items() if s.default]


def build(task: str, model: str):
    return CATALOG[task][model].build()
