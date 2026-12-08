"""Emulation backend abstraction: pick a provider, run bounded experiments."""

from __future__ import annotations

from .base import EmulationProvider, ExperimentConfig, ExperimentResult, detect_capabilities
from .linux import LinuxEmulator
from .software import SoftwareEmulator

__all__ = [
    "ExperimentConfig",
    "ExperimentResult",
    "detect_capabilities",
    "available_providers",
    "get_provider",
    "run_single",
]


def available_providers() -> dict[str, bool]:
    return {"software": True, "linux": LinuxEmulator().available()}


def get_provider(name: str) -> EmulationProvider:
    if name == "linux":
        provider = LinuxEmulator()
        if provider.available():
            return provider
        # Transparent fallback; the result note records the substitution.
        return SoftwareEmulator()
    return SoftwareEmulator()


def run_single(config: ExperimentConfig, provider: str = "software") -> ExperimentResult:
    return get_provider(provider).run(config)
