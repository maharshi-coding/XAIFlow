"""Evidence-provenance vocabulary and helpers.

Every numerical result the platform surfaces is tagged with how it came to be,
so a report can never silently present an estimate or a model guess as a
measurement.  A missing measurement is represented explicitly as ``UNAVAILABLE``
rather than as zero or an invented default.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# Provenance classes (section 15 of the specification).
USER_CONFIGURED = "user_configured"
OBSERVED = "observed"  # read directly from the capture
DERIVED = "derived"  # deterministically computed from observed data
ESTIMATED = "estimated"  # theoretical / model-free estimate
PREDICTED = "model_predicted"  # output of a trained ML model
SIMULATED = "simulated"  # produced by the emulation backend
AI_GENERATED = "ai_generated"  # natural-language interpretation
UNAVAILABLE = "unavailable"  # cannot be determined from available evidence

PROVENANCE_LABELS = {
    USER_CONFIGURED: "User configured",
    OBSERVED: "Directly observed",
    DERIVED: "Deterministically derived",
    ESTIMATED: "Theoretically estimated",
    PREDICTED: "Model predicted",
    SIMULATED: "Simulated / emulated",
    AI_GENERATED: "AI interpretation",
    UNAVAILABLE: "Unavailable",
}


@dataclass
class Evidence:
    """A single value carrying its provenance and measurement metadata."""

    value: Any
    provenance: str
    unit: str = ""
    method: str = ""
    note: str = ""
    source: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "value": self.value,
            "provenance": self.provenance,
            "provenance_label": PROVENANCE_LABELS.get(self.provenance, self.provenance),
            "unit": self.unit,
            "method": self.method,
            "note": self.note,
            "source": self.source,
        }


def unavailable(reason: str, unit: str = "") -> Evidence:
    return Evidence(value=None, provenance=UNAVAILABLE, unit=unit, note=reason)


@dataclass
class EvidenceBundle:
    """A named collection of evidence items with a shared source artifact."""

    source: str = ""
    items: dict[str, Evidence] = field(default_factory=dict)

    def add(self, key: str, evidence: Evidence) -> None:
        if not evidence.source:
            evidence.source = self.source
        self.items[key] = evidence

    def as_dict(self) -> dict[str, Any]:
        return {"source": self.source, "items": {key: ev.as_dict() for key, ev in self.items.items()}}
