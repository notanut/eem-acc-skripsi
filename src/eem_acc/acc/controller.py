"""Adaptive Concurrency Controller (AIMD), implementing revised Section III-C.

Once every `n_c` completed attempts (one control interval) the window W is updated
from that interval's attempts only:

    F   = fraction of the interval's attempts that are overload signals: 429, 503, 504 or a client timeout
          (status.OVERLOAD; D21, D38)
    dL  = (p95 latency of the interval's HTTP 200 attempts and timeouts (at T_out) - L_ctrl) / L_ctrl,
          L_ctrl = kappa * L_target (kappa = 1: base algorithm; D22). No such attempt: no latency sample, and the
          window is HELD unless the throttle branch fires (D30; before: dL = 0, which grew the window)

    if use_throttle_branch and F > 0:          W <- max(W_min, floor(W * (1 - beta * F)))
    elif use_latency_branch and dL > epsilon:  W <- max(W_min, floor(W * (1 - alpha * dL)))
    elif (not use_latency_branch) or dL <= 0:  W <- min(W + 1, W_max)
    else:                                      hold   (tolerance band 0 < dL <= epsilon)

429/503/504 responses and other errors are not latency samples (only HTTP 200 and client timeouts are). Stated in Section III-C (docs/section3_patch_v2.md).

Config flags exist so the same class also implements the ablations/baselines
(no-throttle-branch, no-latency-branch, additive-only, fixed window via `frozen`).
There are NO default values for the hyperparameters: they are experimental decisions.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np


from ..status import LATENCY_SAMPLE, OVERLOAD as OVERLOAD_STATUSES
_FLOOR_EPS = 1e-9   # guards floor() against float error, e.g. 12*(1-0.5*25/30) = 6.999999999999999 (exactly 7)


@dataclass(frozen=True)
class ACCConfig:
    alpha: float
    beta: float
    epsilon: float
    w0: int
    w_min: int
    w_max: int
    n_c: int
    l_target: float
    use_throttle_branch: bool = True
    use_latency_branch: bool = True
    multiplicative_decrease: bool = True   # False -> "additive-only" ablation (never decreases)
    frozen: bool = False                   # True -> fixed window baseline (W stays at w0)
    kappa: float = 1.0                     # controller target L_ctrl = kappa * l_target (l_target = the SLO); 1 = paper's base
    validation: str = "none"               # window validation (RQ2 follow-up, docs/rq2_followup_design.md):
                                           # "none" = paper's ACC; "half" = RFC 7661 style (grow only if the
                                           # interval's peak in-use >= W/2 or the window was limiting);
                                           # "limited" = grow only if the window was limiting in the interval

    def __post_init__(self) -> None:
        if not (1 <= self.w_min <= self.w0 <= self.w_max):
            raise ValueError("need 1 <= w_min <= w0 <= w_max")
        if self.n_c < 1:
            raise ValueError("n_c must be >= 1")
        if self.l_target <= 0:
            raise ValueError("l_target must be > 0")
        if not (0 < self.kappa <= 1):
            raise ValueError("kappa must be in (0, 1]")
        if self.validation not in ("none", "half", "limited"):
            raise ValueError("validation must be 'none', 'half' or 'limited'")

    @property
    def l_ctrl(self) -> float:
        return self.kappa * self.l_target


class ACCController:
    def __init__(self, cfg: ACCConfig):
        self.cfg = cfg
        self.window = int(cfg.w0)
        self._buf: list[tuple[int, float]] = []   # (status, server latency) of current interval
        self.n_updates = 0
        self.trace: list[tuple[float, int, float, float]] = []  # (t, W after update, F, dL)
        self._peak_in_use = 0          # largest in-use count at a grant in the current interval (validation only)
        self._limiting = False         # a grant filled the window or a call waited for a slot in this interval

    def observe_grant(self, in_use: int, limit: int, waited: bool = False) -> None:
        """Called by the gateway on every slot grant; used only by window validation."""
        self._peak_in_use = max(self._peak_in_use, int(in_use))
        if waited or in_use >= limit:
            self._limiting = True

    def _may_grow(self, w: int) -> bool:
        v = self.cfg.validation
        if v == "none":
            return True
        if v == "limited":
            return self._limiting
        return self._limiting or 2 * self._peak_in_use >= w          # "half" (RFC 7661 Section 4.3/4.4)

    # -- signals -------------------------------------------------------------
    @staticmethod
    def throttle_rate(buf: list[tuple[int, float]]) -> float:
        return sum(1 for s, _ in buf if s in OVERLOAD_STATUSES) / len(buf)

    def latency_degradation(self, buf: list[tuple[int, float]]) -> float | None:
        ok = [lat for s, lat in buf if s in LATENCY_SAMPLE]
        if not ok:
            return None                     # no latency sample in this interval
        p95 = float(np.percentile(ok, 95))
        return (p95 - self.cfg.l_ctrl) / self.cfg.l_ctrl

    # -- update --------------------------------------------------------------
    def next_window(self, w: int, f: float, dl: float | None) -> int:
        c = self.cfg
        if c.use_throttle_branch and f > 0:
            if not c.multiplicative_decrease:
                return w
            return max(c.w_min, math.floor(w * (1.0 - c.beta * f) + _FLOOR_EPS))
        if c.use_latency_branch and dl is None:
            return w                        # no latency sample: hold (D30)
        if c.use_latency_branch and dl > c.epsilon:
            if not c.multiplicative_decrease:
                return w
            return max(c.w_min, math.floor(w * (1.0 - c.alpha * dl) + _FLOOR_EPS))
        if (not c.use_latency_branch) or dl <= 0:  # (dl is not None here when the latency branch is used)
            return min(w + 1, c.w_max) if self._may_grow(w) else w
        return w

    def record(self, status: int, latency: float, now: float = 0.0) -> bool:
        """Feed one completed attempt. Returns True if the window was updated."""
        self._buf.append((status, float(latency)))
        if len(self._buf) < self.cfg.n_c:
            return False
        buf, self._buf = self._buf, []
        f = self.throttle_rate(buf)
        dl = self.latency_degradation(buf)
        if not self.cfg.frozen:
            self.window = self.next_window(self.window, f, dl)
        self._peak_in_use, self._limiting = 0, False
        self.n_updates += 1
        self.trace.append((float(now), self.window, f, dl))
        return True

    # -- checkpointing -------------------------------------------------------
    def state_dict(self) -> dict[str, Any]:
        return {"window": self.window, "buf": list(self._buf), "n_updates": self.n_updates,
                "trace": list(self.trace), "peak_in_use": self._peak_in_use, "limiting": self._limiting}

    def load_state_dict(self, s: dict[str, Any]) -> None:
        self.window = int(s["window"])
        self._buf = [tuple(x) for x in s["buf"]]
        self.n_updates = int(s["n_updates"])
        self.trace = [tuple(x) for x in s["trace"]]
        self._peak_in_use = int(s.get("peak_in_use", 0))
        self._limiting = bool(s.get("limiting", False))
