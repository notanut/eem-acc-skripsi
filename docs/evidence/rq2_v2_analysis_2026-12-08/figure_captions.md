# Figure captions (draft for Chapter IV)

**fig_rq2_timeseries.** One test seed (100), M = 32, frozen ACC vs the scenario's best fixed window and the global fixed
window (W = 4). Top: window limit in force at dispatch, averaged per 2-s bin; when demand does not fill it (above the
dotted M line) the window does not constrain anything and keeps growing up to W_max = 128 (window inflation), which is
why the p95 latency spike after the capacity drop lasts several seconds. Middle: successful calls completed per second.
Bottom: p95 latency of HTTP 200 attempts and client timeouts per 2-s bin; dashed line: SLO (0.45 s). Shaded: event.
The re-simulated runs are checked to equal the stored test results.

**fig_rq2_frontier.** All test methods (10 test seeds): score = mean over the 8 loaded cells of goodput normalised by the
frozen dev denominators; x = worst loaded-cell SLO violation (log scale; values below 0.1% drawn at 0.1%). Filled =
meets all three limits (SLO <= 5%, success >= 99%, overload <= 10%) in every loaded cell; open markers may fail on
success or overload even when they lie left of the 5% line (e.g. W = 4 and 15/s fail call success in CAP-burst).

**fig_rq2_robustness.** Normalised goodput (mean over the scenario's loaded cells, test seeds) of the key methods; x and
hatching: the method violates a limit in some loaded cell of that scenario. Values above 1 occur because the
denominators are the best goodput of a FEASIBLE dev method; the colour scale clips at 1.05.
