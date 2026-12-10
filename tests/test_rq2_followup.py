"""RQ2 follow-up (docs/rq2_followup_design.md): adaptive baselines, ACC window validation, new regimes."""

import importlib.util
import math
import sys
from pathlib import Path

import pytest

from eem_acc import scenarios as S
from eem_acc.acc import ACCConfig, ACCController
from eem_acc.acc.baselines import (AIMDDropConfig, AIMDDropController, GradientConfig, GradientController,
                                   VegasConfig, VegasController)
from eem_acc.sim import run_scenario

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
_spec = importlib.util.spec_from_file_location("run_rq2", ROOT / "experiments" / "run_rq2.py")
run_rq2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(run_rq2)

FROZEN = dict(alpha=0.25, beta=0.25, epsilon=0.05, n_c=32, kappa=0.8)


def test_original_spec_hashes_are_unchanged():
    """Adding the follow-up fields must not change the hashes of the original RQ2 units."""
    assert run_rq2.spec_hash("CAP-drop", 32, S.acc_method(**FROZEN), 100) == "e78309bbd8f12119"
    assert run_rq2.spec_hash("RATE-steady", 96, S.fixed_method(20), 3) == "985a9128b90fd57f"
    assert run_rq2.spec_hash("CAP-burst", 8, S.pacer_method(15.0), 0) == "19353268eecd5312"


def test_original_grids_and_cells_are_unchanged():
    assert len(S.acc_grid_methods()) == 243 and len(S.dev_methods()) == 270
    assert S.loaded_cells() == [("CAP-steady", 8), ("CAP-steady", 32), ("CAP-steady", 96), ("RATE-steady", 96),
                                ("CAP-drop", 32), ("CAP-drop", 96), ("CAP-burst", 32), ("CAP-burst", 96)]


def test_new_regimes_have_eight_loaded_cells_and_differ_from_the_original_ones():
    assert S.new_loaded_cells() == [("N-CAP-mid", 32), ("N-CAP-mid", 96), ("N-RATE-low", 32), ("N-RATE-low", 96),
                                    ("N-CAP-ramp", 32), ("N-CAP-ramp", 96), ("N-mixed", 32), ("N-mixed", 96)]
    assert not set(S.NEW_SCENARIOS) & set(S.SCENARIOS)
    assert not set(S.NEW_SEEDS) & (set(S.DEV_SEEDS) | set(S.TEST_SEEDS))


def test_grid_sizes_and_unique_tags():
    g = S.followup_grid_methods()
    assert {k: len(v) for k, v in g.items()} == {"gradient": 243, "vegas": 243, "aimd_drop": 27}
    tags = [S.method_tag(m) for ms in g.values() for m in ms]
    assert len(tags) == len(set(tags))
    assert S.method_tag(S.acc_method(**FROZEN, validation="half")).endswith("_valhalf")
    assert S.method_tag(S.acc_method(**FROZEN)) == "acc_a0.25_b0.25_e0.05_n32_k0.8"


def _acc(validation):
    return ACCController(ACCConfig(alpha=0.25, beta=0.25, epsilon=0.05, w0=8, w_min=1, w_max=128, n_c=2,
                                   l_target=0.45, kappa=0.8, validation=validation))


def _healthy_interval(c, peak=None, limiting=False):
    if peak is not None:
        c.observe_grant(peak, c.window, limiting)
    c.record(200, 0.1)
    c.record(200, 0.1)


def test_acc_without_validation_grows_as_before():
    c = _acc("none")
    _healthy_interval(c)
    assert c.window == 9


def test_validation_limited_grows_only_when_the_window_was_limiting():
    c = _acc("limited")
    _healthy_interval(c, peak=7)                 # 7 of 8 in use, nobody waited: not limiting
    assert c.window == 8
    _healthy_interval(c, peak=8)                 # the window was full
    assert c.window == 9
    _healthy_interval(c, peak=3, limiting=True)  # a call waited for a slot
    assert c.window == 10
    _healthy_interval(c)                         # flags reset after every interval
    assert c.window == 10


def test_validation_half_follows_rfc7661_half_window_rule():
    c = _acc("half")
    _healthy_interval(c, peak=3)                 # 3 < 8/2: non-validated, not limiting -> hold
    assert c.window == 8
    _healthy_interval(c, peak=4)                 # 4 >= 8/2: validated -> grow
    assert c.window == 9


def test_validation_never_blocks_a_decrease():
    c = _acc("limited")
    c.record(429, 0.02)
    c.record(200, 0.1)
    assert c.window < 8


def test_gradient_holds_when_app_limited_and_cuts_on_rising_latency():
    c = GradientController(GradientConfig(tolerance=1.5, smoothing=1.0, long_window=100, queue="2", n_c=1,
                                          w0=20, w_min=1, w_max=128))
    c.record(200, 0.2)                           # first sample sets long RTT; inflight 0 < 10 -> hold
    assert c.window == 20
    c.observe_grant(20, 20)
    c.record(200, 0.2)                           # gradient 1 (clamped) -> 20 + 2
    assert c.window == 22
    c.observe_grant(22, 22)
    c.record(200, 2.0)                           # latency x10 -> gradient clamped at 0.5 -> 11 + 2
    assert c.window == 13


def test_gradient_ignores_drops_and_holds_without_latency_samples():
    c = GradientController(GradientConfig(tolerance=2.0, smoothing=0.2, long_window=10, queue="sqrt", n_c=1,
                                          w0=8, w_min=1, w_max=128))
    c.record(429, 0.02)
    assert c.window == 8 and c.n_updates == 1


def test_vegas_increase_decrease_and_drop():
    c = VegasController(VegasConfig(alpha_factor=3, beta_factor=6, smoothing=1.0, probe_multiplier=100, n_c=1,
                                    w0=20, w_min=1, w_max=128))
    c.record(200, 0.2)                           # sets rtt_noload
    assert c.window == 20
    c.observe_grant(20, 20)
    c.record(200, 0.2)                           # queue 0 <= threshold -> + beta = 6 * log10(20)
    assert math.isclose(c.limit, 20 + 6 * math.log10(20))
    lim = c.limit
    c.observe_grant(30, 30)
    c.record(503, 0.02)                          # drop (no latency sample) -> hold, like ACC
    assert c.limit == lim
    c.observe_grant(30, 30)
    c.record(-1, 1.0)                            # timeout: a latency sample AND a drop -> limit - log10(limit)
    assert math.isclose(c.limit, lim - math.log10(lim))


def test_aimd_drop_backoff_and_app_limited_increase():
    c = AIMDDropController(AIMDDropConfig(backoff=0.5, increase=2, n_c=1, w0=16, w_min=1, w_max=128))
    c.record(200, 0.1)                           # inflight 0 * 2 < 16: hold
    assert c.window == 16
    c.observe_grant(8, 16)
    c.record(200, 0.1)
    assert c.window == 18
    c.record(429, 0.02)
    assert c.window == 9


@pytest.mark.parametrize("meth", [
    S.acc_method(**FROZEN, validation="half"), S.acc_method(**FROZEN, validation="limited"),
    S.followup_grid_methods()["gradient"][100], S.followup_grid_methods()["vegas"][100],
    S.followup_grid_methods()["aimd_drop"][10]])
def test_every_new_method_runs_and_is_deterministic(meth):
    a = run_scenario(S.build("CAP-steady", 8, meth, 0))["metrics"]
    b = run_scenario(S.build("CAP-steady", 8, meth, 0))["metrics"]
    assert a == b and a["goodput"] > 0


def test_new_scenario_runs():
    m = run_scenario(S.build("N-CAP-ramp", 8, S.acc_method(**FROZEN), 200))["metrics"]
    assert m["goodput"] > 0 and "recovery" in m


def test_grant_hook_does_not_change_acc_without_validation(monkeypatch):
    """The gateway now calls observe_grant; with validation 'none' the run must be identical without it."""
    sc = S.build("CAP-drop", 8, S.acc_method(**FROZEN), 101)
    with_hook = run_scenario(sc)
    monkeypatch.delattr(ACCController, "observe_grant")
    without = run_scenario(sc)
    assert with_hook == without
