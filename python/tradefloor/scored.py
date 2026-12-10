"""Scored manifests: a score from :func:`tradefloor.evaluate` or :func:`tradefloor.rank` that anyone can re-run and check.

```python
cards = tf.evaluate(agents, seed=7, universe=u, record="score.json")
# ...anywhere else, with the package and the file...
tf.ScoredManifest.load("score.json").reproduce()          # every card checked; raises on the first mismatch
```

:class:`tradefloor.RunManifest` reproduces a market. This reproduces a score: the call that produced it, with everything it read
embedded (the completeness rule of :mod:`tradefloor.manifest`), and every scorecard it returned (``Scorecard.as_dict()``) or, for
:func:`tradefloor.rank`, ``Ranking.as_dict()``. :meth:`ScoredManifest.reproduce` checks the build first (the same behavioural
:func:`tradefloor.manifest.era_fingerprint` probe RunManifest uses), re-runs the call, and compares every field exactly, raising
:class:`ReproductionError` naming the first field that differs. docs/SCORED-MANIFEST.md is the design.

An agent given as a :class:`tradefloor.StrategySpec` is carried in full and rebuilt. A hand-written agent can't be serialised, so
:func:`tradefloor.evaluate` records its DECISIONS instead (:mod:`tradefloor.recorded`): each step's observation digest and what
``act()`` returned or raised, its refusal lines and its ``explain()`` answers. :meth:`~ScoredManifest.reproduce` replays them with
no agent code, checking the observation at every step, and the manifest is :attr:`~ScoredManifest.complete`. A :func:`tradefloor.rank`
factory is still recorded by name only, and reproduce needs it passed.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
from typing import Any, Callable, Mapping

from ._core import Macro, ModelParams, ValidationError

SCHEMA = "tradefloor-scored-manifest-1"

#: The keywords of each call a manifest carries, in addition to the components it embeds (universe, macro, scenario, model).
_EVALUATE_ARGS = ("seed", "days", "steps_per_day", "ticks_per_step", "cash", "max_leverage", "start", "cash_interest",
                  "trusted_agents", "history_days", "margin_interest", "reinvest_dividends")
_RANK_ARGS = ("seeds", "days", "steps_per_day", "ticks_per_step", "cash", "max_leverage", "start", "oracle", "workers",
              "trusted_agents", "benchmark", "history_days", "margin_interest")


#: An evaluate call's fee schedule, carried only when non-zero.
_FEE_ARGS = ("commission_bps", "borrow_bps")


class ReproductionError(ValidationError):
    """A scored manifest did not reproduce: the message names what differed."""


def _canonical(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def _sha(payload: Any) -> str:
    return hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()


def _plain(payload: Any) -> Any:
    """A value as the JSON file holds it (tuples become lists), so a fresh result compares equal to a loaded one."""
    try:
        return json.loads(_canonical(payload))
    except TypeError as exc:
        raise ValidationError(f"a scored manifest holds only JSON values: {exc}") from None


def _components(universe, macro, scenario, model, days: int, history_days: int) -> dict[str, Any]:
    from . import Universe
    from .manifest import _macro_payload
    roster = universe if isinstance(universe, Universe) else Universe(list(universe))
    out: dict[str, Any] = {
        "universe": json.loads(roster.to_json(sort_keys=True, separators=(",", ":"), indent=None)),
        "universe_fingerprint": roster.fingerprint,
        "macro": None if macro is None else _macro_payload(macro),
    }
    if scenario is None:
        out["scenario"] = None
    else:
        if not hasattr(scenario, "to_json"):
            raise ValidationError(f"scenario {scenario!r} can't be serialised into a scored manifest; pass a tradefloor.Scenario")
        # the path the evaluation applied, realised over every day it ran (the warm-up included)
        out["scenario"] = json.loads(scenario.to_json(int(days) + int(history_days)))
    if model is None or isinstance(model, str):
        out["model"] = {"preset": model}
    elif isinstance(model, ModelParams):
        out["model"] = {"params": _plain(model.to_dict())}
    else:
        raise ValidationError(f"model {model!r} can't be serialised into a scored manifest: pass a preset name or a ModelParams")
    return out


def _rebuild(components: dict[str, Any]) -> dict[str, Any]:
    from . import Scenario, Universe
    model = components["model"]
    return {
        "universe": list(Universe.from_json(json.dumps(components["universe"]))),
        "macro": None if components["macro"] is None else Macro(**components["macro"]),
        "scenario": None if components["scenario"] is None else Scenario.from_json(json.dumps(components["scenario"])),
        "model": model["preset"] if "preset" in model else ModelParams.from_dict(model["params"]),
    }


def _agent_entry(value: Any) -> dict[str, Any]:
    from .spec import StrategySpec
    if isinstance(value, StrategySpec):
        return {"spec": value.as_dict(), "fingerprint": value.fingerprint}
    cls = type(value)
    return {"reference": f"{cls.__module__}.{cls.__qualname__}"}


def _written_by() -> dict[str, Any]:
    import tradefloor as tf
    from .manifest import era_fingerprint
    return {"version": tf.__version__, "era": era_fingerprint(), "python": platform.python_version(),
            "platform": f"{platform.system()} {platform.machine()}"}


class ScoredManifest:
    """A recorded :func:`tradefloor.evaluate` or :func:`tradefloor.rank`, its components and its results. See the module docstring."""

    __slots__ = ("_doc",)

    def __init__(self, doc: dict[str, Any]) -> None:
        if doc.get("schema") != SCHEMA:
            raise ValidationError(f"not a scored manifest: schema {doc.get('schema')!r}, expected {SCHEMA!r}")
        self._doc = doc

    # -- writing ---------------------------------------------------------------------------------------------------------

    @classmethod
    def of_evaluate(cls, agents: Mapping[str, Any], cards: Mapping[str, Any], call: Mapping[str, Any],
                    decisions: Mapping[str, Any] | None = None) -> "ScoredManifest":
        """The manifest of one :func:`tradefloor.evaluate` call: ``call`` is its keywords, ``cards`` what it returned, and
        ``decisions`` each hand-written agent's recorded decisions (``{name: (header, events)}``, :mod:`tradefloor.recorded`)."""
        if call.get("population") is not None:
            raise ValidationError("a populated evaluation can't be recorded yet: its population is part of the market, and "
                                  "carrying one is RunManifest's job, not yet joined to a scored manifest (docs/SCORED-MANIFEST.md)")
        results = {name: _plain(card.as_dict()) for name, card in cards.items()}
        doc = {
            "schema": SCHEMA, "call": "evaluate", "written_by": _written_by(),
            # The fee schedule only when it was set, so a manifest without fees is the document it always was.
            "arguments": _plain({**{k: call[k] for k in _EVALUATE_ARGS},
                                 **{k: call[k] for k in _FEE_ARGS if call.get(k)}}),
            "components": _components(call["universe"], call.get("macro"), call.get("scenario"), call.get("model"),
                                      call["days"], call.get("history_days", 0)),
            "agents": {name: _agent_entry(value) for name, value in agents.items()},
            "results": results,
            "digests": {"cards": {name: _sha(r) for name, r in results.items()}, "all": _sha(results)},
        }
        if decisions:
            # Only when a hand-written agent ran, so a manifest of StrategySpecs alone is the document it always was.
            from .recorded import DECISIONS_SCHEMA
            doc["decisions"] = {"schema": DECISIONS_SCHEMA,
                                "agents": {n: {"header": h, "events": ev} for n, (h, ev) in sorted(decisions.items())}}
            doc["digests"]["decisions"] = _sha(doc["decisions"])
        return cls(doc)

    @classmethod
    def of_rank(cls, make_agents: Any, ranking: Any, call: Mapping[str, Any]) -> "ScoredManifest":
        """The manifest of one :func:`tradefloor.rank` call. A mapping of :class:`tradefloor.StrategySpec` is carried; a factory
        is recorded by the names its agents ranked under, and reproduce needs it passed."""
        if callable(make_agents) and not isinstance(make_agents, Mapping):
            agents = {name: {"reference": "a make_agents factory"} for name in ranking.records}
        else:
            agents = {name: _agent_entry(value) for name, value in make_agents.items()}
        result = _plain(ranking.as_dict())
        doc = {
            "schema": SCHEMA, "call": "rank", "written_by": _written_by(),
            "arguments": _plain({**{k: (list(call[k]) if k == "seeds" else call[k]) for k in _RANK_ARGS},
                                 **{k: call[k] for k in _FEE_ARGS if call.get(k)}}),
            "components": _components(call["universe"], call.get("macro"), call.get("scenario"), call.get("model"),
                                      call["days"], call.get("history_days", 0)),
            "agents": agents,
            "results": result,
            "digests": {"all": _sha(result)},
        }
        return cls(doc)

    def to_json(self) -> str:
        return _canonical(self._doc)

    def write(self, path: str | os.PathLike) -> None:
        # bytes, so the file is the same on every platform (text mode writes CRLF on Windows; tests/test_portable_writes.py)
        with open(path, "wb") as f:
            f.write(self.to_json().encode("utf-8"))

    # -- reading ---------------------------------------------------------------------------------------------------------

    @classmethod
    def from_json(cls, text: str) -> "ScoredManifest":
        doc = json.loads(text)
        m = cls(doc)
        digest = _sha(doc["results"])
        if digest != doc["digests"]["all"]:
            raise ReproductionError(f"the manifest's results don't match its own digest ({digest[:12]} against "
                                    f"{doc['digests']['all'][:12]}): the file was changed after it was written")
        if "decisions" in doc and _sha(doc["decisions"]) != doc["digests"].get("decisions"):
            raise ReproductionError("the manifest's recorded decisions don't match their own digest: the file was changed "
                                    "after it was written")
        return m

    @classmethod
    def load(cls, path: str | os.PathLike) -> "ScoredManifest":
        with open(path, encoding="utf-8") as f:
            return cls.from_json(f.read())

    @property
    def call(self) -> str:
        return self._doc["call"]

    @property
    def results(self) -> dict[str, Any]:
        return self._doc["results"]

    @property
    def recorded(self) -> list[str]:
        """The hand-written agents whose decisions the manifest carries, so :meth:`reproduce` replays them with no agent code."""
        return sorted(self._doc.get("decisions", {}).get("agents", {}))

    @property
    def gaps(self) -> list[str]:
        refs = sorted(n for n, a in self._doc["agents"].items() if "reference" in a and n not in self.recorded)
        if not refs:
            return []
        what = "make_agents" if self.call == "rank" else "agents"
        return [f"agents {refs} are hand-written ({', '.join(sorted({self._doc['agents'][n]['reference'] for n in refs}))}): "
                f"not carried, so reproduce() needs {what}= and checks them by their results only"]

    @property
    def complete(self) -> bool:
        return not self.gaps

    def report(self, path: str | os.PathLike | None = None, *, replay: bool = True) -> str:
        """This manifest as a static HTML report (:func:`tradefloor.report.report`), written to ``path`` if given. Every figure is the
        recorded scorecard's own; evaluate manifests only, for now."""
        from .report import report
        return report(self, path, replay=replay)

    # -- reproducing -----------------------------------------------------------------------------------------------------

    def reproduce(self, agents: Mapping[str, Any] | None = None,
                  make_agents: Callable[[], Mapping[str, Any]] | None = None) -> Any:
        """Re-run the recorded call on this build and compare every result exactly. Returns the fresh cards (evaluate) or
        ranking (rank); raises :class:`ReproductionError` naming the first field that differs."""
        from . import evaluate, rank
        from .manifest import era_fingerprint
        from .spec import StrategySpec
        ours, theirs = era_fingerprint(), self._doc["written_by"]["era"]
        if ours != theirs:
            raise ReproductionError(f"this build's era {ours[:12]} is not the one that scored ({theirs[:12]}, tradefloor "
                                    f"{self._doc['written_by']['version']}): a different build, not a different agent")
        built = _rebuild(self._doc["components"])
        args = dict(self._doc["arguments"])
        args["start"] = tuple(args["start"])
        carried = {n: StrategySpec.from_json(json.dumps(a["spec"])) for n, a in self._doc["agents"].items() if "spec" in a}
        if self.call == "evaluate":
            given = dict(agents or {})
            missing = sorted(n for n, a in self._doc["agents"].items()
                             if "reference" in a and n not in given and n not in self.recorded)
            if missing:
                raise ValidationError(f"agents {missing} are hand-written and not carried: pass them as agents=")
            extra = sorted(set(given) - set(self._doc["agents"]))
            if extra:
                raise ValidationError(f"agents {extra} are not in the manifest")
            replayed = self._recorded_agents(exclude=given)
            try:
                fresh = evaluate({**carried, **replayed, **given}, **built, **args)
            except Exception as exc:
                from .integrations.common import ReplayMiss
                if isinstance(exc, ReplayMiss):
                    raise ReproductionError(f"the recorded decisions didn't replay: {exc}") from None
                raise
            for n, agent in replayed.items():
                if not agent.finished():
                    raise ReproductionError(f"agent {n!r}: the replay made fewer calls than the record holds")
            self._compare_cards({n: _plain(c.as_dict()) for n, c in fresh.items()})
            return fresh
        if make_agents is None:
            if any("reference" in a for a in self._doc["agents"].values()):
                raise ValidationError("this ranking's agents came from a make_agents factory: pass it as make_agents=")
            make_agents = carried
        ranking = rank(make_agents, **built, **args)
        self._compare(_plain(ranking.as_dict()), self._doc["results"], "ranking")
        return ranking

    def _recorded_agents(self, exclude: Mapping[str, Any]) -> dict[str, Any]:
        """A :class:`tradefloor.recorded.RecordedAgent` for each hand-written agent the manifest carries decisions for (and the
        caller didn't pass). A tampered card doesn't replay: the tampering happened in agent code the record can't hold."""
        from .recorded import RecordedAgent
        out = {}
        trusted = bool(self._doc["arguments"].get("trusted_agents"))
        for n, d in self._doc.get("decisions", {}).get("agents", {}).items():
            if n in exclude:
                continue
            if self._doc["results"].get(n, {}).get("tampered"):
                raise ReproductionError(f"agent {n!r}'s card is tampered: its run doesn't replay from its decisions, because "
                                        f"the tampering happened in agent code the record can't hold")
            out[n] = RecordedAgent(n, d["header"], d["events"], trusted=trusted)
        return out

    def _compare_cards(self, fresh: dict[str, Any]) -> None:
        recorded = self._doc["results"]
        if sorted(fresh) != sorted(recorded):
            raise ReproductionError(f"the agents scored {sorted(fresh)}, the manifest recorded {sorted(recorded)}")
        for name in sorted(recorded):
            self._compare(fresh[name], recorded[name], f"agent {name!r}")

    def _compare(self, fresh: Any, recorded: Any, where: str) -> None:
        if _canonical(fresh) == _canonical(recorded):        # as text, so NaN (written "NaN") equals itself
            return
        if isinstance(fresh, dict) and isinstance(recorded, dict):
            for k in sorted(set(fresh) | set(recorded)):
                if k not in fresh or k not in recorded:
                    raise ReproductionError(f"{where}: field {k!r} is in only one of the fresh result and the manifest")
                self._compare(fresh[k], recorded[k], f"{where}, {k}")
        if isinstance(fresh, list) and isinstance(recorded, list) and len(fresh) == len(recorded):
            for i, (a, b) in enumerate(zip(fresh, recorded)):
                self._compare(a, b, f"{where}[{i}]")
        raise ReproductionError(f"{where}: reproduced {_short(fresh)}, the manifest recorded {_short(recorded)}")


def _short(v: Any) -> str:
    text = _canonical(v)
    return text if len(text) <= 120 else text[:117] + "..."
