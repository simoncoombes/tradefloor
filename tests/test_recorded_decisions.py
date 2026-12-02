"""Recorded decisions (tradefloor.recorded; the run-record note's first PR): a hand-written agent's evaluate run, recorded with
record=, replays through ScoredManifest.reproduce() with no agent code, to the same cards, and refuses where the record and the
market part, naming the step."""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

import tradefloor as tf
from tradefloor.baselines import BuyAndHold, reference_agents
from tradefloor.portfolio import Cancel, Exercise, Limit
from tradefloor.recorded import tag, untag
from tradefloor.scored import _sha

U = list(tf.Universe.random(3, seed=5))
T0 = U[0].ticker


def run(agents, tmp_path, **kw):
    p = tmp_path / "rec.json"
    cards = tf.evaluate(agents, seed=11, universe=U, days=kw.pop("days", 3), model="pt-v20", record=p, **kw)
    return cards, p


def same(a, b):
    assert {n: c.as_dict() for n, c in a.items()} == {n: c.as_dict() for n, c in b.items()}


def rewrite(path, edit):
    """The manifest with ``edit`` applied and its own digests refreshed, so only the replay can tell."""
    d = json.loads(path.read_text())
    edit(d)
    d["digests"]["cards"] = {n: _sha(r) for n, r in d["results"].items()}
    d["digests"]["all"] = _sha(d["results"])
    if "decisions" in d:
        d["digests"]["decisions"] = _sha(d["decisions"])
    out = path.with_name("edited-" + path.name)
    out.write_text(json.dumps(d))
    return out


class Raises:
    """Buys on step 0, raises on step 3, holds otherwise."""
    def act(self, obs):
        if obs.step == 3:
            raise ValueError("broken on purpose")
        return {T0: 10} if obs.step == 0 else {}


class BadShapes:
    """Every way act() can return something the harness refuses, one per step."""
    WAYS = [
        [(T0, 5)],                                  # a list of pairs: order_items refuses the shape
        "buy",                                      # a string
        {123: 5},                                   # a ticker that isn't a string
        {T0: "100"},                                # a quantity that's a string
        {T0: float("nan")},                         # NaN
        {T0: np.float64(7.0)},                      # a numpy scalar: valid
        {T0: np.bool_(True)},                       # a numpy bool: refused by its dtype
        {T0: Limit(3, 1e9)},                        # a limit
        {T0: Cancel()},                             # a cancel
        {T0: math.inf},                             # an infinity
    ]

    def act(self, obs):
        return self.WAYS[obs.step % len(self.WAYS)]


class Talks:
    """Answers explain(), raising on day 1; reports refusals."""
    def __init__(self):
        self._n = 0

    def act(self, obs):
        self._n += 1
        return {T0: 1}

    def refusals(self):
        return [f"refused one at call {self._n}"] if self._n % 2 else []

    def explain(self, day):
        if day == 1:
            raise RuntimeError("no idea")
        return "macro"


class Peeks:
    """Declares hidden state and reads it."""
    privileged = True

    def act(self, obs):
        obs.hidden
        return {}


def test_a_hand_written_agent_replays_with_no_agent_code(tmp_path):
    cards, p = run({"bh": BuyAndHold(), "mom": tf.StrategySpec.momentum(lookback_days=1.0, top_k=1)}, tmp_path)
    m = tf.ScoredManifest.load(p)
    assert m.recorded == ["bh"] and m.complete and m.gaps == []
    same(m.reproduce(), cards)
    same(m.reproduce(agents={"bh": BuyAndHold()}), cards)       # passing the agent still works, and wins


@pytest.mark.parametrize("make", [Raises, BadShapes, Talks, Peeks])
def test_raises_bad_shapes_explain_refusals_and_hidden_state_replay(tmp_path, make):
    cards, p = run({"x": make()}, tmp_path, days=4)
    if make is BadShapes:
        assert cards["x"].errors, "the bad shapes must have cost the agent something"
    same(tf.ScoredManifest.load(p).reproduce(), cards)


def test_an_agent_carrying_a_spec_keeps_its_strategy_fingerprint(tmp_path):
    built = tf.StrategySpec.momentum(lookback_days=1.0, top_k=1).build()     # an agent, not a spec: referenced
    cards, p = run({"built": built}, tmp_path)
    assert cards["built"].strategy_fingerprint
    same(tf.ScoredManifest.load(p).reproduce(), cards)


def test_an_edited_order_diverges_at_the_next_step(tmp_path):
    _, p = run({"r": Raises()}, tmp_path)

    def edit(d):
        first = d["decisions"]["agents"]["r"]["events"][0]
        first["returned"] = tag({T0: 20})                       # 20 shares on step 0, not 10
    with pytest.raises(tf.ReproductionError, match=r"agent 'r', step 1 .*the market diverged"):
        tf.ScoredManifest.load(rewrite(p, edit)).reproduce()


def test_an_edited_price_diverges_at_step_0(tmp_path):
    _, p = run({"bh": BuyAndHold()}, tmp_path)

    def edit(d):
        d["components"]["universe"]["instruments"][0]["initial_price"] *= 1.01
    with pytest.raises(tf.ReproductionError, match=r"agent 'bh', step 0 "):
        tf.ScoredManifest.load(rewrite(p, edit)).reproduce()


def test_a_trusted_run_names_why_it_did_not_replay(tmp_path):
    _, p = run({"bh": BuyAndHold()}, tmp_path, trusted_agents=True)

    def edit(d):
        d["decisions"]["agents"]["bh"]["events"][1]["obs"] = "0" * 64
    with pytest.raises(tf.ReproductionError, match="trusted run: the agent acted outside act"):
        tf.ScoredManifest.load(rewrite(p, edit)).reproduce()


def test_a_tampered_card_is_refused(tmp_path):
    _, p = run({"bh": BuyAndHold()}, tmp_path)
    with pytest.raises(tf.ReproductionError, match="tampered"):
        tf.ScoredManifest.load(rewrite(p, lambda d: d["results"]["bh"].__setitem__("tampered", True))).reproduce()


def test_a_shorter_replay_is_refused(tmp_path):
    _, p = run({"bh": BuyAndHold()}, tmp_path)

    def edit(d):
        ev = d["decisions"]["agents"]["bh"]["events"]
        ev.append(dict(ev[-1]))
    with pytest.raises(tf.ReproductionError, match="fewer calls than the record holds"):
        tf.ScoredManifest.load(rewrite(p, edit)).reproduce()


def test_recording_changes_nothing_about_the_run(tmp_path):
    agents = reference_agents(seed=3)
    with_record, _ = run(agents, tmp_path, days=4)
    without = tf.evaluate(reference_agents(seed=3), seed=11, universe=U, days=4, model="pt-v20")
    same(with_record, without)


def test_the_traded_known_answer_is_unchanged_with_record_set(tmp_path, monkeypatch):
    """The traded known answer's run, with every agent recorded: its digest is the committed one."""
    sys.path.insert(0, str(Path(__file__).parent))
    import known_answer_traded as K
    real = tf.evaluate
    monkeypatch.setattr(K.tradefloor, "evaluate", lambda *a, **kw: real(*a, record=tmp_path / "kat.json", **kw))
    baseline = json.loads((Path(__file__).parent / "known_answer_traded.json").read_text())
    buffers = K.part_buffers(*K.traded_run())
    measured = K.part_digests(buffers)
    assert {n: {p: measured[n][p] for p in K.PARTS} for n in K.AGENTS} == \
        {n: {p: baseline["agents"][n][p] for p in K.PARTS} for n in K.AGENTS}
    import hashlib
    assert hashlib.sha256(K.combined_buffer(buffers)).hexdigest() == baseline["sha256"]
    m = tf.ScoredManifest.load(tmp_path / "kat.json")
    assert m.recorded and m.complete


def test_a_manifest_of_specs_alone_carries_no_decisions(tmp_path):
    _, p = run({"mom": tf.StrategySpec.momentum(lookback_days=1.0, top_k=1)}, tmp_path)
    assert "decisions" not in json.loads(p.read_text())


@pytest.mark.parametrize("value", [
    None, True, "x", 0, -7, 2 ** 70, 1.5, float("nan"), float("-inf"), [1, (2.0, "a")], {"a": [1, 2]},
    Limit(3, 101.25), Exercise(4), Cancel(),
])
def test_tag_round_trips(value):
    back = untag(json.loads(json.dumps(tag(value))))
    assert type(back) is type(value)
    assert repr(back) == repr(value) or (isinstance(value, float) and math.isnan(value) and math.isnan(back))


def test_an_opaque_value_keeps_its_name_repr_float_and_dtype():
    back = untag(json.loads(json.dumps(tag(np.float32(2.5)))))
    assert type(back).__name__ == "float32" and repr(back) == repr(np.float32(2.5)) and float(back) == 2.5
    assert str(back.dtype) == "float32" and back.dtype.kind == "f"


class NoRepr:
    """A valid share count whose repr raises: shares() never calls repr on a valid count (a2's check of #380)."""
    def __float__(self):
        return 10.0

    def __repr__(self):
        raise RuntimeError("no repr")


class Huge:
    def act(self, obs):
        from fractions import Fraction
        return {T0: Fraction(10 ** 400, 1)} if obs.step == 0 else {}


class Weird:
    def act(self, obs):
        return {T0: NoRepr()} if obs.step == 0 else {}


@pytest.mark.parametrize("make", [Weird, Huge])
def test_a_recording_never_changes_the_run(tmp_path, make):
    """A value whose repr raises, or whose float() overflows: the card is the same with and without record=, and it replays."""
    with_record, p = run({"x": make()}, tmp_path)
    without = tf.evaluate({"x": make()}, seed=11, universe=U, days=3, model="pt-v20")
    same(with_record, without)
    same(tf.ScoredManifest.load(p).reproduce(), with_record)


def test_an_untaggable_return_never_reaches_the_harness_and_refuses_to_replay(tmp_path, monkeypatch):
    import tradefloor.recorded as R
    real = R.tag

    def failing(value):
        if isinstance(value, dict) and value.get(T0) == 10:
            raise RuntimeError("cannot store this")
        return real(value)
    monkeypatch.setattr(R, "tag", failing)
    with_record, p = run({"r": Raises()}, tmp_path)
    monkeypatch.setattr(R, "tag", real)
    without = tf.evaluate({"r": Raises()}, seed=11, universe=U, days=3, model="pt-v20")
    same(with_record, without)
    with pytest.raises(tf.ReproductionError, match=r"agent 'r', step 0: what act\(\) returned couldn't be recorded"):
        tf.ScoredManifest.load(p).reproduce()
