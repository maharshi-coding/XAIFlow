"""Network dataset generation and flow-feature tabularisation."""

from .synthetic import SCENARIOS, generate_scenario_frames, write_scenario

__all__ = ["SCENARIOS", "generate_scenario_frames", "write_scenario", "flows_to_frame"]


def flows_to_frame(flows, label: str | None = None):
    """Convert extracted flows to a pandas DataFrame of numeric features (+ label)."""
    import pandas as pd

    from app.net.flows import FEATURE_IDS

    rows = []
    for flow in flows:
        row = {fid: flow["features"].get(fid) for fid in FEATURE_IDS}
        row["transport"] = flow["transport"]
        if label:
            row["condition"] = label
        rows.append(row)
    return pd.DataFrame(rows)
