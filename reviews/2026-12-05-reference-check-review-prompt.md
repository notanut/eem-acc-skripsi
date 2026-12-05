# Review request: reference check of the proposal's references [1]–[30]

Repository: https://github.com/notanut/eem-acc-skripsi, file `docs/reference_check.md` (commit given in the push
message that added this prompt).

Context: an IEEE-style thesis paper, "Learning from API Execution Experience: Self-Reflective Agentic AI with Adaptive
Concurrency Control" (Execution Experience Memory, EEM, plus AIMD Adaptive Concurrency Control, ACC). The proposal's
Sections I–III cite references [1]–[30]; Section II patch r4 (`docs/section2_patch.md`) adds [31]–[37], which were
checked earlier and are out of scope here. The proposal text is not in the repository; the user can paste the
reference list and Sections I–II if you need them.

The file does two things: (1) checks each reference's metadata against the published version (venue, authors,
pages, DOI) and gives corrected entries; (2) lists claims in Sections I–II that the cited source does not support,
with suggested rewrites.

Please check independently, using the publisher or proceedings pages where you can:

1. Are the metadata corrections right? In particular [1] (NeurIPS author list), [2], [4], [8] (title and DOI),
   [10], [12], [17], [24], [25].
2. Are the two UNVERIFIED items ([6] IEEE version, [11] Neural Networks DOI) resolvable? If you can see the
   publisher record, give the full entry.
3. Are the claim findings fair: Reflexion "short-term memory", ExpeL for "software debugging and industrial task
   planning", A-MEM for "API execution lessons", [13] for concurrent API calls, ATCC as "adaptive concurrency
   control"?
4. Do the suggested rewrites add any claim their citations do not support?
5. Anything missed: a citing sentence not covered, a reference with a wrong year, a retracted or superseded paper?

Please give findings with severity (High/Medium/Low), location, evidence (link) and a suggested fix.
