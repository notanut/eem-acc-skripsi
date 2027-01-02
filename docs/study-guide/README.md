# Study guide / Panduan belajar: EEM-ACC

A guided tour of this repository, from "what problem is this?" to "how is the test phase blinded?".
Written for friends, reviewers and future contributors. Two languages, same content:

Tur terpandu repositori ini, dari "masalah apa yang diselesaikan?" sampai "bagaimana fase uji dibuat buta (blinded)?".
Ditulis untuk teman, reviewer, dan kontributor berikutnya. Dua bahasa, isi sama:

| # | English (`en/`) | Bahasa Indonesia (`id/`) | Level |
|---|-----------------|--------------------------|-------|
| 01 | [The big picture](en/01-big-picture.md) | [Gambaran besar](id/01-gambaran-besar.md) | Basic / Dasar |
| 02 | [Foundations you need](en/02-foundations.md) | [Fondasi yang perlu dikuasai](id/02-fondasi.md) | Basic / Dasar |
| 03 | [ACC: the AIMD concurrency controller](en/03-acc.md) | [ACC: pengendali konkurensi AIMD](id/03-acc.md) | Intermediate / Menengah |
| 04 | [RQ2: simulator and experiment](en/04-rq2-simulation.md) | [RQ2: simulator dan eksperimen](id/04-rq2-simulasi.md) | Intermediate / Menengah |
| 05 | [EEM: execution experience memory](en/05-eem.md) | [EEM: memori pengalaman eksekusi](id/05-eem.md) | Intermediate-Advanced / Menengah-Lanjut |
| 06 | [Agent loop, API suite, conditions, RQ3](en/06-agent-and-suite.md) | [Loop agen, API suite, kondisi, RQ3](id/06-agen-dan-suite.md) | Advanced / Lanjut |
| 07 | [Running the LLM reproducibly on a T4](en/07-llm-on-t4.md) | [Menjalankan LLM secara reprodusibel di T4](id/07-llm-di-t4.md) | Advanced / Lanjut |
| 08 | [Statistics, frozen analysis, test chain](en/08-statistics-and-chain.md) | [Statistik, analisis beku, rantai uji](id/08-statistik-dan-rantai.md) | Advanced / Lanjut |
| 09 | [Repo map, how to run, exercises, glossary](en/09-reference.md) | [Peta repo, cara menjalankan, latihan, glosarium](id/09-referensi.md) | Reference / Referensi |
| 10 | [Results: what the experiments found](en/10-results.md) | [Hasil: apa yang ditemukan eksperimen](id/10-hasil.md) | All / Semua |

**Learning paths / Jalur belajar**
- 1 hour, "what is it?" / 1 jam, "ini apa?": 01 -> 03 (sections 1-3) -> 05 (sections 1-3).
- Just the results / Hasilnya saja: 01 -> 10 (then 08 sections 1-3 and 7 for the statistics and the wording / lalu bab 08 bagian 1-3 dan 7 untuk statistik dan istilahnya).
- Run code yourself / Coba jalankan sendiri: 02 -> 03 -> 04 -> 09 (exercises / latihan).
- Thesis defence prep / Persiapan sidang: everything, then the `docs/*_spec.md` files. / semua bab, lalu file `docs/*_spec.md`.

## Sync log / Catatan sinkronisasi

The guide is renewed after every new code or spec change (HANDOFF working rule 12). `tests/test_study_guide.py`
fails if a module in `src/eem_acc/`, a notebook, a tool or an experiment script is missing from chapter 09's map in
either language.

Panduan ini diperbarui setiap ada kode atau spesifikasi baru (aturan kerja HANDOFF nomor 12). `tests/test_study_guide.py`
gagal jika ada modul di `src/eem_acc/`, notebook, skrip tool, atau skrip eksperimen yang belum tercantum di peta bab 09
(kedua bahasa).

| Date / Tanggal | Code state described / Kode yang dijelaskan | Change / Perubahan |
|----------------|---------------------------------------------|--------------------|
| 2026-12-01 | `6fafd2d` (S3.5 freeze released, test phase not yet run) | First version, chapters 01-09 / Versi pertama, bab 01-09 |
| 2026-12-03 | the S-part commit (S3.5 T running, blocks 1-5 done) | Chapter 08 section 6: the S part is built (retry rule, start gate, D199/D201, re-pins after AP, G) / Bab 08 bagian 6: bagian S sudah dibuat |
| 2026-12-03 | the S-part second-opinion fixes (D226, D227) | Chapter 08 section 6: a revert keeps units it cannot replay; stalls are recorded / Bab 08 bagian 6: revert menyimpan unit yang tidak bisa di-replay; stall dicatat |
| 2026-12-04 | the S-part third-opinion fixes (D228, D229) | Chapter 08 section 6: a stall fix needs no recorded stall; an interrupt is never a stall / Bab 08 bagian 6: perbaikan stall tidak perlu stall tercatat; interupsi bukan stall |
| 2026-12-04 | the S-part fourth-opinion fix (D230) | Chapter 08 section 6: a re-pin made while a revert is due is not judged / Bab 08 bagian 6: re-pin saat revert wajib tidak dinilai |
| 2026-12-05 | Section III patch r8 (paper text) | Chapter 05 header: Section III-B now describes the parser, scrub and outcome update / Header Bab 05: Section III-B kini menjelaskan parser, scrub, dan outcome update |
| 2026-12-05 | Reference check of [1]-[30] (paper references only) | No guide change: the guide does not cite these references / Tidak ada perubahan guide: guide tidak mengutip referensi ini |
| 2026-12-08 | Chapter IV RQ2 draft (paper text; RQ2 results reproduced) | No guide change: the guide's RQ2 numbers are the same values / Tidak ada perubahan guide: angka RQ2 di guide sama |
| 2026-12-09 | `9e0f7a0` (S3.5 test phase over; primary hash reproduced; Chapter IV RQ2 r3) | New chapter 10 (RQ1/RQ3/RQ2 results); status updated in 01, 05, 06, 07, 08, 09; ablation renamed "no decrease" and client-side cost added in 03/04 / Bab 10 baru (hasil); status diperbarui di 01, 05, 06, 07, 08, 09; ablasi diganti nama "no decrease" dan biaya sisi klien ditambahkan di 03/04 |
| 2026-12-09 | Chapter IV assembled (`tools/build_chapter4.py`), Figs. 4-5, LLM-step rates | 09 reference map (EN + ID): new tool row / peta referensi 09: baris alat baru |
| 2026-12-09 | RQ4 section, Abstract/Conclusion, appendices, full paper draft (`tools/build_paper_draft.py`) | 09 reference map (EN + ID): new tool row / peta referensi 09: baris alat baru |
| 2026-12-09 | Chapter IV reordered (RQ1 first; one part file per section) | 04, 09, 10 (EN + ID): paths to the new part files / path ke file bagian yang baru |
| 2026-12-09 | 6-page IEEE version (`tools/build_ieee_paper.py`, `docs/paper_ieee/`) | 09 reference map (EN + ID): new tool row / peta referensi 09: baris alat baru |
| 2026-12-09 | Full draft in IEEE format (`tools/build_ieee_full.py`, `docs/paper_ieee_full/`) | 09 reference map (EN + ID): new tool row / peta referensi 09: baris alat baru |
| 2026-12-10/11 | RQ2 follow-up code (`acc/baselines.py`, window validation), RQ1 arms DR and DRC (`agent/loop.py`), notebooks 07-08 | 04 section 9, 05 section 7, 09 map (EN + ID) / 04 bagian 9, 05 bagian 7, peta 09 |
| 2026-12-12 | `e833d79` (all follow-up results in; 6-page IEEE paper final after three rounds of simulated reviews; not yet submitted) | 10: new section 6 (review analyses, DR, DRC, RQ2 F1-F3) and summary; 08: new section 7 (pre-specified, confirmatory, exploratory, data-suggested); "pre-registered" -> "pre-specified" everywhere; status in 01, 04, 05, 07, 09; paper files and evidence in the 09 map / 10: bagian 6 baru dan ringkasan; 08: bagian 7 baru (istilah); "pre-registered" -> "pre-specified" (ID: "ditetapkan sebelumnya"); status dan peta diperbarui |
| 2027-01-02 | resumable API runs (`llm/api_runner.py`, `llm/api_text.py`, `experiments/run_api.py`) | 07 new section 8, 09 map (EN + ID) / 07 bagian 8 baru, peta 09 |
| 2027-01-02 | same results on Windows as on Linux (`src/eem_acc/__init__.py`, `llm/fsio.py`, `.gitattributes`) | 09 map (EN + ID) / peta 09 |
| 2027-01-02 | main DeepSeek experiment, built but not run (`llm/api_main.py`, `experiments/run_api_main.py`, `experiments/analyze_api_main.py`) | 07 section 8, 09 map (EN + ID) / 07 bagian 8, peta 09 |
| 2027-01-02 | `c135fdd` (main experiment, plan r4 rules) | 07 section 8 and question 5, 09 map (EN + ID) / 07 bagian 8 dan soal 5, peta 09 |
| 2027-01-02 | main experiment, plan r5 rules (`llm/api_main.py`, `experiments/analyze_api_main.py`) | 07 section 8 (EN + ID) / 07 bagian 8 |

**Honesty note / Catatan kejujuran.** Numbers quoted here come from `HANDOFF.md`, `docs/evidence/` or a command you can
re-run (marked "illustration"). RQ1/RQ3 results are the frozen analysis of the finished test phase
(`docs/evidence/s35_results_2026-12-09/`); descriptive and dev numbers are labelled as such.
Angka di sini berasal dari `HANDOFF.md`, `docs/evidence/`, atau perintah yang bisa dijalankan ulang (ditandai
"ilustrasi"). Hasil RQ1/RQ3 adalah analisis beku dari fase uji yang sudah selesai
(`docs/evidence/s35_results_2026-12-09/`); angka deskriptif dan angka dev diberi label.
