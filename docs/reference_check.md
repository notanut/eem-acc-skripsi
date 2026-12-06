# Reference check, proposal references [1]–[30] (2026-12-05)

Scope: every reference in the proposal's list (Project PDF) and every place Sections I–III cite it. Each entry was
looked up on the web on 2026-12-05 (publisher page, proceedings page, Crossref or arXiv); exceptions are marked
UNVERIFIED or noted below the corrected entries. [31]–[37] were checked on 2026-11-21
(`docs/section2_patch.md`, "New references") and are not repeated here.

Status words: **OK** = metadata matches a published source; **FIX** = an error to correct; **UPDATE** = cited as a
preprint but a peer-reviewed version exists (cite that); **UNVERIFIED** = could not be confirmed from here, check by hand.

Nothing in this file changes a result or a design decision; it is for the final paper's reference list and wording.

## 1. Reference metadata

| # | Status | What to change |
|---|---|---|
| [1] Reflexion | UPDATE + FIX | Published at NeurIPS 2023. The proceedings list five authors (Shinn, Cassano, Gopinath, Narasimhan, Yao); "E. Berman" appears only on arXiv versions. |
| [2] Xu et al. survey | FIX | Venue missing: *Data Science and Engineering*, vol. 10, no. 4, pp. 533–563, 2025 (Springer). "Springer Nature" is the publisher, not the venue. DOI is correct. |
| [3] ReAct | UPDATE | Published at ICLR 2023. |
| [4] ExpeL | UPDATE | *Proc. AAAI Conf. Artif. Intell.*, vol. 38, no. 17, pp. 19632–19642, 2024, doi: 10.1609/aaai.v38i17.29936. |
| [5] AnyTool | UPDATE | *Proc. 41st ICML*, PMLR vol. 235, pp. 11812–11829, 2024. |
| [6] Singh et al. | UPDATE (open DOI once) | Conference version: *2024 IEEE World AI IoT Congress (AIIoT)*, pp. 527–532, doi: 10.1109/AIIoT61789.2024.10578990 (from the second opinion's Crossref lookup; IEEE Xplore not opened by either check). One record spells the title "…Large Language Models"; use the spelling on the DOI page. |
| [7] Wang et al. survey | FIX (minor) | Venue missing: *Frontiers of Computer Science*, vol. 18, no. 6, art. 186345, 2024. "Higher Education Press" is the publisher. |
| [8] Renze & Guven | FIX | Published title: "Self-Reflection in Large Language Model Agents: Effects on Problem-Solving Performance", *2024 2nd Int. Conf. Foundation and Large Language Models (FLLM)*, pp. 516–525, doi: 10.1109/FLLM63129.2024.10852426. The proposal's DOI (…10852493) could not be found and is probably wrong. |
| [9] A-MEM | UPDATE | Published at NeurIPS 2025 as "A-Mem: Agentic Memory for LLM Agents". The proceedings order (Xu, Liang, Mei, Gao, Tan, Zhang) is the proposal's; arXiv v9 has another order, ignore it. |
| [10] TPS-Bench | FIX | Year only, no venue. Published in *Proc. ACL 2026 (Long Papers)*, pp. 34949–34961, doi: 10.18653/v1/2026.acl-long.1614; arXiv:2511.01527. |
| [11] MUSE | FIX (open DOI once) | The DOI is right but the title is not: per ScienceDirect (second opinion) it is "Metacognition for Unknown Situations and Environments (MUSE)", *Neural Networks*, vol. 194, art. 108131, Feb. 2026. The proposal used the arXiv v2 title ("Competence-Aware AI Agents with ..."); the journal title is the arXiv v1 title. Year 2025 → 2026. |
| [12] DynTaskMAS | FIX | "www.aaai.org" is not a reference. *Proc. Int. Conf. Automated Planning and Scheduling (ICAPS)*, vol. 35, no. 1, 2025, doi: 10.1609/icaps.v35i1.36130. |
| [13] LLM-Agent-UMF | OK | *Information Fusion*, vol. 127, art. 103865, Mar. 2026. (The Introduction's use of it is a problem; see Section 2.) |
| [14] TopFull | OK | — |
| [15] DRACO | OK | Add article number 104935 if the style wants it. |
| [16] Bhattacharya et al. | OK | Add "Art. no. 22". |
| [17] Farkiani et al. | UPDATE | Published at the 2026 IEEE 23rd CCNC, pp. 1–7, doi: 10.1109/CCNC65079.2026.11366354 (this settles the open note in `section2_patch.md`). |
| [18] ATCC | OK | arXiv preprint. |
| [19] CoAgent | OK | arXiv preprint. |
| [20] HiveMind | OK | arXiv preprint. |
| [21] AgentRM | OK | arXiv preprint (the text cites it wrongly as "She"; see Section 2). |
| [22] AIOS | UPDATE | Published at COLM 2025. |
| [23] Toolformer | FIX | Author field is garbled (names run together, "FAIR" as an author). Use "T. Schick et al." and *Advances in Neural Information Processing Systems 36 (NeurIPS)*, 2023. Optional DOI from the NeurIPS page: 10.52202/075280-2997 (second opinion; not opened here). |
| [24] Li review | FIX | Published in *Proc. COLING 2025*, pp. 9760–9779, with the title "A Review of Prominent Paradigms for LLM-Based Agents: Tool Use, Planning (Including RAG), and Feedback Learning" (the parenthesis moved). |
| [25] TPTU-v2 | FIX | Venue missing: *Proc. EMNLP 2024: Industry Track*, pp. 371–385, doi: 10.18653/v1/2024.emnlp-industry.27. |
| [26] Sentence to Model | OK | SIGMOD '25 companion, doi 10.1145/3722212.3725134. |
| [27] Voyager | UPDATE | Published in *Transactions on Machine Learning Research (TMLR)*, 2024. |
| [28] μConAdapter | OK | — |
| [29] LLM-X | OK | arXiv preprint. |
| [30] Runtime policy, MCP | OK | *Electronics*, vol. 15, no. 13, art. 2829, 2026. |

Corrected entries, in the proposal's style (fill page/article numbers only where given above):

- [1] N. Shinn, F. Cassano, A. Gopinath, K. Narasimhan, and S. Yao, "Reflexion: Language Agents with Verbal
  Reinforcement Learning," in *Advances in Neural Information Processing Systems 36 (NeurIPS)*, Dec. 2023.
- [2] W. Xu, C. Huang, S. Gao, and S. Shang, "LLM-Based Agents for Tool Learning: A Survey," *Data Science and
  Engineering*, vol. 10, no. 4, pp. 533–563, 2025, doi: 10.1007/s41019-025-00296-9.
- [3] S. Yao et al., "ReAct: Synergizing Reasoning and Acting in Language Models," in *Proc. Int. Conf. Learning
  Representations (ICLR)*, May 2023.
- [4] A. Zhao, D. Huang, Q. Xu, M. Lin, Y.-J. Liu, and G. Huang, "ExpeL: LLM Agents Are Experiential Learners," in
  *Proc. AAAI Conf. Artificial Intelligence*, vol. 38, no. 17, pp. 19632–19642, 2024, doi: 10.1609/aaai.v38i17.29936.
- [5] Y. Du, F. Wei, and H. Zhang, "AnyTool: Self-Reflective, Hierarchical Agents for Large-Scale API Calls," in
  *Proc. 41st Int. Conf. Machine Learning (ICML)*, PMLR vol. 235, pp. 11812–11829, Jul. 2024.
- [6] A. Singh, A. Ehtesham, S. Kumar, and T. T. Khoei, "Enhancing AI Systems with Agentic Workflows Patterns in
  Large Language Model," in *Proc. 2024 IEEE World AI IoT Congress (AIIoT)*, Seattle, WA, USA, May 2024,
  pp. 527–532, doi: 10.1109/AIIoT61789.2024.10578990.
- [7] L. Wang et al., "A survey on large language model based autonomous agents," *Frontiers of Computer Science*,
  vol. 18, no. 6, Art. no. 186345, 2024, doi: 10.1007/s11704-024-40231-1.
- [8] M. Renze and E. Guven, "Self-Reflection in Large Language Model Agents: Effects on Problem-Solving
  Performance," in *Proc. 2nd Int. Conf. Foundation and Large Language Models (FLLM)*, Nov. 2024, pp. 516–525,
  doi: 10.1109/FLLM63129.2024.10852426.
- [9] W. Xu, Z. Liang, K. Mei, H. Gao, J. Tan, and Y. Zhang, "A-Mem: Agentic Memory for LLM Agents," in *Advances
  in Neural Information Processing Systems 38 (NeurIPS)*, Dec. 2025.
- [10] H. Xu, X. Huang, Y. Liu, and Z. Deng, "TPS-Bench: Evaluating AI Agents' Tool Planning & Scheduling Abilities in
  Compounding Tasks," in *Proc. 64th Annu. Meeting Assoc. Computational Linguistics (ACL), Long Papers*, 2026,
  pp. 34949–34961, doi: 10.18653/v1/2026.acl-long.1614.
- [11] R. Valiente and P. K. Pilly, "Metacognition for Unknown Situations and Environments (MUSE)," *Neural
  Networks*, vol. 194, Art. no. 108131, Feb. 2026, doi: 10.1016/j.neunet.2025.108131.
- [12] J. Yu, Y. Ding, and H. Sato, "DynTaskMAS: A Dynamic Task Graph-driven Framework for Asynchronous and Parallel
  LLM-based Multi-Agent Systems," in *Proc. Int. Conf. Automated Planning and Scheduling (ICAPS)*, vol. 35, no. 1,
  2025, doi: 10.1609/icaps.v35i1.36130.
- [17] B. Farkiani, F. Liu, and P. Crowley, "Rethinking HTTP API Rate Limiting: A Client-Side Approach," in *Proc.
  IEEE 23rd Consumer Communications & Networking Conf. (CCNC)*, Jan. 2026, pp. 1–7,
  doi: 10.1109/CCNC65079.2026.11366354.
- [22] K. Mei et al., "AIOS: LLM Agent Operating System," in *Proc. Conf. Language Modeling (COLM)*, 2025.
- [23] T. Schick et al., "Toolformer: Language Models Can Teach Themselves to Use Tools," in *Advances in Neural
  Information Processing Systems 36 (NeurIPS)*, Dec. 2023.
- [24] X. Li, "A Review of Prominent Paradigms for LLM-Based Agents: Tool Use, Planning (Including RAG), and Feedback
  Learning," in *Proc. 31st Int. Conf. Computational Linguistics (COLING)*, Jan. 2025, pp. 9760–9779.
- [25] Y. Kong et al., "TPTU-v2: Boosting Task Planning and Tool Usage of Large Language Model-based Agents in
  Real-world Industry Systems," in *Proc. EMNLP 2024: Industry Track*, Nov. 2024, pp. 371–385,
  doi: 10.18653/v1/2024.emnlp-industry.27.
- [27] G. Wang et al., "Voyager: An Open-Ended Embodied Agent with Large Language Models," *Transactions on Machine
  Learning Research*, 2024.

The "ICML Jul. 2024", "ICLR May 2023", "NeurIPS Dec." and "COLING Jan. 2025" months are the conference months, not
looked up separately; drop the months if the style does not need them. Author lists of the published versions were
checked for [1] only; for [3], [5], [22], [23], [25], [27] "et al." or the existing names are kept.

## 2. Claims that the cited source does not support

Section I (Introduction):

- (1) **Stray sentence.** The Introduction starts with a copy of the ACC bullet ("An Adaptive Concurrency Controller
   (ACC) that dynamically regulates ... metrics.") run into "Large Language Model (LLM)-based ...". Delete it.
- (2) **"from automated software debugging to industrial task planning [4]".** ExpeL [4] is evaluated on HotpotQA,
   ALFWorld, WebShop and FEVER; it has neither. Suggested: "... ranging from code generation [1] to industrial task
   planning [25]" (Reflexion has programming tasks; TPTU-v2 is about industry systems).
- (3) **"experiential learning [4], [6]".** [6] is about agentic workflow patterns, not learning from experience.
   Suggested: "experiential learning [4], [27]".
- (4) **"A-MEM [9] significantly enhances an agent's ability to recall past API execution lessons in complex,
   compounding task environments [10], [11]".** A-MEM is evaluated on long-term conversational question answering
   (LoCoMo, DialSim), not on API execution, and neither [10] (a planning and scheduling benchmark) nor [11]
   (metacognition) evaluates memory of API lessons. Suggested: "Structured agentic memory, such as the
   Zettelkasten-inspired linking of A-MEM [9], improves question answering over long conversations; whether a
   memory of API errors helps an agent recover from them is the question this paper studies (RQ1)."
- (5) **"agents frequently trigger high-frequency, concurrent API calls [12], [13]".** [12] fits (asynchronous,
   parallel multi-agent execution). [13] is a modelling framework for agent architectures and says nothing about
   call rates. Suggested: replace [13] with [20] and drop "frequently" and "high-frequency": [20] shows that
   uncoordinated agents sharing a rate-limited endpoint fail under contention, not that calls are frequent. [20]
   regulates the agents' calls to LLM providers, not tool APIs, so the sentence should stay general ("concurrent
   calls to shared, rate-limited endpoints [12], [20]").
- (6) **"adaptive concurrency control (ATCC) [18]".** ATCC is database concurrency control for agents' SQL
   transactions (it switches between optimistic and pessimistic execution per transaction), not control of request
   concurrency. Already noted in `docs/section3_revised.md`. Fixing the phrase alone is not enough: the sentence
   still says [18]-[22] show the need "to regulate execution bursts without causing system thrashing", which fits
   neither [18] nor CoAgent [19] (agents repair their plans after conflicting writes to shared state). Rewrite the
   whole sentence, e.g. "Recent work adapts database concurrency control to agents' SQL transactions [18], lets
   agents repair their plans after conflicting writes to shared state [19], and applies OS-style scheduling to agent
   resources [20]-[22]."
- (7) **"Traditional client-side rate limiters and admission controllers [17] lack visibility into dynamic LLM task
   dependencies."** [17] does not mention LLM agents or task dependencies, so state this as our argument, not as a
   claim of [17]. The R7 wording in `section2_patch.md` ("adapts a token-bucket rate on 429 responses only") holds
   for its ATB algorithm only; its AATB variant adds aggregated telemetry from a telemetry server. Write "ATB [17]"
   or mention the telemetry variant (R7 in `section2_patch.md` now says "whose ATB algorithm").
- (8) **Last sentence** ("achieves high task completion rates ...") states a result; rewrite after Chapter IV
   (already noted in `section2_patch.md` R7).
- (13) **"scaling these systems requires expanding both cognitive execution capabilities and underlying system
  infrastructure [5], [2], [6], [7]".** None of the four argues the infrastructure half (and [5] is not a survey).
  Cite [20]-[22] for that half, or drop it.
- (14) **"Unregulated agent transactions can quickly breach API rate limits, violate microservice SLOs, or cause severe
  server-side overload [14], [15], [16]".** These are microservice overload-control papers and do not mention
  agents. Split the claim: overload control protects microservice SLOs [14]-[16]; uncoordinated agents sharing a
  rate-limited endpoint fail under contention [20].
- (15) **"Traditional agents either stall or repeatedly issue invalid payloads"** has no citation. Cite a source, or
  support it later with our own pilot data (Section IV) and say so.

Section II (Related Works):

- (9) **"Reflexion [1] ... store verbal error analysis in short-term memory".** Reflexion keeps its reflections in an
   episodic memory buffer and calls this long-term memory (the current trajectory is the short-term memory).
   Suggested: "... store verbal reflections in an episodic memory buffer used in later trials".
- (10) **"She [21]"** → "AgentRM [21]" (She is the author's surname).
- (16) **"Subsequent surveys [2], [24], [7] classify agent architectures into planning, tool selection, feedback
  integration, and execution orchestration".** None of them uses that split. Suggested: "Surveys organise agent
  designs by tool retrieval, planning and interaction [2], by the tool-use, planning and feedback-learning
  paradigms [24], and by profile, memory, planning and action modules [7]."
- (17) **"Traditional client-side API throttling [17] lacks awareness of agentic multi-step dependencies"** (II-C):
  same problem as item 7, same fix.
- (18) **"Renze and Guven [8] empirically demonstrated that reflection loops directly boost problem-solving success
  rates".** The study is one reflection on each wrongly answered multiple-choice question, then a re-answer; no
  loop. Suggested: "showed that self-reflection significantly improves accuracy when LLMs re-answer the
  multiple-choice questions they missed [8]".
- (19) **"Agentic workflow abstractions [6] further formalize iterative critique and planning patterns into structured
  software modules".** [6] is a case-study paper that describes four design patterns. Suggested: "[6] describes
  four agentic design patterns: reflection, planning, multi-agent collaboration and tool use".
- (11) **"A-MEM [9] ... dynamically interlink and update past execution logs as new environment feedback arrives".**
  A-MEM links and evolves memory notes from interactions; "execution logs" overstates it for an API setting.
  Suggested: "... interlink memory notes and update existing notes as new memories arrive".
- (12) Keep [1] in the first Introduction sentence: Reflexion's abstract names APIs among the environments agents
  interact with. (Withdrawn: an earlier version suggested dropping it; the "[5], [2], [6], [7]" list is item 13.)

Section III: the r8 text (`docs/section3_revised.md`) cites [1], [4], [8], [9], [20], [37] and three unnumbered
references ([RFC5681], [HF96], [SRE-SLO]); [18] appears only in its authors' notes. The proposal's "[18], [28]" for
ACC was already replaced in r8 by [20], [37]. [8] for putting retrieved notes into the prompt is acceptable
(Renze and Guven feed the reflection back into the prompt). No further change.

Added 2026-12-06 (user's second opinion on the wording patch):

- (20) **"runtime policy enforcement frameworks [30] govern Model Context Protocol (MCP) compliance".** [30] is a
  policy enforcement point at the tool-call boundary against indirect prompt injection. Fixed by W14 of
  `docs/section12_wording_patch.md`.
- (21) **"Admission controllers such as DRACO [15] and dynamic overload balancers [16] stabilize backend
  microservice tiers during demand surges".** DRACO is evaluated on a virtualized IP Multimedia Subsystem and a
  distributed fileserver, not microservices. Fixed by W13.

## 3. Open items for the user

- [6], [11]: click the two DOIs once (neither check could open IEEE Xplore; ScienceDirect was read by the second
  opinion only) and use the title spelling shown there.
- Decide whether to apply items 1–21 now (a Section I/II wording patch) or together with the Section II patch r4,
  which still awaits review (D45).
- Years that change with the published versions: [11] 2025 → 2026; [24] 2024 → 2025; [4] "Dec. 2024" (an arXiv
  revision date) → 2024 (AAAI).
- Not re-checked by either check: [3] (ICLR 2023), pages 83–86 of [26], volume and issue of [30]. No retraction
  database was searched; no retraction notice was seen on the pages opened.

## 4. Review record

- Fresh-context check (2026-12-05, of the first version): 0 High, 3 Medium, 8 Low, all applied. It could not read
  the proposal PDF; the quoted phrases were checked against the Project PDF by the author of this file.
- User's second opinion (2026-12-05, of 5b16c7c): 0 High. All nine named corrections confirmed; [6] and [11]
  resolved ([11] has a different journal title, Medium); [7] issue number and an optional [23] DOI added. Rewrites
  changed: item 4 (wording), item 5 (drop "frequently"), item 6 (whole sentence, Medium), item 7 (ATB only, not
  [17]'s claim), item 12 (advice withdrawn). New items 13–19 (M1–M7; M1–M3 Medium). Checked here before applying:
  the MUSE v1/v2 titles, the four patterns of [6], HiveMind's contention result, ATB/AATB, the MCQA re-answer design
  of [8], CoAgent's plan repair. Taken from the second opinion without own check: the [6] and [11] publisher
  records (volume, pages), the [7] issue, the [23] DOI, the taxonomies of [2] and [24].
