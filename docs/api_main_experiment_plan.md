# Plan: main DeepSeek experiment (RQ1, current tasks and step limit)

**Status: r5, 2027-01-02. The rehearsal was run with r4 (10 of 10 units, $0.0641, scores not looked at). The user approved building section
6 and the free checks, with the recommended option for every decision in
section 10. Every other paid run needs a separate yes. The test also waits for the supervisor's answer.** Streams
2014-2033 were never run with a model; existing unit tests do generate them. Changes after the two reviews: section 12.

## 1. Question

Does an agent with EEM (C2) solve more tasks **within a fixed step budget** than the same agent without memory (C0), when the API
changes during the stream?

Secondary: how does C2 compare with simple memory (C1), with free current documentation after an error (DR) and with a charged
documentation lookup after an error (DRC); does it repeat fewer mistakes; what does it need in steps and money?

Tasks, API changes, prompts, step limit (minimal calls + 1 + 6) and EEM settings (k 5, k_s 3, theta_link 0.65) stay as they are.
This is separate from the harder-tasks plan (`docs/api_harder_tasks_plan.md`), which still waits for the supervisor.

## 2. What is already known (so that nobody reads it as new)

Development pilots on streams 1002-1006, 100 tasks per arm, many providers, word-count tokenizer, bag-of-words embedder:

| Arm | Solved | Per stream | Steps per task | Paid per stream |
|---|---|---|---|---|
| C0 (27 Dec) | 78 | 16, 18, 12, 14, 18 | 8.9 | $0.0064 |
| C2 (27 Dec) | 99 | 20, 20, 19, 20, 20 | 6.9 | $0.0128 |
| C0 (2 Jan) | 79 | 15, 18, 13, 16, 17 | 8.9 | $0.0069 |
| DR (2 Jan) | 100 | 20, 20, 20, 20, 20 | 7.1 | $0.0059 |
| DRC (2 Jan) | 86 | 16, 20, 14, 16, 20 | 8.9 | $0.0061 |

Also seen, not counted above: stream 1000 on 27 December (C0 19, C2 20 of 20); a repeat on streams 1002-1006 on 1 January with
uncommitted edits, marked "not evidence" (C0 78, C2 99); a pilot file of 2 January that stopped during C0 on stream 1002 (older code,
never used); one task of stream 1011 as a technical check (scores not looked at).

- **C1 has never been run on DeepSeek.** C2 has not been run together with DR or DRC.
- **C2 here is not exactly the pilot's C2:** the embedder is now MiniLM and the tokenizer DeepSeek's own. 99% may not carry over.
- C0's failures in the pilot were nearly all at the step limit (42 of 43).
- **C2 and DR are both near 100%.** This experiment is unlikely to show that C2 beats DR, and it has no
  test for it.
- In the Qwen study C2 did not beat C0 (48 against 60 of 280 tasks). That result stays in the paper beside this one.
- **Rates can fall a lot from development to test streams.** With Qwen, C0 went from 38 of 100 to 60 of 280 and C2 from 28 of 100 to
  48 of 280. So neither the pilot's gap nor its ceiling is a safe expectation here.

## 3. Arms

| Arm | What the agent gets |
|---|---|
| C0 | no memory |
| C1 | the reflections of its past errors, retrieved into the prompt |
| C2 | EEM |
| DR | after each error, the current documentation of that operation, for free |
| DRC | after an error, a forced documentation lookup that costs a step |

Every arm may also look up documentation itself, which costs a step. C1 and C2 also see their new reflection or note right after an
error, within the same task; C0 does not. H1 therefore compares whole agents, not only memory between tasks.

## 4. Streams and order

- **Test: 20 new streams, 2014-2033, 20 tasks each: 400 tasks per arm, 2,000 in total.** Streams 2000-2013 were used by the Qwen
  study and are not used again. The harder-tasks plan would then use later streams (from 2034) and must be changed.
- **Rehearsal: development streams 1021 and 1022, all five arms.** No record shows them being used with a model. Purpose: check the
  new code, C1, and the real cost. Scores of the rehearsal are not looked at before the freeze, and it changes nothing but
  code errors and the spend limit. Signs without scores are checked for C1 and C2: notes or reflections are made, retrieved and
  shown, and nothing is cut by the context limit.
- Streams run in number order. Within a stream the five arms run one after another, in a fixed balanced order: each arm
  is in each position in exactly 4 of the 20 streams, so that time of day, provider load and caching do not favour an arm.
- **New streams are not new API changes.** They draw from the same 37 test changes as the Qwen study's streams, in other combinations
  and tasks. Claims are limited to this catalogue. Development streams use 37 other changes, so pilot rates may not carry over (section 2).

**Why 20.** Simulated power (exact test, 20 tasks per stream, 3,000 runs per case). The assumed rates are guesses based on one small
pilot, not findings. Assumed spread of the true rate between streams (SD): C0 0.08, DRC 0.12, C1 0.03 (0.05 at 95%), C2 0.02-0.03.

| Comparison | Assumed solved | 14 streams | 20 streams |
|---|---|---|---|
| C2 > C0 (level 0.025) | 99% against 78.5% | > 0.99 | > 0.99 |
| | 90% against 78.5% | 0.78 | 0.94 |
| | 87% against 78.5% | 0.49 | 0.66 |
| C2 > C1 (stricter Holm level, 0.0125) | 99% against 90% | 0.94 | 0.99 |
| | 99% against 95% | 0.27 | 0.50 |
| C2 > DRC (0.0125) | 99% against 86% | 0.92 | 0.99 |
| | 95% against 86% | 0.37 | 0.63 |

14 streams are enough for the main question if the pilot holds. Six more cost about $0.22 and protect the main test if the effect is
about half as large. If C1 also solves about 95%, even 20 streams may not separate it from C2. 20 is also the most the existing exact
test accepts.

## 5. Outcomes and tests

Unit of analysis: the stream. Per stream, the difference in tasks solved (of 20) between two arms on the same tasks.

**Main test, H1: C2 solves more tasks than C0.** Exact one-sided paired sign-flip test (`stats.sign_flip_one_sided`, as in the Qwen
study), alpha 0.025. Also reported: mean difference with a 95% t interval, number of tied streams, smallest detectable difference.

**Secondary tests.** Only if H1 is supported. Same test, Holm correction over the two, family-wise one-sided alpha 0.025:

| Test | Claim |
|---|---|
| S1 | C2 solves more tasks than C1 |
| S2 | C2 solves more tasks than DRC |

If H1 is not supported, both are shown with intervals only.

**One p value per test.** Each test is computed on the complete streams and, if a started stream lacks a unit of at least one of the
two compared arms, also with the worst case
for EEM (section 8). **The larger of the two p values is the result**, for H1 and, inside the Holm correction, for S1 and S2. H1 counts
as supported, and opens S1 and S2, only if that larger value is at most 0.025. Both values are reported.

**C2 against DR has no test.** The difference, its 95% t interval, all 20 per-stream differences and C2's worst stream are shown. A
"not much worse" test was planned in r1 and dropped: with DR at 20 of 20 the differences are lopsided, and in simulation the test
passed wrongly in up to about 7% of cases where 1.25% is allowed. The t interval is approximate for the same reason.

**Always reported, without a claim** (mean difference per stream and 95% t interval, C2 against each other arm):
- **Repeated mistakes:** share of repeat exposures to a changed operation where the first call fails because of the change. C0, DR
  and DRC have no memory and fail almost always by construction (pilot, 27 December: C0 162/169, C2
  65/170; 2 January: C0 162/168, DR 170/170, DRC 166/169), so only **C2 against C1** says something about memory. Planned exposures that
  were never called are counted and shown.
- **Steps per task**, over all tasks and over tasks solved by both arms. Unsolved tasks usually stop at the limit.
- **Cost per stream and per solved task**, LLM calls, tokens, share of cached tokens. C2 and C1 pay for extra reflection calls.
- Solved tasks split by whether the changed operations were new or repeated in the stream (pilot: new C0 10/14, C2 13/14; repeated
  C0 59/75, C2 75/75), by number of changed operations and by position; documentation lookups; reasons for failure.
- All other pairs of arms, including DR against C2 in the direction that favours DR.

**Reading rules, fixed now**
- "Not supported" means inconclusive, not equal.
- H1 supported means: the agent with EEM solves more tasks than the same agent without it **within a fixed step budget**. These words
  are also used in the abstract and the conclusion. It does not show that EEM's design, or memory between tasks alone, is the reason.
  Failure reasons stand beside H1 in the paper.
- EEM is called better than simple memory only if S1 is supported.
- C2 is never called better than, equal to or "as good as" DR.
- C2 and DR are given as counts, for example "DR solved 398 tasks, EEM 397; this difference was not tested". No words such as "at least
  as well". If DR solved as many or more, abstract and conclusion give both counts. Cost is given beside them.
- If C2 or C1 is at 98% or more, the paper says that the tasks are too easy to separate the better arms.
- No result is left out because it goes against EEM. The Qwen result is reported beside it.

**Follow-up with a larger step limit (descriptive, no test).** After the test closes, C0 and C2 run on development streams 1023-1027
(100 tasks per arm; no record of earlier use) with a limit of minimal calls + 1 + 12 instead of + 6, same code and settings. Reported: tasks solved per arm
at +12, and at every smaller limit by cutting the logs short (approximate for C2, whose memory would differ). The user decides on
paying for it before the analysis of the test is run; if it is not done, the paper says so. Fixed reading: if H1 is supported and C2
minus C0 at +12 averages at most one task per stream, the paper says that EEM's advantage here is mainly that it needs fewer steps.

**Further models.** Any further model run on this experiment's tasks uses the same test streams, arms, step limit, tests, reading rules and stop rules. Only
what the model itself needs may change (provider, prices, tokenizer, spend limit), and it is written down and pushed before that model's
first test call. Each model is tested separately at 0.025, without correction across models, and all are
reported. A statement such as "EEM helps stronger models more" stays a description: no test compares models, and Qwen ran on other
streams.

**Differences from the Qwen study (approved Stage 3 design).** That design first tested that C2 is not worse than C0 and C1 by more than
one task per stream, then superiority, and also tested API calls on tasks both arms solved.
- Non-inferiority is dropped: the question is now whether EEM helps, and "not much worse" would not answer it.
- API calls are reported, not tested: on tasks both arms solve, the harder ones are left out, and fewer tests keep more power for H1.
- The weighted graphical procedure is replaced by H1 first, then Holm over S1 and S2.
- The Qwen results were known when this was decided: only "not worse than C1" was supported. "Not worse than C0" and both tests of API
  calls were not.
- New: arms DR and DRC in the same run, 20 streams instead of 14, a balanced order, no C3 (EEM without links).

## 6. What must be built first (free)

1. `run_api.py` refuses test streams today. Add a separate test command that accepts only the frozen streams, arms, number of tasks and
   settings written in one file, `configs/api_main_test.json`. Everything else stays refused.
2. An analysis script (`experiments/analyze_api_main.py`) that reads only complete units (streams as in section 8), checks the run's commit,
settings, provider, model name and stream hash, and then
   computes section 5. Tested on made-up data with known answers, and on the rehearsal files without showing scores.
3. Per-stream repeated-mistake counts for these files. The existing function has the right rule but reads another file format.
4. In the runner: the balanced order; one raise of the limit, to at most $6.00; the seven-day deadline; both counted over all test
   runs together. Progress is printed per stream, because the running cost after each unit would show cost per arm. A check that
   nothing printed reveals a score.
5. After approval, check streams 2014-2033 without a model: they are valid, and all five arms see the same tasks. No stream is replaced after this.
6. The follow-up with 12 extra steps, and the commands that close a run, save the sha256 of its files and void a run.
7. A switch in `configs/api_main_test.json` that refuses the test until the supervisor has answered and the user approves it.

Independent review, tests, a review prompt and the study guide follow the project rules.

## 7. Cost and time

Pilot tokens at Parasail's listed price of 2 January 2027 (C1 assumed as dear as C2):

| Phase | Tasks | Expected | If nothing were cached | Hard limit | Time |
|---|---|---|---|---|---|
| Rehearsal (2 streams) | 200 | $0.08 | $0.19 | $0.30 | about 20 minutes |
| Test (20 streams) | 2,000 | $0.75 | $1.90 | $3.00 | about 3 hours |
| Follow-up, 12 extra steps (5 streams, C0 and C2) | 200 | $0.10 | $0.30 | $0.50 | about 30 minutes |

The listed price includes a 50% discount; without it these amounts double. The program refuses calls above twice the listed price.

## 8. Freeze and stop rules

**Freeze.** The supervisor's answer and the user's approval come first; the switch of section 6 is turned on in the frozen commit.
After the rehearsal and before the first test call: commit code, this plan, settings and analysis script, and write the
commit in section 11. **The commit is pushed to GitHub before the first test call**; the program refuses to start otherwise. All test
units must come from one run with this commit. Later commits may change documentation only.

**During the test**
- Nobody looks at scores before the test is closed. There is no interim analysis and no early stop for success or failure.
- **A new stream starts only if at least $0.15 of the limit and more than 2 hours before the deadline are left.** A stream that has
  started may always be finished, also after the deadline, until the test is closed or the spend limit is reached. One missing C2 unit
  costs much of the power (section 12), so losses must be rare.
- A finished unit is never run again. A unit that stops on a technical error starts again from its first task, at most **five** times;
  outages do not count, but after ten the unit is given up. Ctrl+C, a closed window and a power cut do not count either, but after
  more than twenty the unit is given up. Scores are hidden, so this favours no arm.
- Half characters (broken emoji) in a reply are replaced before the agent reads it, in every arm. Otherwise they stop the program, and
  only C1 and C2 write the free text in which they are likely.
- A task that ends at the step limit, at the context limit or with badly formatted replies is a result (not solved), not a technical
  error.

**The test closes when the first of these happens**
1. All 100 units are finished or given up.
2. The spend limit of $3.00 is reached, or less than $0.15 is left for a new stream. The user may raise it once, to at most $6.00, before any score is seen.
3. Seven days after the first test call, or less than 2 hours before that for a new stream. If a started stream is unfinished, closing is
   refused for 24 hours after the deadline. After that the user may finish the stream or close the test without it.
4. Parasail stops serving the model, changes its name or version, or its price passes the cap. Providers and models are never mixed.
   The provider counts as gone only after the same kind of refusal in at least 3 attempts in a row, spread over at least 24 hours. Only
   "not found" (404), server errors (5xx) and answers from another provider or model count, not a request refused for its content.

The limit and the seven days cover all test calls together, including a voided run and its repeat. The follow-up has its own limit.

**Public record.** The start of the test and of the follow-up, every voided run and the closing are written to `docs/evidence/api_main/` and
pushed: the start before the first call, a voided run (with the sha256 of its files) before a repeat. Repeating the test needs changed
code. The follow-up must use the test's code, so it may be voided and repeated once with the reason reported. A follow-up of a voided test does
not count for the next one. The report lists voided runs. A voided run is
pushed also if it is not repeated. A record that was ever on GitHub may not be deleted: the program looks through the history. This cannot
stop someone who wants to cheat on their own computer, but it leaves a trace.

**After closing**
- **When the test is closed, the user's yes or no to the follow-up is recorded.** Without it there is no analysis. The follow-up cannot start
  after a no. After a yes, the test is analysed only when the follow-up is closed and its file list is on GitHub. If it was not run or
  not finished, the analysis asks for the reason and reports it. After the analysis of the test, the follow-up cannot be started,
  continued, closed or voided, so nothing about it can depend on the result.
- **Before the analysis, the sha256 of every file of the run is committed and pushed** (`docs/evidence/api_main/`). The analysis refuses to
  run if that list is not on GitHub or a file differs from it. A file's content is not shown before that. The sha256 of each unit file is also logged when
  the unit finishes, and compared. The report names every missing unit and why it is missing. A corrected analysis does not replace the
  first one.
- Each comparison uses every stream in which **its own two arms** are complete. Planned and achieved numbers are reported per comparison.
- A comparison with fewer than 10 such streams has no test, only a description. Without a test of H1 there are no secondary tests.
- **Worst case for EEM.** A stream has started once a request to the model was sent for any of its five units. If a started stream lacks a complete unit of at
  least one of the two compared arms, **for whatever reason**, the test is also computed with that stream included: a missing C2 unit counts as 0
  solved, a missing C0, C1 or DRC unit as 20. The larger p value counts (section 5). Streams that never started are reported separately.
- A code error that can change results, found before scores are seen, voids the whole test. It is repaired, frozen again and run once
  more on the same streams, if the remaining limit and days allow. A second such error ends the test phase without statistical tests. An
  error found after scores are seen is reported, the corrected analysis is labelled as such, and nothing is run again. Only the analysis
  script may be corrected after the freeze without a new run; the report then says so.

## 9. Limits that remain

- One model, one provider, one simulated API. Replies do not repeat exactly, even at temperature 0.
- C2 and DR may both be at the ceiling (section 2), and C0 may look weak because of the step limit.
- No arm simply saves fetched documentation, the obvious simple alternative to EEM. The paper names this as a limitation.
- The provider could change the model without changing its name. We could not see that.
- DR is an ideal: real documentation is not always current, and looking it up is not free.
- JSON mode is used after a format error; the Qwen study used a grammar, and ran on other streams. The two studies are not compared
  by a test.

## 10. Decisions of the user (2027-01-02: the recommended option in all five)

1. **Streams:** 20 (recommended, about $0.75), or 14 as in the Qwen study (about $0.53).
2. **Secondary tests:** S1 and S2 as above (recommended), or intervals only.
3. **Comparison with DR:** interval only (recommended), or a test that is known to be too lenient here.
4. **Rehearsal on two development streams** ($0.08): yes (recommended), or go straight to the test.
5. **Hard limits:** $0.30 for the rehearsal and $3.00 for the test.

This allows building and the free checks. The rehearsal, the test and the follow-up are each asked for again before anything is paid.

## 11. Freeze record

Commit: (empty until the freeze). Date: . Run: .

## 12. Changes after review

**r1 to r2** (11 findings, all accepted): no test against DR; full pilot history; H1 worded as a comparison of whole agents; missing
data handled per comparison and the worst case widened; one limit and deadline over all runs; shared API changes disclosed; status line
corrected; memory checks in the rehearsal; balanced order; cost per arm hidden during the run; spread assumptions stated. Power was
recomputed for two secondary tests instead of three.

**r2 to r3** (review by another LLM, 7 findings): "within a fixed step budget" everywhere, and the follow-up with a larger limit; the same
plan for further models; one p value per test, the larger of two; pushed commit and pushed file hashes; differences from the Qwen study;
the drop from development to test streams, and no "cannot" or "at least as well"; the stopped pilot file. One part was not an error:
C0's 162/168 repeated mistakes are from 2 January and 162/169 from 27 December. Both are now given with their dates. A short
independent check of these changes gave six points on wording, all accepted. While building,
two sentences of section 8 were made exact, before any run: when a stream counts as started, and that only the analysis script may be
corrected after the freeze.

**r3 to r4** (review of the code by another LLM, 7 findings; before any run). The worst-case rule stays, but it is harsh. With the rates
assumed in section 4, the reviewer's simulation gives this chance of a supported result:

| Test | Nothing lost | One C2 unit lost | Closed inside stream 15, C2 missing |
|---|---|---|---|
| H1, 99% against 78.5% | 1.00 | 0.91 | 0.28 |
| H1, 90% against 78.5% | 0.94 | 0.08 | 0.01 |
| S1, 99% against 90% | 0.99 | 0.00 | 0.00 |
| S2, 99% against 86% | 0.99 | 0.04 | 0.00 |

So losses are made rare: money and time must be left before a stream starts, started streams may finish, five restarts instead of two (the
user agreed to these), broken characters are replaced. Also new: the public record, the recorded decision on the follow-up, the stricter rule
for a provider that is gone, and the logged sha256 of each unit.

**r4 to r5** (review of the r4 code by another LLM, 6 findings and 2 missing tests; after the rehearsal, before the freeze; approved by the
user). The end of the follow-up can no longer depend on the test's result; refusals for content no longer count as "provider gone"; Ctrl+C
and power cuts no longer use up restarts; deleted records are noticed; clearer words on finishing a started stream and on publishing every
void. One proposal was not taken: that "provider gone" needs two different units. The program retries the same unit first, so a unit would
have to be given up before the rule could be met. None of this changes what the model sees or how a task is scored, so the rehearsal is
not repeated.
