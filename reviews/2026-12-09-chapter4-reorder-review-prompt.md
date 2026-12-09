# Review prompt: Chapter IV reordered (RQ1 first) and new Introduction motivation (2026-12-09)

Paste this into a second LLM together with `docs/paper_draft.md` and `docs/chapter4.md`. Ask for findings only.

---

On 2026-12-09 the authors made two decisions about the paper draft:

1. Chapter IV now presents RQ1 first. It has one shared setup section:
   - A. Experimental Setup: 1) RQ1 and RQ3: LLM Agents; 2) RQ2: Simulated Server
   - B. RQ1 Results
   - C. RQ2 Results
   - D. RQ3 Results
   - E. RQ4
   - F. Limitations

   A script renumbered the sections, tables and figures so that they follow their order of appearance:
   - Tables: II→VI, III→VII, IV→VIII, V→II, VI→III, VII→IV, VIII→V.
   - Figures: 1→2, 2→3, 3→4, 4→1.
   - The RQ2 limitations moved into F.
2. The Introduction no longer calls the system a "unified framework" (change W4). Change **[Δ N2]** now motivates the joint study by an RQ3 observation: overload hides drift. Without a concurrency limit, 56–61 drift errors per run were observed, against 78–82 with one.

Please check:
- **References.** Does every "Table N", "Fig. N" and "Section IV-X" reference point to the right content? Read each caption.
- **Reading order.** Does the new order read well? Is anything used before it is introduced?
- **N2.** Is it fair and accurate as a motivation?
   - It cites a result (Section IV-D) in the Introduction. Is that acceptable?
   - Does it fit Section III's statement that EEM and ACC "share no runtime signal"?
- **Section F.** Does merging the RQ2 limitations into F lose anything?

Report each finding as ERROR, OVERCLAIM or MINOR, with location, evidence and a fix.

## Fresh-context check already done (2026-12-09)

All 7 findings were verified and applied:

1. The IV-A intro now says "setup of RQ1–RQ3 (A; RQ4 reuses their selection sweeps)".
2. The RQ3 design now points forward to the closed-loop agents (Section IV-A2) and to the frozen configuration (Section IV-C1).
3. N2 is now scoped to "our simulated API", and the mechanism is stated (calls whose retries ran out never reached schema validation; Section IV-D3).
4. The RQ2 figures are now numbered by first citation: Fig. 2 frontier, Fig. 3 robustness, Fig. 4 time series. A test now checks the first-citation order of tables and figures.
5. D1 now cites Tables IX and X.
6. "(Section IV-B4)" was added for the crowded retrievals.
7. In Section III, the references to the scrub exceptions, the audit and the timing rules now point to Appendix D. "(Section IV)" was dropped after the validator.

Also: "Section IV-C" was made more precise as "Section IV-C2".

## Second opinion received (2026-12-09) and r5

The reviewer confirmed the renumbering, and withdrew their earlier claim that [38] was never cited. They raised
2 ERROR, 3 OVERCLAIM and several MINOR items. Each was verified before it was applied.

**ERRORs**
- **IV-A1, virtual clock:** the pointer now goes to Appendix D (Section III never describes the clock).
- **III-B audit:** now points to Appendix D.

**OVERCLAIMs**
- **B1:** "partly because near-duplicate reflections crowd" became an observation ("its retrievals were crowded").
- **N2:** rewritten.
  - It now motivates with the a-priori argument: "gateways commonly enforce limits before arguments are validated … one can mask the other".
  - The RQ3 observation is now an illustration (56.5–60.6 vs 79.6–81.5 drift errors per run, without the descriptive W = 4 cell).
  - "and from any memory of its errors", "interact" and "therefore" were dropped. Table IX shows notes per run about equal (20.4 vs 19.2).
  - The simulator's order (token bucket and hard cap before `suite.execute`) was confirmed in `rq3.py`.

**MINORs**
- **Equations:** numbered (1) J and (2) L_ctrl.
- **Section III pointers:** made precise (Appendix D, IV-A1, IV-A2, IV-C3, IV-C5 for CAP-burst, IV-C6, IV-A3/IV-D).
- **Section III opening:** "combines", plus "ACC changes which errors reach the agents and hence EEM (Section IV-D3)".
- **Fig. 1:** redrawn from its own cell code without the in-plot title, so the values are unchanged; the caption now names C1 and C3.
- **Table IX:** caption defines "notes created per run (merges not counted)".
- **RQ3 design:** moved to a new IV-A3, after the RQ2 setup.
- **Section F:**
  - RQ1/RQ3 first, all bullets.
  - The RQ2 dense-traffic bullet was reconciled with the 1–1.5% RQ3 load.
  - An RQ4 item was added.
  - The re-pin pointer is now "(Section IV-A1)".
  - A caveat that "overload hides drift" depends on the simulator's check order was added.

**Left to the user:** whether the Abstract, N1 and Section V should present RQ1 (EEM) before RQ2 (ACC).

**Fresh-context check of r5.** It found 5 findings. Each was verified; 4 were applied and 1 was kept:
- **N2** is now worded as an assumption: "if limits are enforced before arguments are validated, as we assume of API gateways … In our simulator, which checks its limits first, …".
- **IV-D3:** "never reach schema validation" became "were mostly rejected (429 or 503) before schema validation". Timed-out attempts were admitted and may have been executed (`rq3.py`, `hidden_execution`).
- **IV-C7:** the primary J averages the latency excess over all attempts, as in Eq. (1) (`metrics.py`: `mean_latency_excess_all_attempts`). The text had said "over all latency samples".
- **Section III-C:** now reads "Section IV-C5 reports the server's peak concurrency for CAP-burst".
- **Kept:** the F RQ2 bullet "(RQ3 adds four LLM agents, whose calls were 1–1.5% …)". This change of meaning is intended, as the second opinion asked.
- **Table IX caption:** now says that background J uses call success as its success term.

**Open:**
- **LLM J in Table IX:** resolved. `llm_J` is `J_rq3` (`analysis/secondary.py`), which is task success − 0.5 × mean latency excess − 0.5 × overload rate. The caption now says so.
- **"Drift errors / run":** resolved (user asked). In `agent/loop.py` `task_summary`, steps whose truth kind is "drift" or "silent_drift" are counted, as set by `apisuite/suite.py` (a validation or moved-operation error caused by drift, or a silent error in an HTTP 200 body). Calls that run out of retries carry truth "transient" and are not counted. Table IV and Table IX captions now define the measure. The check is consistent: about 80 per run of 20 tasks is about 4 per task, as in RQ1.
