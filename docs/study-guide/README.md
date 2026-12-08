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

**Learning paths / Jalur belajar**
- 1 hour, "what is it?" / 1 jam, "ini apa?": 01 -> 03 (sections 1-3) -> 05 (sections 1-3).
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

**Honesty note / Catatan kejujuran.** Numbers quoted here come from `HANDOFF.md`, `docs/evidence/` or a command you can
re-run (marked "illustration"). RQ1/RQ3 test results do not exist yet; the guide never invents them.
Angka di sini berasal dari `HANDOFF.md`, `docs/evidence/`, atau perintah yang bisa dijalankan ulang (ditandai
"ilustrasi"). Hasil uji RQ1/RQ3 belum ada; panduan ini tidak pernah mengarangnya.
