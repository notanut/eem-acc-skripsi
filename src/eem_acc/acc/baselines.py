"""Adaptive baseline controllers for the RQ2 follow-up (docs/rq2_followup_design.md, 2026-12-10).

Each class has the interface the gateway uses for ACCController:
    .window, .record(status, latency, now) -> bool (True if a control interval ended), .trace, .n_updates,
    .observe_grant(in_use, limit, waited)  (called by the gateway on every slot grant)

All three work on the same control interval as ACC: every `n_c` finished attempts. Latency samples are the
interval's HTTP 200 attempts and client timeouts (at T_out), as for ACC; an interval "dropped" if any attempt was an
overload signal (429, 503, 504 or a client timeout). `inflight` is the largest number of slots in use at any grant
during the interval (the analogue of the in-flight count the Netflix limiters check against limit / 2).

- GradientController follows Netflix concurrency-limits Gradient2Limit (v0.3.x `_update`): a long-term
  exponential average of the RTT, a gradient clamp(tolerance * longRtt / shortRtt, 0.5, 1), new = gradient * limit
  + queue, exponential smoothing, and no change while inflight < limit / 2. Drops are ignored, as in the library.
- VegasController follows Netflix VegasLimit: rtt_noload = minimum interval RTT (re-probed every
  probe_multiplier * limit intervals, without the library's random jitter), queue = ceil(limit * (1 - noload / rtt)),
  decrease on a drop, no change while inflight * 2 < limit, then the threshold / alpha / beta rule with log10
  functions scaled by alpha_factor and beta_factor, and exponential smoothing.
- AIMDDropController follows Netflix AIMDLimit: on a drop, limit * backoff; else, if inflight * 2 >= limit,
  limit + increase. It reacts to overload signals only (no latency signal), like a client-side 429 limiter.

Simplifications are listed in the design document (interval statistics instead of per-request samples, no jitter).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np

from ..status import LATENCY_SAMPLE, OVERLOAD


def _log10(x: float) -> float:
    """log10 with a floor of 1 (Netflix Log10RootFunction returns at least 1 for small limits)."""
    return max(1.0, math.log10(max(x, 1.0)))


@dataclass(frozen=True)
class GradientConfig:
    tolerance: float
    smoothing: float
    long_window: int          # intervals in the long-term exponential average
    queue: str                # "2", "4" or "sqrt" (queue allowance added to gradient * limit)
    n_c: int
    w0: int
    w_min: int
    w_max: int


@dataclass(frozen=True)
class VegasConfig:
    alpha_factor: float       # alpha = alpha_factor * log10(limit)
    beta_factor: float        # beta = beta_factor * log10(limit)
    smoothing: float
    probe_multiplier: int     # re-probe rtt_noload every probe_multiplier * limit intervals
    n_c: int
    w0: int
    w_min: int
    w_max: int


@dataclass(frozen=True)
class AIMDDropConfig:
    backoff: float            # limit * backoff on a drop
    increase: int             # limit + increase otherwise (when not app-limited)
    n_c: int
    w0: int
    w_min: int
    w_max: int


class _IntervalController:
    """Shared interval bookkeeping. Subclasses implement _update(lat_samples, dropped, inflight) -> float limit."""

    def __init__(self, n_c: int, w0: int, w_min: int, w_max: int):
        if not (1 <= w_min <= w0 <= w_max) or n_c < 1:
            raise ValueError("need 1 <= w_min <= w0 <= w_max and n_c >= 1")
        self.n_c, self.w_min, self.w_max = int(n_c), int(w_min), int(w_max)
        self.limit = float(w0)              # estimated limit (float, as in the libraries)
        self.window = int(w0)
        self._buf: list[tuple[int, float]] = []
        self._inflight = 0
        self.n_updates = 0
        self.trace: list[tuple[float, int, float, Any]] = []

    def observe_grant(self, in_use: int, limit: int, waited: bool = False) -> None:
        self._inflight = max(self._inflight, int(in_use))

    def _clamp(self, x: float) -> float:
        return float(min(self.w_max, max(self.w_min, x)))

    def record(self, status: int, latency: float, now: float = 0.0) -> bool:
        self._buf.append((status, float(latency)))
        if len(self._buf) < self.n_c:
            return False
        buf, self._buf = self._buf, []
        inflight, self._inflight = self._inflight, 0
        lat = [l for s, l in buf if s in LATENCY_SAMPLE]
        f = sum(1 for s, _ in buf if s in OVERLOAD) / len(buf)
        self.limit = self._clamp(self._update(lat, f > 0, inflight))
        self.window = max(self.w_min, int(self.limit))
        self.n_updates += 1
        self.trace.append((float(now), self.window, f, inflight))
        return True

    def _update(self, lat: list[float], dropped: bool, inflight: int) -> float:   # pragma: no cover
        raise NotImplementedError


class GradientController(_IntervalController):
    def __init__(self, cfg: GradientConfig):
        super().__init__(cfg.n_c, cfg.w0, cfg.w_min, cfg.w_max)
        if cfg.queue not in ("2", "4", "sqrt") or not (0 < cfg.smoothing <= 1) or cfg.long_window < 1:
            raise ValueError("bad GradientConfig")
        self.cfg = cfg
        self.long_rtt: float | None = None

    def _queue(self) -> float:
        q = self.cfg.queue
        return math.sqrt(self.limit) if q == "sqrt" else float(q)

    def _update(self, lat, dropped, inflight):
        if not lat:
            return self.limit                                    # no latency sample: hold (as ACC)
        short = float(np.mean(lat))
        if short <= 0:
            return self.limit
        a = 1.0 / self.cfg.long_window
        self.long_rtt = short if self.long_rtt is None else (1 - a) * self.long_rtt + a * short
        long_ = self.long_rtt
        if long_ / short > 2:                                    # Gradient2: let the baseline drift down
            self.long_rtt = self.long_rtt * 0.95
        if inflight < self.limit / 2:                            # app-limited: no change
            return self.limit
        gradient = max(0.5, min(1.0, self.cfg.tolerance * long_ / short))
        new = self.limit * gradient + self._queue()
        return self.limit * (1 - self.cfg.smoothing) + new * self.cfg.smoothing


class VegasController(_IntervalController):
    def __init__(self, cfg: VegasConfig):
        super().__init__(cfg.n_c, cfg.w0, cfg.w_min, cfg.w_max)
        if not (0 < cfg.smoothing <= 1) or cfg.probe_multiplier < 1 or cfg.beta_factor < cfg.alpha_factor:
            raise ValueError("bad VegasConfig")
        self.cfg = cfg
        self.rtt_noload: float | None = None
        self.probe_count = 0

    def _update(self, lat, dropped, inflight):
        c = self.cfg
        if not lat:
            return self.limit
        rtt = float(np.mean(lat))
        if rtt <= 0:
            return self.limit
        self.probe_count += 1
        if self.probe_count >= c.probe_multiplier * self.limit:  # re-probe the no-load RTT
            self.probe_count = 0
            self.rtt_noload = rtt
            return self.limit
        if self.rtt_noload is None or rtt < self.rtt_noload:
            self.rtt_noload = rtt
            return self.limit
        lim = self.limit
        if dropped:
            new = lim - _log10(lim)
        elif inflight * 2 < lim:                                 # app-limited: no change
            return lim
        else:
            queue = math.ceil(lim * (1 - self.rtt_noload / rtt))
            lg = _log10(lim)
            alpha, beta, threshold = c.alpha_factor * lg, c.beta_factor * lg, lg
            if queue <= threshold:
                new = lim + beta
            elif queue < alpha:
                new = lim + lg
            elif queue > beta:
                new = lim - lg
            else:
                return lim
        new = self._clamp(new)
        return (1 - c.smoothing) * lim + c.smoothing * new


class AIMDDropController(_IntervalController):
    def __init__(self, cfg: AIMDDropConfig):
        super().__init__(cfg.n_c, cfg.w0, cfg.w_min, cfg.w_max)
        if not (0 < cfg.backoff < 1) or cfg.increase < 1:
            raise ValueError("bad AIMDDropConfig")
        self.cfg = cfg

    def _update(self, lat, dropped, inflight):
        if dropped:
            return math.floor(self.limit * self.cfg.backoff + 1e-9)
        if inflight * 2 >= self.limit:
            return self.limit + self.cfg.increase
        return self.limit
