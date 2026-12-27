"""Credential filtering for portable records."""

import re
from typing import Any


def redact(value: Any) -> Any:
    """Strip credentials from portable metadata and telemetry."""
    if isinstance(value, dict):
        return {
            k: (
                "[redacted]"
                if re.search(
                    r"(?i)(^|_)(token|secret|password|api_key|authorization|credentials)$",
                    k,
                )
                else redact(v)
            )
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [redact(v) for v in value]
    if isinstance(value, str):
        if value == "hf_training_agents_fundamentals":
            return value
        return re.sub(
            r"(?i)https?://[^/\s]*@|(?:hf_|ghp_|sk-|github_pat_)[\w-]{8,}|(?:bearer\s+|(?:token|password|api_key|secret)\s*[:=]\s*)\S+",
            "[redacted]",
            value,
        )
    return value
