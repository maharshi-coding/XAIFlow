"""Integrated network-intelligence tests: leakage-safe split, metrics, SHAP, baseline."""

import numpy as np
import pandas as pd
import pytest

from app.net.ml import train_network_classifier


def _dataset(seed=0):
    rng = np.random.RandomState(seed)
    rows = []
    # 4 sessions per class so a session-holdout split is possible and leakage-safe.
    for session in range(4):
        for _ in range(8):
            rows.append({
                "throughput_mbps": rng.normal(90, 3),
                "mean_rtt_ms": rng.normal(10, 1),
                "retransmission_count": rng.normal(0.2, 0.2),
                "session": f"normal-{session}",
                "condition": "normal",
            })
        for _ in range(8):
            rows.append({
                "throughput_mbps": rng.normal(20, 3),
                "mean_rtt_ms": rng.normal(100, 5),
                "retransmission_count": rng.normal(8, 1),
                "session": f"congested-{session}",
                "condition": "congested",
            })
    return pd.DataFrame(rows)


def test_supervised_classifier_with_leakage_safe_split_and_shap():
    result = train_network_classifier(_dataset(), "condition", model_type="random_forest", session_column="session", seed=1)
    assert result["split"]["method"] == "session_holdout"
    assert "session" not in result["split"]["features"]  # session must not be a predictive feature
    assert result["metrics"]["accuracy"] >= 0.8  # separable classes
    assert result["baseline_metrics"]["accuracy"] <= result["metrics"]["accuracy"]
    assert result["explanation"]["global_importance"]  # real SHAP attributions
    assert result["explanation"]["notice"]  # causation caveat present


def test_decision_tree_supported():
    result = train_network_classifier(_dataset(2), "condition", model_type="decision_tree", session_column="session", seed=2)
    assert result["model_type"] == "decision_tree"
    assert "accuracy" in result["metrics"]


def test_isolation_forest_anomaly_detection():
    result = train_network_classifier(_dataset(3), "condition", model_type="isolation_forest", session_column="session", seed=3)
    assert result["model_type"] == "isolation_forest"
    assert "flagged_anomalies" in result["metrics"]
    assert result["explanation"] is None  # IF reports scores, not SHAP


def test_requires_two_classes():
    frame = _dataset()
    frame = frame[frame["condition"] == "normal"]
    with pytest.raises(ValueError):
        train_network_classifier(frame, "condition", session_column="session")
