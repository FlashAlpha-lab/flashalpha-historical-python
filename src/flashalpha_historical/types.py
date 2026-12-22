"""Typed response models for the FlashAlpha Historical SDK.

These are ``TypedDict`` aliases — at runtime each is a plain ``dict``. Existing
code that does ``result["field"]`` keeps working unchanged. Static type
checkers (mypy/pyright) and IDEs see the field shape and provide autocomplete.

The Historical API returns the same response shapes as the live API — the
only difference is that every analytics endpoint requires an ``at=`` parameter.
The types defined here mirror the live SDK exactly; if a typed shape changes
on the live side, change it here too.

Currently typed:
    - ``ExposureSummaryResponse`` (full payload of GET /v1/exposure/summary/{symbol})

All numeric fields that the API can leave ``null`` are typed
``Optional[float]`` / ``Optional[int]``. For historical responses, several
fields are documented as always-null/zero ("backtest_mode" gaps) — those are
typed as their nullable form so callers don't write code assuming a value.
"""

from typing import Any, Dict, List, Literal, Optional, TypedDict


# ─── ExposureSummary ─────────────────────────────────────────────────────────
#
# Typed model for ``GET /v1/exposure/summary/{symbol}?at=...``.
#
# Direction casing: /v1/exposure/summary/ and /v1/exposure/zero-dte/ both
# return lowercase "buy" / "sell". Docs and typed models use that casing
# consistently.


class DataAsOf(TypedDict, total=False):
    """When each upstream feed last delivered to the node that served the response.

    Present on every successful response. On this replay service every feed is
    ``None``: a replay node reads the archive and consumes no live feed. The object
    is still returned so the envelope has one shape across the live and historical
    services, and so a response cannot be mistaken for a live one.

    The vintage that matters here is :class:`ArchiveAsOf`, carried alongside it as
    ``archive_as_of``.
    """

    node: str
    equity_feed: Optional[str]
    equity_options_feed: Optional[str]
    index_feed: Optional[str]
    index_options_feed: Optional[str]
    futures_feed: Optional[str]
    futures_options_feed: Optional[str]
    flow_feed: Optional[str]
    oi_feed: Optional[str]
    macro_feed: Optional[str]


class ArchiveAsOf(TypedDict, total=False):
    """The vintage of the archive rows actually replayed for the timestamp requested.

    Same shape as :class:`DataAsOf` - the key order is a contract shared with the live
    service - but the values describe stored rows rather than live feeds. A field is
    ``None`` when the response did not read that class of data.

    This is what makes an archive gap detectable. Request a moment with no row and the
    query returns the most recent earlier row; nothing else in the response
    distinguishes the two. Point-in-time work should read this and drop or flag
    observations whose inputs precede the requested instant by more than the study
    tolerates.

    ``oi_feed`` trailing by a session is correct rather than a gap: settled open
    interest is published once per session, so the newest figure that existed at any
    intraday moment is the prior close.
    """

    node: str
    equity_feed: Optional[str]
    equity_options_feed: Optional[str]
    index_feed: Optional[str]
    index_options_feed: Optional[str]
    futures_feed: Optional[str]
    futures_options_feed: Optional[str]
    flow_feed: Optional[str]
    oi_feed: Optional[str]
    macro_feed: Optional[str]


class ExposureSummaryExposures(TypedDict, total=False):
    # Field-level Optional matches C#/Go/Java (defensive — API may return null
    # under unobserved edge conditions even when the parent block is present).
    net_gex: Optional[float]
    net_dex: Optional[float]
    net_vex: Optional[float]
    net_chex: Optional[float]


class ExposureSummaryInterpretation(TypedDict, total=False):
    gamma: Optional[str]
    vanna: Optional[str]
    charm: Optional[str]


class ExposureSummaryHedgingMove(TypedDict, total=False):
    dealer_shares_to_trade: Optional[float]
    direction: Optional[Literal["buy", "sell"]]
    notional_usd: Optional[float]


class ExposureSummaryHedgingEstimate(TypedDict, total=False):
    spot_up_1pct: ExposureSummaryHedgingMove
    spot_down_1pct: ExposureSummaryHedgingMove


class ExposureSummaryZeroDte(TypedDict, total=False):
    net_gex: Optional[float]
    pct_of_total_gex: Optional[float]
    expiration: Optional[str]


class ExposureSummaryResponse(TypedDict, total=False):
    symbol: str
    underlying_price: Optional[float]
    as_of: str
    # Note: ``as_of_requested`` exists on /v1/exposure/{gex,dex,narrative} but
    # NOT on /v1/exposure/summary. Don't add it to this type even if it would
    # be defensive — the field genuinely isn't returned for this endpoint.
    gamma_flip: Optional[float]
    # Why ``gamma_flip`` is or isn't published. ``"available"`` when a
    # level is returned; otherwise a reason code for the withholding:
    # ``"no_boundary"``, ``"stored_sign_mismatch"``,
    # ``"insufficient_local_coverage"``, ``"insufficient_quote_quality"``,
    # ``"sensitive_root"``, ``"uncertain_root_path"``, ``"search_budget"``,
    # ``"quality_budget"``. New codes may be added server-side, so treat
    # ANY value other than ``"available"`` as "no flip published" -- in
    # that case ``gamma_flip`` is ``None`` and ``regime`` is ``"unknown"``.
    gamma_flip_status: Optional[str]
    # Confirmed live values in tests across Py/JS/.NET/Go/Java:
    #   positive_gamma | negative_gamma | unknown
    # ``unknown`` is returned when there's no usable options data.
    # Don't conflate with ``maxpain.signal`` (also bullish/bearish/neutral but
    # a separate field).
    regime: Literal["positive_gamma", "negative_gamma", "unknown"]
    exposures: ExposureSummaryExposures
    interpretation: ExposureSummaryInterpretation
    hedging_estimate: ExposureSummaryHedgingEstimate
    zero_dte: ExposureSummaryZeroDte


# ─── VRP (Variance Risk Premium) ─────────────────────────────────────────────
#
# Typed model for ``GET /v1/vrp/{symbol}?at=...`` (Alpha+).
#
# The Historical API returns the same shape as the live API with two
# differences in ``macro``:
#   - ``hy_spread`` is populated (live currently returns ``None``)
#   - ``fed_funds`` is ABSENT on historical (live includes it)
#
# This is THE classic nested-trap endpoint. Common silent-null patterns
# these types make impossible at the SDK boundary:
#
#   - ``response["z_score"]``  ✗  → use ``response["vrp"]["z_score"]``
#   - ``response["percentile"]`` ✗ → use ``response["vrp"]["percentile"]``
#   - ``response["put_vrp"]`` ✗ → use ``response["directional"]["downside_vrp"]``
#   - ``response["net_gex"]`` ✗ → use ``response["regime"]["net_gex"]``
#
# On historical responses with insufficient warm-up (``at`` near
# 2017-01-03), ``vrp.z_score``, ``vrp.percentile``, ``regime.vrp_regime``,
# ``strategy_scores``, and ``net_harvest_score`` are all ``None``.

    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf


class VrpCore(TypedDict, total=False):
    """Core VRP metrics block — the heart of the response.

    The variance risk premium is the spread between IMPLIED volatility
    (forward-looking, priced into options) and REALIZED volatility
    (backward-looking, observed from spot returns). Positive VRP = options
    are pricing more vol than the underlying actually moved → premium for
    selling vol. Negative VRP = options too cheap relative to realized →
    premium for buying vol.

    Nested under ``response["vrp"]`` — NOT top-level.
    """

    # At-the-money implied volatility (annualised, percentage points,
    # e.g. 18.5 = 18.5%). Pulled from the SVI fit at ``at``.
    atm_iv: Optional[float]
    # Realized volatility ladders — annualised %, computed from spot
    # log-returns over the trailing 5/10/20/30 trading days BEFORE ``at``
    # (no future leakage on historical responses).
    rv_5d: Optional[float]
    rv_10d: Optional[float]
    rv_20d: Optional[float]
    rv_30d: Optional[float]
    # Variance risk premia at each horizon: ``atm_iv - rv_Nd``. Positive =
    # IV richer than realised (premium for selling vol).
    vrp_5d: Optional[float]
    vrp_10d: Optional[float]
    vrp_20d: Optional[float]
    vrp_30d: Optional[float]
    # Z-score of the current 20-day VRP vs its trailing ``history_days``-
    # day window. ``None`` when ``at`` is close to the dataset start
    # (2017-01-03) and there's insufficient history. Use percentile or
    # raw vrp_20d in that case.
    z_score: Optional[float]
    # Percentile rank (0-100) of the current VRP within the trailing
    # window. ``None`` when ``history_days`` is too small.
    percentile: Optional[int]
    # Number of trading days in the trailing percentile/z-score window.
    # Scales with how far past 2017-01-03 the ``at`` timestamp is. When
    # this is small (<30), treat ``z_score`` and ``percentile`` as noise.
    history_days: Optional[int]


class VrpDirectional(TypedDict, total=False):
    """Directional VRP skew — separates upside-tail vs downside-tail premia.

    Splits the variance risk premium by direction: how much premium are
    options pricing on the DOWNSIDE (puts) vs the UPSIDE (calls). A large
    ``downside_vrp`` with small ``upside_vrp`` is the classic "expensive
    crash insurance" pattern — premium for selling puts in calm tape.

    The canonical field names are ``downside_vrp`` and ``upside_vrp``.
    Customers from other vendors often type ``put_vrp`` / ``call_vrp`` —
    those don't exist on this response.
    """

    put_wing_iv_25d: Optional[float]
    call_wing_iv_25d: Optional[float]
    downside_rv_20d: Optional[float]
    upside_rv_20d: Optional[float]
    # ``put_wing_iv_25d - downside_rv_20d``. Positive = downside crash
    # protection priced richer than actual downside RV.
    downside_vrp: Optional[float]
    # ``call_wing_iv_25d - upside_rv_20d``. Positive = upside calls rich.
    upside_vrp: Optional[float]


class VrpTermItem(TypedDict, total=False):
    """One row of the VRP term structure — an (DTE, IV, RV, VRP) tuple."""

    dte: Optional[int]
    iv: Optional[float]
    rv: Optional[float]
    vrp: Optional[float]


class VrpGexConditioned(TypedDict, total=False):
    """VRP harvest score conditioned on the prevailing dealer-gamma regime."""

    # Gamma regime at this snapshot. ``"positive_gamma"`` |
    # ``"negative_gamma"`` | ``"unknown"`` (when there's insufficient data
    # to classify).
    regime: Optional[Literal["positive_gamma", "negative_gamma", "unknown"]]
    # 0-100 composite. >70 = strong harvest signal; <30 = avoid.
    harvest_score: Optional[float]
    interpretation: Optional[str]


class VrpVannaConditioned(TypedDict, total=False):
    """VRP outlook conditioned on net dealer vanna exposure."""

    outlook: Optional[str]
    interpretation: Optional[str]


class VrpRegime(TypedDict, total=False):
    """Regime snapshot block.

    ``net_gex`` lives here, NOT at the top level.
    """

    # ``"positive_gamma"`` | ``"negative_gamma"`` | ``"unknown"``.
    gamma: Optional[Literal["positive_gamma", "negative_gamma", "unknown"]]
    # ``None`` on historical with insufficient warmup.
    vrp_regime: Optional[str]
    # Net dealer gamma exposure in dollars per 1% spot move.
    net_gex: Optional[float]
    gamma_flip: Optional[float]
    # Why ``gamma_flip`` is or isn't published -- ``"available"``, else a
    # reason code. Same values as ``ExposureSummaryResponse.gamma_flip_status``;
    # treat anything other than ``"available"`` as no flip published.
    gamma_flip_status: Optional[str]


class VrpStrategyScores(TypedDict, total=False):
    """0-100 suitability scores for canonical short-vol strategies.

    Each field can be ``None`` on historical when inputs are not
    computable for the given ``at`` timestamp.
    """

    short_put_spread: Optional[int]
    short_strangle: Optional[int]
    iron_condor: Optional[int]
    calendar_spread: Optional[int]


class VrpMacro(TypedDict, total=False):
    """Macro-context snapshot used to condition the VRP outlook.

    Note: ``fed_funds`` is intentionally absent on historical responses
    (it exists on the live SDK type only).
    """

    vix: Optional[float]
    vix_3m: Optional[float]
    # ``(vix_3m - vix) / vix * 100`` — % steepness. Positive = contango.
    vix_term_slope: Optional[float]
    # 10-year US Treasury yield (%, FRED ``DGS10``).
    dgs10: Optional[float]
    # ICE BofA US High Yield OAS. Populated on historical responses;
    # the live SDK currently returns ``None`` here (data gap).
    hy_spread: Optional[float]


class VrpResponse(TypedDict, total=False):
    """Variance Risk Premium dashboard from ``GET /v1/vrp/{symbol}?at=...``.

    Same shape as the live API with two macro-block diffs:
        - ``macro.hy_spread`` is populated here; live returns ``None``.
        - ``macro.fed_funds`` is absent here; live includes it.

    Common silent-null traps (now type-checked at the SDK boundary):
        - ``response.z_score``  → use ``response["vrp"]["z_score"]``
        - ``response.percentile`` → use ``response["vrp"]["percentile"]``
        - ``response.atm_iv`` → use ``response["vrp"]["atm_iv"]``
        - ``response.put_vrp`` → use ``response["directional"]["downside_vrp"]``
        - ``response.net_gex`` → use ``response["regime"]["net_gex"]``
        - ``response.harvest_score`` → use ``response["gex_conditioned"]["harvest_score"]``
          (``response["net_harvest_score"]`` is a SEPARATE composite.)

    Returns 403 ``tier_restricted`` for anything below Alpha plan.

    Historical-specific empty/null caveats:
        - ``vrp.z_score`` / ``vrp.percentile`` / ``regime.vrp_regime`` /
          ``strategy_scores`` / ``net_harvest_score`` are all ``None`` on
          early historical timestamps where there's insufficient
          back-window to compute percentiles. ``warnings`` will explain.
    """

    symbol: str
    underlying_price: Optional[float]
    as_of: str
    market_open: Optional[bool]
    vrp: VrpCore
    variance_risk_premium: Optional[float]
    convexity_premium: Optional[float]
    fair_vol: Optional[float]
    directional: VrpDirectional
    term_vrp: List[VrpTermItem]
    gex_conditioned: VrpGexConditioned
    vanna_conditioned: VrpVannaConditioned
    regime: VrpRegime
    # ``None`` on historical when warmup is too short.
    strategy_scores: Optional[VrpStrategyScores]
    # ``None`` on historical when warmup is too short.
    net_harvest_score: Optional[int]
    dealer_flow_risk: Optional[int]
    # Server-side warnings about data quality. Examples:
    # ``"insufficient_history_for_zscore"``. Always present (possibly empty).
    warnings: List[str]
    macro: VrpMacro


# ─── MaxPain ─────────────────────────────────────────────────────────────────
#
# Typed model for ``GET /v1/maxpain/{symbol}?at=...`` (Basic+).
#
# The historical version returns the same shape as the live API, with one
# operational difference: ``oi_by_strike.*.call_volume`` and ``put_volume``
# are always ``0`` on historical (the minute-resolution options table doesn't
# carry intraday volume). Use ``call_oi`` / ``put_oi`` for the historical
# positioning view; the volume fields are placeholders for shape parity.

    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf


class MaxPainDistance(TypedDict, total=False):
    """Distance from spot to the max-pain strike."""

    # Dollar distance: ``|underlying_price - max_pain_strike|``.
    absolute: Optional[float]
    # Percent of spot: ``absolute / underlying_price * 100``. Use this to
    # compare across symbols of different price levels.
    percent: Optional[float]
    # ``"above"`` (spot > max_pain), ``"below"`` (spot < max_pain), or
    # ``"at"`` (within rounding). The signal field uses this + a 5%
    # threshold to derive the bullish/bearish/neutral classification.
    direction: Optional[Literal["above", "below", "at"]]


class MaxPainCurveRow(TypedDict, total=False):
    """One row of the strike-by-strike pain curve.

    Each row is the dollar pain (intrinsic value × OI × 100 contract
    multiplier) summed across all expirations at that strike. The strike
    where ``total_pain`` is minimized is the max-pain strike.
    """

    strike: Optional[float]
    # Dollar intrinsic value of all calls at this strike summed across the
    # chain (when spot pins here, this is what call holders collectively win
    # vs the dealer side).
    call_pain: Optional[float]
    # Dollar intrinsic value of all puts at this strike. Mirror of
    # ``call_pain`` for the put side.
    put_pain: Optional[float]
    # ``call_pain + put_pain``. The pain curve's minimum identifies max pain.
    total_pain: Optional[float]


class MaxPainOiRow(TypedDict, total=False):
    """One row of the OI-by-strike breakdown.

    Per-strike open interest and volume by side. Lets you see where the
    OI is concentrated independent of the dollar-weighted pain calculation.

    Note: on the Historical API, ``call_volume`` and ``put_volume`` are
    always ``0`` (placeholder fields — the minute table doesn't carry
    intraday volume).
    """

    strike: Optional[float]
    call_oi: Optional[int]
    put_oi: Optional[int]
    total_oi: Optional[int]
    call_volume: Optional[int]
    put_volume: Optional[int]


class MaxPainByExpirationRow(TypedDict, total=False):
    """Per-expiry max-pain breakdown when no ``expiration`` filter is applied.

    Lets you see how max pain shifts across the term structure — useful for
    spotting cases where the front-week max pain differs sharply from the
    LEAP max pain (often a sign of where the dealer flow is most active).

    This list is ``None`` when the request specifies an ``expiration``
    filter — the response is then scoped to that single expiry and the
    multi-expiry view is suppressed.
    """

    # ``"yyyy-MM-dd"`` of this expiry.
    expiration: Optional[str]
    # Max-pain strike for this expiry's option chain alone.
    max_pain_strike: Optional[float]
    # Days to expiry (counting from ``as_of``).
    dte: Optional[int]
    # Sum of OI across all contracts at this expiry.
    total_oi: Optional[int]


class MaxPainDealerAlignment(TypedDict, total=False):
    """GEX-based dealer-alignment overlay on the max-pain view.

    Re-uses the same gamma-exposure inputs as ``/v1/exposure/levels`` and
    ``/v1/exposure/summary``. The headline ``alignment`` label tells you
    whether dealer hedging will REINFORCE the max-pain pin or fight it:

        - ``"converging"``: max pain near gamma flip and between the
          walls — dealer hedging supports the pin (strongest pin setup).
        - ``"moderate"``: max pain between the walls but far from flip.
        - ``"diverging"``: max pain outside the wall range — dealer
          hedging actively pushes spot away from max pain.
        - ``"unknown"``: insufficient data to classify.
    """

    alignment: Optional[Literal["converging", "moderate", "diverging", "unknown"]]
    # Plain-English explanation. Safe to surface verbatim.
    description: Optional[str]
    # Strike where net dealer gamma crosses zero. Same definition as
    # ``exposure_summary.gamma_flip``.
    gamma_flip: Optional[float]
    # Why ``gamma_flip`` is or isn't published -- ``"available"``, else a
    # reason code. Same values as ``ExposureSummaryResponse.gamma_flip_status``;
    # treat anything other than ``"available"`` as no flip published.
    gamma_flip_status: Optional[str]
    # Strike with highest absolute call GEX (dealer-side resistance).
    call_wall: Optional[float]
    # Strike with highest absolute put GEX (dealer-side support).
    put_wall: Optional[float]


class MaxPainExpectedMove(TypedDict, total=False):
    """Implied move from the ATM straddle, contextualized vs max pain.

    Tells you whether the max-pain strike is even reachable within the
    options-implied 1σ move. If ``max_pain_within_expected_range`` is
    ``False``, the pin is unlikely to play out by expiry under the current
    IV regime — the magnet exists but spot probably can't get there.
    """

    # ATM straddle mid in dollars. Rough proxy for the 1σ implied move.
    straddle_price: Optional[float]
    # ATM implied volatility (annualised %, e.g. 18.5 = 18.5%).
    atm_iv: Optional[float]
    # ``True`` when ``|spot - max_pain_strike| <= straddle_price``.
    max_pain_within_expected_range: Optional[bool]


class MaxPainResponse(TypedDict, total=False):
    """Max pain dashboard from ``GET /v1/maxpain/{symbol}``.

    Returns the strike where total option-holder pain (intrinsic value × OI)
    is minimized, plus:

        - per-strike pain curve and OI breakdown
        - per-expiry calendar (when no ``expiration`` filter is set)
        - GEX-based dealer alignment overlay (call wall / put wall /
          gamma flip — same numbers as ``/v1/exposure/levels``)
        - expected move from the ATM straddle
        - 0-100 pin probability composite

    The endpoint accepts an optional ``expiration`` query filter
    (``yyyy-MM-dd``). When present, the response is scoped to that single
    expiry and ``max_pain_by_expiration`` is ``None``. When absent, the
    full-chain max pain is returned alongside the multi-expiry calendar.

    Returns 403 ``tier_restricted`` for Free-tier users; requires Basic+.
    """

    symbol: str
    underlying_price: Optional[float]
    as_of: str
    # The headline number. Strike where total chain pain is minimized.
    max_pain_strike: Optional[float]
    # Distance from spot to ``max_pain_strike`` (absolute, percent, direction).
    distance: MaxPainDistance
    # ``"bullish"`` (spot >= 5% below max_pain — pin attracts upside),
    # ``"bearish"`` (>= 5% above), or ``"neutral"`` (within 5%).
    signal: Optional[Literal["bullish", "bearish", "neutral"]]
    # Expiration this view is scoped to. When the request omits the
    # ``expiration`` filter, this field is the front-month expiry the
    # full-chain max pain happened to land on.
    expiration: Optional[str]
    # Total put OI / total call OI across the relevant chain. >1.0 means
    # put-heavy positioning. Often correlates with ``signal == "bullish"``
    # (puts are protection; heavy-put chains often have spot below max pain).
    put_call_oi_ratio: Optional[float]
    # Strike-by-strike pain curve. The minimum is at ``max_pain_strike``.
    pain_curve: List[MaxPainCurveRow]
    # Per-strike OI + volume breakdown. Same strike grid as ``pain_curve``.
    oi_by_strike: List[MaxPainOiRow]
    # Per-expiry calendar. ``None`` when the request specified an expiry.
    max_pain_by_expiration: Optional[List[MaxPainByExpirationRow]]
    # GEX-based dealer alignment overlay. See ``MaxPainDealerAlignment``.
    dealer_alignment: MaxPainDealerAlignment
    # Same gamma classification as on ``exposure_summary``:
    # positive_gamma | negative_gamma | unknown.
    regime: Optional[Literal["positive_gamma", "negative_gamma", "unknown"]]
    # Expected move from the ATM straddle, contextualized vs max pain.
    expected_move: MaxPainExpectedMove
    # 0-100 composite — likelihood of pinning to ``max_pain_strike``.
    # Inputs: OI concentration (30%), magnet proximity (25%), time
    # remaining (25%), gamma magnitude (20%). Most meaningful for near-term
    # expiries — for LEAPs this score will be low regardless of OI shape.
    pin_probability: Optional[int]


# ─── StockSummary ────────────────────────────────────────────────────────────
#
# Typed model for ``GET /v1/stock/{symbol}/summary?at=...``.
#
# Historical replay of FlashAlpha's "single best snapshot" endpoint —
# one round-trip returns the price quote, IV/HV/VRP, the 25-delta skew
# triangle, the IV term structure, options flow aggregates, the full
# dealer-exposure view, and the macro context AS OF the requested
# timestamp. Same shape as the live endpoint with two operational
# differences:
#
#   - ``at=`` is REQUIRED on every request (ISO8601 ET timestamp).
#   - ``as_of`` is SNAPPED to the nearest available minute in the
#     historical dataset (the request ``at`` is the target; the
#     response ``as_of`` is what was actually served).
#
# Hedging-estimate sign convention DIFFERS from /v1/exposure/zero-dte:
#   - On stock_summary, ``hedging_estimate.spot_*_1pct.dealer_shares``
#     is a MAGNITUDE; the ``direction`` field carries the sign.
#   - On zero-dte, ``dealer_shares_to_trade`` is signed.

    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf


class StockSummaryPrice(TypedDict, total=False):
    """Quote block — bid/ask/mid/last for the underlying.

    On historical, all four fields are minute-snapped to the prevailing
    NBBO at ``as_of`` — bid/ask reflect the quote regime at that minute,
    not a continuous live tick.
    """

    bid: Optional[float]
    ask: Optional[float]
    # ``(bid + ask) / 2``. Reference price for all dollarised numbers.
    mid: Optional[float]
    # Last printed trade at or before ``as_of``.
    last: Optional[float]
    # ET wall-clock timestamp of the underlying ``last`` print.
    last_update: Optional[str]


class StockSummarySkew25d(TypedDict, total=False):
    """25-delta skew snapshot at the front-month expiry as of ``at``."""

    expiry: Optional[str]
    days_to_expiry: Optional[int]
    put_25d_iv: Optional[float]
    atm_iv: Optional[float]
    call_25d_iv: Optional[float]
    # ``put_25d_iv - call_25d_iv``. Positive = puts richer (typical
    # equity-index regime).
    skew_25d: Optional[float]
    # ``(put_25d_iv + call_25d_iv) / (2 * atm_iv)``. ``> 1`` = wings
    # richer than ATM.
    smile_ratio: Optional[float]


class StockSummaryIvTermItem(TypedDict, total=False):
    """One row of the IV term structure — (expiry, IV, DTE)."""

    expiry: Optional[str]
    iv: Optional[float]
    days_to_expiry: Optional[int]


class StockSummaryVolatility(TypedDict, total=False):
    """Volatility block — ATM IV, HV ladders, VRP, skew, term structure.

    HV ladders are computed from spot returns over the trailing 20/60
    trading days BEFORE ``at`` (no future leakage on historical).
    """

    atm_iv: Optional[float]
    hv_20: Optional[float]
    hv_60: Optional[float]
    # ``atm_iv - hv_20`` at ``as_of``. Positive = options pricing more
    # vol than the underlying realised over the trailing 20d.
    vrp: Optional[float]
    skew_25d: StockSummarySkew25d
    iv_term_structure: List[StockSummaryIvTermItem]


class StockSummaryOptionsFlow(TypedDict, total=False):
    """Aggregated chain flow — total OI, volume, and put/call ratios.

    Note on historical: chain volume reflects what was traded between
    market open and ``as_of`` on the requested day; on snapshots before
    market open or on weekends/holidays, volume fields will be ``0``.
    """

    total_call_oi: Optional[int]
    total_put_oi: Optional[int]
    total_call_volume: Optional[int]
    total_put_volume: Optional[int]
    pc_ratio_oi: Optional[float]
    pc_ratio_volume: Optional[float]
    active_expirations: Optional[int]


class StockSummaryInterpretation(TypedDict, total=False):
    """Plain-English narrative for each Greek regime — safe verbatim."""

    gamma: Optional[str]
    vanna: Optional[str]
    charm: Optional[str]


class StockSummaryHedgingMove(TypedDict, total=False):
    """One side (up or down) of the dealer-hedging-flow estimate.

    NOTE — sign convention on stock_summary: ``dealer_shares`` is the
    absolute MAGNITUDE; ``direction`` carries the sign. This DIFFERS
    from the zero-dte endpoint, where ``dealer_shares_to_trade`` is
    signed.
    """

    # MAGNITUDE only — see parent docstring.
    dealer_shares: Optional[float]
    direction: Optional[Literal["buy", "sell"]]
    notional_usd: Optional[float]


class StockSummaryHedgingEstimate(TypedDict, total=False):
    """Estimated dealer hedging flow at +/- 1% spot moves."""

    spot_up_1pct: StockSummaryHedgingMove
    spot_down_1pct: StockSummaryHedgingMove


class StockSummaryZeroDte(TypedDict, total=False):
    """Same-day-expiration contribution to the chain totals at ``as_of``."""

    net_gex: Optional[float]
    pct_of_total: Optional[float]
    # ``"yyyy-MM-dd"`` of the same-day expiry; ``None`` on names without
    # a 0DTE on the requested date.
    expiration: Optional[str]


class StockSummaryTopStrike(TypedDict, total=False):
    """One row of the "top strikes by net GEX" leaderboard."""

    strike: Optional[float]
    net_gex: Optional[float]
    call_oi: Optional[int]
    put_oi: Optional[int]
    total_oi: Optional[int]


class StockSummaryExposure(TypedDict, total=False):
    """Full dealer-exposure block at ``as_of``.

    ``Optional[StockSummaryExposure]`` on the parent — the entire
    block is ``None`` on names with no usable options chain at the
    requested timestamp.
    """

    net_gex: Optional[float]
    net_dex: Optional[float]
    net_vex: Optional[float]
    net_chex: Optional[float]
    gamma_flip: Optional[float]
    gamma_flip_status: Optional[str]
    call_wall: Optional[float]
    put_wall: Optional[float]
    max_pain: Optional[float]
    highest_oi_strike: Optional[float]
    regime: Optional[Literal["positive_gamma", "negative_gamma", "unknown"]]
    interpretation: StockSummaryInterpretation
    # NOTE: ``dealer_shares`` is MAGNITUDE; ``direction`` carries sign.
    hedging_estimate: StockSummaryHedgingEstimate
    zero_dte: StockSummaryZeroDte
    top_strikes: List[StockSummaryTopStrike]
    oi_weighted_dte: Optional[float]


class StockSummaryMacroIndex(TypedDict, total=False):
    """One macro index level (VIX, VVIX, SKEW, SPX, MOVE).

    Historical macro is sourced from FRED / CBOE end-of-day series;
    intraday minute snapshots use the most recent available daily
    close. All three fields can be ``None`` together on weekends or
    when the upstream feed didn't carry the index on the requested date.
    """

    value: Optional[float]
    change: Optional[float]
    change_pct: Optional[float]


class StockSummaryVixTermLevels(TypedDict, total=False):
    """VIX term-structure levels: 9-day / 30-day / 3-month / 6-month."""

    vix9d: Optional[float]
    vix: Optional[float]
    vix3m: Optional[float]
    vix6m: Optional[float]


class StockSummaryVixTermStructure(TypedDict, total=False):
    """VIX term structure shape — levels, near slope, contango/backwardation."""

    levels: StockSummaryVixTermLevels
    near_slope_pct: Optional[float]
    structure: Optional[Literal["contango", "backwardation"]]


class StockSummaryVixFutures(TypedDict, total=False):
    """VIX futures basis — front-month vs spot VIX."""

    front_month: Optional[float]
    spot: Optional[float]
    spread: Optional[float]
    basis_pct: Optional[float]
    basis: Optional[Literal["contango", "backwardation"]]


class StockSummaryFearAndGreed(TypedDict, total=False):
    """CNN-style fear-and-greed composite."""

    score: Optional[int]
    rating: Optional[str]


class StockSummaryMacro(TypedDict, total=False):
    """Macro context block at ``as_of`` — VIX/VVIX/SKEW/SPX/MOVE.

    Block always present on a successful response; individual leaves
    can be ``None`` on dates outside the upstream macro feed's coverage.
    """

    vix: StockSummaryMacroIndex
    vvix: StockSummaryMacroIndex
    skew: StockSummaryMacroIndex
    spx: StockSummaryMacroIndex
    move: StockSummaryMacroIndex
    vix_term_structure: StockSummaryVixTermStructure
    vix_futures: StockSummaryVixFutures
    fear_and_greed: StockSummaryFearAndGreed


class StockSummaryResponse(TypedDict, total=False):
    """Historical replay of FlashAlpha's "single best snapshot" endpoint.

    Response from ``GET /v1/stock/{symbol}/summary?at=...``. Returns
    the full picture for a name as of the requested timestamp:
    price, IV/HV/VRP, 25-delta skew, IV term structure, options flow
    aggregates, full dealer exposure (Greeks, walls, gamma flip, max
    pain, hedging estimate, 0DTE attribution, top strikes), and macro
    context (VIX, VVIX, SKEW, SPX, MOVE, term structure, fear/greed).

    Historical-specific behaviour
    -----------------------------
    - **``at=`` is REQUIRED.** Pass an ISO8601 ET timestamp
      (``"YYYY-MM-DDTHH:MM:SS"``). The historical client raises
      ``InvalidAtError`` if it's missing or malformed.
    - **``as_of`` is SNAPPED.** The requested ``at`` is the target;
      the response ``as_of`` is the actual minute the historical
      dataset served — typically within ±1 minute, occasionally further
      around feed gaps. Always read ``as_of`` rather than echoing your
      request ``at`` for downstream timestamping.
    - On dates near the dataset start (2017-01-03), HV ladders may
      have insufficient warmup and individual fields will be ``None``.
      ``warnings``-style errors are surfaced via the response shape's
      ``Optional`` fields, not a separate warnings list on this
      endpoint.

    Hedging-estimate sign convention (IMPORTANT)
    --------------------------------------------
    On THIS endpoint, ``exposure.hedging_estimate.spot_*_1pct.dealer_shares``
    is a MAGNITUDE; ``direction`` (``"buy"``/``"sell"``) carries the
    sign. This DIFFERS from the zero-dte endpoint, where the
    ``dealer_shares_to_trade`` field is signed.
    """

    symbol: str
    # SNAPPED minute — read THIS, not your request ``at``.
    as_of: str
    # ``True`` if NYSE was open at ``as_of``.
    market_open: Optional[bool]
    price: StockSummaryPrice
    volatility: StockSummaryVolatility
    options_flow: StockSummaryOptionsFlow
    # ``None`` on names without a usable options chain at ``as_of``.
    exposure: Optional[StockSummaryExposure]
    # Block always present; individual leaves can be ``None``.
    macro: StockSummaryMacro


# ─── ExposureNarrative ───────────────────────────────────────────────────────
#
# Typed model for ``GET /v1/exposure/narrative/{symbol}?at=...`` (Growth+).
#
# Historical replay of FlashAlpha's "LLM-friendly verbal output"
# endpoint — narrative strings safe verbatim, paired with the numeric
# data block that backs them.

    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf


class NarrativeOiChange(TypedDict, total=False):
    """One row of the "top OI changes vs prior session" leaderboard."""

    strike: Optional[float]
    type: Optional[Literal["call", "put"]]
    # Signed: positive = position added, negative = closed.
    oi_change: Optional[int]
    volume: Optional[int]


class NarrativeData(TypedDict, total=False):
    """Numeric data block backing the narrative strings at ``as_of``."""

    net_gex: Optional[float]
    # Net dealer GEX at the prior session's close (anchor for
    # ``net_gex_change_pct``).
    net_gex_prior: Optional[float]
    net_gex_change_pct: Optional[float]
    vix: Optional[float]
    gamma_flip: Optional[float]
    gamma_flip_status: Optional[str]
    call_wall: Optional[float]
    put_wall: Optional[float]
    # Dealer-positioning regime classification. ``"positive_gamma"`` |
    # ``"negative_gamma"`` | ``"unknown"`` (same enum as
    # ``exposure_summary.regime``).
    regime: Optional[Literal["positive_gamma", "negative_gamma", "unknown"]]
    zero_dte_pct: Optional[float]
    top_oi_changes: List[NarrativeOiChange]


class Narrative(TypedDict, total=False):
    """Narrative strings + the data block that backs them.

    Every string field below is editorially safe to surface verbatim
    in customer-facing UIs / LLM tool-call outputs.
    """

    regime: Optional[str]
    gex_change: Optional[str]
    key_levels: Optional[str]
    flow: Optional[str]
    vanna: Optional[str]
    charm: Optional[str]
    zero_dte: Optional[str]
    outlook: Optional[str]
    data: NarrativeData


class NarrativeResponse(TypedDict, total=False):
    """FlashAlpha's "LLM-friendly verbal output" endpoint — historical replay.

    Response from ``GET /v1/exposure/narrative/{symbol}?at=...``
    (Growth+). Returns plain-English narrative strings paired with the
    numeric data block that backs them. Every string is editorially
    safe to surface verbatim in chat / newsletters / LLM outputs.

    ``at=`` is required; ``as_of`` is snapped to the nearest available
    minute. Tier requirement: Growth+ (returns 403 ``tier_restricted``).
    """

    symbol: str
    underlying_price: Optional[float]
    # Snapped minute — read THIS, not your request ``at``.
    as_of: str
    narrative: Narrative


# ─── ExposureLevels ──────────────────────────────────────────────────────────
#
# Typed model for ``GET /v1/exposure/levels/{symbol}?at=...``.

    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf


class ExposureLevels(TypedDict, total=False):
    """The seven canonical dealer-flow levels for a symbol at ``as_of``."""

    gamma_flip: Optional[float]
    gamma_flip_status: Optional[str]
    max_positive_gamma: Optional[float]
    max_negative_gamma: Optional[float]
    call_wall: Optional[float]
    put_wall: Optional[float]
    highest_oi_strike: Optional[float]
    # ``None`` on dates where the symbol had no same-day expiry.
    zero_dte_magnet: Optional[float]


class ExposureLevelsResponse(TypedDict, total=False):
    """Dealer-flow levels from ``GET /v1/exposure/levels/{symbol}?at=...``.

    Pared-down view returning just the headline strikes — gamma flip,
    max ±gamma, call wall, put wall, highest OI strike, 0DTE magnet —
    as of the requested timestamp. Cheaper / smaller payload than
    ``/v1/exposure/summary``.

    ``at=`` is required; ``as_of`` is snapped to the nearest minute.
    """

    symbol: str
    underlying_price: Optional[float]
    # Snapped minute — read THIS, not your request ``at``.
    as_of: str
    levels: ExposureLevels


# ─── Volatility ──────────────────────────────────────────────────────────────
#
# Typed model for ``GET /v1/volatility/{symbol}?at=...`` (Growth+).
#
# Same shape as the live API. Single-call vol dashboard bundling the
# realized-vol ladder, ATM IV, IV-RV spreads at multiple horizons, per-expiry
# skew profiles, term-structure slope, IV dispersion, GEX/theta by DTE bucket,
# the put/call profile, OI concentration, the multi-move dealer hedging
# table, and chain liquidity.
#
# Historical-specific gap: ``put_call_profile.by_expiry[*].call_volume`` /
# ``put_volume`` and ``pc_ratio_volume`` are always ``0`` / ``null`` — the
# minute table doesn't carry intraday volume.

    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf


class VolatilityRealizedVol(TypedDict, total=False):
    """Realized-volatility ladder — annualised %, computed from spot
    log-returns over the trailing 5/10/20/30/60 trading days BEFORE
    ``at`` (no future leakage on historical responses)."""

    rv_5d: Optional[float]
    rv_10d: Optional[float]
    rv_20d: Optional[float]
    rv_30d: Optional[float]
    rv_60d: Optional[float]


class VolatilityIvRvSpreads(TypedDict, total=False):
    """IV-RV spreads (variance risk premia) at standard horizons.

    Each ``vrp_Nd`` field is ``atm_iv - rv_Nd``. ``assessment`` is a
    plain-text categorical label summarising the regime.
    """

    vrp_5d: Optional[float]
    vrp_10d: Optional[float]
    vrp_20d: Optional[float]
    vrp_30d: Optional[float]
    # Free-form classification string (e.g. ``"rich"``, ``"fair"``,
    # ``"cheap"``).
    assessment: Optional[str]


class VolatilitySkewProfile(TypedDict, total=False):
    """One per-expiry row of the skew profile.

    Reports IV at five canonical points across the smile (10-delta put,
    25-delta put, ATM, 25-delta call, 10-delta call) along with two
    derived measures and the wing-tail convexity descriptor.
    """

    expiry: Optional[str]
    days_to_expiry: Optional[int]
    put_10d_iv: Optional[float]
    put_25d_iv: Optional[float]
    atm_iv: Optional[float]
    call_25d_iv: Optional[float]
    call_10d_iv: Optional[float]
    # ``put_25d_iv - call_25d_iv``. Positive = puts richer than calls.
    skew_25d: Optional[float]
    # ``(put_25d_iv + call_25d_iv) / (2 * atm_iv)`` — wing-vs-ATM
    # curvature premium.
    smile_ratio: Optional[float]
    tail_convexity: Optional[float]


class VolatilityTermStructure(TypedDict, total=False):
    """IV term-structure shape — near/far slopes + categorical state."""

    near_slope_pct: Optional[float]
    far_slope_pct: Optional[float]
    # Free-form label (e.g. ``"contango"``, ``"backwardation"``,
    # ``"flat"``).
    state: Optional[str]


class VolatilityIvDispersion(TypedDict, total=False):
    """IV dispersion across the surface (cross-expiry vs cross-strike)."""

    cross_expiry: Optional[float]
    cross_strike: Optional[float]


class VolatilityGexByDte(TypedDict, total=False):
    """One row of the GEX-by-DTE-bucket breakdown."""

    # Bucket label (e.g. ``"0-7d"``, ``"8-30d"``, ``"31-90d"``,
    # ``">90d"``). Free-form.
    bucket: Optional[str]
    net_gex: Optional[float]
    pct_of_total: Optional[float]
    contract_count: Optional[int]


class VolatilityThetaByDte(TypedDict, total=False):
    """One row of the theta-by-DTE-bucket breakdown."""

    bucket: Optional[str]
    net_theta: Optional[float]
    contract_count: Optional[int]


class VolatilityPcByExpiry(TypedDict, total=False):
    """One row of the per-expiry put/call OI + volume breakdown.

    Historical-specific: ``call_volume`` / ``put_volume`` /
    ``pc_ratio_volume`` are always ``0`` / ``null`` — minute table
    doesn't carry intraday volume.
    """

    expiry: Optional[str]
    call_oi: Optional[int]
    put_oi: Optional[int]
    pc_ratio_oi: Optional[float]
    call_volume: Optional[int]
    put_volume: Optional[int]
    pc_ratio_volume: Optional[float]


class VolatilityPcByMoneyness(TypedDict, total=False):
    """Put/call OI grouped into OTM / ATM / ITM buckets."""

    otm_call_oi: Optional[int]
    atm_call_oi: Optional[int]
    itm_call_oi: Optional[int]
    otm_put_oi: Optional[int]
    atm_put_oi: Optional[int]
    itm_put_oi: Optional[int]


class VolatilityPutCallProfile(TypedDict, total=False):
    """Put/call profile — per-expiry rows + an OTM/ATM/ITM moneyness cube."""

    by_expiry: List[VolatilityPcByExpiry]
    by_moneyness: VolatilityPcByMoneyness


class VolatilityOiConcentration(TypedDict, total=False):
    """OI concentration — top-N strike share + Herfindahl index."""

    top_3_pct: Optional[float]
    top_5_pct: Optional[float]
    top_10_pct: Optional[float]
    # 0-1 normalised Herfindahl-Hirschman index over per-strike OI.
    herfindahl: Optional[float]


class VolatilityHedgingScenario(TypedDict, total=False):
    """One row of the multi-move dealer-hedging-flow table.

    ``move_pct`` is signed (positive = spot up, negative = spot down).
    """

    move_pct: Optional[float]
    dealer_shares: Optional[float]
    # ``"buy"`` or ``"sell"`` — convenience label matching the sign of
    # ``dealer_shares``.
    direction: Optional[Literal["buy", "sell"]]
    notional_usd: Optional[float]


class VolatilityLiquidity(TypedDict, total=False):
    """Chain-liquidity summary — ATM vs wing average spreads + counts."""

    atm_avg_spread_pct: Optional[float]
    wing_avg_spread_pct: Optional[float]
    atm_contracts: Optional[int]
    wing_contracts: Optional[int]


class VolatilityResponse(TypedDict, total=False):
    """Comprehensive vol dashboard from ``GET /v1/volatility/{symbol}?at=...``.

    Same shape as the live API. ``at=`` is required; ``as_of`` is
    snapped to the nearest available minute. Tier requirement: Growth+.

    Historical-specific gaps (vs live):
        - ``put_call_profile.by_expiry[*].call_volume`` / ``put_volume`` /
          ``pc_ratio_volume`` always ``0`` / ``null`` (no minute volume).
    """

    symbol: str
    underlying_price: Optional[float]
    # Snapped minute — read THIS, not your request ``at``.
    as_of: str
    market_open: Optional[bool]
    realized_vol: VolatilityRealizedVol
    atm_iv: Optional[float]
    iv_rv_spreads: VolatilityIvRvSpreads
    skew_profiles: List[VolatilitySkewProfile]
    term_structure: VolatilityTermStructure
    iv_dispersion: VolatilityIvDispersion
    gex_by_dte: List[VolatilityGexByDte]
    theta_by_dte: List[VolatilityThetaByDte]
    put_call_profile: VolatilityPutCallProfile
    oi_concentration: VolatilityOiConcentration
    hedging_scenarios: List[VolatilityHedgingScenario]
    liquidity: VolatilityLiquidity


# ─── AdvVolatility ───────────────────────────────────────────────────────────
#
# Typed model for ``GET /v1/adv_volatility/{symbol}?at=...`` (Alpha+).
#
# Same shape as the live API. Quant-level vol surface analytics: SVI
# parameters per expiry, forward prices, the full total-variance surface,
# arbitrage flags, variance-swap fair values, and the higher-order Greek
# surfaces (vanna, charm, volga, speed).

    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf


class AdvVolSviParam(TypedDict, total=False):
    """One per-expiry row of fitted SVI parameters.

    SVI total-variance form:
    ``a + b * (rho * (k - m) + sqrt((k - m)^2 + sigma^2))``
    where ``k`` is log-moneyness.
    """

    expiry: Optional[str]
    days_to_expiry: Optional[int]
    forward: Optional[float]
    a: Optional[float]
    b: Optional[float]
    # Skew direction parameter (-1..+1).
    rho: Optional[float]
    m: Optional[float]
    sigma: Optional[float]
    atm_total_variance: Optional[float]
    atm_iv: Optional[float]


class AdvVolForwardPrice(TypedDict, total=False):
    """Per-expiry forward price + basis breakdown."""

    expiry: Optional[str]
    days_to_expiry: Optional[int]
    forward: Optional[float]
    spot: Optional[float]
    # ``(forward - spot) / spot * 100``. Positive = contango.
    basis_pct: Optional[float]


class AdvVolTotalVarianceSurface(TypedDict, total=False):
    """Full total-variance / IV surface as parallel grids.

    ``total_variance`` and ``implied_vol`` are 2D lists indexed
    ``[i][j]`` where ``i`` is the moneyness index and ``j`` is the
    expiry index.
    """

    moneyness: List[float]
    expiries: List[str]
    tenors: List[float]
    total_variance: List[List[float]]
    implied_vol: List[List[float]]


class AdvVolArbitrageFlag(TypedDict, total=False):
    """One arbitrage-violation flag detected on the fitted surface.

    Common ``type`` values: ``"calendar"``, ``"butterfly"``. Treat as
    free-form.
    """

    expiry: Optional[str]
    type: Optional[str]
    strike_or_k: Optional[float]
    description: Optional[str]


class AdvVolVarianceSwap(TypedDict, total=False):
    """Per-expiry variance-swap fair values.

    ``convexity_adjustment`` = ``fair_vol - atm_iv``.
    """

    expiry: Optional[str]
    days_to_expiry: Optional[int]
    fair_variance: Optional[float]
    fair_vol: Optional[float]
    atm_iv: Optional[float]
    convexity_adjustment: Optional[float]


class AdvVolGreekSurface(TypedDict, total=False):
    """One higher-order Greek surface as a parallel grid.

    ``values`` is a 2D list indexed ``[i][j]`` where ``i`` is the strike
    index and ``j`` is the expiry index.
    """

    strikes: List[float]
    expiries: List[str]
    values: List[List[float]]


class AdvVolGreeksSurfaces(TypedDict, total=False):
    """The four higher-order Greek surfaces (vanna, charm, volga, speed)."""

    # ``∂²Price / ∂Spot∂σ`` — how delta changes with IV.
    vanna: AdvVolGreekSurface
    # ``∂²Price / ∂Spot∂t`` — how delta drifts with time.
    charm: AdvVolGreekSurface
    # ``∂²Price / ∂σ²`` — vol-of-vol.
    volga: AdvVolGreekSurface
    # ``∂³Price / ∂Spot³`` — gamma-of-spot.
    speed: AdvVolGreekSurface


class AdvVolatilityResponse(TypedDict, total=False):
    """Advanced volatility dashboard from
    ``GET /v1/adv_volatility/{symbol}?at=...`` (Alpha+).

    Same shape as the live API. ``at=`` is required; ``as_of`` is
    snapped to the nearest available minute.
    """

    symbol: str
    underlying_price: Optional[float]
    as_of: str
    market_open: Optional[bool]
    svi_parameters: List[AdvVolSviParam]
    forward_prices: List[AdvVolForwardPrice]
    total_variance_surface: AdvVolTotalVarianceSurface
    # Empty list = clean (no arbitrage detected).
    arbitrage_flags: List[AdvVolArbitrageFlag]
    variance_swap_fair_values: List[AdvVolVarianceSwap]
    greeks_surfaces: AdvVolGreeksSurfaces


# ─── Surface ─────────────────────────────────────────────────────────────────
#
# Typed model for ``GET /v1/surface/{symbol}?at=...``.
#
# 50×50 implied-vol grid. May raise ``InsufficientDataError`` for historical
# dates with too few liquid OTM contracts to fill the grid.

    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf


class SurfaceResponse(TypedDict, total=False):
    """Implied-vol surface grid from ``GET /v1/surface/{symbol}?at=...``.

    Returns a rectangular ``tenors × moneyness`` grid of implied vols
    (annualised %) along with the axes and the list of expiry slices
    that fed the fit.

    Raises ``InsufficientDataError`` for historical dates with too few
    OTM+liquid contracts to fill the grid.
    """

    symbol: str
    spot: Optional[float]
    # Snapped minute — read THIS, not your request ``at``.
    as_of: str
    grid_size: Optional[int]
    # Tenor axis in years (one entry per row of ``iv``).
    tenors: List[float]
    # Log-moneyness axis (one entry per column of ``iv``).
    moneyness: List[float]
    # IV grid, annualised %. Indexed ``iv[i][j]`` with ``i`` = tenor
    # index, ``j`` = moneyness index.
    iv: List[List[float]]
    # Expiry slices used to build the fit.
    slices_used: List[str]


# ─── Exposure (GEX/DEX/VEX/CHEX) ─────────────────────────────────────────────
#
# Typed models for the per-strike exposure endpoints:
#   - ``GET /v1/exposure/gex/{symbol}?at=...``
#   - ``GET /v1/exposure/dex/{symbol}?at=...``
#   - ``GET /v1/exposure/vex/{symbol}?at=...``
#   - ``GET /v1/exposure/chex/{symbol}?at=...``
#
# Same wire shape as the live API; ``at=`` is required.
#
# Historical-specific gaps on GEX:
#   - ``call_volume`` / ``put_volume`` always ``0`` (no minute volume).
#   - ``call_oi_change`` / ``put_oi_change`` always ``None`` (no prior-day
#     OI join yet).

    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf


class GexStrikeRow(TypedDict, total=False):
    """One per-strike row of the GEX breakdown.

    Historical-specific: ``call_volume`` / ``put_volume`` always ``0``;
    ``call_oi_change`` / ``put_oi_change`` always ``None`` (no prior-day
    OI join yet).
    """

    strike: Optional[float]
    call_gex: Optional[float]
    put_gex: Optional[float]
    # ``call_gex - put_gex`` (positive = dealers long gamma at strike).
    net_gex: Optional[float]
    call_oi: Optional[int]
    put_oi: Optional[int]
    call_volume: Optional[int]
    put_volume: Optional[int]
    call_oi_change: Optional[int]
    put_oi_change: Optional[int]


class GexResponse(TypedDict, total=False):
    """Per-strike GEX breakdown from ``GET /v1/exposure/gex/{symbol}?at=...``.

    Filterable by ``expiration`` and ``min_oi`` query parameters.
    Same shape as live; historical adds the always-null/zero gaps
    documented on ``GexStrikeRow``.
    """

    symbol: str
    underlying_price: Optional[float]
    # Snapped minute — read THIS, not your request ``at``.
    as_of: str
    gamma_flip: Optional[float]
    gamma_flip_status: Optional[str]
    net_gex: Optional[float]
    # Plain-text categorical label (e.g. ``"long_gamma"``,
    # ``"short_gamma"``, ``"flat"``).
    net_gex_label: Optional[str]
    strikes: List[GexStrikeRow]

    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf


class DexStrikeRow(TypedDict, total=False):
    """One per-strike row of the DEX breakdown."""

    strike: Optional[float]
    call_dex: Optional[float]
    put_dex: Optional[float]
    net_dex: Optional[float]


class DexResponse(TypedDict, total=False):
    """Per-strike DEX breakdown from ``GET /v1/exposure/dex/{symbol}?at=...``."""

    symbol: str
    underlying_price: Optional[float]
    as_of: str
    net_dex: Optional[float]
    strikes: List[DexStrikeRow]

    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf


class VexStrikeRow(TypedDict, total=False):
    """One per-strike row of the VEX (vanna exposure) breakdown."""

    strike: Optional[float]
    call_vex: Optional[float]
    put_vex: Optional[float]
    net_vex: Optional[float]


class VexResponse(TypedDict, total=False):
    """Per-strike VEX breakdown from ``GET /v1/exposure/vex/{symbol}?at=...``.

    ``vex_interpretation`` is a plain-English narrative summarising the
    prevailing vanna posture — safe to surface verbatim.
    """

    symbol: str
    underlying_price: Optional[float]
    as_of: str
    net_vex: Optional[float]
    vex_interpretation: Optional[str]
    strikes: List[VexStrikeRow]

    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf


class ChexStrikeRow(TypedDict, total=False):
    """One per-strike row of the CHEX (charm exposure) breakdown."""

    strike: Optional[float]
    call_chex: Optional[float]
    put_chex: Optional[float]
    net_chex: Optional[float]


class ChexResponse(TypedDict, total=False):
    """Per-strike CHEX breakdown from ``GET /v1/exposure/chex/{symbol}?at=...``.

    ``chex_interpretation`` is a plain-English narrative for the charm
    regime — safe to surface verbatim.
    """

    symbol: str
    underlying_price: Optional[float]
    as_of: str
    net_chex: Optional[float]
    chex_interpretation: Optional[str]
    strikes: List[ChexStrikeRow]


# ─── Account / Reference / System ────────────────────────────────────────────
#
# Typed models for the small endpoints that don't fit anywhere else:
#   - ``GET /v1/account``      — quota & plan
#   - ``GET /v1/tickers``      — list of available tickers (also serves as
#                                 the historical coverage table — see SDK
#                                 docs; tests on this repo target the
#                                 coverage shape, not this generic shape)
#   - ``GET /v1/symbols``      — symbols with live data
#   - ``GET /v1/options/{t}``  — option-chain metadata (expirations + strikes)
#   - ``GET /health``          — health check (public)

    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf


class AccountResponse(TypedDict, total=False):
    """Account info & quota from ``GET /v1/account``.

    Note ``daily_limit`` and ``remaining`` are **strings, not ints** —
    numeric (e.g. ``"1000"``) on bounded plans, literal ``"unlimited"``
    on Alpha / Enterprise tiers. Only ``usage_today`` is a true integer.
    """

    user_id: Optional[str]
    email: Optional[str]
    plan: Optional[str]
    # Numeric string on bounded plans; ``"unlimited"`` on uncapped tiers.
    daily_limit: Optional[str]
    usage_today: Optional[int]
    remaining: Optional[str]
    resets_at: Optional[str]

    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf


class TickersResponse(TypedDict, total=False):
    """List of available stock tickers from ``GET /v1/tickers``.

    Note: on the Historical API, the ``tickers()`` method actually returns
    a coverage table (different shape — see ``FlashAlphaHistorical.tickers``
    docstring). This generic shape is included for completeness / parity
    with the live SDK; integration tests on this repo target the coverage
    shape directly.
    """

    tickers: List[str]
    count: Optional[int]

    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf


class SymbolsResponse(TypedDict, total=False):
    """Currently queried symbols with live data from ``GET /v1/symbols``."""

    symbols: List[str]
    count: Optional[int]
    # Free-form note from the server (e.g. coverage caveats).
    note: Optional[str]
    # ISO timestamp of the last refresh of the symbol list.
    last_updated: Optional[str]

    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf


class OptionsMetaExpiration(TypedDict, total=False):
    """One per-expiry row of the option-chain metadata."""

    # ``"yyyy-MM-dd"`` of the expiry.
    expiration: Optional[str]
    strikes: List[float]


class OptionsMetaResponse(TypedDict, total=False):
    """Option-chain metadata from ``GET /v1/options/{ticker}``.

    Returns the list of expirations and the strikes available at each
    expiry.
    """

    symbol: Optional[str]
    expirations: List[OptionsMetaExpiration]
    expiration_count: Optional[int]
    total_contracts: Optional[int]

    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf


class HealthResponse(TypedDict, total=False):
    """Public health-check response from ``GET /health``."""

    status: Optional[str]


# ─── Screener ────────────────────────────────────────────────────────────────
#
# Typed model for ``POST /v1/screener``.
#
# Same envelope shape as the live API: a ``meta`` block + a ``data`` list of
# rows. Rows are intentionally untyped — ``select`` and ``formulas`` make
# the row shape user-controlled, so the canonical type is
# ``List[Dict[str, Any]]``.

    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf


class ScreenerMeta(TypedDict, total=False):
    """Query metadata returned with every screener response."""

    total_count: Optional[int]
    returned_count: Optional[int]
    universe_size: Optional[int]
    offset: Optional[int]
    limit: Optional[int]
    tier: Optional[str]
    # ET wall-clock timestamp the result set was computed at.
    as_of: Optional[str]


class ScreenerResponse(TypedDict, total=False):
    """Screener envelope from ``POST /v1/screener``.

    The ``data`` list rows are intentionally typed as ``List[Dict[str, Any]]``
    because the row shape is user-controlled — ``select`` chooses which fields
    are returned and ``formulas`` (Alpha+) adds computed columns.
    """

    meta: ScreenerMeta
    # Rows are select-dependent; left untyped. Read with ``row["symbol"]`` etc.
    data: List[Dict[str, Any]]

    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf

# ── sell-window ─────────────────────────────────────────────────────
#
# Own response shape: not the StrategyDecisionResponse envelope.


class SellWindowLeg(TypedDict, total=False):
    """One contract of a sell-window trade."""

    side: Literal["sell", "buy"]
    # Contracts per unit of the trade: 2 for the sold body of put_bwb, otherwise 1.
    quantity: int
    type: Literal["call", "put"]
    strike: float
    # The contract's own delta when the answer was served (negative for puts).
    delta: float
    bid: float
    ask: float


class SellWindowCandidate(TypedDict, total=False):
    """One trade to consider on a sell window."""

    structure: Literal[
        "short_put",
        "short_call",
        "short_strangle",
        "short_straddle",
        "tail_hedged_put",
        "put_credit_spread",
        "put_bwb",
    ]
    # expiry: hold to expiration. tp50: close at half of the credit, else hold.
    exit: Literal["expiry", "tp50"]
    # Absent when no option chain could be loaded for the answer.
    legs: List[SellWindowLeg]
    # Net credit per share at mid. Multiply by 100 for one unit in dollars.
    mid_credit: float


class SellWindowWindow(TypedDict, total=False):
    """One of the four windows, named by its listed expiry."""

    # Absent when no listed expiry falls in the window's range.
    expiry: str
    days_to_expiry: int
    action: Literal["sell", "skip", "unavailable"]
    # Present only when action is "sell". Can be empty: a trade whose legs
    # cannot all be found in the chain is left out.
    candidates: List[SellWindowCandidate]


class SellWindowResponse(TypedDict, total=False):
    """sell-window answer from ``GET /v1/strategies/sell-window/{symbol}``?at=....

    ``spot``, ``quoted_at`` and ``legs_indicative`` are present when a window sells
    and an option chain could be loaded.
    When ``legs_indicative`` is true the quotes are from before that session's
    09:35 ET entry: call again at or after 09:35 ET for the strikes to trade.
    """

    symbol: str
    # yyyy-MM-dd. The trading session the answer applies to.
    session: str
    spot: float
    quoted_at: str
    legs_indicative: bool
    # Always four entries: same day, then about one week, two weeks, one month.
    windows: List[SellWindowWindow]
    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf


# ── Expiry impact / strike dependency (SPY, QQQ) ────────────────────
#
# Typed models for ``GET /v1/exposure/expiry-impact/{symbol}?at=...`` and
# ``GET /v1/exposure/strike-dependency/{symbol}?at=...`` (Growth+; Growth: the last
# 12 months, Alpha: the full archive). Both responses
# carry the same metadata fields (``GammaContextMetadata``). Every ``*_usd``
# value is GEX in USD per 1% move; ``*_pct`` values are 0-100. Timestamps are
# ISO-8601 UTC strings and expiries are ``yyyy-MM-dd`` strings.


class GammaContextReason(TypedDict, total=False):
    """One machine-coded reason behind ``data_status``."""

    code: str
    message: str
    # Excluded-contract count for exclusion reasons, otherwise None.
    contract_count: Optional[int]


class GammaContextMetadata(TypedDict, total=False):
    """Metadata shared by the expiry impact and strike dependency responses."""

    symbol: str
    underlying_price: float
    # SHA-256 fingerprint of the captured inputs; identical inputs give identical IDs.
    snapshot_id: str
    generated_at: str
    quote_at: Optional[str]
    greeks_oldest_at: Optional[str]
    greeks_newest_at: Optional[str]
    calculation_version: str
    pricing_basis: str
    # ``partial`` in normal operation (open-interest vintage is unknown), ``stale``
    # when an input predates the market-session freshness cutoff, ``unavailable``
    # when no contract qualifies.
    data_status: str
    reasons: List[GammaContextReason]
    oi_as_of: Optional[str]
    oi_vintage_status: str
    eligible_contract_count: int
    rejected_contract_count: int
    observed_min_strike: Optional[float]
    observed_max_strike: Optional[float]
    gex_unit: str
    sign_convention: str
    analysis_type: str


class GammaTotals(TypedDict, total=False):
    """Gross, net, call and put GEX (USD per 1% move) and the contract count."""

    gross_gex_usd: float
    net_gex_usd: float
    call_gex_usd: float
    put_gex_usd: float
    contract_count: int
    # Present on ``excluding_expiry`` only: ``available``, ``zero_gross_exposure``
    # or ``no_remaining_contracts``.
    status: str


class GammaExpiryRow(GammaTotals, total=False):
    """One expiry's share of the gamma at a strike (``by_expiry`` row)."""

    expiry: str
    valuation_cutoff_at: str
    last_trading_at: str
    last_trading_status: str
    settlement_at: Optional[str]
    settlement_status: str
    calendar_days_to_expiry: int
    gross_share_pct: Optional[float]
    # Omitted when null.
    share_of_strike_gross_pct: float


class GammaStrikeImpact(TypedDict, total=False):
    """One strike's current, excluded and remaining gross/net GEX."""

    strike: float
    distance_from_spot_pct: float
    current_gross_gex_usd: float
    current_net_gex_usd: float
    excluded_gross_gex_usd: float
    excluded_net_gex_usd: float
    remaining_gross_gex_usd: float
    remaining_net_gex_usd: float
    excluded_share_at_strike_pct: Optional[float]


class GammaRemovalImpact(TypedDict, total=False):
    """What changes when the selected expiry is excluded."""

    # ``100 × excluded gross / current gross``. Null when current gross is zero.
    removed_gross_share_pct: Optional[float]
    retained_gross_share_pct: Optional[float]
    # ``remaining net − current net`` (minus the excluded net).
    net_gex_change_usd: float
    net_sign_before: str
    net_sign_after: str
    net_sign_changed: Optional[bool]
    # Top ``limit`` strikes by gross removed.
    largest_gross_reductions: List[GammaStrikeImpact]
    # Top ``limit`` strikes by gross remaining.
    strongest_remaining_concentrations: List[GammaStrikeImpact]


class GammaContextFact(TypedDict, total=False):
    """A plain-language statement with its supporting values."""

    code: str
    text: str
    # Keys vary by ``code``.
    supporting_values: Dict[str, Any]


class ExpiryImpactResponse(GammaContextMetadata, total=False):
    """Expiry impact from ``GET /v1/exposure/expiry-impact/{symbol}?at=...`` (Growth+).

    Compares the current SPY or QQQ gamma distribution with the same captured
    inputs after excluding one expiry. Spot, Greeks and open interest are held
    fixed, so this measures how much of today's concentration depends on one
    maturity. It is not a forecast of post-expiry prices, dealer hedging or the
    next session's chain.
    """

    selected_expiry: str
    selection_source: str
    available_expiries: List[str]
    # The whole eligible chain.
    current: GammaTotals
    # The selected expiry.
    excluded_expiry: GammaTotals
    # The chain without the selected expiry.
    excluding_expiry: GammaTotals
    impact: GammaRemovalImpact
    # Every eligible strike, whatever ``limit`` is.
    strikes: List[GammaStrikeImpact]
    facts: List[GammaContextFact]
    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf


class StrikeDependencyResponse(GammaContextMetadata, total=False):
    """Strike dependency from ``GET /v1/exposure/strike-dependency/{symbol}?at=...`` (Growth+).

    Attributes the gamma at one exact observed SPY or QQQ strike to its expiries:
    does the level depend on a single maturity? It reports concentration at that
    strike, not a support/resistance probability.
    """

    strike: float
    distance_from_spot_pct: float
    gross_gex_usd: float
    net_gex_usd: float
    call_gex_usd: float
    put_gex_usd: float
    contract_count: int
    by_expiry: List[GammaExpiryRow]
    dominant_expiry: Optional[str]
    dominant_expiry_share_pct: Optional[float]
    # Response envelope, present on every successful response.
    endpoint_version: str
    data_as_of: DataAsOf
    archive_as_of: ArchiveAsOf
