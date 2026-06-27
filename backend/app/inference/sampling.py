"""Sampling configuration tuned for narrative quality (anti-slop).

Per-story overrides are pinned in `stories.sampling` so a playthrough's voice stays stable
across model/server upgrades (BUILD_SPEC.md §6 note, §7.1).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace

from app.core.config import settings

_FIELDS = {"temperature", "top_p", "frequency_penalty", "presence_penalty", "max_tokens"}


@dataclass(frozen=True)
class SamplingParams:
    temperature: float = settings.sampling_temperature
    top_p: float = settings.sampling_top_p
    frequency_penalty: float = settings.sampling_frequency_penalty
    presence_penalty: float = settings.sampling_presence_penalty
    max_tokens: int = settings.inference_max_tokens

    @classmethod
    def from_overrides(cls, overrides: dict | None) -> SamplingParams:
        base = cls()
        if not overrides:
            return base
        clean = {k: v for k, v in overrides.items() if k in _FIELDS and v is not None}
        return replace(base, **clean)

    def to_payload(self) -> dict:
        return asdict(self)
