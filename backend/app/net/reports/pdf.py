"""Build an academic-style PDF research report from saved networking artifacts.

Uses reportlab (pure Python, no paid services). Every figure in the report comes from the
supplied saved data; nothing is hardcoded. Measured, derived, simulated and unavailable
values keep their provenance labels.
"""

from __future__ import annotations

from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

_TEAL = colors.HexColor("#0d9488")


def _styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle("NetTitle", parent=styles["Title"], textColor=_TEAL, fontSize=22, spaceAfter=4))
    styles.add(ParagraphStyle("NetH2", parent=styles["Heading2"], textColor=colors.HexColor("#102a30"), spaceBefore=12))
    styles.add(ParagraphStyle("Small", parent=styles["Normal"], fontSize=8.5, textColor=colors.grey))
    return styles


def _table(data, col_widths=None):
    table = Table(data, colWidths=col_widths, hAlign="LEFT")
    table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), _TEAL),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5d9")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f7f7")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ])
    )
    return table


def build_report_pdf(path: str, report: dict[str, Any]) -> None:
    styles = _styles()
    story: list = []
    S = styles

    story.append(Paragraph(report.get("title", "XAIFlow Net — Research Report"), S["NetTitle"]))
    story.append(Paragraph(f"Project: {report.get('project', '—')}", S["Normal"]))
    story.append(Paragraph(f"Generated: {report.get('generated_at', '')}", S["Small"]))
    story.append(HRFlowable(width="100%", color=_TEAL, thickness=1.2, spaceAfter=8))

    story.append(Paragraph("1. Objective", S["NetH2"]))
    story.append(Paragraph(
        report.get("objective",
                   "Evaluate network communication behaviour and explainable condition classification "
                   "using reproducible, provenance-tagged measurements and controlled experiments."),
        S["Normal"],
    ))

    env = report.get("environment", {})
    if env:
        story.append(Paragraph("2. Execution environment", S["NetH2"]))
        rows = [["Component", "Value"]] + [[str(k), str(v)] for k, v in env.items()]
        story.append(_table(rows, col_widths=[60 * mm, 110 * mm]))

    for capture in report.get("captures", []):
        story.append(Paragraph(f"3. Capture analysis — {capture.get('name', '')}", S["NetH2"]))
        summary = capture.get("summary", {})
        story.append(Paragraph(
            f"{summary.get('packet_count', 0)} packets, {capture.get('flow_count', '—')} flows, "
            f"{summary.get('conversations', 0)} conversations over {summary.get('capture_duration', 0)} s.",
            S["Normal"],
        ))
        metrics = capture.get("metrics", {})
        if metrics:
            rows = [["Metric", "Value", "Provenance", "Note"]]
            for key, ev in metrics.items():
                value = "—" if ev.get("value") is None else f"{ev.get('value')} {ev.get('unit', '')}".strip()
                rows.append([key.replace("_", " "), value, ev.get("provenance_label", ""), (ev.get("note", "") or "")[:70]])
            story.append(_table(rows, col_widths=[38 * mm, 32 * mm, 34 * mm, 66 * mm]))

    experiments = report.get("experiments", [])
    if experiments:
        story.append(Paragraph("4. Controlled experiments", S["NetH2"]))
        rows = [["Experiment", "Protocol", "Provider", "Throughput (mean)", "Trials"]]
        for exp in experiments:
            tp = (exp.get("statistics", {}).get("throughput_mbps") or {}).get("mean")
            rows.append([
                exp.get("name", ""), exp.get("protocol", "").upper(), exp.get("provider", ""),
                f"{tp} Mbit/s" if tp is not None else "—", str(len(exp.get("trials", []))),
            ])
        story.append(_table(rows, col_widths=[55 * mm, 22 * mm, 28 * mm, 38 * mm, 20 * mm]))

    intel = report.get("intelligence")
    if intel:
        story.append(Paragraph("5. Explainable network intelligence", S["NetH2"]))
        metrics = intel.get("metrics", {})
        split = intel.get("split", {})
        story.append(Paragraph(
            f"Model: {intel.get('model_type')} ({intel.get('framework')}). "
            f"Split: {split.get('method')} ({split.get('train_rows')} train / {split.get('test_rows')} test rows).",
            S["Normal"],
        ))
        rows = [["Metric", "Value"]]
        for key in ("accuracy", "precision", "recall", "f1", "roc_auc"):
            if key in metrics and metrics[key] is not None:
                rows.append([key.upper(), f"{metrics[key]:.4f}"])
        if intel.get("baseline_metrics"):
            rows.append(["Baseline accuracy (majority)", f"{intel['baseline_metrics']['accuracy']:.4f}"])
        story.append(_table(rows, col_widths=[60 * mm, 40 * mm]))
        explanation = intel.get("explanation")
        if explanation and explanation.get("global_importance"):
            story.append(Spacer(1, 4))
            story.append(Paragraph("Top SHAP feature importances:", S["Normal"]))
            rows = [["Feature", "Mean |attribution|"]] + [
                [item["feature"], f"{item['importance']:.4f}"] for item in explanation["global_importance"][:8]
            ]
            story.append(_table(rows, col_widths=[80 * mm, 40 * mm]))
            story.append(Paragraph(explanation.get("notice", ""), S["Small"]))

    story.append(Paragraph("6. Provenance & limitations", S["NetH2"]))
    story.append(Paragraph(
        "Values are tagged as observed, derived, simulated or unavailable. Single-point UDP packet "
        "loss is reported as unavailable rather than estimated. Software-emulator results are "
        "application-level; Linux (netem) results are kernel-level. SHAP attributions indicate "
        "contributing evidence, not proven physical causation.",
        S["Normal"],
    ))
    for limitation in report.get("limitations", []):
        story.append(Paragraph(f"• {limitation}", S["Normal"]))

    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", color=colors.HexColor("#cbd5d9"), thickness=0.6))
    story.append(Paragraph("Generated by XAIFlow Net — reproducible from saved artifacts. No paid services used.", S["Small"]))

    SimpleDocTemplate(path, pagesize=A4, topMargin=18 * mm, bottomMargin=18 * mm, leftMargin=18 * mm, rightMargin=18 * mm).build(story)
