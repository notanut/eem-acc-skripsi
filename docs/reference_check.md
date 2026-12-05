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
| [6] Singh et al. | UNVERIFIED | TechRxiv preprint is real. A conference version ("…Patterns in Large Language Models", IEEE World AI IoT Congress 2024) exists, but its DOI could not be found from here; check IEEE Xplore, or keep the TechRxiv DOI and write "TechRxiv preprint". |
| [7] Wang et al. survey | FIX (minor) | Venue missing: *Frontiers of Computer Science*, vol. 18, art. 186345, 2024. "Higher Education Press" is the publisher. |
| [8] Renze & Guven | FIX | Published title: "Self-Reflection in Large Language Model Agents: Effects on Problem-Solving Performance", *2024 2nd Int. Conf. Foundation and Large Language Models (FLLM)*, pp. 516–525, doi: 10.1109/FLLM63129.2024.10852426. The proposal's DOI (…10852493) could not be found and is probably wrong. |
| [9] A-MEM | UPDATE | Published at NeurIPS 2025 as "A-Mem: Agentic Memory for LLM Agents". The proceedings order (Xu, Liang, Mei, Gao, Tan, Zhang) is the proposal's; arXiv v9 has another order, ignore it. |
| [10] TPS-Bench | FIX | Year only, no venue. Published in *Proc. ACL 2026 (Long Papers)*, pp. 34949–34961, doi: 10.18653/v1/2026.acl-long.1614; arXiv:2511.01527. |
| [11] MUSE | UNVERIFIED | arXiv:2411.13537 is real (v2, Nov. 2025). The *Neural Networks* DOI 10.1016/j.neunet.2025.108131 could not be confirmed; check ScienceDirect before keeping it, otherwise cite the arXiv version. |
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
| [23] Toolformer | FIX | Author field is garbled (names run together, "FAIR" as an author). Use "T. Schick et al." and *Advances in Neural Information Processing Systems 36 (NeurIPS)*, 2023. |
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
- [7] L. Wang et al., "A survey on large language model based autonomous agents," *Frontiers of Computer Science*,
  vol. 18, Art. no. 186345, 2024, doi: 10.1007/s11704-024-40231-1.
- [8] M. Renze and E. Guven, "Self-Reflection in Large Language Model Agents: Effects on Problem-Solving
  Performance," in *Proc. 2nd Int. Conf. Foundation and Large Language Models (FLLM)*, Nov. 2024, pp. 516–525,
  doi: 10.1109/FLLM63129.2024.10852426.
- [9] W. Xu, Z. Liang, K. Mei, H. Gao, J. Tan, and Y. Zhang, "A-Mem: Agentic Memory for LLM Agents," in *Advances
  in Neural Information Processing Systems 38 (NeurIPS)*, Dec. 2025.
- [10] H. Xu, X. Huang, Y. Liu, and Z. Deng, "TPS-Bench: Evaluating AI Agents' Tool Planning & Scheduling Abilities in
  Compounding Tasks," in *Proc. 64th Annu. Meeting Assoc. Computational Linguistics (ACL), Long Papers*, 2026,
  pp. 34949–34961, doi: 10.18653/v1/2026.acl-long.1614.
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

1. **Stray sentence.** The Introduction starts with a copy of the ACC bullet ("An Adaptive Concurrency Controller
   (ACC) that dynamically regulates ... metrics.") run into "Large Language Model (LLM)-based ...". Delete it.
2. **"from automated software debugging to industrial task planning [4]".** ExpeL [4] is evaluated on HotpotQA,
   ALFWorld, WebShop and FEVER; it has neither. Suggested: "... ranging from code generation [1] to industrial task
   planning [25]" (Reflexion has programming tasks; TPTU-v2 is about industry systems).
3. **"experiential learning [4], [6]".** [6] is about agentic workflow patterns, not learning from experience.
   Suggested: "experiential learning [4], [27]".
4. **"A-MEM [9] significantly enhances an agent's ability to recall past API execution lessons in complex,
   compounding task environments [10], [11]".** A-MEM is evaluated on long-term conversational question answering
   (LoCoMo, DialSim), not on API execution, and neither [10] (a planning and scheduling benchmark) nor [11]
   (metacognition) evaluates memory of API lessons. Suggested: "Structured agentic memory, such as the
   Zettelkasten-inspired linking of A-MEM [9], improves recall over long interactions; whether a memory of API
   errors helps an agent recover from them is the question this paper studies (RQ1)."
5. **"agents frequently trigger high-frequency, concurrent API calls [12], [13]".** [12] fits (asynchronous,
   parallel multi-agent execution). [13] is a modelling framework for agent architectures and says nothing about
   call rates. Suggested: replace [13] with [20] (concurrent LLM agent workloads). Note that [20] regulates the
   agents' calls to LLM providers, not tool APIs, so the sentence should stay general ("concurrent calls").
6. **"adaptive concurrency control (ATCC) [18]".** ATCC is database concurrency control for agents' SQL
   transactions (it switches between optimistic and pessimistic execution per transaction), not control of request
   concurrency. Already noted in
   `docs/section3_revised.md`; reword as "concurrency control for agentic transactions [18]".
7. **"Traditional client-side rate limiters and admission controllers [17] lack visibility into dynamic LLM task
   dependencies."** This is our reading, not a claim of [17]. The rewrite in `section2_patch.md` R7 (token-bucket rate
   adapted on 429 only) is the safer kind of wording, but check it against the CCNC paper before adopting it; it was
   not re-checked here.
8. **Last sentence** ("achieves high task completion rates ...") states a result; rewrite after Chapter IV
   (already noted in `section2_patch.md` R7).

Section II (Related Works):

9. **"Reflexion [1] ... store verbal error analysis in short-term memory".** Reflexion keeps its reflections in an
   episodic memory buffer and calls this long-term memory (the current trajectory is the short-term memory).
   Suggested: "... store verbal reflections in an episodic memory buffer used in later trials".
10. **"She [21]"** → "AgentRM [21]" (She is the author's surname).
11. **"A-MEM [9] ... dynamically interlink and update past execution logs as new environment feedback arrives".**
    A-MEM links and evolves memory notes from interactions; "execution logs" overstates it for an API setting.
    Suggested: "... interlink memory notes and update existing notes as new memories arrive".
12. Smaller, acceptable as written: [5] AnyTool listed among surveys in the Introduction ("[5], [2], [6], [7]");
    [1] cited for agents calling APIs. Consider dropping [5] and [1] from those two lists.

Section III: the r8 text (`docs/section3_revised.md`) cites [1], [4], [8], [9], [20], [37] and three unnumbered
references ([RFC5681], [HF96], [SRE-SLO]); [18] appears only in its authors' notes. The proposal's "[18], [28]" for
ACC was already replaced in r8 by [20], [37]. [8] for putting retrieved notes into the prompt is acceptable
(Renze and Guven feed the reflection back into the prompt). No further change.

## 3. Open items for the user

- [6], [11]: check the publisher pages (IEEE Xplore, ScienceDirect) or cite the preprints.
- Decide whether to apply items 1–11 now (a Section I/II wording patch) or together with the Section II patch r4,
  which still awaits review (D45).
