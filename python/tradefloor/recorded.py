"""Recorded decisions: a hand-written agent's run, as data that replays with no agent code (the user-feedback plan's P2-1, first step).

``tf.evaluate(..., record=path)`` wraps every hand-written agent in :class:`_Recording`, which passes each call through unchanged and
writes down what came back: each step's observation digest and what ``act()`` returned (or raised), the refusal lines the agent
reported, and each close's ``explain()`` answer (or raise). :class:`tradefloor.ScoredManifest` carries those decisions, and its
:meth:`~tradefloor.ScoredManifest.reproduce` replays them through a :class:`RecordedAgent`: no model, no agent code. The design is
the run-record note's "smallest first PR" (values tagged losslessly, so the harness's own validation and error lines replay word for
word; the observation checked at every step, so a divergent market is named where it starts).
"""
from __future__ import annotations

import hashlib
import json
import math
import struct
from collections.abc import Mapping
from typing import Any

#: The decision stream's format, recorded in the manifest beside it.
DECISIONS_SCHEMA = "tradefloor-decisions-1"


# -- lossless values ------------------------------------------------------------------------------------------------------

def _bits(x: float) -> str:
    return struct.pack(">d", float(x)).hex()


def _unbits(h: str) -> float:
    return struct.unpack(">d", bytes.fromhex(h))[0]


def tag(value: Any) -> Any:
    """``value`` as JSON that :func:`untag` turns back into something the harness treats exactly as it treated ``value``.

    str, int, bool and None stand for themselves; a float is its 64 bits (NaN and the infinities survive); lists, tuples and
    mappings keep their kind and order; the order types keep their fields; anything else is kept by its type name, its repr and,
    where ``float()`` takes it, that float, which is all the harness reads of it."""
    from .portfolio import Cancel, Exercise, Limit
    if value is None or isinstance(value, (bool, str)):
        return value
    if type(value) is int:
        return {"i": str(value)}
    if type(value) is float:
        return {"f": _bits(value)}
    if isinstance(value, Limit):
        return {"limit": [tag(value.quantity), tag(value.price)]}
    if isinstance(value, Exercise):
        return {"exercise": [tag(value.quantity)]}
    if isinstance(value, Cancel):
        return {"cancel": []}
    if type(value) is list:
        return {"list": [tag(v) for v in value]}
    if type(value) is tuple:
        return {"tuple": [tag(v) for v in value]}
    if isinstance(value, Mapping):
        return {"map": [[tag(k), tag(v)] for k, v in value.items()]}
    # Never raises: a recording must not change the run (a2's check of #380). What repr() and float() did, value or exception,
    # is what the harness can see of this value, so both outcomes are kept.
    body: dict[str, Any] = {"type": type(value).__name__, "repr": None, "repr_error": None, "float": None, "float_error": None,
                            "dtype": None}
    try:
        body["repr"] = repr(value)
    except Exception as exc:                            # noqa: BLE001
        body["repr_error"] = _error(exc)
    try:
        body["float"] = _bits(float(value))
    except Exception as exc:                            # noqa: BLE001
        body["float_error"] = _error(exc)
    try:
        dtype = getattr(value, "dtype", None)
        if dtype is not None:
            body["dtype"] = {"str": str(dtype), "kind": getattr(dtype, "kind", None)}
    except Exception:                                   # noqa: BLE001
        pass
    return {"opaque": body}


def _error(exc: BaseException) -> dict[str, str]:
    return {"type": type(exc).__name__, "message": str(exc)}


def _exception(err: Mapping[str, str]) -> BaseException:
    """The recorded exception again: the builtin class when the name is one (so ``except OverflowError`` catches it as it
    did), otherwise a class of the same name."""
    import builtins
    cls = getattr(builtins, err["type"], None)
    if not (isinstance(cls, type) and issubclass(cls, Exception)):
        cls = type(err["type"], (Exception,), {})
    return cls(err["message"])


def untag(value: Any) -> Any:
    """The inverse of :func:`tag`."""
    from .portfolio import Cancel, Exercise, Limit
    if value is None or isinstance(value, (bool, str)):
        return value
    (kind, body), = value.items()
    if kind == "i":
        return int(body)
    if kind == "f":
        return _unbits(body)
    if kind == "limit":
        return Limit(untag(body[0]), untag(body[1]))
    if kind == "exercise":
        return Exercise(untag(body[0]))
    if kind == "cancel":
        return Cancel()
    if kind == "list":
        return [untag(v) for v in body]
    if kind == "tuple":
        return tuple(untag(v) for v in body)
    if kind == "map":
        return {untag(k): untag(v) for k, v in body}
    if kind == "opaque":
        return _opaque(body)
    raise ValueError(f"not a tagged value: {value!r}")


def _opaque(body: dict) -> Any:
    """An object with the recorded type name and repr, whose float() is the recorded float, and whose dtype (if it had one)
    names the recorded kind: what portfolio.shares() and _describe() read of a value the record couldn't hold as itself."""
    def _repr(self: Any) -> str:
        if body.get("repr_error"):
            raise _exception(body["repr_error"])
        return body["repr"]

    ns: dict[str, Any] = {"__repr__": _repr}
    if body["float"] is not None:
        f = _unbits(body["float"])
        ns["__float__"] = lambda self: f
    elif body.get("float_error"):
        def _float(self: Any) -> float:
            raise _exception(body["float_error"])
        ns["__float__"] = _float
    if body.get("dtype") is not None:
        d = body["dtype"]
        dtype = type("dtype", (), {"__str__": lambda self: d["str"], "kind": d["kind"]})()
        ns["dtype"] = dtype
    return type(body["type"], (), ns)()


# -- the observation's digest -------------------------------------------------------------------------------------------

def obs_digest(obs: Any) -> str:
    """SHA-256 of an observation's values: step, day, steps per day, the roster, the prices, the depth (ADV) the participation cap
    is sized from, and the agent's cash and holdings. Not the live views an agent can query: the prices and the portfolio pin the
    market, so a divergence shows here at the step it starts."""
    port = obs.portfolio
    held = {t: _bits(float(getattr(p, "quantity", p))) for t, p in sorted(port.positions.items())}
    payload = {
        "step": int(obs.step), "day": int(obs.day), "steps_per_day": int(obs.steps_per_day),
        "tickers": list(obs.tickers), "prices": [_bits(p) for p in obs.prices],
        "adv": [_bits(a) for a in obs._adv], "cash": _bits(port.cash), "positions": held,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


# -- recording ------------------------------------------------------------------------------------------------------------

class _Recording:
    """An agent, passed through unchanged, with what it did written down.

    Everything the harness reads of an agent reaches the original: ``privileged``, ``spec`` and any other attribute by delegation;
    ``refusals()`` and ``explain()`` only when the original's are callable; exceptions unchanged (a ReplayMiss still stops the run).
    So a run with the recording is the run without it, card for card."""

    def __init__(self, agent: Any) -> None:
        object.__setattr__(self, "_agent", agent)
        object.__setattr__(self, "events", [])

    def __getattr__(self, name: str) -> Any:
        agent = object.__getattribute__(self, "_agent")
        if name == "explain":
            fn = getattr(agent, "explain", None)
            if not callable(fn):
                raise AttributeError(name)
            return self._explain
        if name == "refusals":
            fn = getattr(agent, "refusals", None)
            if not callable(fn):
                raise AttributeError(name)
            return self._refusals
        return getattr(agent, name)

    def act(self, obs: Any) -> Any:
        from .integrations.common import ReplayMiss
        event: dict[str, Any] = {"t": "act", "step": int(obs.step), "day": int(obs.day), "obs": obs_digest(obs)}
        self.events.append(event)
        try:
            out = self._agent.act(obs)
        except ReplayMiss:
            raise
        except Exception as exc:                        # noqa: BLE001 (the harness scores it; the record keeps it)
            event["raised"] = {"type": type(exc).__name__, "message": str(exc)}
            raise
        try:
            event["returned"] = tag(out)
        except Exception as exc:                        # noqa: BLE001 (never reaches the harness: the run stays the run)
            event["untaggable"] = _error(exc)
        return out

    def _refusals(self) -> Any:
        lines = self._agent.refusals()
        if self.events and self.events[-1]["t"] == "act":
            self.events[-1]["refusals"] = None if lines is None else [str(x) for x in lines]
        return lines

    def _explain(self, day: Any) -> Any:
        from .integrations.common import ReplayMiss
        event: dict[str, Any] = {"t": "explain", "day": int(day)}
        self.events.append(event)
        try:
            answer = self._agent.explain(day)
        except ReplayMiss:
            raise
        except Exception as exc:                        # noqa: BLE001
            event["raised"] = {"type": type(exc).__name__, "message": str(exc)}
            raise
        try:
            event["answer"] = tag(answer)
        except Exception as exc:                        # noqa: BLE001
            event["untaggable"] = _error(exc)
        return answer

    def header(self) -> dict[str, Any]:
        """What a replay needs to stand in for the agent: whether it declared hidden state, whether it answers explain(), and its
        spec (the card's strategy_fingerprint) when it carries one."""
        from .spec import StrategySpec
        agent = self._agent
        spec = getattr(agent, "spec", None)
        return {"privileged": bool(getattr(agent, "privileged", False)),
                "has_explain": callable(getattr(agent, "explain", None)),
                "has_refusals": callable(getattr(agent, "refusals", None)),
                "spec": spec.as_dict() if isinstance(spec, StrategySpec) else None}


# -- replaying ------------------------------------------------------------------------------------------------------------

def _divergence(message: str) -> Exception:
    """A ReplayMiss (so the harness stops instead of scoring it as the agent's error) carrying the replay's message."""
    from .integrations.common import ReplayMiss
    return ReplayMiss(message)


def _raise(raised: dict) -> None:
    raise type(raised["type"], (Exception,), {})(raised["message"])


class RecordedAgent:
    """Stands in for a hand-written agent: answers every call with what the agent did when it was recorded, and refuses (with a
    ReplayMiss naming the step) the moment the market it is shown differs from the one it was recorded in. No model, no agent
    code."""

    def __init__(self, name: str, header: Mapping[str, Any], events: list[dict], trusted: bool = False) -> None:
        from .spec import StrategySpec
        self._name, self._events, self._i, self._trusted = name, list(events), 0, trusted
        self._last_refusals: Any = []
        self.privileged = bool(header["privileged"])
        self._has_explain, self._has_refusals = bool(header["has_explain"]), bool(header.get("has_refusals"))
        if header.get("spec") is not None:
            self.spec = StrategySpec.from_json(json.dumps(header["spec"]))

    def __getattr__(self, name: str) -> Any:
        if name == "explain" and self.__dict__.get("_has_explain"):
            return self._explain
        if name == "refusals" and self.__dict__.get("_has_refusals"):
            return self._refusals
        raise AttributeError(name)

    def _next(self, kind: str, where: str) -> dict:
        if self._i >= len(self._events):
            raise _divergence(f"agent {self._name!r}: the replay asked for {where}, but the record ends after "
                              f"{len(self._events)} calls")
        e = self._events[self._i]
        self._i += 1
        if e["t"] != kind:
            raise _divergence(f"agent {self._name!r}: the replay asked for {where}, the record's next call is "
                              f"{e['t']} ({e.get('step', e.get('day'))})")
        return e

    def act(self, obs: Any) -> Any:
        e = self._next("act", f"act() at step {obs.step}")
        here = obs_digest(obs)
        if e["obs"] != here or e["step"] != obs.step:
            why = ("trusted run: the agent acted outside act()'s return (it held the live engine), so its record can't "
                   "replay it" if self._trusted else "the market diverged")
            raise _divergence(f"agent {self._name!r}, step {obs.step} (day {obs.day}): the observation's digest is {here[:12]}, "
                              f"the record's {e['obs'][:12]} (step {e['step']}): {why}")
        self._last_refusals = e.get("refusals", [])
        if "raised" in e:
            _raise(e["raised"])
        if "untaggable" in e:
            raise _divergence(f"agent {self._name!r}, step {obs.step}: what act() returned couldn't be recorded "
                              f"({e['untaggable']['type']}: {e['untaggable']['message']}), so this run doesn't replay")
        return untag(e["returned"])

    def _refusals(self) -> Any:
        return self._last_refusals

    def _explain(self, day: Any) -> Any:
        e = self._next("explain", f"explain() on day {day}")
        if e["day"] != day:
            raise _divergence(f"agent {self._name!r}: explain() on day {day}, the record's is day {e['day']}")
        if "raised" in e:
            _raise(e["raised"])
        if "untaggable" in e:
            raise _divergence(f"agent {self._name!r}: what explain() returned on day {day} couldn't be recorded "
                              f"({e['untaggable']['type']}: {e['untaggable']['message']}), so this run doesn't replay")
        return untag(e["answer"])

    def finished(self) -> bool:
        return self._i == len(self._events)
