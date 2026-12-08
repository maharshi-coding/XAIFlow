"""Explainable network-condition classification, reusing the XAIFlow ML/XAI engine.

Runs entirely on a flow/experiment-derived dataset: a leakage-safe split, train-only
preprocessing, a model from the shared ML adapters, evaluation via the shared metric code,
a deterministic rule-based baseline for comparison, and real SHAP attributions from the
shared explainer. Supervised models reuse ``create_adapter`` + ``evaluate_model`` +
``ShapAdapter`` unchanged; Isolation Forest is handled as an unsupervised anomaly detector.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from app.ml.adapters import create_adapter, python_value
from app.ml.evaluation import evaluate_model
from app.xai.shap_adapter import ShapAdapter

SUPERVISED_MODELS = {
    "random_forest": {"n_estimators": 200, "max_depth": 8, "random_state": 42},
    "logistic_regression": {"C": 1.0, "max_iter": 1000, "random_state": 42},
    "decision_tree": {"max_depth": 8, "random_state": 42},
}


def _numeric_features(frame: pd.DataFrame, target: str, exclude: list[str]) -> list[str]:
    drop = {target, *exclude}
    return [
        column
        for column in frame.columns
        if column not in drop and pd.api.types.is_numeric_dtype(frame[column]) and not pd.api.types.is_bool_dtype(frame[column])
    ]


def _session_split(frame, target, session_column, test_fraction, seed):
    """Hold out whole sessions for test, preventing correlated-row leakage."""
    sessions = list(frame[session_column].unique())
    rng = np.random.RandomState(seed)
    rng.shuffle(sessions)
    n_test = max(1, int(round(len(sessions) * test_fraction)))
    test_sessions = set(sessions[:n_test])
    train_mask = ~frame[session_column].isin(test_sessions)
    return train_mask, test_sessions, set(sessions) - test_sessions


def train_network_classifier(
    frame: pd.DataFrame,
    target_column: str,
    model_type: str = "random_forest",
    session_column: str | None = None,
    exclude: list[str] | None = None,
    test_fraction: float = 0.3,
    seed: int = 42,
    max_shap_samples: int = 15,
) -> dict[str, Any]:
    exclude = list(exclude or [])
    if session_column and session_column not in exclude:
        exclude.append(session_column)
    notes: list[str] = []
    if target_column not in frame.columns:
        raise ValueError(f"Target column '{target_column}' not found.")
    frame = frame.dropna(subset=[target_column]).reset_index(drop=True)
    if frame[target_column].nunique() < 2:
        raise ValueError("Need at least two condition classes to train a classifier.")
    features = _numeric_features(frame, target_column, exclude)
    if not features:
        raise ValueError("No numeric feature columns available for training.")

    # ---- leakage-safe split -------------------------------------------------
    method = "stratified_random"
    if session_column and session_column in frame.columns and frame[session_column].nunique() >= 4:
        train_mask, test_sessions, train_sessions = _session_split(
            frame, target_column, session_column, test_fraction, seed
        )
        train_df, test_df = frame[train_mask], frame[~train_mask]
        if train_df[target_column].nunique() >= 2 and len(test_df) > 0:
            method = "session_holdout"
            notes.append(f"Held out {len(test_sessions)} whole session(s) for test to prevent row-level leakage.")
        else:
            notes.append("Session split could not yield two training classes; fell back to stratified split.")
    if method == "stratified_random":
        from sklearn.model_selection import train_test_split

        try:
            train_df, test_df = train_test_split(
                frame, test_size=test_fraction, random_state=seed, stratify=frame[target_column]
            )
        except ValueError:
            train_df, test_df = train_test_split(frame, test_size=test_fraction, random_state=seed)
        if session_column:
            notes.append("Only one session present; used a stratified split (single-session limitation).")

    # ---- train-only preprocessing (impute median + standardize) -------------
    medians = train_df[features].median(numeric_only=True)
    train_X = train_df[features].fillna(medians)
    test_X = test_df[features].fillna(medians)
    means, stds = train_X.mean(), train_X.std(ddof=0).replace(0, 1)
    train_arr = ((train_X - means) / stds).to_numpy(dtype=float)
    test_arr = ((test_X - means) / stds).to_numpy(dtype=float)
    train_y = train_df[target_column].to_numpy()
    test_y = test_df[target_column].to_numpy()

    split_info = {
        "method": method,
        "train_rows": int(len(train_df)),
        "test_rows": int(len(test_df)),
        "classes": sorted(str(c) for c in frame[target_column].unique()),
        "features": features,
        "leakage_controls": [
            "Preprocessing (impute + standardize) fit on training rows only.",
            "Target and session columns excluded from predictive features.",
            *notes,
        ],
    }

    if model_type == "isolation_forest":
        return _isolation_forest(train_arr, test_arr, train_y, test_y, features, split_info, seed)

    if model_type not in SUPERVISED_MODELS:
        raise ValueError(f"Unsupported model '{model_type}'. Choose one of: {', '.join(SUPERVISED_MODELS)} or isolation_forest.")

    params = {**SUPERVISED_MODELS[model_type], "random_state": seed}
    adapter = create_adapter(model_type, params)
    adapter.fit(train_arr, train_y)
    metrics = evaluate_model(adapter, test_arr, test_y)

    baseline = _majority_baseline(train_y, test_y)
    comparison = {
        "baseline": "majority_class",
        "accuracy_delta": round(metrics["accuracy"] - baseline["accuracy"], 6),
        "model_better": metrics["accuracy"] > baseline["accuracy"],
    }

    explanation = None
    local_explanations: list[dict] = []
    if len(test_arr) and len(features) <= 60:
        try:
            shap = ShapAdapter()
            explanation = shap.explain_global(
                adapter, train_arr, test_arr, features, max_samples=min(max_shap_samples, len(test_arr)), random_state=seed
            )
            for index in range(min(3, len(test_arr))):
                local_explanations.append(
                    {**shap.explain_local(adapter, train_arr, test_arr[index], features, sample_index=0, random_state=seed),
                     "actual": python_value(test_y[index])}
                )
        except Exception as exc:  # explanation must never fabricate; record why it was unavailable
            notes.append(f"SHAP explanation unavailable: {exc}")

    return {
        "model_type": model_type,
        "framework": adapter.framework,
        "provenance": "model_predicted",
        "split": split_info,
        "metrics": metrics,
        "baseline_metrics": baseline,
        "comparison": comparison,
        "explanation": explanation,
        "local_explanations": local_explanations,
        "notes": notes,
    }


def _majority_baseline(train_y, test_y) -> dict[str, Any]:
    from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score

    values, counts = np.unique(train_y, return_counts=True)
    majority = values[int(counts.argmax())]
    predictions = np.full(len(test_y), majority)
    return {
        "strategy": f"always predict '{python_value(majority)}'",
        "accuracy": float(accuracy_score(test_y, predictions)),
        "precision": float(precision_score(test_y, predictions, average="weighted", zero_division=0)),
        "recall": float(recall_score(test_y, predictions, average="weighted", zero_division=0)),
        "f1": float(f1_score(test_y, predictions, average="weighted", zero_division=0)),
    }


def _isolation_forest(train_arr, test_arr, train_y, test_y, features, split_info, seed) -> dict[str, Any]:
    from sklearn.ensemble import IsolationForest
    from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score

    normal_mask = np.array([str(label) == "normal" for label in train_y])
    fit_data = train_arr[normal_mask] if normal_mask.any() else train_arr
    contamination = float(np.mean(~normal_mask)) if normal_mask.any() and (~normal_mask).any() else "auto"
    model = IsolationForest(n_estimators=200, contamination=contamination, random_state=seed)
    model.fit(fit_data)
    predicted_anomaly = model.predict(test_arr) == -1  # True == flagged anomaly
    truth_anomaly = np.array([str(label) != "normal" for label in test_y])
    scores = model.decision_function(test_arr)
    metrics = {
        "accuracy": float(accuracy_score(truth_anomaly, predicted_anomaly)),
        "precision": float(precision_score(truth_anomaly, predicted_anomaly, zero_division=0)),
        "recall": float(recall_score(truth_anomaly, predicted_anomaly, zero_division=0)),
        "f1": float(f1_score(truth_anomaly, predicted_anomaly, zero_division=0)),
        "false_positives": int(np.sum(predicted_anomaly & ~truth_anomaly)),
        "false_negatives": int(np.sum(~predicted_anomaly & truth_anomaly)),
        "flagged_anomalies": int(np.sum(predicted_anomaly)),
        "mean_anomaly_score": float(np.mean(scores)),
    }
    return {
        "model_type": "isolation_forest",
        "framework": "scikit-learn",
        "provenance": "model_predicted",
        "split": split_info,
        "metrics": metrics,
        "baseline_metrics": None,
        "comparison": None,
        "explanation": None,
        "local_explanations": [],
        "notes": [
            "Unsupervised anomaly detection: fitted on 'normal' rows; evaluated as normal-vs-anomalous.",
            "SHAP attributions are provided for the supervised models; Isolation Forest reports anomaly scores instead.",
        ],
    }
