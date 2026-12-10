# Review record: RQ2 follow-up code and design, version 1 (2026-12-10)

Prompt: `reviews/2026-12-10-rq2-followup-code-review-prompt.md`; fresh-context subagent, read-only. It ran a few
in-memory spot checks, two of them on a test seed (100) and a fresh seed (200); those numbers were used for
nothing and are not reported. An `fdev` run on version 1 had already started; it was stopped after about 3,600 of
20,520 units and discarded (old root `/home/claude/rq2fu`, not in the repository).

| Finding | Verdict | Action |
|---|---|---|
| B1: resume and `fselect` did not check results against the current code; `fselect` did not require a complete `fdev` | Correct | Results carry a hash of `baselines.py` + `controller.py`; `check_results` refuses foreign or stale results; `fselect` requires all `fdev` units; `ftest`/`fnew` require `fselect`; new result root. Tests added. |
| U1: Vegas held the limit on intervals with only overload responses (library decreases on didDrop) | Correct | Vegas decreases on such intervals; the wrong test comment ("hold, like ACC") corrected. |
| U2: Vegas used a continuous log10; the library's is integer | Correct | `_log10 = max(1, int(log10(int(limit))))`, α and β integer. Test added. |
| D1: Gradient and Vegas do not know the SLO; with the planned grids they cannot pass CAP-steady | Correct | User decision: wider grids, about the same budget (Gradient 270, Vegas 243); design version 2. |
| D2: N-CAP-ramp is a CAP-drop variant and its recovery window was cut to 20 s | Correct | User decision: steps at 30/45/60/75 s; called a CAP-drop variant in the design. |
| M1: Gradient long-RTT average (1/L instead of the library's warm-up mean + 2/(L+1)); √ queue not integer | Correct | Matched to the library. Test added. |
| M2: tie-break should end on the tag | Correct | Added for the follow-up families only (original selection unchanged). Test added. |
| M3: reproducibility check only in an uncommitted script | Correct | `experiments/analyze_rq2_followup.py` committed with tests. |
| M4: baseline trace field 3 differs from ACC's; validation flags missing from `state_dict` | Correct | Trace documented; flags saved and restored. Test added. |

The original RQ2 hashes stay pinned by `tests/test_rq2_followup.py` and pass.

## Re-review of the fixes (fresh-context subagent, read-only, no simulations)

It confirmed the original RQ2 unit ids and spec hashes (all 20,460) are unchanged against commit 653f343.

| Finding | Verdict | Action |
|---|---|---|
| BUG: the code hash was read from disk per unit, not from the code that ran; it left out gateway/metrics/sim | Correct | Hash computed once at import (`CODE_HASH`), over `baselines.py`, `controller.py`, `gateway.py`, `metrics.py`, `sim.py`, `scenarios.py`; `check_results` also compares the stored `source_hash`. |
| BUG: the analysis did not check its inputs | Correct | It requires complete `ftest`/`fnew` from the current code and the selection file's `fdev` digest. |
| UNFAIR: only Gradient lost n_c = 8 | Correct | n_c {8, 16, 32} restored; queue {2, √} instead (still 270). |
| DESIGN: the Vegas overload-only decrease depends on which library path is the reference | Correct | Stated as a deliberate choice that never favours Vegas (design and code). |
| DESIGN: F3 did not name the tested metric; stale counts (513, 243) | Correct | The during-window overload is the tested metric (SLO descriptive); 540 configurations, 21,600 units. |
| MINOR: warm-up mean kept a ×0.95 step that the library's sum/count overwrites | Correct | Raw sum / count during warm-up. |
| MINOR: NaN passed the reproducibility check; seed count not compared | Correct | NaN and a seed count other than 10 count as a mismatch. Tests added. |
| MINOR: recovery counted only "recovered" | Correct | All three statuses counted. |
| MINOR: selection file not tied to a result root | Correct | `fdev_digest` stored and checked. |
| MINOR: F1 and F3 had no tests | Correct | Synthetic tests added. |

## Guard tests that failed after the follow-up commit (7d8dd3a)

Full pytest found four failures that commit 7d8dd3a had introduced: the S3.4/S3.5 protocol guards
(`test_d188_s34_code_is_unchanged...`, `test_end_to_end_on_the_real_runner`,
`test_the_d212_repin_changes_only_the_chain_and_notebook_06`, `test_d188_finds_a_changed_s34_behaviour_module`) compared
the S3.4 snapshot with the *working tree*, which the follow-up legitimately extends (the RQ2 simulator modules are in
the S3.4 protocol file set because RQ3 uses the gateway and ACC). These guards are about the code the S3.5 chain ran
with, so they now read the protocol sources at the freeze (22caee6) or at 653f343 (last commit before the follow-up).
A new test checks that everything that differs from the S3.4 snapshot in the working tree lies in the RQ2 simulator
modules, never in `stage3/`. The original-RQ2 hash pins and the hook-on/hook-off identity tests stay. Also failing:
the study-guide map (three new files); the guide now has a follow-up section (EN and ID, chapter 04) and map rows.

## Accuracy check of the results write-up (fresh-context subagent, read-only)

No errors: every number in the evidence README, the full draft's Section IV-C8 and the Chapter V sentence matched the
CSVs. Applied:
- **Overclaim.** The write-up left out the selected Vegas in the new regimes (6 of 8, score 0.968, failing the same
  rate-limited cells). It is now stated, and the Gradient and AIMD rows are in the README.
- **Minor.**
  - N-CAP-ramp is now called a CAP-drop variant.
  - The text says "version 2, revised after a discarded partial development run".
  - The budget is stated per family (243 / 270 / 27).
  - The causal "so" about SLO-unaware limiters is replaced by what failed.
  - "Largest window" is now the per-run maximum, and the pre-specified mean window has been added.
  - The event-window SLO violation is labelled descriptive.
  - Chapter V's wording is tightened ("re-implementations", "all 8 original loaded cells on development seeds").
