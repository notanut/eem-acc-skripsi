# III. METHODOLOGY

<!-- Section III patch v2 r7 (docs/section3_patch_v2.md) applied 2026-11-15; patch r8 (docs/section3_patch_r8.md) applied 2026-12-05 -->

The system combines symbolic cognitive reasoning with system-level execution management through four modules deployed together: the Agentic Planning and Execution Engine, the Execution Experience Memory (EEM), the Adaptive Concurrency Controller (ACC), and the API Gateway Interface. EEM and ACC are complementary: they address different failure classes (API-contract errors versus infrastructure overload) and share no runtime signal, but ACC changes which errors reach the agents and hence EEM (Section IV-D3); their combination is evaluated empirically through a factorial design (Sections IV-A3 and IV-D).

## A. Problem Formulation

Let $\mathcal{T}$ denote a high-level user task decomposed into $N$ sub-goals $(g_1, g_2, \dots, g_N)$. At step $t$, the agent receives an environment state $s_t \in \mathcal{S}$ and retrieves a set of candidate API tools $\mathcal{A}_t \subseteq \mathcal{A}$. It produces an action $a_t \in \mathcal{A}_t$ with input arguments $x_t \in \mathcal{X}$ that advances $s_t$ to $s_{t+1}$. One *step* consists of one action generation by the LLM (two if the format fallback is used) and at most one dispatched API call. A generation that cannot be parsed as an action is regenerated once under a grammar that enforces the action format; if that also fails, the step ends with an invalid-format observation and no API call. Reflections (Section III-B) are additional LLM calls, not steps, and retries performed by the gateway (Section III-C) do not consume steps either. A task is *successful* if the agent ends it with the $\text{Finish}$ action and all sub-goals $g_1,\dots,g_N$ are verified by a programmatic checker against the final ground-truth environment state, within $\text{MaxSteps}$ steps. $\text{MaxSteps}$ is fixed per task a priori, as the task's minimal number of steps plus a constant slack (Appendix D). A task also fails, without using a step, when its prompt would not leave room for the action in the model's context window.

Under $M$ concurrent agents sharing API endpoints, let $j$ index API call attempts dispatched through the gateway. Let $L_j$ denote the server round-trip latency of attempt $j$ (excluding gateway queue wait), $f_j \in \{0,1\}$ indicate an *overload signal*, i.e. that attempt $j$ returned HTTP 429 (Too Many Requests), 503 (Service Unavailable) or 504 (Gateway Timeout), or was abandoned by the client after the timeout $T_{\text{out}}$ (in which case $L_j = T_{\text{out}}$), and $L_{\text{target}}$ the p95 latency Service Level Objective (SLO). The SLO is server-side: it is judged on HTTP 200 attempts and timed-out attempts, and it excludes time spent waiting in the gateway queue; client-side waiting is therefore reported separately (end-to-end latency and queue length, Section IV-C3). For a set of tasks $\mathcal{T}_{\text{set}}$ and the set of attempts $\mathcal{J}$ made while solving them, we define the evaluation objective

$$
J = \frac{1}{|\mathcal{T}_{\text{set}}|}\sum_{\mathcal{T}\in\mathcal{T}_{\text{set}}}\mathbb{1}\big[\text{Success}_{\mathcal{T}}\big]
\;-\; \lambda\,\frac{1}{|\mathcal{J}|}\sum_{j\in\mathcal{J}}\max\!\Big(0,\frac{L_j-L_{\text{target}}}{L_{\text{target}}}\Big)
\;-\; \gamma\,\frac{1}{|\mathcal{J}|}\sum_{j\in\mathcal{J}} f_j , \qquad (1)
$$

where $\lambda,\gamma \ge 0$ are dimensionless weights balancing task success against infrastructure penalties. $J$ is a reported metric, not a quantity maximized by a solver: the memory-augmented prompt state $\theta$ and the concurrency window $W$ are adapted online by EEM and ACC, respectively. A timed-out attempt is an overload signal because, like a 429 or 503 response, it shows that the server could not serve the request within the time the client is willing to wait; a 504 from an intermediate proxy reports the same about the upstream server. TCP also treats a retransmission timeout as a congestion signal, and reacts to it more strongly than to other loss signals by reducing its congestion window to one segment [RFC5681, Sec. 3.1]; in $F_\tau$, ACC does not distinguish a timeout from a 429, 503 or 504. For a timed-out attempt we set $L_j = T_{\text{out}}$, a lower bound on its true round-trip latency, so the latency term of $J$ understates the cost of a timeout; the attempt is additionally penalised through $f_j$. Since $T_{\text{out}} > L_{\text{target}}$, every timeout also counts as an SLO violation. In $J$, the latency term averages over all attempts, so 429/503 responses (which typically return quickly) contribute little or no excess, whereas a 504, which a proxy typically returns only after its own timeout, can contribute a large one; the SLO violation rate (Section IV-A2) is computed over HTTP 200 and timed-out attempts only.

## B. Execution Experience Memory (EEM)

EEM provides cognitive adaptation through a three-stage reflection pipeline building on verbal reinforcement principles [1], [4], followed by a deterministic outcome update that records what eventually worked.

A single store $\mathcal{M}$ is shared by all $M$ agents, so a lesson learned by one agent is available to the others.

**Trigger.** EEM handles only *non-transient* errors: any HTTP error status that the gateway does not retry (4xx other than 408 and 429, and 5xx other than 500, 502, 503 and 504), schema or validation errors, and HTTP 200 responses carrying an error payload. Errors that the gateway retries (408, 429, 500, 502, 503, 504 and client timeouts; Section III-C) never generate reflections; if their retries are exhausted, the agent receives a transient-failure observation. Errors of the documentation lookup tool (Section IV-A1) do not generate reflections either. When an action $a_t$ with arguments $x_t$ yields such an exception state $e_t = (\text{StatusCode}, \text{ErrorPayload})$, the interceptor captures it. The agent always sees the server's own error (status code and body, truncated to a fixed length); EEM does not replace this observation but appends the note it has just written. The note is meant to carry the lesson rather than the task's data; $e_t$ is processed as follows.

1. **Failure trajectory parsing.** A deterministic, rule-based parser (no LLM call) converts $e_t$ into the structured tuple $k_t = (\text{API\_Name}, \text{Schema\_Expected}, \text{Schema\_Received}, \text{Error\_Type})$. Its rules are written for the error formats of our API suite (Section IV-A1); a format it does not recognise yields the type unknown. The parser and the error formats have the same authors, which we list as a threat to validity. $\text{API\_Name}$ is the operation identifier the agent called. $\text{Error\_Type}$ comes from a fixed taxonomy of 14 types: missing field, unknown field, type error, enumeration error, literal error, format error, value error, unspecified bad request, operation removed, route not found, resource not found, business rule, silent error (an HTTP 200 response with an error payload) and unknown. $\text{Schema\_Expected}$ is what the error states the server expects (e.g. a required or forbidden field, a type, the allowed values, or the identifier of a replacement operation), the error's message for resource and business-rule errors (value-free in our suite), or "unknown" when the error does not say. $\text{Schema\_Received}$ lists the keys of the sent arguments with their JSON types and without their values, except that for an enumeration error the sent value is kept if it is a documented value or one that the error itself lists; for a moved or unknown operation it is the called identifier. Since the agent chooses the operation and key names, the fields of $k_t$ are scrubbed like $c_t$ (step 2).
2. **Verbal reflection synthesis.** The same LLM that drives the agent produces a concise natural-language fix instruction $c_t = \text{LLM}_{\text{reflect}}(s_t, a_t, x_t, k_t)$: one short imperative instruction, given the task instruction, the failed action with its arguments, and $k_t$ (if the reflection prompt would not fit the context, the note is stored without a reflection). Before $c_t$ is stored, every occurrence of a known task value in it is replaced by a typed placeholder such as `<customer_id>`: the task's entities and parameters and the scalar values of its call arguments and successful responses, also in normalised forms (e.g. with thousand separators). The constants of the documented schemas are kept (Appendix D lists the other exceptions). Values that the LLM paraphrases or invents are not caught; the audit described in Appendix D searches the stored notes for the stream's entity values.
3. **Memory storage and retrieval.** A note $n=(c_t,k_t,z,\ell)$ with embedding $z=\text{Emb}(c_t \,\Vert\, k_t)$ and an initially empty outcome line $\ell$ (step 4) is inserted into a Zettelkasten-inspired store $\mathcal{M}$ [9]. The note also keeps the failed call's arguments $x_t$ as its *trigger arguments*, separately for each agent and task that wrote it; they are used only for the comparison in step 4, never shown to the agents and not embedded.
   - *Merge:* if a note with the same $(\text{API\_Name},\text{Error\_Type})$ key exists, its reflection, $k_t$ and embedding are replaced by the newer ones instead of creating a duplicate. Items of its outcome line are kept but marked as possibly outdated (re-checked as described in step 4), and the note is open again.
   - *Link:* the note is linked to existing notes whose cosine similarity with $z$ exceeds $\theta_{\text{link}}$ (links are undirected and recomputed when a note is merged).
   - *Retrieve:* at step $t$ the query is $q_t=\text{Emb}(\tilde{s}_t \,\Vert\, \text{desc}(\mathcal{A}_t))$, where $\tilde{s}_t$ summarises $s_t$ as the task instruction, the name and argument keys (without values) of the last action, and the beginning of the last observation (without an appended note). The top-$k_s$ notes by cosine similarity to $q_t$ are taken as seeds and expanded with their 1-hop linked neighbours (ranked by similarity to $q_t$) until $k$ notes are selected; if fewer than $k$ are reached, the next notes by similarity fill the selection. The selected notes $\mathcal{M}_{\text{rel}}$ enrich the prompt $\theta_t$ for the generation at step $t$ [8], each rendered as one plain-text line of bounded length that shows $k_t$, the reflection and the outcome line (example below).
4. **Outcome update.** A reflection is a hypothesis; what eventually worked is recorded separately, without an LLM call. When an agent that wrote a note later calls the same operation successfully (HTTP 200 without an error payload) in the same task, its part of the note is *closed*: EEM compares that agent's trigger arguments with the successful arguments, key by key, against the documented schema the agent was given, and adds the result to the note's outcome line $\ell$, "Last working change: ...". Only differences that the documented schema does not already explain are recorded; a correction that just follows the documented schema adds nothing. The possible items are a renamed key (old $\rightarrow$ new, with its JSON type), a removed key, an added key with its JSON type, a new value of an undocumented key that the error named, a JSON type that differs from the documented one, a documented enumeration value replaced by an undocumented one (old $\rightarrow$ new), and, for an operation that has moved, its new identifier (learned from an error's pointer or from the documentation tool). No value is recorded for renamed, removed or type-changed keys or for keys named `id` or `*_id`. A new value is recorded only if it does not occur among the failed call's arguments; the only old value recorded is the documented enumeration value of a remap. Outcome lines are not scrubbed: the values that remain are schema constants only because the server rejects unknown keys and accepts only schema-defined values for a new field or an enumeration field, as our suite's validator does; if such a field took free values, task values could enter the store. The audit (Appendix D) covers $k_t$, reflections and outcome lines. The line is labelled a *last working change*, not a verified fix: the call worked, but the difference is not proven to be the cause. It is not part of $z$, so it does not change retrieval.
   - *Possibly outdated.* When a new error that can signal schema drift (any type except resource not found, business rule and unknown) occurs on an operation, the outcome lines of the other notes on that operation are marked as possibly outdated, and the mark is shown to the agents with the line. At the next success of that operation by any agent, each item of a marked line is re-checked against the successful call, and items that do not hold are removed; then the mark is cleared. The re-check only removes items, so it cannot add a lesson even after a logic error such as a wrong identifier; an item is removed only if a successful call contradicts it or does not send its key.
   - *Example* (a development stream, not a test stream): `- find_customer (bad_request): expected unknown; sent email: string. Fix: Use the correct customer lookup method for email. Last working change: 'email' is now 'email_address' (string)`. The terse error gave the parser nothing to report and the reflection is vague; the outcome line records the rename with which a later call in the same task succeeded.

A new or merged note becomes visible to every agent once its reflection has been generated, and outcome updates take effect when the successful response arrives (Appendix D gives the full timing rules for the shared store).

## C. Adaptive Concurrency Controller (ACC)

The ACC regulates execution dispatch between the planner and the API gateway, applying AIMD concurrency control against a latency (or queueing-delay) target, as used for agents' LLM calls [20] and in server overload control [37], to the agents' tool calls. Datacenter congestion control adapts a window to congestion signals in a similar way (ECN marks in DCTCP [45], delay in Swift [46]), and open-source client-side limiters adapt a concurrency limit to latency (Netflix's concurrency-limits [48], Envoy's adaptive concurrency filter [49]).

**Window.** $W$ limits the number of *outstanding* attempts (sent, and neither answered nor timed out), shared globally across all $M$ agents: an attempt is dispatched only when fewer than $W$ attempts are outstanding (`AcquireSlot`), and its slot is released when the attempt is answered or times out. A decrease of $W$ does not cancel outstanding attempts, so their number can exceed the new $W$ until enough of them finish. The server may continue an attempt the client has abandoned, so the server's concurrency can exceed $W$ until that work finishes; Section IV-C5 reports the server's peak concurrency for CAP-burst. $W$ is bounded by $W_{\min} \le W \le W_{\max}$ with $W_{\min}\ge 1$, integer-valued, initialized to $W_0$.

**Control interval and signals.** The window is updated once every $n_c$ attempts that have an outcome (a response or a client timeout), forming a control interval $\tau$; only the attempts of the current interval are used, so earlier events are not counted twice. Define

- the overload rate $F_\tau = \frac{1}{n_c}\sum_{j\in\tau} f_j$ (fraction of attempts in interval $\tau$ that returned 429, 503 or 504 or timed out), and
- the latency degradation $\Delta L_\tau = \dfrac{\hat{L}^{95}_\tau - L_{\text{ctrl}}}{L_{\text{ctrl}}}$, where $\hat{L}^{95}_\tau$ is the p95 latency of the latency samples of interval $\tau$: its HTTP 200 attempts and its timed-out attempts, the latter counted at $T_{\text{out}}$. A 200 response whose payload EEM treats as an error (Section III-B) still measures server latency and is a latency sample; 429, 503 and 504 responses and other errors are not. The controller's latency target is

$$
L_{\text{ctrl}} = \kappa\, L_{\text{target}}, \qquad 0 < \kappa \le 1 . \qquad (2)
$$

**Update rule (AIMD).** At most one multiplicative decrease occurs per interval:

- If $F_\tau > 0$ (overload): $W_{\tau+1} = \max\big(W_{\min}, \lfloor W_\tau (1-\beta F_\tau)\rfloor\big)$
- Else if interval $\tau$ has no latency sample: $W_{\tau+1} = W_\tau$ (no evidence either way). This happens only when every attempt of the interval is a non-overload error (e.g. a 4xx other than 429, or a 500): an interval of only 429/503/504 responses has $F_\tau > 0$, and a timeout is a latency sample.
- Else if $\Delta L_\tau > \epsilon$ (latency degradation): $W_{\tau+1} = \max\big(W_{\min}, \lfloor W_\tau (1-\alpha \Delta L_\tau)\rfloor\big)$
- Else if $\Delta L_\tau \le 0$ (healthy): $W_{\tau+1} = \min(W_\tau + 1, W_{\max})$
- Otherwise ($0<\Delta L_\tau\le\epsilon$, tolerance band): $W_{\tau+1}=W_\tau$

*Controller target.* The controller regulates latency to $L_{\text{ctrl}} = \kappa L_{\text{target}}$ rather than to the SLO itself, for three reasons. First, with $\kappa = 1$ the tolerance band $(L_{\text{target}}, (1+\epsilon)L_{\text{target}}]$ lies entirely above the SLO, so the controller would hold the window while the interval p95 violates the SLO; the band lies at or below the SLO only if $\kappa \le 1/(1+\epsilon)$. Second, $\hat{L}^{95}_\tau$ is estimated from at most $n_c$ values and is biased low: for independent latencies from any continuous distribution, the expected fraction of attempts above the sample p95 (Hyndman-Fan type 7 [HF96], the common default) of $n_c \in \{8, 16, 32\}$ values is at least 1/9, 1/17 and 2/33 (11.1%, 5.9% and 6.1%), so holding the estimate at $L_{\text{target}}$ does not hold the violation rate at 5%. Third, additive increase probes past the server's capacity knee, and the interval that should detect a probe may consist partly, or when $n_c$ does not exceed the number of attempts still outstanding at the update entirely, of attempts dispatched before it. A tighter internal target provides headroom for these effects, analogous to keeping a safety margin between internal and user-facing objectives [SRE-SLO], at the cost of a smaller window; Breakwater [37] likewise sets its delay target below the SLO. Because $\Delta L_\tau$ and $\epsilon$ are relative to $L_{\text{ctrl}}$, the effective gain of $\alpha$ with respect to $L_{\text{target}}$ is $\alpha/\kappa$. $\kappa$ is chosen on the development split together with the other controller hyperparameters, and $\kappa = 1$ is reported both with the same configuration and re-tuned (Section IV-C6). The band condition $\kappa(1+\epsilon) \le 1$ is not imposed on the selection; whether the selected configuration satisfies it is reported.

**Retry policy.** The gateway retries attempts that return 408 (Request Timeout), 429 (Too Many Requests), 500, 502, 503 or 504 (server-side and gateway errors that are usually transient), or that exceed the client timeout $T_{\text{out}}$, using truncated exponential backoff with jitter (honouring `Retry-After` when present) for at most $r_{\max}$ retries; no slot is held during backoff, and a retry after a timeout is a new request for the server. Any other response, successful or not, is returned to the agent at once (non-transient errors are handled by EEM, Section III-B). Only 429, 503, 504 and timeouts are overload signals ($f_j = 1$); 408, 500 and 502 are retried and count as attempts of the control interval, but with $f_j = 0$, and they are not latency samples (nor is a 504). Every attempt, including retries, enters the statistics above. Retries do not consume agent steps. If retries are exhausted, the agent receives a transient-failure observation, which counts as one step and generates no reflection.

**Algorithm 1: Self-Reflective Agentic Execution with Adaptive Concurrency Control**

```
Input:  Task T, Tools A, Memory M, Target latency L_target, client timeout T_out,
        controller parameters Theta_ACC = (alpha, beta, epsilon, kappa, n_c, W_min, W_max, W0),
        memory parameters (k_s, k, theta_link)
Output: Task result R_final or Failure report
 1: s_1 <- InitializeState(T)   // the window W is shared by all agents, initialised once to W0
 2: for step t = 1 to MaxSteps do
 3:   M_rel <- RetrieveNotes(M, s_t, A_t, k_s, k)
 4:   P_t <- ConstructPrompt(s_t, A, M_rel)
 5:   if P_t exceeds the context window then return ExecutionFailed("Context overflow")   // not a step
 6:   (Thought_t, Action_t, Args_t) <- LLM_Generate(P_t)   // unparsable: regenerated once under the action grammar
 7:   if no valid action then s_{t+1} <- InjectFormatNotice(s_t); continue   // a step without an API call
 8:   if Action_t == Finish then return Args_t        // success iff the checker verifies every sub-goal
 9:   (Status, Payload) <- DispatchWithRetry(Action_t, Args_t)   // Algorithm 2
10:   if Status == SUCCESS then                      // HTTP 200 without an error payload
11:     OutcomeUpdate(M, Action_t, Args_t)   // close this agent's open notes of this task on this operation;
                                             // re-check marks; a docs response records learned identifiers
12:     s_{t+1} <- UpdateState(s_t, Payload)
13:   else if IsNonTransient(Status, Payload) and Action_t != DocsLookup then
14:     k_t <- Scrub(ParseError(Action_t, Args_t, Status, Payload))        // deterministic
15:     c_t <- Scrub(LLM_Reflect(s_t, Action_t, Args_t, k_t))   // none if it would not fit the context
16:     n_t <- StoreNote(M, c_t, k_t, Args_t)        // create or merge + link + mark possibly outdated
17:     s_{t+1} <- AppendObservation(s_t, Status, Payload, n_t)   // the raw error first, then the note
18:   else if IsNonTransient(Status, Payload) then   // error of the documentation lookup tool: no note
19:     s_{t+1} <- AppendObservation(s_t, Status, Payload)
20:   else                    // retries exhausted (retried status or timeout)
21:     s_{t+1} <- InjectTransientNotice(s_t)
22:   end
23: end
24: return ExecutionFailed("Max steps exceeded")
```

_Note:_ the window update (Algorithm 2, line 5) is driven by the shared gateway statistics of all agents, not by a single agent's call. In the multi-agent setting, $M$ copies of this loop run concurrently and share both the window $W$ and the EEM store $\mathcal{M}$. Each writer's part of a note is closed only by that writer's own success in the same task (line 11), and the note stays open while any writer is pending; the re-check of possibly-outdated lines uses any agent's success.

**Algorithm 2: DispatchWithRetry**

```
Algorithm 2: DispatchWithRetry(a, x)   // shared by all agents: window W, interval buffer B
Parameters: n_c, r_max, T_out
 1: for r = 0 to r_max do
 2:   AcquireSlot(W)                   // wait until fewer than W attempts are outstanding
 3:   (status, payload, L) <- Send(a, x) with timeout T_out
                                        // on timeout: status <- TIMEOUT, L <- T_out
 4:   append (status, L) to B
 5:   if |B| = n_c then W <- AdaptWindow(W, F(B), ΔL(B)); B <- ∅   // before the slot is released
 6:   ReleaseSlot()
 7:   if status ∉ {408, 429, 500, 502, 503, 504, TIMEOUT} then return (status, payload)
 8:   if r < r_max then Sleep(max(RetryAfter, Backoff(r)))   // no slot held while waiting
 9: end for
10: return (status, payload)                             // retries exhausted
```

_Note:_ lines 4-6 execute without interleaving with other agents (in the asyncio implementation there is no suspension point between recording an outcome, adapting the window and releasing the slot), which is what makes the shared buffer B safe.

### References added in this revision

- [HF96] R. J. Hyndman and Y. Fan, "Sample quantiles in statistical packages," *The American Statistician*, vol. 50, no. 4, pp. 361-365, 1996, doi:10.1080/00031305.1996.10473566.
- [RFC5681] M. Allman, V. Paxson, and E. Blanton, "TCP Congestion Control," RFC 5681, IETF, Sep. 2009, doi:10.17487/RFC5681.
- [SRE-SLO] C. Jones, J. Wilkes, N. Murphy, and C. Smith, "Service Level Objectives," in *Site Reliability Engineering*, B. Beyer, C. Jones, J. Petoff, and N. R. Murphy, Eds. O'Reilly Media, 2016, ch. 4.

(These take the next free numbers in the paper's reference list.)

Section III-C now also cites [20] (HiveMind, already in the paper's reference list) and [37] (Breakwater, added by the Section II patch, `docs/section2_patch.md` r4).

---

## Notes for the authors (not part of the paper text)

- Hyperparameter values are symbolic in Section III ($\lambda, \gamma, \alpha, \beta, \epsilon, \kappa, n_c, W_0, W_{\min}, W_{\max}, r_{\max}, T_{\text{out}}, L_{\text{target}}, \theta_{\text{link}}, k_s, k, \text{MaxSteps}$). The controller parameters $\alpha, \beta, \epsilon, \kappa, n_c$ and the EEM parameters $\theta_{\text{link}}, k_s, k$ are chosen on development data (RQ2 dev phase; the S3.4 EEM selection on dev streams 1007-1010: $k = 5$, $k_s = 3$, $\theta_{\text{link}} = 0.65$); $\lambda, \gamma, W_0, W_{\min}, W_{\max}, r_{\max}, T_{\text{out}}, L_{\text{target}}$ and MaxSteps (minimal steps + 6) are fixed a priori ($\lambda, \gamma$ only weight the reported metric $J$). All values are reported in Section IV, together with the implementation details left out of Section III: the observation lengths (400 characters for an error, 1,500 for a success body except documentation responses, which are shown in full, 200 for the query's observation part), the reflection limit (one instruction of at most 40 words, at most 60 generated tokens), the note line budget (120 tokens including the `- ` prefix: $k_t$ at most 30, outcome line at most 40, the reflection the rest and at most 60), the context limit, the embedding model, $\mathcal{A}_t = \mathcal{A}$ (so $\text{desc}(\mathcal{A}_t)$ is constant), the documentation lookup tool, and the EEM fine print moved out of III-B in r8 (`docs/section4_eem_details.md`).
- The example note line in III-B step 4 is taken verbatim (rendered by the store's own format) from the S3.4 dev pilot (unit `s34-B-r1-rq1-s1002-C2`, dev seed 1002, note 2, `find_customer`); it is development data, never test data.
- Decided: the EEM store is shared across agents; a private-per-agent store is run only as a small ablation.

### Required edits elsewhere in the paper

1. **Abstract:** currently empty; the sentence "An Adaptive Concurrency Controller (ACC) that dynamically regulates request dispatch rates ..." is duplicated at the start of the Introduction and should be removed from there. The Abstract is written after the results exist.
2. **Introduction, "tightly coupled":** replace "two tightly coupled components" with "two complementary components".
3. **Introduction, last sentence:** "By unifying ... the proposed system achieves high task completion rates while ensuring underlying infrastructure stability" is an unverified outcome claim; rephrase as the goal (e.g. "aims to achieve ...") until Section IV supports it.
4. **Introduction, "(ATCC)":** ATCC is the name of method [18], not an abbreviation of "adaptive concurrency control"; reword.
5. **Section III opening line:** "four tightly coupled modules" -> "four modules deployed together" (done in the text above).
6. **Related Works / Introduction citations:** every cited work's claims must be verified against the source before submission (references [1]-[30] checked 2026-12-05, findings and corrected entries in `docs/reference_check.md`; Chapter IV will only cite verified papers).
7. **Reference [20] (HiveMind):** an arXiv preprint (arXiv:2604.17111, 18 Apr 2026); its reference entry must say so.
