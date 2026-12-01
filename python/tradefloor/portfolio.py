"""Positions, cash and P&L for one trader.

Positions are kept in Python, outside the engine state. Position accounting is
arithmetic over IEEE-754 doubles, identical in both languages, and keeping it
out of the engine keeps broker logic out of the market model. It also lets a
harness hold several portfolios against one market without the engine knowing
about any of them, which running N agents on one seed requires.

## Execution and impact are separate channels

:meth:`Portfolio.execute` prices a fill against the instrument's live book,
the same book the tick settles through, so slippage is real levels consumed.
That tells you what you paid, and tells the market nothing.

The market learns about your trading through the flow
:meth:`Portfolio.pending_flow` accumulates, handed to the next session as
``Engine.run_session(..., fills=...)``, which applies it once, on the
session's first tick (or as ``order_flow`` to a single ``Engine.tick``). A
harness that executes without feeding the flow back has a trader whose fills
are realistic and whose footprint is invisible, profitable in a way no real
trader could be.

A harness that feeds it back on every tick of a step is the opposite error,
and every harness here made it until 0.8.5. ``run_session``'s old
``order_flow`` held the flow for the whole session, so one order was counted
65 times at six steps a day, after the agent had already filled at the
pre-trade book. The agent collected its own impact instead of paying it. A
buy of 1% of daily volume, sold the next step, beat a one-share control by
12 to 52 bp in 10 of the 20 names of ``Universe.random(20, seed=93001)`` that
way, measured on 2026-09-24 on pt-v19.
``run_session`` now refuses ``order_flow`` and names the two arguments that
replace it.

## When the book is live, the engine executes

Under a model with ``book_shared`` or ``book_resting`` on
(``Engine.book_live``), :meth:`Portfolio.execute` sends the order to the
engine's own book instead of pricing it off a snapshot. What it takes is
gone for every trader after it until the book refills, its fills can be
another trader's resting order, and the engine applies its flow to the
market itself, once, on the next tick. :meth:`pending_flow` then holds
nothing for that trade, so a harness that passes ``fills=pending_flow()``
counts it once either way. The portfolio's ``owner`` is the label its
orders carry in the book, which is how several portfolios share one.

A limit order (:meth:`submit_limit`) always goes to the engine. Its
unfilled part waits: in the book's queue with ``book_resting`` on, for the
traded range with it off. What fills later, during a session, reaches the
portfolio through :meth:`sync`.

The simulated rate indices (``UST2Y``, ``UST10Y``, ``IGCORP``) are not in
that book: they quote their own ladder whatever the dials say. An order on
one is priced off its book as before and its flow waits in
:meth:`pending_flow` for ``run_session``'s ``fills``, and a limit order on
one is refused.
"""

from __future__ import annotations

import math
import numbers
import re
import struct
from typing import Any, Literal

from . import _core
from ._arith import ordered_sum
from ._core import Engine, OrderError, ValidationError
from ._core import rate_specs as _rate_specs

#: The simulated rate indices. They quote their own ladder and are not in the
#: engine's agent-facing book, so an order on one is priced off its book and
#: its flow goes to ``run_session``'s ``fills`` whatever the book's dials say.
_RATE_TICKERS = frozenset(spec["ticker"] for spec in _rate_specs())

#: A listed future's symbol, ``ROOT.Fnnnn``. The engine
#: lists contracts; they hold no slot in a price column.
_FUTURE_SYMBOL = re.compile(r"^[A-Za-z0-9_\-]+(?:\.[A-Za-z0-9_\-]+)*\.F\d{4,}$")


def is_future_symbol(ticker: object) -> bool:
    """Whether ``ticker`` is spelled as a listed future's symbol."""
    return isinstance(ticker, str) and bool(_FUTURE_SYMBOL.match(ticker))


def _future_expiry(symbol: str) -> int:
    """A future's expiry session, the digits after its ``.F``."""
    return int(symbol.rsplit(".F", 1)[1])


#: A listed option's symbol, ``ROOT.Onnnn.Rk.cc``: the root,
#: the expiry session, the right and the strike in dollars and cents.
_OPTION_SYMBOL = re.compile(
    r"^[A-Za-z0-9_\-]+(?:\.[A-Za-z0-9_\-]+)*\.O(\d{4,})\.[CP]\d+\.\d{2}$")


def is_option_symbol(ticker: object) -> bool:
    """Whether ``ticker`` is spelled as a listed option's symbol."""
    return isinstance(ticker, str) and bool(_OPTION_SYMBOL.match(ticker))


def _option_expiry(symbol: str) -> int:
    match = _OPTION_SYMBOL.match(symbol)
    assert match is not None, symbol
    return int(match.group(1))


def _option_root(symbol: str) -> str:
    """An option symbol's root: ``IDX`` for an index option, the ticker for
    a single-name option."""
    return symbol.rsplit(".", 3)[0]


def is_name_option(symbol: object) -> bool:
    """Whether ``symbol`` is spelled as a single-name option's symbol: an
    option whose root is a ticker rather than ``IDX``."""
    return is_option_symbol(symbol) and _option_root(symbol) != "IDX"  # type: ignore[arg-type]


#: The most orders a worked liquidation (``margin_liquidation_worked``)
#: sends for one contract after its first: enough to sell a position many
#: times a dealer's ladder, and a bound if a book refills at every order.
LIQUIDATION_ORDERS = 100


class MarginError(OrderError):
    """An order refused because the account's equity after it would be under
    the initial margin it asks (``margin_pretrade_check``).

    A subclass of :class:`OrderError`, so code that catches that still
    catches this.
    """


class LeverageError(OrderError):
    """An order refused because it would take the portfolio past
    ``max_leverage``.

    A subclass of :class:`OrderError`, so code that catches that still
    catches this. It exists so a harness can count leverage refusals apart
    from the other reasons an order is refused (``Scorecard.leverage_refusals``).
    """


def _leverage_refusal(projected: float, limit: float) -> str:
    """The refusal message, with the two leverages printed to as many places
    as it takes for them to differ.

    At two places a trade projected at 2.004x against a 2.0x limit read
    "2.00x, above the 2.00x limit". A refusal is only raised when the
    projection is strictly above the limit, so some precision separates
    them; past twelve places the shortest repr does.
    """
    for places in range(2, 13):
        shown, allowed = f"{projected:.{places}f}", f"{limit:.{places}f}"
        if shown != allowed:
            break
    else:
        shown, allowed = repr(float(projected)), repr(float(limit))
    return f"trade would take leverage to {shown}x, above the {allowed}x limit"


def _describe(value: Any) -> str:
    """A short ``repr`` of what an agent sent, with its type."""
    text = repr(value)
    if len(text) > 80:
        text = text[:77] + "..."
    return f"{text} ({type(value).__name__})"


def _not_a_count(value: Any) -> bool:
    """Whether ``value`` is refused as a share count before ``float()`` is
    tried: a ``bool`` (Python's or numpy's), a string, bytes, or a complex
    number. ``float()`` would take ``True`` and ``"100"``, and a numpy or
    torch value carries its kind in ``dtype``, so a 0-d bool, complex or
    string array is refused the same way.
    """
    if isinstance(value, (bool, str, bytes, bytearray)):
        return True
    if isinstance(value, numbers.Complex) and not isinstance(value,
                                                             numbers.Real):
        return True
    dtype = getattr(value, "dtype", None)
    if dtype is None:
        return False
    # numpy names a dtype "bool" or "complex128", torch "torch.bool" or
    # "torch.complex64"; numpy's string kinds are "U" and "S".
    name = str(dtype).rsplit(".", 1)[-1]
    return (name == "bool" or name.startswith("complex")
            or getattr(dtype, "kind", None) in ("U", "S"))


def shares(value: Any, *, what: str = "quantity",
           expected: str = "a number of shares") -> float:
    """``value`` as a signed number of shares, or a :class:`ValidationError`.

    Whatever ``float()`` turns into a finite number counts: an int, a
    float, a numpy scalar or 0-d array, a ``Decimal``, a ``Fraction``, a
    torch scalar tensor. A ``bool``, a string, bytes and a complex number
    do not, although ``float()`` takes the first two. Before 0.8.5 ``True``
    and ``"100"`` traded 1 and 100 shares, while the framework adapters
    refused ``"100"`` as not a number of shares. Zero passes, and the
    caller decides what it means. The message shows the value with its
    sign, so ``-inf`` reads as ``-inf``. ``expected`` is what the message
    says the value should have been.
    """
    if _not_a_count(value):
        raise ValidationError(
            f"{what} must be {expected}, got {_describe(value)}")
    try:
        quantity = float(value)
    except OverflowError:
        raise ValidationError(
            f"{what} must be finite, got {_describe(value)}") from None
    except Exception:                                   # noqa: BLE001
        # float() on an arbitrary object can raise anything; what matters
        # to the reader is what was sent.
        raise ValidationError(
            f"{what} must be {expected}, got {_describe(value)}") from None
    if not math.isfinite(quantity):
        raise ValidationError(f"{what} must be finite, got {quantity}")
    return quantity


def order_items(orders: Any) -> list[tuple[Any, Any]]:
    """The ``(ticker, order)`` pairs of what an agent's ``act()`` returned.

    ``act()`` returns a mapping of ticker to order. ``None`` and an empty
    mapping trade nothing. Anything else, a list of pairs, a string, a
    number, raises :class:`ValidationError` with what came back, and the
    harness that asked decides what that costs the agent:
    :func:`tradefloor.evaluate` writes it to the scorecard's ``errors`` and
    trades nothing that step, :class:`tradefloor.World` raises it or, under
    ``on_refusal="skip"``, records the step as unusable, and
    :func:`tradefloor.tca.analyse` raises it.

    The entries themselves are not checked here. :func:`check_order` checks
    one at a time, so one bad entry is refused and the rest still trade.
    """
    if orders is None:
        return []
    items = getattr(orders, "items", None)
    if isinstance(orders, (str, bytes)) or not callable(items):
        raise ValidationError(_shape_message(orders))
    try:
        return [(ticker, order) for ticker, order in items()]
    except Exception:                                   # noqa: BLE001
        # A mapping-like object whose items() does not give pairs. What it
        # raised is less useful to the reader than what it was.
        raise ValidationError(_shape_message(orders)) from None


def _shape_message(orders: Any) -> str:
    kind = type(orders).__name__
    return ("act() must return a mapping of ticker to order, such as "
            "{'AAA': 100} or {'AAA': tf.Limit(100, 25.0)}, or None to trade "
            f"nothing. It returned a {kind}: {_describe(orders)}")


def check_order(ticker: Any, order: Any) -> "Limit | Cancel | Exercise | float | None":
    """One entry of an ``act()`` mapping, checked.

    Returns a :class:`Limit`, :class:`Cancel` or :class:`Exercise` as given,
    a market order's signed share count as a float, or ``None`` for an entry
    that trades nothing (``None`` or zero). A market order's count is checked by
    :func:`shares`. Raises :class:`ValidationError`, naming the ticker, for
    a ticker that is not a string and for a value :func:`shares` refuses: a
    ``bool``, a string, a complex number, NaN, an infinity, or anything
    ``float()`` cannot read. Whether the ticker is listed is left to the
    engine, which refuses an unknown one with its own
    :class:`ValidationError`.
    """
    if not isinstance(ticker, str):
        raise ValidationError(
            f"a ticker must be a string, got {_describe(ticker)}")
    if order is None or isinstance(order, (Limit, Cancel, Exercise)):
        return order
    quantity = shares(order, what=f"the order for {ticker!r}",
                      expected="a number of shares, a tf.Limit, a "
                               "tf.Cancel or a tf.Exercise")
    return quantity if quantity != 0 else None

def _fee_rate(name: str, value: object) -> float:
    """A fee rate in basis points: a finite real number, 0 or more."""
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise ValidationError(f"{name} is a fee in basis points, a number, got {value!r}")
    value = float(value)
    if not math.isfinite(value) or value < 0:
        raise ValidationError(f"{name} must be finite and 0 or more, got {value}")
    return value


def _finite_positive(value: object) -> bool:
    """Whether ``value`` is a finite number above zero. False for NaN, the
    infinities, and anything that is not a number."""
    try:
        return math.isfinite(value) and value > 0  # type: ignore[arg-type]
    except (TypeError, OverflowError):
        return False


class Limit:
    """A limit order, as a value in an agent's ``act()`` mapping.

    ``{"AAA": tf.Limit(500, 101.25)}`` buys up to 500 shares at 101.25 or
    better; a negative quantity sells. What does not fill at once waits
    (see :meth:`Portfolio.submit_limit`), and a new ``Limit`` for the same
    ticker from the same agent replaces the one waiting. A plain number in
    the mapping is a market order, as it always was.

    The part that waits fills at its own price when the market's flow
    reaches it inside a tick, and a bar keeps only each tick's last print,
    so a check of fills against bars will find some below the day's low or
    above its high (2% of resting fills on 40 names over four sessions)
    that the engine made as docs/MODEL.md describes.

    :func:`tradefloor.evaluate` and :class:`tradefloor.World` take it from
    a Python agent. :func:`tradefloor.tca.analyse` refuses it, because the
    part that waits fills inside a session, where the untraded market has
    no price to compare it with. The framework adapters in
    :mod:`tradefloor.integrations` send one for an LLM's action that carries
    a ``limit_price`` (decision schema 2, from 0.8.5).
    """

    __slots__ = ("quantity", "price")

    def __init__(self, quantity: float, price: float) -> None:
        quantity = shares(quantity, what="a Limit's quantity")
        if quantity == 0:
            raise ValidationError(
                f"a Limit needs a non-zero, finite quantity, got {quantity}")
        try:
            limit_price = shares(price, what="a Limit's price")
        except ValidationError:
            limit_price = float("nan")
        if not limit_price > 0:
            raise ValidationError(
                f"a Limit needs a finite positive price, got {price!r}")
        self.quantity = quantity
        self.price = limit_price

    def __repr__(self) -> str:
        return f"Limit({self.quantity:g}, {self.price:g})"

    # A value, compared by what it says. A World's trace holds the orders
    # each step sent, and `agree` compares two forks' traces: compared by
    # identity, the copies a fork makes reported every shared history that
    # held a limit order as DIFFERENT.
    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Limit):
            return NotImplemented
        return self.quantity == other.quantity and self.price == other.price

    def __hash__(self) -> int:
        return hash((Limit, self.quantity, self.price))


class Exercise:
    """Exercise a single-name option, as a value in an agent's ``act()``
    mapping: ``{"ACME.O0035.C42.50": tf.Exercise(5)}`` exercises 5 of the
    contracts held at the session's close, on a model that lists them
    (``options_names_listed``).

    A call's holder pays the strike for 100 shares a contract, and a put's
    delivers 100 shares for it: the shares arrive in, or leave, the
    portfolio's stock position at the close, through
    :meth:`Portfolio.settle_close`, and a position can go short this way.
    The quantity is positive contracts, at most the long position held;
    several in one session add up. An index option is European and cannot
    be exercised. See :meth:`Portfolio.exercise`.
    """

    __slots__ = ("quantity",)

    def __init__(self, quantity: float) -> None:
        quantity = shares(quantity, what="an Exercise's quantity",
                          expected="a number of contracts")
        if not quantity > 0:
            raise ValidationError(
                f"an Exercise needs a positive, finite number of contracts, got {quantity}")
        self.quantity = quantity

    def __repr__(self) -> str:
        return f"Exercise({self.quantity:g})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Exercise):
            return NotImplemented
        return self.quantity == other.quantity

    def __hash__(self) -> int:
        return hash((Exercise, self.quantity))


class Cancel:
    """Cancel every waiting order on a ticker: ``{"AAA": tf.Cancel()}``."""

    __slots__ = ()

    def __repr__(self) -> str:
        return "Cancel()"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Cancel):
            return NotImplemented
        return True

    def __hash__(self) -> int:
        return hash(Cancel)


class Position:
    """A holding in one instrument.

    ``quantity`` is signed, and negative is short. A harness that could not
    express a short would narrow what an agent can be evaluated on.
    """

    __slots__ = ("ticker", "quantity", "avg_cost", "realised")

    def __init__(self, ticker: str) -> None:
        self.ticker = ticker
        self.quantity = 0.0
        self.avg_cost = 0.0
        self.realised = 0.0

    def market_value(self, price: float) -> float:
        return self.quantity * price

    def unrealised(self, price: float) -> float:
        return (price - self.avg_cost) * self.quantity

    def __repr__(self) -> str:
        return (
            f"Position({self.ticker!r}, quantity={self.quantity:g}, "
            f"avg_cost={self.avg_cost:.4f}, realised={self.realised:.2f})"
        )


class FuturesPosition:
    """A holding in one listed future.

    ``quantity`` is signed contracts. ``mark`` is the price the position is
    held at: the last settlement mark, or the price of its first trade before
    one. A trade pays only its distance from the mark; at each close the
    mark moves to the new settlement mark and the difference is paid in cash
    (variation margin), and at expiry the last payment is to the settlement
    price. ``variation`` is the cash those payments have moved, net.
    """

    __slots__ = ("symbol", "quantity", "multiplier", "mark", "variation")

    def __init__(self, symbol: str, multiplier: float, mark: float) -> None:
        self.symbol = symbol
        self.quantity = 0.0
        self.multiplier = float(multiplier)
        self.mark = float(mark)
        self.variation = 0.0

    def value(self, price: float) -> float:
        """What the position is worth over its mark at ``price``."""
        return self.quantity * self.multiplier * (price - self.mark)

    def notional(self, price: float) -> float:
        return abs(self.quantity) * self.multiplier * price

    def __repr__(self) -> str:
        return (f"FuturesPosition({self.symbol!r}, quantity={self.quantity:g}, "
                f"multiplier={self.multiplier:g}, mark={self.mark:.4f})")


class OptionPosition:
    """A holding in one listed option.

    ``quantity`` is signed contracts. The premium moves cash when a trade
    fills, ``quantity * multiplier * price``, and the position is worth its
    dealer's mid until it settles in cash at expiry. ``cost`` is the average
    premium per contract the open quantity was traded at, and ``realised``
    the premium gained on what was closed.
    """

    __slots__ = ("symbol", "quantity", "multiplier", "cost", "realised")

    def __init__(self, symbol: str, multiplier: float) -> None:
        self.symbol = symbol
        self.quantity = 0.0
        self.multiplier = float(multiplier)
        self.cost = 0.0
        self.realised = 0.0

    def value(self, price: float) -> float:
        """What the position is worth at ``price`` a contract."""
        return self.quantity * self.multiplier * price

    def __repr__(self) -> str:
        return (f"OptionPosition({self.symbol!r}, quantity={self.quantity:g}, "
                f"multiplier={self.multiplier:g}, cost={self.cost:.4f})")


class Portfolio:
    """Cash, positions and P&L for one trader."""

    __slots__ = ("cash", "starting_cash", "positions", "_flow", "fills",
                 "max_leverage", "_stamp", "cash_interest", "interest",
                 "owner", "_in_book", "margin_interest", "dividends", "distributions",
                 "_collected", "reinvest_dividends", "futures", "margin_calls",
                 "_margin_call", "liquidations", "settled", "options", "deliveries",
                 "commission_bps", "borrow_bps", "fees")

    def __init__(self, cash: float = 1_000_000.0,
                 *, max_leverage: float | None = None,
                 cash_interest: bool = False,
                 owner: str = "agent",
                 margin_interest: bool = True,
                 reinvest_dividends: bool = True,
                 commission_bps: float = 0.0,
                 borrow_bps: float = 0.0) -> None:
        """
        ``commission_bps`` and ``borrow_bps`` are a fee schedule, both 0 by
        default, and at 0 nothing about a run changes. ``commission_bps`` is
        charged on every fill, in basis points of its traded notional (price
        times quantity times the contract's multiplier, so a future pays on
        its full contract value and an option on its premium). ``borrow_bps``
        is a stock-borrow fee, in basis points a year of a short stock
        position's value at the mark, charged one trading day (1/252) at a
        time by :meth:`accrue`. Each is taken from cash, and :attr:`fees`
        keeps the totals. Exercise, delivery and expiry settlement are not
        trades and pay no commission. See :meth:`commission` and
        :meth:`borrow_fee`.

        ``reinvest_dividends`` is a dividend reinvestment plan: on a model
        that pays dividends, a long position's dividend buys more of the
        paying name at the ex-date open, fractional shares, so a holder that
        never trades earns the total return, as a total-return index and
        every fund comparison assume. On by default. Off, the dividend is
        credited as cash, which earns nothing unless ``cash_interest`` is
        set. A short pays its dividend in cash either way. Nothing is read
        or changed on a model without dividends. See
        :meth:`collect_dividends`.

        ``cash_interest`` makes cash earn the policy rate, one day at a time,
        when :meth:`accrue` is called; the harness and a World call it once a
        day before the close. Off by default, and with it off cash earns
        nothing.

        ``margin_interest`` charges a negative balance, which is borrowing,
        the same policy rate in the same call. On by default. Pass False to
        borrow for free, as every run did before 0.8.5. See :meth:`accrue`.

        ``max_leverage`` caps gross exposure as a multiple of net worth. It
        defaults to ``None``, meaning unconstrained, because a bare simulator should
        not impose a broker's risk policy on a researcher studying, say, what
        an unconstrained strategy does.

        For an evaluation harness it should almost always be set. The order
        book makes large trades cost more, but with no funding limit
        arbitrarily large is always available and "trade everything" becomes
        a strategy. A leverage cap makes impact limit what a strategy can
        earn as well as move its prices.
        """
        # `x != x or x <= 0` let +inf through, and an infinite cash balance
        # or leverage cap is not a portfolio anybody can hold.
        if not _finite_positive(cash):
            raise ValidationError(f"cash must be finite and positive, got {cash}")
        if max_leverage is not None and not _finite_positive(max_leverage):
            raise ValidationError(
                f"max_leverage must be finite and positive, got {max_leverage}"
            )
        self.max_leverage = max_leverage
        self.commission_bps = _fee_rate("commission_bps", commission_bps)
        self.borrow_bps = _fee_rate("borrow_bps", borrow_bps)
        #: Fees paid so far: ``commission`` on fills and ``borrow`` on
        #: shorts. Both stay 0.0 with the default schedule.
        self.fees = {"commission": 0.0, "borrow": 0.0}
        from . import _checks
        self.cash_interest = _checks.flag("cash_interest", cash_interest)
        self.margin_interest = _checks.flag("margin_interest",
                                            margin_interest)
        self.reinvest_dividends = bool(reinvest_dividends)
        # Interest credited so far, net of any charged on a negative balance.
        self.interest = 0.0
        #: Cash dividends received so far, net of any paid on a short.
        self.dividends = 0.0
        #: One entry per position that went ex: ``day``, ``ticker``,
        #: ``quantity``, ``amount`` per share and ``cash`` (quantity x
        #: amount, negative on a short). See :meth:`collect_dividends`.
        self.distributions: list[dict] = []
        # The (engine, day) last collected, so a second call on one open
        # credits nothing.
        self._collected = None
        self._stamp = (0, 0, 0)
        self.cash = float(cash)
        self.starting_cash = float(cash)
        self.positions: dict[str, Position] = {}
        self._flow: dict[str, list[float]] = {}
        self.fills: list[dict] = []
        if not isinstance(owner, str) or not owner:
            raise ValidationError(
                f"owner is the label this portfolio's orders carry in the "
                f"book, a non-empty string, got {owner!r}")
        #: The label this portfolio's orders carry in the engine's book.
        self.owner = owner
        # Whether this portfolio has sent anything to the engine's book, so
        # `sync` has something to collect. A portfolio that never has asks
        # the engine nothing, and its run's order log is the one it was.
        self._in_book = False
        #: Futures positions by symbol. Empty, and every
        #: futures hook a no-op that asks the engine nothing, for a portfolio
        #: that never traded one.
        self.futures: dict[str, FuturesPosition] = {}
        #: Every margin call: ``day``, ``equity``, ``maintenance`` and
        #: ``initial`` requirement at the close that made it, and ``met``
        #: (equity back at or above initial at the next open) once decided.
        self.margin_calls: list[dict] = []
        self._margin_call: dict | None = None
        #: One entry per contract liquidated on an unmet call: ``day``,
        #: ``symbol``, ``quantity`` asked and ``filled`` (in all, when
        #: ``margin_liquidation_worked`` sends the sale again).
        self.liquidations: list[dict] = []
        #: One entry per futures or options position settled at expiry:
        #: ``day``, ``symbol``, ``quantity``, ``price`` and ``cash``.
        self.settled: list[dict] = []
        #: Option positions by symbol. Empty, and every
        #: option hook a no-op that asks the engine nothing, for a portfolio
        #: that never traded one.
        self.options: dict[str, OptionPosition] = {}
        #: One entry per single-name option exercised or assigned, as
        #: :meth:`settle_close` delivered it: ``day`` (the session it was
        #: exercised at), ``symbol``, ``event`` (``"exercise"`` or
        #: ``"assignment"``), ``contracts``, ``ticker``, ``shares`` received
        #: (negative: delivered), ``price`` (the strike) and ``cash`` received
        #: (negative: paid).
        self.deliveries: list[dict] = []

    # -- trading ----------------------------------------------------------

    def execute(self, engine: Engine, ticker: str, quantity: float) -> dict:
        """Trade ``quantity`` shares at the price the book actually gives.

        Positive buys, negative sells. Returns the fill.

        The price comes from sweeping the live book, so a large order pays
        worse prices because it consumed levels. There is no slippage
        coefficient anywhere on this path.

        A partial fill is reported as partial. Filling the remainder at the
        last level would invent liquidity that was not there, which makes a
        backtest profitable and a live strategy not.

        ``quantity`` is a finite real number, numpy scalars included. A
        string or a ``bool`` is refused with a :class:`ValidationError`
        (see :func:`shares`).
        """
        quantity = shares(quantity)
        if quantity == 0:
            raise ValidationError(
                f"quantity must be non-zero and finite, got {quantity}"
            )

        if (is_future_symbol(ticker) or is_option_symbol(ticker)) and ticker not in engine.tickers:
            # A listed future trades in its own book in the engine, and a
            # listed option with its dealer, whatever `book_live` says.
            return self._execute_in_book(engine, ticker, float(quantity), None)
        if getattr(engine, "book_live", False) and ticker not in _RATE_TICKERS:
            return self._execute_in_book(engine, ticker, float(quantity), None)
        if getattr(engine, "night_walked", False):
            # The engine refuses the same order on the book's path.
            raise OrderError(f"{ticker} does not trade at night: stocks trade from the next open")

        side: Literal["buy", "sell"] = "buy" if quantity > 0 else "sell"
        size = abs(float(quantity))
        cost = engine.book(ticker).sweep_cost(side, size)
        if cost is None or cost.filled <= 0:
            raise OrderError(f"the book for {ticker!r} could not fill {size:g} shares")

        size = min(size, cost.filled)
        filled = size if side == "buy" else -size
        price = cost.average_price
        notional = filled * price

        if self.max_leverage is not None:
            # Checked BEFORE anything is mutated. A limit enforced after the
            # position moved would leave the portfolio in a state it was not
            # allowed to reach, and unwinding it correctly is harder than not
            # entering it.
            projected = self._projected_leverage(engine, ticker, filled, price, notional)
            if projected > self.max_leverage:
                raise LeverageError(_leverage_refusal(projected, self.max_leverage))
        self._check_initial_margin(engine, ticker, filled, price)

        position = self.positions.setdefault(ticker, Position(ticker))
        self._apply(position, filled, price)
        self.cash -= notional
        self.commission(notional)

        flow = self._flow.setdefault(ticker, [0.0, 0.0])
        flow[0 if filled > 0 else 1] += size

        fill = {
            "ticker": ticker,
            "quantity": filled,
            "price": price,
            "worst_price": cost.worst_price,
            "notional": notional,
            "requested": float(quantity),
            "partial": size < abs(quantity),
            "day": self._stamp[0],
            "step": self._stamp[1],
            "tick": self._stamp[2],
        }
        self.fills.append(fill)
        return fill

    def submit_limit(self, engine: Engine, ticker: str, quantity: float,
                     price: float) -> dict:
        """Send a limit order to the engine's book. Returns the engine's report.

        What the book holds at ``price`` or better fills at once and is
        applied here. The rest waits: in the book's queue, behind the depth
        already at its price, with ``book_resting`` on; outside it, to fill
        in full at ``price`` when a print reaches it, with it off. Either
        way its later fills reach this portfolio through :meth:`sync`.

        The leverage limit is checked against the whole order filling at
        its limit, before anything is sent, because a resting order that
        fills during a session cannot be refused then.

        The part that fills at once is recorded in :attr:`fills` as one
        fill, the way :meth:`execute` records a market order, with the
        engine's ``order_id``, ``liquidity="taker"`` and ``limit=True``. The
        part that waits is recorded fill by fill as :meth:`sync` collects
        it. So an agent's own ``obs.portfolio.fills``, :meth:`fills_table`
        and the scorecard's impact see every share a limit order traded.
        """
        quantity = shares(quantity)
        if quantity == 0:
            raise ValidationError(
                f"quantity must be non-zero and finite, got {quantity}")
        if not (price > 0) or price != price:
            raise ValidationError(f"price must be finite and positive, got {price}")
        if ticker in _RATE_TICKERS:
            raise ValidationError(
                f"{ticker} is a simulated rate index, which the engine's book "
                "does not hold: a limit order cannot wait on it. Trade it with "
                "execute().")
        return self._execute_in_book(engine, ticker, float(quantity), float(price),
                                     report=True)

    def cancel(self, engine: Engine, *, ticker: str | None = None,
               order_id: str | None = None) -> int:
        """Cancel this portfolio's waiting orders: one by id, every one on a
        ticker, or all of them. Returns how many were cancelled."""
        count = 0
        for order in engine.open_orders(self.owner):
            if order_id is not None and order["order_id"] != order_id:
                continue
            if ticker is not None and order["ticker"] != ticker:
                continue
            count += bool(engine.cancel(order["order_id"], agent=self.owner))
        return count

    def open_orders(self, engine: Engine) -> list[dict]:
        """This portfolio's waiting orders, in arrival order."""
        return engine.open_orders(self.owner)

    def sync(self, engine: Engine) -> list[dict]:
        """Apply every fill the engine holds for this portfolio.

        A resting or waiting order fills during a session, when the
        portfolio is not being called, so the engine keeps the fills until
        they are collected. A harness calls this after each session. It is
        a no-op, and asks the engine nothing, for a portfolio that has
        never sent an order to the book. Returns the fills applied.
        """
        if not self._in_book:
            return []
        return self._drain(engine)

    def _drain(self, engine: Engine, skip_order: str | None = None) -> list[dict]:
        """Collect this portfolio's fills and apply them.

        Each is recorded in :attr:`fills` as it happened, except those of
        ``skip_order``, the order :meth:`execute` is reporting as one fill.
        """
        taken = engine.take_fills(self.owner)
        for f in taken:
            signed = f["quantity"] if f["side"] == "buy" else -f["quantity"]
            multiplier = 1.0
            if f["ticker"] not in engine.tickers and is_option_symbol(f["ticker"]):
                multiplier = self._apply_option(engine, f["ticker"], signed, f["price"])
            elif f["ticker"] in engine.tickers or not is_future_symbol(f["ticker"]):
                position = self.positions.setdefault(f["ticker"], Position(f["ticker"]))
                self._apply(position, signed, f["price"])
                self.cash -= signed * f["price"]
            else:
                multiplier = self._apply_future(engine, f["ticker"], signed, f["price"])
            self.commission(signed * f["price"] * multiplier)
            if f["order_id"] == skip_order and f["liquidity"] == "taker":
                continue
            self.fills.append({
                "ticker": f["ticker"],
                "quantity": signed,
                "price": f["price"],
                "worst_price": f["price"],
                "notional": signed * f["price"] * multiplier,
                "requested": signed,
                "partial": False,
                "day": int(f["day"]),
                "step": self._stamp[1],
                "tick": int(f["tick"]),
                "order_id": f["order_id"],
                "liquidity": f["liquidity"],
                "counterparty": f["counterparty"],
            })
        return taken

    def _execute_in_book(self, engine: Engine, ticker: str, quantity: float,
                         limit: float | None, report: bool = False,
                         liquidation: bool = False) -> dict:
        """:meth:`execute` and :meth:`submit_limit` against the engine's book.

        Priced first off the book as it stands, read-only, so an order the
        book cannot fill at all, or that would break the leverage limit, is
        refused before anything is sent: the same order of checks the
        snapshot path makes. A ``liquidation`` (:meth:`settle_open`) skips
        the leverage limit: it takes risk off an account the limit may
        already see as over it, or as insolvent.
        """
        side: Literal["buy", "sell"] = "buy" if quantity > 0 else "sell"
        size = abs(quantity)
        if limit is None:
            cost = engine.book(ticker).sweep_cost(side, size)
            if cost is None or cost.filled <= 0:
                raise OrderError(
                    f"the book for {ticker!r} could not fill {size:g} shares")
            price = cost.average_price
            expected = min(size, cost.filled)
        else:
            # Checked as though it all filled at its limit: a resting order
            # that fills during a session cannot be refused then.
            price = limit
            expected = size
        if self.max_leverage is not None and not liquidation:
            filled = expected if side == "buy" else -expected
            if is_future_symbol(ticker) and ticker not in engine.tickers:
                projected = self._projected_futures_leverage(engine, ticker, filled, price)
            elif is_option_symbol(ticker) and ticker not in engine.tickers:
                projected = self._projected_options_leverage(engine, ticker, filled, price)
            else:
                projected = self._projected_leverage(engine, ticker, filled, price,
                                                     filled * price)
            if projected > self.max_leverage:
                raise LeverageError(_leverage_refusal(projected, self.max_leverage))
        if not liquidation:
            self._check_initial_margin(engine, ticker, expected if side == "buy" else -expected, price)
        # A future's or an option's notional is its price times its multiplier.
        multiplier = (float(engine.quote(ticker)["multiplier"])
                      if (is_future_symbol(ticker) or is_option_symbol(ticker))
                      and ticker not in engine.tickers else 1.0)
        out = engine.submit(self.owner, ticker, quantity, limit_price=limit)
        self._in_book = True
        self._drain(engine, skip_order=out["order_id"])
        if report:
            if out["filled"] > 0:
                # The part of a limit order that filled at once, as one
                # fill. `_drain` skipped these taker fills so they would not
                # be counted twice, and for a market order the block below
                # records them; a limit order returned here before it did.
                signed = out["filled"] if side == "buy" else -out["filled"]
                self.fills.append({
                    "ticker": ticker,
                    "quantity": signed,
                    "price": out["average_price"],
                    "worst_price": out["worst_price"],
                    "notional": multiplier * ordered_sum(
                        (f["quantity"] if side == "buy" else -f["quantity"])
                        * f["price"] for f in out["fills"]),
                    "requested": quantity,
                    "partial": out["filled"] < size,
                    "day": self._stamp[0],
                    "step": self._stamp[1],
                    "tick": self._stamp[2],
                    "order_id": out["order_id"],
                    "liquidity": "taker",
                    "limit": True,
                })
            return out
        if out["filled"] <= 0:
            # The preview filled and the book did not: the only difference
            # between them is this portfolio's own resting orders, which an
            # order never trades against.
            raise OrderError(
                f"the book for {ticker!r} could not fill {size:g} shares "
                f"against anyone but this portfolio's own orders")
        filled = out["filled"] if side == "buy" else -out["filled"]
        fill = {
            "ticker": ticker,
            "quantity": filled,
            "price": out["average_price"],
            "worst_price": out["worst_price"],
            "notional": multiplier * ordered_sum(
                (f["quantity"] if side == "buy" else -f["quantity"])
                * f["price"] for f in out["fills"]),
            "requested": quantity,
            "partial": out["filled"] < size,
            "day": self._stamp[0],
            "step": self._stamp[1],
            "tick": self._stamp[2],
        }
        self.fills.append(fill)
        return fill

    @staticmethod
    def _apply(position: Position, filled: float, price: float) -> None:
        """Update a position, realising P&L only on the part that closes.

        Average-cost basis. The branch that matters is a trade crossing through
        zero: selling more than you hold flips you short, and only the part
        that actually closed realises P&L. Booking the whole trade as a close
        would report profit on shares that were never held, and it would look
        plausible, because the number would still be finite and the direction
        still right.
        """
        existing = position.quantity

        if existing == 0 or (existing > 0) == (filled > 0):
            total = existing + filled
            if total != 0:
                position.avg_cost = (
                    position.avg_cost * existing + price * filled
                ) / total
            position.quantity = total
            return

        closing = min(abs(filled), abs(existing))
        direction = 1.0 if existing > 0 else -1.0
        position.realised += (price - position.avg_cost) * closing * direction

        remaining = existing + filled
        position.quantity = remaining
        if remaining == 0:
            position.avg_cost = 0.0
        elif (remaining > 0) != (existing > 0):
            # Crossed through zero: the new side begins at this price, not at
            # a cost basis inherited from the side that just closed.
            position.avg_cost = price

    def _projected_leverage(self, engine: Engine, ticker: str, filled: float,
                            price: float, notional: float) -> float:
        """Leverage this trade would produce, without performing it."""
        prices = self.marks(engine)
        gross = 0.0
        for held in self.positions.values():
            quantity = held.quantity + (filled if held.ticker == ticker else 0.0)
            gross += abs(quantity) * prices.get(held.ticker, held.avg_cost)
        if ticker not in self.positions:
            gross += abs(filled) * price
        equity = (self.cash - notional) + ordered_sum(
            (held.quantity + (filled if held.ticker == ticker else 0.0))
            * prices.get(held.ticker, held.avg_cost)
            for held in self.positions.values()
        )
        if ticker not in self.positions:
            equity += filled * price
        if self.futures or self.options:
            # The futures and options held count as gross_exposure and
            # net_worth count them, so a stock order after them meets the
            # same limit as a futures or option order after the stock.
            gross += (ordered_sum(f.notional(self._future_price(engine, f))
                                  for f in self.futures.values())
                      + self._options_exposure(engine))
            equity += self.futures_value(engine) + self.options_value(engine)
        # Non-positive equity means insolvent, not "infinitely levered".
        # Reporting infinity makes the comparison behave and the message read
        # correctly rather than dividing by zero.
        return float("inf") if equity <= 0 else gross / equity

    def gross_exposure(self, engine: Engine) -> float:
        """Absolute market value across every position, longs and shorts alike.

        It is absolute because a long and a short of equal size are two
        positions with two risks. Netting them would report a hedged trader
        and a reckless one as identical.
        """
        prices = self.marks(engine)
        stocks = ordered_sum(
            abs(p.quantity) * prices[p.ticker]
            for p in self.positions.values()
            if p.ticker in prices
        )
        if not self.futures and not self.options:
            return stocks
        # A future counts at its notional, as a broker's leverage limit does,
        # and an option at its delta-notional.
        return (stocks
                + ordered_sum(f.notional(self._future_price(engine, f))
                              for f in self.futures.values())
                + self._options_exposure(engine))

    def leverage(self, engine: Engine) -> float:
        """Gross exposure as a multiple of net worth."""
        equity = self.net_worth(engine)
        return float("inf") if equity <= 0 else self.gross_exposure(engine) / equity

    # -- valuation --------------------------------------------------------

    def quantity_of(self, ticker: str) -> float:
        """Shares held in ``ticker``, signed, or 0.0 with no position.

        :meth:`Observation.position <tradefloor.harness.Observation.position>`
        reads this, and so does the sandbox's
        :class:`~tradefloor.sandbox.PortfolioView`.
        """
        held = self.positions.get(ticker)
        if held is None and ticker in self.futures:
            return self.futures[ticker].quantity
        if held is None and ticker in self.options:
            return self.options[ticker].quantity
        return held.quantity if held else 0.0

    def marks(self, engine: Engine) -> dict[str, float]:
        """Current price per ticker, from the engine."""
        values = struct.unpack("<%dd" % len(engine.tickers), engine.prices())
        return dict(zip(engine.tickers, values))

    def market_value(self, engine: Engine) -> float:
        prices = self.marks(engine)
        return ordered_sum(
            p.market_value(prices[p.ticker])
            for p in self.positions.values()
            if p.ticker in prices
        )

    def net_worth(self, engine: Engine) -> float:
        """Cash plus the marked value of every position, and each futures
        position's value over its mark at the contract's price now."""
        if not self.futures and not self.options:
            return self.cash + self.market_value(engine)
        return (self.cash + self.market_value(engine) + self.futures_value(engine)
                + self.options_value(engine))

    # -- futures ----------------------------------------------------------

    def _future_price(self, engine: Engine, position: FuturesPosition) -> float:
        """A held contract's price now: its quote's, or its mark once it is
        no longer listed (the next hook settles it)."""
        try:
            return float(engine.quote(position.symbol)["price"])
        except ValidationError:
            return position.mark

    def futures_value(self, engine: Engine) -> float:
        """The futures positions' value over their marks, dollars."""
        return ordered_sum(f.value(self._future_price(engine, f)) for f in self.futures.values())

    def _apply_future(self, engine: Engine, symbol: str, filled: float, price: float) -> float:
        """A fill of ``filled`` contracts at ``price``. The trade's distance
        from the position's mark is paid in cash at once, so the position
        stays held at its mark. Returns the contract's multiplier."""
        held = self.futures.get(symbol)
        if held is None:
            quote = engine.quote(symbol)
            mark = quote["mark"] if quote["mark"] is not None else price
            held = self.futures[symbol] = FuturesPosition(symbol, quote["multiplier"], mark)
        cash = filled * held.multiplier * (held.mark - price)
        self.cash += cash
        held.variation += cash
        held.quantity += filled
        if held.quantity == 0:
            del self.futures[symbol]
        return held.multiplier

    def _projected_futures_leverage(self, engine: Engine, symbol: str, filled: float,
                                    price: float) -> float:
        """Leverage a futures trade would produce: its notional joins the
        gross exposure, and no cash moves."""
        equity = self.net_worth(engine)
        held = self.futures.get(symbol)
        multiplier = held.multiplier if held else engine.quote(symbol)["multiplier"]
        before = held.quantity if held else 0.0
        gross = (self.gross_exposure(engine) - abs(before) * multiplier * price
                 + abs(before + filled) * multiplier * price)
        return float("inf") if equity <= 0 else gross / equity

    def margin_requirement(self, engine: Engine, *, maintenance: bool = False) -> float:
        """The initial (or maintenance) margin the futures and option
        positions ask, dollars: each future's margin as the last close set
        it, times the contracts held, plus the option positions' scan
        (:meth:`Engine.option_margin`), which nets offsetting options, plus
        the stock's own scan (:meth:`Engine.stock_margin`) on the shares an
        exercise or an assignment delivered in a name whose options it no
        longer holds (:meth:`_delivered_stock`). 0.0 on a model without
        margin (``margin_scan_coverage``)."""
        key = "maintenance_margin" if maintenance else "initial_margin"
        total = 0.0
        for f in self.futures.values():
            try:
                per = engine.quote(f.symbol)[key]
            except ValidationError:
                per = None
            total += abs(f.quantity) * (per or 0.0)
        names: set[str] = set()
        if self.options:
            held = [(o.symbol, o.quantity) for o in self.options.values()]
            # The stock in a name whose options are held, so a covered call
            # or a protective put margins net.
            names = {_option_root(o.symbol) for o in self.options.values()
                     if is_name_option(o.symbol)}
            held += [(t, p.quantity) for t, p in self.positions.items()
                     if t in names and p.quantity]
            scan = engine.option_margin(held)
            if scan is not None:
                total += scan / 1.1 if maintenance else scan
        delivered = self._delivered_stock({t: p.quantity for t, p in self.positions.items()}, names)
        if delivered:
            scan = engine.stock_margin(delivered)
            if scan is not None:
                total += scan / 1.1 if maintenance else scan
        return total

    def _delivered_stock(self, stocks: dict[str, float], names: set[str]) -> list[tuple[str, float]]:
        """The stock in ``stocks`` (ticker to signed shares) that the scan
        margins on its own: the shares held in a name an exercise or an
        assignment delivered (:attr:`deliveries`) and outside ``names``, the
        names whose options are held, which the option scan takes as cover.
        An expiry's assignment can leave an account many times its equity in
        stock after its last option settles, and this keeps that stock
        margined. Stock in a name the account never took delivery in asks
        nothing."""
        if not self.deliveries:
            return []
        delivered = {d["ticker"] for d in self.deliveries}
        return [(t, q) for t, q in sorted(stocks.items()) if q and t in delivered and t not in names]

    def _initial_margin_with(self, engine: Engine, symbol: str, filled: float) -> float:
        """:meth:`margin_requirement`'s initial requirement with ``filled``
        more of ``symbol`` held, without trading it."""
        futures = {s: f.quantity for s, f in self.futures.items()}
        options = {s: o.quantity for s, o in self.options.items()}
        stocks = {t: p.quantity for t, p in self.positions.items()}
        if is_future_symbol(symbol) and symbol not in engine.tickers:
            futures[symbol] = futures.get(symbol, 0.0) + filled
        elif is_option_symbol(symbol) and symbol not in engine.tickers:
            options[symbol] = options.get(symbol, 0.0) + filled
        else:
            stocks[symbol] = stocks.get(symbol, 0.0) + filled
        total = 0.0
        for s, q in futures.items():
            try:
                per = engine.quote(s)["initial_margin"]
            except ValidationError:
                per = None
            total += abs(q) * (per or 0.0)
        held = [(s, q) for s, q in options.items() if q]
        names: set[str] = set()
        if held:
            names = {_option_root(s) for s, _ in held if is_name_option(s)}
            held += [(t, q) for t, q in stocks.items() if t in names and q]
            scan = engine.option_margin(held)
            if scan is not None:
                total += scan
        delivered = self._delivered_stock(stocks, names)
        if delivered:
            scan = engine.stock_margin(delivered)
            if scan is not None:
                total += scan
        return total

    def _check_initial_margin(self, engine: Engine, symbol: str, filled: float, price: float) -> None:
        """Refuse an order that leaves the account's equity under the initial
        margin it would then ask (``margin_pretrade_check``): FINRA Rule
        4210(b), margin deposited for a new commitment at Regulation T's
        initial amounts (12 CFR 220.4(c)), checked before the order goes.
        Equity counts the order's distance from the marks, which leaves the
        account at once. An order that asks no more than the account already
        owes, which takes risk off, is never refused, nor is a liquidation.
        Nothing on a model with the switch off, or for an account that holds
        no contract and orders none."""
        if not getattr(engine.model, "margin_pretrade_check", 0.0):
            return
        contract = (is_future_symbol(symbol) or is_option_symbol(symbol)) and symbol not in engine.tickers
        if not (contract or self.futures or self.options):
            return
        before = self.margin_requirement(engine)
        after = self._initial_margin_with(engine, symbol, filled)
        if after <= before:
            return
        if contract:
            q = engine.quote(symbol)
            mark = q["mid"] if is_option_symbol(symbol) else q["price"]
            cost = filled * float(q["multiplier"]) * (price - mark)
        else:
            cost = filled * (price - self.marks(engine)[symbol])
        equity = self.net_worth(engine) - cost
        if equity < after:
            raise MarginError(
                f"{symbol} {filled:+g}: the account's equity after the order, {equity:,.0f}, would be under "
                f"the initial margin it asks, {after:,.0f} (margin_pretrade_check)")

    def margin(self, engine: Engine) -> dict[str, Any]:
        """The account's margin now, a dict: ``initial`` and ``maintenance``,
        the requirements the futures, the options and the delivered stock
        held ask (:meth:`margin_requirement`), dollars; ``equity``, the net worth they
        are measured against; ``excess``, equity less the initial
        requirement, the room left before a close could call; and ``call``,
        the margin call the last close made and the next open decides
        (``day``, ``equity``, ``maintenance``, ``initial``), or None. The
        calls already decided are in :attr:`margin_calls`.

        Every figure is 0.0 for an account without futures, options or
        delivered stock (:meth:`_delivered_stock`), which asks the engine
        nothing new: ``equity`` is then its net worth."""
        equity = self.net_worth(engine)
        initial = self.margin_requirement(engine)
        maintenance = self.margin_requirement(engine, maintenance=True)
        call = self._margin_call
        return {"initial": initial, "maintenance": maintenance,
                "equity": equity, "excess": equity - initial,
                "call": None if call is None else
                {k: call[k] for k in ("day", "equity", "maintenance", "initial")}}

    # -- options -----------------------------------------------------------

    def _option_price(self, engine: Engine, position: OptionPosition) -> float:
        """A held option's value a contract now: its dealer's mid, or its
        settlement once it has settled and before the next hook pays it."""
        try:
            return float(engine.quote(position.symbol)["mid"])
        except ValidationError:
            pass
        for s in engine.settlements(_option_expiry(position.symbol)):
            if s["symbol"] == position.symbol:
                return float(s["value"])
        return 0.0

    def options_value(self, engine: Engine) -> float:
        """The option positions at their dealer's mids, dollars."""
        return ordered_sum(o.value(self._option_price(engine, o)) for o in self.options.values())

    def _options_exposure(self, engine: Engine) -> float:
        """The option positions' delta-notional: contracts times the
        multiplier times the absolute delta times the index."""
        total = 0.0
        for o in self.options.values():
            try:
                q = engine.quote(o.symbol)
            except ValidationError:
                continue
            total += abs(o.quantity) * o.multiplier * abs(q["delta"]) * q["index"]
        return total

    def _apply_option(self, engine: Engine, symbol: str, filled: float, price: float) -> float:
        """A fill of ``filled`` contracts at ``price``: the premium moves
        cash at once. Returns the contract's multiplier."""
        held = self.options.get(symbol)
        if held is None:
            held = self.options[symbol] = OptionPosition(symbol, engine.quote(symbol)["multiplier"])
        self.cash -= filled * held.multiplier * price
        existing = held.quantity
        if existing == 0 or (existing > 0) == (filled > 0):
            total = existing + filled
            held.cost = (held.cost * existing + price * filled) / total if total else 0.0
            held.quantity = total
        else:
            closing = min(abs(filled), abs(existing))
            direction = 1.0 if existing > 0 else -1.0
            held.realised += (price - held.cost) * closing * direction * held.multiplier
            held.quantity = existing + filled
            if held.quantity != 0 and (held.quantity > 0) != (existing > 0):
                held.cost = price
        if held.quantity == 0:
            del self.options[symbol]
        return held.multiplier

    def _projected_options_leverage(self, engine: Engine, symbol: str, filled: float,
                                    price: float) -> float:
        """Leverage an option trade would produce: the premium leaves cash
        for the position, so equity moves only by the spread, and the
        position's delta-notional joins the gross exposure."""
        equity = self.net_worth(engine)
        q = engine.quote(symbol)
        held = self.options.get(symbol)
        before = held.quantity if held else 0.0
        per = q["multiplier"] * abs(q["delta"]) * q["index"]
        gross = self.gross_exposure(engine) - abs(before) * per + abs(before + filled) * per
        equity -= filled * q["multiplier"] * (price - q["mid"])
        return float("inf") if equity <= 0 else gross / equity

    def exercise(self, engine: Engine, symbol: str, quantity: float) -> float:
        """Exercise ``quantity`` contracts of a single-name option this
        portfolio holds long, at the session's close, on a model that lists
        them (``options_names_listed``). Returns the contracts instructed for the
        close so far.

        The instruction waits in the engine (``Engine.exercise``) until the
        close, which exercises it up to the long position held then; the
        shares and the cash move at :meth:`settle_close`. Refused with a
        :class:`ValidationError` for a quantity that is not a positive
        number, and with an :class:`OrderError` for more than the position
        held, for an index option (European) and for a symbol not listed.
        """
        quantity = shares(quantity, what="an exercise's quantity",
                          expected="a number of contracts")
        if not quantity > 0:
            raise ValidationError(
                f"an exercise needs a positive, finite number of contracts, got {quantity}")
        held = self.options.get(symbol)
        if held is None or held.quantity < quantity - 1e-9:
            raise OrderError(
                f"this portfolio holds {held.quantity if held else 0.0:g} contracts "
                f"of {symbol} long and cannot exercise {quantity:g}")
        return float(engine.exercise(self.owner, symbol, quantity))

    def _close_option(self, held: OptionPosition, filled: float, price: float) -> None:
        """Close ``filled`` contracts of ``held`` at ``price`` a contract,
        realising its premium on what closes, with no cash: an exercise or an
        assignment closes the option at no premium, the strike moving the
        cash."""
        existing = held.quantity
        closing = min(abs(filled), abs(existing))
        direction = 1.0 if existing > 0 else -1.0
        held.realised += (price - held.cost) * closing * direction * held.multiplier
        held.quantity = existing + filled
        if abs(held.quantity) < 1e-12:
            held.quantity = 0.0
        if held.quantity == 0:
            self.options.pop(held.symbol, None)

    def _deliver(self, engine: Engine, session: int) -> None:
        """The single-name options' exercises and assignments at the close
        of ``session``: each closes its contracts and moves
        its shares into or out of the name's stock position at the strike,
        and its cash; a delisted name's options are paid in cash; and every
        name option expiring at that close and still held closes at nothing,
        having finished out of the money.

        Shares delivered this way are holdings like any other, valued at the
        name's price and traded by the next order like any other, but they
        are not trades: they reach :attr:`deliveries`, not :attr:`fills`,
        and move no price."""
        rows = [r for r in engine.settlements(session)
                if r.get("agent") == self.owner and is_name_option(r["symbol"])]
        for r in rows:
            symbol = r["symbol"]
            held = self.options.get(symbol)
            if r["event"] in ("exercise", "assignment"):
                contracts = float(r["quantity"])
                if held is not None:
                    self._close_option(held, -contracts if r["event"] == "exercise"
                                       else contracts, 0.0)
                ticker = r["root"]
                moved = float(r["shares"])
                strike = abs(float(r["cash"]) / moved) if moved else 0.0
                position = self.positions.setdefault(ticker, Position(ticker))
                self._apply(position, moved, strike)
                self.cash += float(r["cash"])
                self.deliveries.append({
                    "day": session, "symbol": symbol, "event": r["event"],
                    "contracts": contracts, "ticker": ticker, "shares": moved,
                    "price": strike, "cash": float(r["cash"])})
            elif r["event"] == "settlement" and held is not None:
                # A delisted name's options, paid at their intrinsic value.
                self.cash += float(r["cash"])
                self.settled.append({"day": session, "symbol": symbol,
                                     "quantity": held.quantity,
                                     "price": float(r["value"]), "cash": float(r["cash"])})
                self._close_option(held, -held.quantity, float(r["value"]))
        for symbol in [s for s, o in self.options.items()
                       if is_name_option(s) and _option_expiry(s) <= session]:
            held = self.options[symbol]
            self.settled.append({"day": session, "symbol": symbol,
                                 "quantity": held.quantity, "price": 0.0, "cash": 0.0})
            self._close_option(held, -held.quantity, 0.0)

    def _settle_options(self, engine: Engine, day: int) -> None:
        """Pay out every held index option whose expiry has settled, at its
        settlement value, and close it. A single-name option settles in
        shares at its close instead (:meth:`_deliver`)."""
        for symbol in [s for s, o in self.options.items()
                       if not is_name_option(s) and _option_expiry(s) <= day]:
            values = {s["symbol"]: s["value"] for s in engine.settlements(_option_expiry(symbol))}
            if symbol not in values:
                continue
            held = self.options.pop(symbol)
            cash = held.quantity * held.multiplier * values[symbol]
            self.cash += cash
            self.settled.append({"day": day, "symbol": symbol, "quantity": held.quantity,
                                 "price": values[symbol], "cash": cash})

    def _settle_expired(self, engine: Engine, day: int) -> None:
        """Pay out every held contract that has settled, its last variation
        margin to the settlement price, and close it."""
        if not self.futures:
            return
        # Each held contract's settlement is read at its own expiry session
        # (the `Fnnnn` of its symbol) and after, not over the whole history:
        # with the index options listed every expiry adds some 700 rows, and
        # reading them all at each open and close made a long traded run
        # quadratic in its length. The rows found are the same.
        values = {}
        for symbol in self.futures:
            for session in range(_future_expiry(symbol), day + 1):
                hit = [s["value"] for s in engine.settlements(session) if s["symbol"] == symbol]
                if hit:
                    values[symbol] = hit[0]
                    break
        for symbol, value in values.items():
            held = self.futures.pop(symbol)
            cash = held.quantity * held.multiplier * (value - held.mark)
            self.cash += cash
            held.variation += cash
            self.settled.append({"day": day, "symbol": symbol, "quantity": held.quantity,
                                 "price": value, "cash": cash})

    def settle_open(self, engine: Engine) -> None:
        """At an open, after the engine's: settle the contracts that expired
        at it, then decide the last close's margin call. A call is met when
        the account's equity is back at or above the initial requirement and,
        under ``margin_deficit_liquidates``, the close that made it did not
        leave the account below zero; otherwise every contract held is closed
        at the market through its book, and so is the stock in each name
        whose options it held or that an exercise or an assignment delivered
        shares in. With ``margin_liquidation_worked`` each sale is sent again
        for what is left while the book still takes some. A no-op, asking the
        engine nothing, for a portfolio with no futures, no options and no
        call open. The harnesses call it after the open."""
        if not self.futures and not self.options and self._margin_call is None:
            return
        day = int(engine.day_count)
        self._settle_expired(engine, day)
        if self.options:
            self._settle_options(engine, day)
        call, self._margin_call = self._margin_call, None
        if call is None:
            return
        call["met"] = not call.get("deficit") and self.net_worth(engine) >= self.margin_requirement(engine)
        if call["met"]:
            return
        held = [(s, f.quantity) for s, f in self.futures.items()]
        held += [(s, o.quantity) for s, o in self.options.items()]
        worked = getattr(engine.model, "margin_liquidation_worked", 0.0)
        for symbol, quantity in held:
            filled = 0.0
            try:
                filled = self._execute_in_book(engine, symbol, -quantity, None,
                                               liquidation=True)["quantity"]
            except OrderError:
                pass
            # Worked as a broker works a market order
            # (``margin_liquidation_worked``): what is left is sent again
            # while the book, quoting afresh, still takes some of it.
            for _ in range(LIQUIDATION_ORDERS if worked else 0):
                left = -quantity - filled
                if abs(left) <= 1e-9:
                    break
                try:
                    more = self._execute_in_book(engine, symbol, left, None,
                                                 liquidation=True)["quantity"]
                except OrderError:
                    break
                if not more:
                    break
                filled += more
            self.liquidations.append({"day": day, "symbol": symbol, "quantity": -quantity,
                                      "filled": filled})
        # The stock in each name whose options the account held, or that an
        # exercise or an assignment delivered shares in, goes with them, as a
        # broker's liquidation takes the whole position: an assignment can
        # hand an account several times its equity in stock. Shares in other
        # names are left.
        names = {_option_root(s) for s, _ in held if is_name_option(s)}
        names |= {d["ticker"] for d in self.deliveries}
        for ticker in sorted(names):
            position = self.positions.get(ticker)
            if position is None or not position.quantity:
                continue
            quantity = position.quantity
            filled = 0.0
            try:
                filled = self.execute(engine, ticker, -quantity)["quantity"]
            except OrderError:
                pass
            self.liquidations.append({"day": day, "symbol": ticker, "quantity": -quantity,
                                      "filled": filled})

    def settle_close(self, engine: Engine) -> None:
        """At a close, after the engine's: each futures position's variation
        margin to its new settlement mark, the contracts that settle at this
        close paid out, the single-name options exercised and assigned at it
        delivered (:meth:`_deliver`), and a margin call when the account's
        equity is under the maintenance requirement, the delivered stock's
        own scan counted (:meth:`margin_requirement`), so the call comes at
        the close the shares arrive even when the assignment settled the
        last option. A no-op, asking the engine nothing, for a portfolio with
        no futures, no options and no delivered stock. The harnesses call it
        after the close."""
        if not self.futures and not self.options and not self._holds_delivered():
            return
        day = int(engine.day_count)
        for held in self.futures.values():
            try:
                mark = engine.quote(held.symbol)["mark"]
            except ValidationError:
                continue
            if mark is None:
                continue
            cash = held.quantity * held.multiplier * (mark - held.mark)
            self.cash += cash
            held.variation += cash
            held.mark = float(mark)
        self._settle_expired(engine, day)
        if any(is_name_option(s) for s in self.options):
            # The close just made is session `day - 1`: the day count moved
            # on at it.
            self._deliver(engine, day - 1)
        if not self.futures and not self.options and not self._holds_delivered():
            return
        maintenance = self.margin_requirement(engine, maintenance=True)
        equity = self.net_worth(engine)
        if maintenance > 0 and equity < maintenance:
            self._margin_call = {"day": day, "equity": equity, "maintenance": maintenance,
                                 "initial": self.margin_requirement(engine), "met": None}
            # ``margin_deficit_liquidates``: a call made on an account in
            # deficit is one no recovery meets (17 CFR 1.22(c): the broker
            # carries the deficit from this close).
            if equity < 0 and getattr(engine.model, "margin_deficit_liquidates", 0.0):
                self._margin_call["deficit"] = True
            self.margin_calls.append(self._margin_call)

    def _holds_delivered(self) -> bool:
        """Whether the account holds stock in a name an exercise or an
        assignment delivered."""
        return bool(self._delivered_stock({t: p.quantity for t, p in self.positions.items()}, set()))

    def pnl(self, engine: Engine) -> float:
        """Total profit and loss against starting cash."""
        return self.net_worth(engine) - self.starting_cash

    def unrealised(self, engine: Engine) -> float:
        prices = self.marks(engine)
        return ordered_sum(
            p.unrealised(prices[p.ticker])
            for p in self.positions.values()
            if p.ticker in prices
        )

    def realised(self) -> float:
        return ordered_sum(p.realised for p in self.positions.values())

    # -- cash -------------------------------------------------------------

    def accrue(self, engine: Engine) -> float:
        """Book one trading day's interest on cash.

        ``cash * policy_rate / 252``, at the policy rate in force now
        (``engine.macro_fields["federal_funds_rate"]``), added to cash and to
        :attr:`interest`. Returns the amount.

        A positive balance earns it only with ``cash_interest`` on, and earns
        nothing otherwise. A negative balance, which is borrowing to hold
        more than the account is worth, is charged it while
        ``margin_interest`` is on, which is the default, whatever
        ``cash_interest`` says. That is cheaper than any broker lends, so a
        levered strategy's financing cost here is a lower bound.

        Until 0.8.5 nothing charged borrowing by default:
        :func:`tradefloor.evaluate`, :func:`tradefloor.rank` and
        :class:`tradefloor.World` all let a levered run borrow for free. On
        the 90 graded pt-v20 histories, 1.8 times the index beat the index
        by 2.33 points a year and was ahead in 64% of one-year windows that
        way, against 0.21 points and 57% with the policy rate charged.
        ``margin_interest=False`` restores free borrowing.

        Call it once per trading day. The harness calls it just before the
        close, so the day's interest is at the rate the day traded under and
        the close's macro step, which may move the rate, applies to the next
        day. Before ``cash_interest`` existed cash earned nothing. A
        portfolio holding cash through a rate shock gained nothing from the
        higher rate, and a 60/40 portfolio's bond sleeve was compared against
        cash that paid zero.
        """
        amount = 0.0
        if not ((self.cash >= 0 and not self.cash_interest)
                or (self.cash < 0 and not self.margin_interest)):
            rate = engine.macro_fields["federal_funds_rate"]
            amount = self.cash * rate / 252.0
            self.cash += amount
            self.interest += amount
        if self.borrow_bps:
            # After the interest, so the day's interest is on the balance
            # the day traded with, as it was before fees existed.
            self.borrow_fee(engine)
        return amount

    def commission(self, notional: float) -> float:
        """Charge the commission on one fill of signed ``notional``.

        ``|notional| * commission_bps / 10,000``, taken from cash and added
        to ``fees["commission"]``. Returns the amount; 0.0, with nothing
        touched, at the default rate of 0. The portfolio calls it on every
        fill it applies.
        """
        if not self.commission_bps:
            return 0.0
        fee = abs(notional) * self.commission_bps / 10_000.0
        self.cash -= fee
        self.fees["commission"] += fee
        return fee

    def borrow_fee(self, engine: Engine) -> float:
        """Charge one trading day's stock-borrow fee on the short positions.

        The short stock value at the engine's prices now, times
        ``borrow_bps / 10,000 / 252``, taken from cash and added to
        ``fees["borrow"]``. Returns the amount; 0.0, asking the engine
        nothing, with ``borrow_bps`` 0 or no short stock. :meth:`accrue`
        calls it once a day.
        """
        shorts = [p for p in self.positions.values() if p.quantity < 0]
        if not self.borrow_bps or not shorts:
            return 0.0
        prices = self.marks(engine)
        short_value = ordered_sum(-p.quantity * prices[p.ticker]
                                  for p in shorts if p.ticker in prices)
        fee = short_value * self.borrow_bps / 10_000.0 / 252.0
        self.cash -= fee
        self.fees["borrow"] += fee
        return fee

    def collect_dividends(self, engine: Engine) -> float:
        """Credit the dividends this session's open made payable.

        On a model that pays dividends (``dividend_payout_share``), a name
        going ex opens lower by the amount per share; a holder of record is
        owed ``quantity * amount`` and a short owes it in cash, as a stock
        loan makes the borrower pay the lender. With ``reinvest_dividends``
        (the default) a long position's dividend buys ``quantity * amount /
        open`` more shares of the paying name at the ex-date open, where the
        price already carries the drop, and its cost goes into
        ``avg_cost``; the purchase sends no flow to the market, as a plan's
        pooled purchase is a rounding error on the name's volume. Without
        it the long's dividend is credited as cash.

        Reinvestment is the default because a holder that buys once and keeps
        its dividends as cash holds less of the market every quarter, and
        with cash earning nothing any strategy that re-targets its net worth
        beats it by reinvesting them. On pt-v20 with dividends on (held-out
        seeds 201-230, ten years), the registered rate-news agent (R7b) beat
        such a holder by 0.25 to 0.29 points a year, ahead in 21 to 24 of
        30 histories; under the plan it trails by 0.48 to 0.49, ahead in 4
        or 5 (0.34 behind, 5 of 30, without dividends). The paired
        difference is the plan's +0.75 points; the market's own change is
        -0.15.

        Call it once per session, right after ``open_market`` and before
        trading; the harness, the gym, a World and the TCA path all do.
        Returns the dividends received, net of those paid on shorts, all of
        which are added to :attr:`dividends`; :attr:`cash` gains the part
        not reinvested. One entry per position goes to
        :attr:`distributions`, with ``reinvested`` the shares bought (0.0
        for cash). 0.0 on every model without dividends, where nothing is
        read. A second call on the same open credits nothing.
        """
        amounts = struct.unpack("<%dd" % len(engine.tickers),
                                engine.column("dividend"))
        if not any(amounts):
            return 0.0
        key = (id(engine), int(engine.day_count))
        if self._collected == key:
            return 0.0
        self._collected = key
        index = {t: i for i, t in enumerate(engine.tickers)}
        prices = None
        total = 0.0
        credited = 0.0
        for ticker, position in self.positions.items():
            i = index.get(ticker)
            if i is None or not position.quantity:
                continue
            amount = amounts[i]
            if amount == 0.0:
                continue
            quantity = position.quantity
            cash = quantity * amount
            total += cash
            shares = 0.0
            if self.reinvest_dividends and quantity > 0.0:
                if prices is None:
                    raw = engine.prices()
                    prices = struct.unpack("<%dd" % (len(raw) // 8), raw)
                price = prices[i]
                if price > 0.0:
                    shares = cash / price
                    held = quantity + shares
                    position.avg_cost = (position.avg_cost * quantity + cash) / held
                    position.quantity = held
            if shares == 0.0:
                credited += cash
            self.distributions.append({
                "day": int(engine.day_count), "ticker": ticker,
                "quantity": quantity, "amount": amount, "cash": cash,
                "reinvested": shares,
            })
        self.cash += credited
        self.dividends += total
        return total

    def distributions_table(self):
        """:attr:`distributions` as a list of dicts, oldest first."""
        return list(self.distributions)

    # -- impact -----------------------------------------------------------

    def pending_flow(self) -> dict[str, tuple[float, float]]:
        """Order flow accumulated since the last :meth:`clear_flow`.

        Feed this to the next ``run_session`` as ``fills``, or to the next
        single ``tick`` as ``order_flow``, so the market feels the trading
        once, on the minute after the fills. Then call :meth:`clear_flow`,
        or the flow is sent again with the next step's.
        """
        return {
            ticker: (buy, sell)
            for ticker, (buy, sell) in self._flow.items()
            if buy > 0 or sell > 0
        }

    def clear_flow(self) -> None:
        """Forget accumulated flow, once it has been applied to a tick."""
        self._flow.clear()

    def fills_table(self, tickers: list[str]):
        """The fill log as an Arrow stream, joinable to the tape.

        ``tickers`` is the roster, so fills carry an ``instrument_id`` index
        rather than a repeated string, and this table joins to ``bars`` and
        ``truth`` on that key.

        ``bars`` says where the price was, this says where you were filled,
        and the gap between them is your execution quality. Neither table can
        answer that alone.

        # Why there is a ``tick`` column as well as a ``step``

        ``bars``, ``truth`` and ``book`` are keyed on a within-day tick, and
        ``step`` is a global counter, so a fill at ``day=1, step=6`` under
        four steps a day looks wrong and joins to nothing. Recovering the tick
        needed ``steps_per_day`` and ``ticks_per_step``, which appear in no
        table, so the join was possible only for someone who still had the
        call that produced the data.

        ``tick`` is the number of ticks already run that day when the order
        crossed. Agents act at the start of a step and the session runs
        afterwards, so a fill at within-day step ``k`` carries
        ``k * ticks_per_step``: the index of the next tick to run. Joining on
        ``(day, tick, instrument_id)`` therefore lines a fill up with the bar
        it immediately preceded, which is the bar its impact shows up in.
        """
        index = {t: i for i, t in enumerate(tickers)}
        rows = [f for f in self.fills if f["ticker"] in index]
        return _core.fills_stream(
            [int(f.get("day", 0)) for f in rows],
            [int(f.get("step", 0)) for f in rows],
            [int(f.get("tick", 0)) for f in rows],
            [index[f["ticker"]] for f in rows],
            [f["quantity"] for f in rows],
            [f["price"] for f in rows],
            [f["worst_price"] for f in rows],
            [f["notional"] for f in rows],
        )

    def stamp(self, day: int, step: int, tick: int) -> None:
        """Tag subsequent fills with a day, a global step and a within-day tick.

        Called by the harness between steps. Without it every fill would sit
        at day zero and the fills table could not be joined to anything on
        time, which is most of what it is for.

        ``tick`` is required. A default would put every fill at tick zero,
        and the table would join cleanly to the wrong bar with nothing to
        indicate it. Leaving it out raises a TypeError instead.
        See :meth:`fills_table` for what the value means.
        """
        self._stamp = (int(day), int(step), int(tick))

    def __repr__(self) -> str:
        held = {t: round(p.quantity, 2) for t, p in self.positions.items() if p.quantity}
        return f"Portfolio(cash={self.cash:,.2f}, positions={held})"
