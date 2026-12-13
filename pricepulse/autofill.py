"""Merge a generated draft into the phase-1 form without losing the founder's own text.

The form is filled automatically in two ways: by loading an example and by
interpreting an uploaded database. ``autofill`` remembers the last value
written automatically into each field. A field counts as the founder's own
(and is never overwritten) when it is not empty and differs from that value.
Pure functions, so the rule is unit-tested outside Streamlit.
"""

from __future__ import annotations

from typing import Any


def is_free(current: Any, last_auto: Any) -> bool:
    """True if the field can be overwritten: empty, or still holding the last automatic value."""
    return current is None or (isinstance(current, str) and not current.strip()) or current == last_auto


def merge_fields(
    current: dict[str, Any], autofill: dict[str, Any], proposed: dict[str, Any]
) -> tuple[dict[str, Any], list[str], list[str]]:
    """Return (updates, filled keys, kept keys) for the proposed values.

    ``proposed`` values of ``None`` are skipped. A key is "kept" when the
    founder wrote something different from the proposal.
    """
    updates: dict[str, Any] = {}
    filled: list[str] = []
    kept: list[str] = []
    for key, value in proposed.items():
        if value is None:
            continue
        cur = current.get(key)
        if is_free(cur, autofill.get(key)):
            updates[key] = value
            filled.append(key)
        elif cur != value:
            kept.append(key)
    return updates, filled, kept


def merge_segments(
    base: list[dict], auto_desc: dict[str, str], proposed_desc: dict[str, str]
) -> tuple[list[dict], int, int]:
    """Fill segment descriptions that are free. Returns (segments, filled, kept).

    ``base`` holds the segments to show (name, share_pct, description as the
    founder has it now); descriptions are matched by name, ignoring case.
    """
    out = []
    filled = kept = 0
    for seg in base:
        key = str(seg["name"]).strip().lower()
        new = proposed_desc.get(key)
        cur = seg.get("description", "")
        if new and is_free(cur, auto_desc.get(key)):
            out.append({**seg, "description": new})
            filled += 1
        else:
            if new and cur != new:
                kept += 1
            out.append(dict(seg))
    return out, filled, kept
