# Sections I and II wording patch, revision 1, 2026-12-05

_Draft for the user's review (r1 after a fresh-context check: 0 High, 4 Medium, 6 Low, all applied but the optional W4 wording; record at the end). It applies the claim findings of `docs/reference_check.md` (items 1–19) and the
open Introduction edits listed in `docs/section3_revised.md` ("Required edits elsewhere in the paper", 1–4). Each
change gives the exact proposal text (Old) and the replacement (New). Reference numbers are the proposal's; the
corrected reference entries themselves are in `docs/reference_check.md`, Section 1._

_Relation to the Section II patch r4 (`docs/section2_patch.md`, still awaiting review, D45): r4 already rewrites the
ATCC sentence (R3), the "She [21]" sentence (R4) and the closing sentence of II-B (R2); this patch does not touch
those sentences. Where both patches change the same paragraph, the changes are to different sentences and can be
applied in any order. r4's R7 (contribution claims) is not applied here._

_Every New sentence cites a source only for what that source was checked to say (`docs/reference_check.md`); a
statement that is our own argument carries no citation._

## Section I (Introduction)

### W1. First paragraph (items 1, 2, 13; required edit 1)

**Old:**
> An Adaptive Concurrency Controller (ACC) that dynamically regulates request dispatch rates and active worker
> windows based on real-time API latency and throttle metrics.Large Language Model (LLM)-based autonomous agents have
> rapidly evolved from passive text generators into active problem-solving entities capable of interacting with
> external environments via Application Programming Interfaces (APIs) [1] – [2] . By interleaving internal reasoning
> with external tool calls—a paradigm popularized by ReAct [3] —LLM agents execute multi-step workflows ranging from
> automated software debugging to industrial task planning [4] . As surveyed across recent autonomous agent
> literature, scaling these systems requires expanding both cognitive execution capabilities and underlying system
> infrastructure [5] , [2] , [6] , [7] .

**New:**
> Large Language Model (LLM)-based autonomous agents have rapidly evolved from passive text generators into active
> problem-solving entities capable of interacting with external environments via Application Programming Interfaces
> (APIs) [1], [2]. By interleaving internal reasoning with external tool calls, a paradigm popularized by ReAct [3],
> LLM agents carry out multi-step tasks ranging from sequential decision-making and programming [1] to task planning
> in industrial systems [25]. Surveys describe how such agents plan, select and call tools [2], [7]; running many
> of them at once also raises resource-management problems, which recent systems address with OS-inspired scheduling
> [20]–[22].

_Why:_ the first sentence was a stray copy of the ACC bullet (it belongs to nobody; the Abstract is written after the
results). ExpeL [4] has neither debugging nor industrial planning. None of [5], [2], [6], [7] argues the
infrastructure half; [5] is not a survey and [6] is a pattern case study. "[1] – [2]" becomes "[1], [2]" (IEEE style
for two references).

### W2. Challenge 1 (items 3, 4, 15)

**Old:**
> 1. Adaptation to Dynamic Execution Failures: Static prompt structures struggle when API endpoints encounter runtime
>    anomalies, unexpected parameters, or schema mutations. Traditional agents either stall or repeatedly issue
>    invalid payloads. Recent cognitive paradigms demonstrate that linguistic self-reflection [1] , [8] and
>    experiential learning [4] , [6] allow agents to evaluate past trial outputs and recover from execution errors
>    without parameter fine-tuning. Furthermore, structuring agentic memory networks—such as Zettelkasten-inspired
>    linking in A-MEM [9] —significantly enhances an agent's ability to recall past API execution lessons in complex,
>    compounding task environments [10] , [11] .

**New:**
> 1. Adaptation to Dynamic Execution Failures: An agent's prompt documents each tool's interface, but the API behind
>    it can change at run time, for example by renaming a parameter, adding a required one or changing a value
>    format, and the agent then issues calls the server rejects. Linguistic self-reflection [1], [8] and experiential
>    learning [4], [27] let agents evaluate earlier attempts and improve on later ones without parameter fine-tuning,
>    and structured agentic memory, such as the Zettelkasten-inspired linking of A-MEM [9], improves question
>    answering over long conversations. Whether a memory of API errors helps agents recover from such changes is one
>    of the questions this paper studies (RQ1).

_Why:_ "Traditional agents either stall or repeatedly issue invalid payloads" had no source (item 15); the New text
states only the mechanism (a stale prompt leads to rejected calls), which Section IV can illustrate with our own runs. If the
Section II patch r4 is accepted, cite ToolQA-D [32] and ReliabilityBench [35] after "value format" (both evaluate
agents under such interface changes; checked 2026-11-21). [6] is not about learning from experience; Voyager [27]
uses environment feedback and execution errors without fine-tuning. [8] is about re-answering missed questions, so
"recover from execution errors" became "improve on later attempts". A-MEM is evaluated on long-conversation question
answering (LoCoMo, DialSim), not on API lessons, and [10], [11] do not evaluate memory.

### W3. Challenge 2 (items 5, 6, 7, 14; required edit 4)

**Old:**
> 2. Infrastructure Concurrency and SLO Protection: When scaling multi-agent workloads, agents frequently trigger
>    high-frequency, concurrent API calls [12] , [13] . Unregulated agent transactions can quickly breach API rate
>    limits, violate microservice Service Level Objectives (SLOs), or cause severe server-side overload [14] , [15] ,
>    [16] . Traditional client-side rate limiters and admission controllers [17] lack visibility into dynamic LLM task
>    dependencies. Recent system architectures highlight the necessity of adaptive concurrency control (ATCC) [18] ,
>    LLM-guided state concurrency management [19] , and OS-inspired resource scheduling [20] , [21] , [22] to
>    regulate execution bursts without causing system thrashing.

**New:**
> 2. Infrastructure Concurrency and SLO Protection: Multi-agent frameworks such as DynTaskMAS [12] run agents and
>    their calls in parallel, and uncoordinated agents that share a rate-limited endpoint fail under contention [20].
>    On the server side, TopFull [14] controls overload to protect the Service Level Objectives (SLOs) of
>    microservices, DRACO [15] applies resource-aware admission control in large-scale multi-tier systems, and
>    BLOC [16] balances load in microservices using overload-control feedback. Client-side
>    rate limiting of HTTP APIs [17] adapts a client's request rate to HTTP 429 responses; it was not designed for
>    LLM agents, whose next call depends on the outcome of the previous one. Recent work adapts database concurrency control to agents' SQL transactions [18], lets agents
>    repair their plans after conflicting writes to shared state [19], and applies OS-style scheduling to agents'
>    resources [20]–[22].

_Why:_ [13] is a modelling framework and says nothing about call rates; [20] shows contention, not "high-frequency"
calls. [14]–[16] do not mention agents. [17] does not mention LLM agents or task dependencies, so that clause is now
our own argument (no citation on it); "a client's request rate" covers both of its algorithms (W11 names the
telemetry variant). [12] is one framework, so it is named. [16] (BLOC) is a load balancer that uses overload
feedback; it does not claim SLO protection or admission control. DRACO's text was not read by either check, so it is
described by its title only (admission control for multi-tier systems). ATCC is the name of method [18] and is database concurrency control; CoAgent
[19] is about conflicting writes to shared state; neither regulates "execution bursts". Note that [20] regulates
calls to LLM providers; the New text says "endpoint" and "calls", not "tool APIs".

### W4. Contribution paragraph (required edits 2, 3)

**Old:**
> To bridge the gap between symbolic cognitive adaptation and low-level system execution control, we introduce a
> unified agentic framework: Self-Reflective Agentic AI with Adaptive Concurrency Control. Our approach introduces
> two tightly coupled components:

**New:**
> To bridge the gap between symbolic cognitive adaptation and low-level system execution control, we introduce a
> unified agentic framework: Self-Reflective Agentic AI with Adaptive Concurrency Control. Our approach introduces
> two complementary components:

### W5. ACC bullet (consistency with Section III-C)

**Old:**
> - An Adaptive Concurrency Controller (ACC) that dynamically regulates request dispatch rates and active worker
>   windows based on real-time API latency and throttle metrics.

**New:**
> - An Adaptive Concurrency Controller (ACC) that limits the number of outstanding API call attempts of all agents
>   together (the concurrency window) and adapts this limit with an additive-increase/multiplicative-decrease (AIMD)
>   rule to measured API latency and to overload signals (HTTP 429, 503 and 504 responses and timeouts).

_Why:_ in Section III-C (r8) ACC controls one global window of outstanding attempts; it sets no dispatch rate and
no per-worker window. Attempts, not calls, because gateway retries also occupy the window. AIMD is spelled out
here because this is its first use in the paper.

### W6. Last sentence (item 8; required edit 3)

**Old:**
> By unifying cognitive error recovery with adaptive rate control, the proposed system achieves high task completion
> rates while ensuring underlying infrastructure stability.

**New:**
> We evaluate EEM and ACC separately against baselines, and jointly under simultaneous interface drift and overload
> (Section IV).

_Why:_ the Old sentence states a result. Replace it with the actual finding after Section IV (and align it with the
contribution claims of `section2_patch.md` R7 if r4 is accepted).

### W12. EEM bullet (consistency with Section III-B)

**Old:**
> - An Execution Experience Memory (EEM) that logs runtime API feedback, parses error tracebacks, and injects verbal
>   self-reflections into future reasoning steps.

**New:**
> - An Execution Experience Memory (EEM) that turns each non-transient API error into a structured key and a short
>   verbal reflection, stores them as a note in a memory shared by all agents, records on the note the call that
>   later succeeded, and retrieves relevant notes into the agents' prompts.

_Why:_ in Section III-B (r8) EEM handles only errors the gateway does not retry, parses them with rules (no
tracebacks), shares one store across agents and adds a deterministic outcome update.

_Optional (W4):_ "unified" and "bridge the gap" remain in the framework sentence although EEM and ACC share no runtime
signal (Section III); the name of the framework is kept, so this is left as it is.

## Section II (Related Works)

### W7. II-A, survey sentence (item 16)

**Old:**
> Subsequent surveys [2], [24] , [7] classify agent architectures into planning, tool selection, feedback integration,
> and execution orchestration.

**New:**
> Surveys organize the field by the components of a tool-learning framework and by methods for tool retrieval and
> tool planning [2], by the tool-use, planning and feedback-learning paradigms [24], and by the profile, memory,
> planning and action modules of an agent [7].

_Check before use:_ the wording for [2] follows the Springer page as read by the fresh-context check (framework
components; sections on tool retrieval and tool planning); the second opinion's "multimodal interaction" was not
confirmed. [24] was confirmed; the module split of [7] is the survey's well-known framework but its text was not
re-read here.

### W8. II-B, "Verbal Reinforcement & Reflection" bullet (items 9, 18)

**Old:**
> Verbal Reinforcement & Reflection: Reflexion [1] introduced linguistic self-reflection loops, enabling agents to
> store verbal error analysis in short-term memory to prevent recurring mistakes. Renze and Guven [8] empirically
> demonstrated that reflection loops directly boost problem-solving success rates, while Valiente and Pilly [11]
> expanded this through metacognitive frameworks for unknown environments.

**New:**
> Verbal Reinforcement & Reflection: Reflexion [1] introduced linguistic self-reflection: agents reflect verbally on
> task feedback and keep the reflections in an episodic memory buffer that is used in later trials. Renze and Guven
> [8] showed that self-reflection significantly improves accuracy when LLMs re-answer the multiple-choice questions
> they missed, while Valiente and Pilly [11] add metacognition to agents, with competence awareness and strategy
> selection for novel tasks.

_Why:_ Reflexion calls its reflection buffer long-term memory; [8] has one reflection and a re-answer, no loop.
"Competence awareness and strategy selection" is wording that both arXiv versions of [11] use.

### W9. II-B, "Experiential & Lifelong Learning" bullet, first and last sentences (items 19 and a wording fix)

**Old:**
> Experiential & Lifelong Learning: Frameworks like ExpeL [4] show that agents act as experiential learners by
> harvesting heuristic rules from prior execution logs. [...] Agentic workflow abstractions [6] further formalize
> iterative critique and planning patterns into structured software modules.

**New:**
> Experiential & Lifelong Learning: ExpeL [4] shows that agents can learn from experience by extracting insights in
> natural language from their past successful and failed trajectories and recalling similar past successes. [...]
> Singh et al. [6] describe four agentic design patterns: reflection, planning, multi-agent collaboration and tool
> use.

_Why:_ [6] is a case-study paper that describes the four patterns; it does not formalise software modules. ExpeL
learns from task trajectories, not "execution logs". The Voyager sentence ([...]) stays.

### W10. II-B, "Agentic Memory Evolution" bullet (item 11)

**Old:**
> Agentic Memory Evolution: Extending past static episodic buffers, A-MEM [9] proposed Zettelkasten-inspired agentic
> memory networks, allowing agents to dynamically interlink and update past execution logs as new environment feedback
> arrives.

**New:**
> Agentic Memory Evolution: Extending past static episodic buffers, A-MEM [9] proposed Zettelkasten-inspired agentic
> memory networks, allowing agents to interlink memory notes and to update existing notes as new memories arrive.

### W11. II-C, first sentence of "Adaptive Rate Control & Microservices" (item 17)

**Old:**
> Traditional client-side API throttling [17] lacks awareness of agentic multi-step dependencies.

**New:**
> Client-side rate limiting of HTTP APIs [17] adapts a client's request rate to HTTP 429 responses, in one variant
> with telemetry aggregated across clients; it does not model the multi-step tasks of agents.

_Why:_ same as W3. If r4 is accepted, R5's Breakwater sentence is appended to the same bullet; no conflict.

## Not changed

- II-A: TPS-Bench [10], LLM-Agent-UMF [13], AnyTool [5], TPTU-v2 [25], Sentence to Model [26] sentences: fit their
  sources as far as checked.
- II-C: CoAgent [19] sentence (checked), governance bullet ([29], [30]).
- II-C: ATCC [18] sentence and "She [21]" sentence: rewritten by r4 (R3, R4). If r4 is not accepted, apply at least
  "She [21]" → "AgentRM [21]" and R3's ATCC sentence.
- II-B closing sentence: rewritten by r4 (R2).

## Review record

- Fresh-context check of r1 (2026-12-05): 0 High, 4 Medium, 6 Low. Applied: [16] described as BLOC (load
  balancing with overload feedback), not as SLO/admission control (W3); [2] described by its framework components
  and retrieval/planning sections (W7); new W12 for the EEM bullet; [17] wording covers both algorithms (W3, W11);
  W5 says attempts, lists the overload signals and spells out AIMD; W2 "one of the questions (RQ1)"; W3 names
  DynTaskMAS; W6 reworded; IEEE ranges and American spelling. Not applied: the optional W4 point (kept, see W12
  note). Not verified by the check: DRACO's text, AIOS's wording, the [7] modules from the full text.
