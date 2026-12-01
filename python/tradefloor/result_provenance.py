"""Where a result came from, as data: the label every export carries.

A result from this package is always **synthetic**: it describes how an agent
behaved in the simulated market, not in a backtest on recorded prices, a paper
account or a live one. The README's "Limits" and the harness docstring have
always said so in prose. This module says it in a field a downstream tool can
read, so that a result mixed with others keeps its kind.

:func:`label` builds the field. It never runs anything and never reads engine
state: it is built from facts a result already holds (the model and universe
fingerprints, the seeds, the population) and the version of this package.

**The envelope.** Whether a question falls inside what the model is certified
for is the question's, not the result's, so nothing here calls
:func:`tradefloor.envelope.check`. A caller who asked hands the
:class:`~tradefloor.envelope.Verdict` in, and the label carries it, with the
refusal's reasons verbatim when it is outside. A result nobody checked says
``"checked": False``. It never says inside by default.

**Execution.** Metrics that price trading itself (impact, slippage, partial
fills, sliced-order and implementation-shortfall cost) rest on market
structure that is not calibrated below 65 minutes, nor for crisis depth
(``docs/REALISM.md``). A result that carries any of them carries
:data:`EXECUTION_CAVEAT` in ``caveats``.

The label is never part of a digest (and is not `tradefloor.provenance`, which records where each DIAL value came from). A scorecard's :meth:`as_dict` and an
execution report's are what known answers hash, and they are unchanged: the
label is a property beside them, and their ``to_record()`` adds it for export.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping

#: The kinds a result can be. This package only ever emits ``"synthetic"``.
#: The others are named so a tool that mixes results from several sources can
#: tell them apart, and so that synthetic is a stated value, not an absence.
KINDS = ("synthetic", "backtest", "paper", "live")

#: One fixed sentence, attached to any result that carries an execution metric.
EXECUTION_CAVEAT = (
    "Execution metrics (impact, slippage, partial fills, sliced-order and "
    "implementation-shortfall cost) rest on market structure that is not "
    "calibrated below 65 minutes or for crisis depth; see docs/REALISM.md.")

_PRESET_BY_FINGERPRINT: dict[str, str] | None = None


def preset_for(model_fingerprint: str) -> str | None:
    """The registered preset whose fingerprint this is, or None for a custom model."""
    global _PRESET_BY_FINGERPRINT
    if not model_fingerprint:
        return None
    if _PRESET_BY_FINGERPRINT is None:
        from ._core import ModelParams, preset_names

        table: dict[str, str] = {}
        for name in preset_names():
            try:
                table.setdefault(ModelParams.from_preset(name).fingerprint, name)
            except Exception:  # a preset this build cannot construct names nothing
                continue
        _PRESET_BY_FINGERPRINT = table
    return _PRESET_BY_FINGERPRINT.get(model_fingerprint)


def envelope_field(verdict: Any = None) -> dict[str, Any]:
    """The envelope part of a label: unchecked, or the verdict the caller passed."""
    if verdict is None:
        return {"checked": False}
    reasons = [str(r) for r in getattr(verdict, "reasons", ())]
    return {"checked": True, "inside": bool(verdict.inside), "reasons": reasons}


def label(*, model_fingerprint: str = "", universe_fingerprint: str = "",
          seeds: Iterable[int] = (), population_fingerprint: str = "",
          execution: bool = False, verdict: Any = None,
          extra: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """A result's provenance as a plain dict (JSON-safe)."""
    from . import __version__

    out: dict[str, Any] = {
        "kind": "synthetic",
        "simulator": "tradefloor",
        "version": __version__,
        "preset": preset_for(model_fingerprint),
        "model_fingerprint": model_fingerprint,
        "universe_fingerprint": universe_fingerprint,
        "mode": "populated" if population_fingerprint else "isolated",
        "seeds": [int(s) for s in seeds],
        "envelope": envelope_field(verdict),
        "caveats": [EXECUTION_CAVEAT] if execution else [],
    }
    if extra:
        out.update(extra)
    return out
