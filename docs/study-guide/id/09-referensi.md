# 09. Referensi: peta repo, cara menjalankan, latihan, glosarium, FAQ

> Level: referensi. Buka bab ini saat membaca kode.

## 1. Peta modul

Setiap modul Python di `src/eem_acc/` (file `__init__.py` hanya meng-ekspor ulang). `tests/test_study_guide.py`
mengecek bahwa bagian ini memuat setiap modul, notebook, tool, dan skrip eksperimen dengan path lengkapnya, dalam kedua
bahasa.

### Dasar bersama dan RQ2 (Stage 1-2)

| Modul | Fungsinya | Bab |
|-------|-----------|-----|
| `src/eem_acc/status.py` | himpunan status: `OVERLOAD`, `RETRYABLE`, `LATENCY_SAMPLE`, `CLIENT_TIMEOUT` | 02 |
| `src/eem_acc/keyed.py` | undian acak ber-kunci yang tidak bergantung urutan (common random numbers) | 02 |
| `src/eem_acc/env/vtime.py` | event loop asyncio waktu virtual, `run_virtual` (di Windows, `src/eem_acc/__init__.py` memperbaiki presisi jamnya) | 02 |
| `src/eem_acc/env/server.py` | server tiruan: token bucket (429), hard cap (503), latensi bergantung beban, capacity event | 04 |
| `src/eem_acc/acc/controller.py` | ACC: update window AIMD, flag ablasi, validasi window (follow-up), bisa di-checkpoint | 03 |
| `src/eem_acc/acc/baselines.py` | baseline follow-up RQ2: limiter gaya Netflix Gradient2, Vegas dan AIMD khusus overload | 04 |
| `src/eem_acc/agent/gateway.py` | `SlotPool`, `Gateway` (window + retry + timeout), `TokenBucketPacer` | 03 |
| `src/eem_acc/agent/scripted.py` | agen terskrip, mode horizon, sumber burst open-loop | 04 |
| `src/eem_acc/sim.py` | `Scenario`, `run_scenario`, `SIM_VERSION` | 04 |
| `src/eem_acc/scenarios.py` | desain RQ2 yang dibekukan: rezim, skenario, grid, seed, batasan | 04 |
| `src/eem_acc/metrics.py` | goodput, pelanggaran SLO, laju overload, J, jendela event, waktu pemulihan | 04 |
| `src/eem_acc/analysis.py` | seleksi dev, matriks robustness, sign-flip, TOST, Holm, perbandingan utama | 04, 08 |
| `src/eem_acc/rq2_report.py` | tabel Bab IV untuk RQ2 | 04 |
| `src/eem_acc/rq2_figures.py` | gambar Bab IV untuk RQ2 | 04 |
| `src/eem_acc/viz.py` | ilustrasi ACC live dan gambar progres untuk notebook | 04 |
| `src/eem_acc/monitor.py` | snapshot progres fase RQ2 yang sedang berjalan | 04 |
| `src/eem_acc/utils/seed.py` | memberi seed ke semua RNG | 02 |
| `src/eem_acc/utils/atomic.py` | penulisan file atomik (file sementara + rename) | 02 |
| `src/eem_acc/utils/checkpoint.py` | checkpoint ber-checksum, rotasi, state RNG | 02 |
| `src/eem_acc/utils/results.py` | satu JSON per unit, atomik | 02 |
| `src/eem_acc/utils/runner.py` | `run_resumable`: resume, penjaga konfigurasi yang tidak cocok | 02 |
| `src/eem_acc/utils/progress.py` | log progres dengan ETA | 02 |
| `src/eem_acc/utils/paths.py` | struktur folder Drive | 02 |

### Stage 3: API suite (S3.1)

| Modul | Fungsinya | Bab |
|-------|-----------|-----|
| `src/eem_acc/stage3/apisuite/ops.py` | 16 operasi: skema terdokumentasi, handler, aturan bisnis | 06 |
| `src/eem_acc/stage3/apisuite/schema.py` | spesifikasi field dan validator ketat gaya pydantic | 06 |
| `src/eem_acc/stage3/apisuite/errors.py` | body error dalam gaya informative dan terse | 06 |
| `src/eem_acc/stage3/apisuite/docs.py` | render dokumentasi teks biasa | 06 |
| `src/eem_acc/stage3/apisuite/drift.py` | katalog drift (pair), view skema terkini, kanonikalisasi, pool dev/uji | 06 |
| `src/eem_acc/stage3/apisuite/world.py` | state world di memori, id deterministik | 06 |
| `src/eem_acc/stage3/apisuite/templates.py` | 31 template tugas: sampling, solusi referensi, sub-goal | 06 |
| `src/eem_acc/stage3/apisuite/streams.py` | sampler stream: set drift, gaya error, penempatan, rentang seed | 06 |
| `src/eem_acc/stage3/apisuite/suite.py` | `ApiSuite.execute`: route -> validasi -> cek silent -> bisnis -> eksekusi | 06 |
| `src/eem_acc/stage3/apisuite/oracle.py` | solver oracle / docs-only / naive, `min_calls`, `check` | 06 |
| `src/eem_acc/stage3/apisuite/leakcheck.py` | diff "Last working change" dan cek ulang item | 05 |

### Stage 3: agen dan EEM (S3.2)

| Modul | Fungsinya | Bab |
|-------|-----------|-----|
| `src/eem_acc/stage3/agent/loop.py` | Algorithm 1, unit RQ1, ringkasan tugas, arm follow-up DR (`REFRESH_*`) dan DRC (`LOOKUP_*`, `lookup_envelope`) | 06 |
| `src/eem_acc/stage3/agent/memory.py` | semua kondisi memori; `EEMStore` merge/link/retrieve/outcome update | 05 |
| `src/eem_acc/stage3/agent/parser.py` | parser k_t deterministik | 05 |
| `src/eem_acc/stage3/agent/prompts.py` | teks prompt, wording docs W1-W4, format observasi | 06 |
| `src/eem_acc/stage3/agent/scrub.py` | scrub nilai tugas sebelum disimpan | 05 |
| `src/eem_acc/stage3/agent/backend.py` | protokol backend, `t_llm`, tokenizer stub, embedder bag-of-words, cosine | 06 |
| `src/eem_acc/stage3/agent/scripted.py` | pengganti LLM berbasis aturan di CPU | 06 |
| `src/eem_acc/stage3/rq3.py` | wiring RQ3: server semantik, gateway bertag, agen LLM + agen latar | 06 |
| `src/eem_acc/stage3/feasibility.py` | kelayakan S3.0: `parse_action`, fit waktu, toko contoh mini | 06, 07 |

### Stage 3: platform LLM (S3.3)

| Modul | Fungsinya | Bab |
|-------|-----------|-----|
| `src/eem_acc/stage3/llm/llama_backend.py` | backend llama.cpp, tokenizer Qwen, KV baru tiap panggilan | 07 |
| `src/eem_acc/stage3/llm/openrouter_backend.py` | model API lewat OpenRouter: batas biaya, retry terbatas, biaya per panggilan (pilot biaya; cara menjalankan: `docs/api_pilot.md`) | 07 |
| `src/eem_acc/stage3/llm/api_runner.py` | run API yang bisa dilanjutkan: satu file per unit selesai, catatan sebelum dan sesudah tiap panggilan berbayar, batas biaya memakai batas atas, provider tetap, cek kode yang sama (`docs/api_runs.md`) | 07 |
| `src/eem_acc/stage3/llm/api_main.py` | eksperimen utama DeepSeek: urutan seimbang, persetujuan dan commit di GitHub sebelum uji, batas biaya dan waktu untuk semua run, syarat memulai stream baru, catatan publik, penutupan dengan hash file (`docs/api_main.md`) | 07 |
| `src/eem_acc/stage3/llm/api_text.py` | tokenizer DeepSeek dan MiniLM untuk run API, diunduh sekali dan dicek dengan sha256 | 07 |
| `src/eem_acc/stage3/llm/embed.py` | embedder MiniLM di CPU, jalur kode dipin | 07 |
| `src/eem_acc/stage3/llm/embed_setup.py` | instal/pin library embedder di Colab | 07 |
| `src/eem_acc/stage3/llm/cache.py` | replay cache per unit, replay ketat | 07 |
| `src/eem_acc/stage3/llm/canary.py` | canary determinisme, epoch platform | 07 |
| `src/eem_acc/stage3/llm/runner.py` | runner unit: plan, resume, kegagalan, lease, claim, verify_replay | 07 |
| `src/eem_acc/stage3/llm/ledger.py` | ledger anggaran GPU-jam | 07 |
| `src/eem_acc/stage3/llm/audit.py` | audit scrub atas catatan yang tersimpan | 07 |
| `src/eem_acc/stage3/llm/fsio.py` | helper file yang aman dari crash (durable) untuk Drive | 07 |
| `src/eem_acc/stage3/llm/t4.py` | pengecekan T4 S3.3b: verifikasi, kill, benchmark | 07 |
| `src/eem_acc/stage3/llm/unit_worker.py` | proses worker untuk benchmark dua proses | 07 |

### Stage 3: rantai dan analisis (S3.4, S3.5)

| Modul | Fungsinya | Bab |
|-------|-----------|-----|
| `src/eem_acc/stage3/s34.py` | rantai pilot S3.4: aturan, gate, freeze, seleksi, state machine | 08 |
| `src/eem_acc/stage3/s34_platform.py` | callback rantai pada runner sungguhan (platform Colab) | 08 |
| `src/eem_acc/stage3/s35.py` | rantai uji S3.5 yang di-blind (`TestChain`, `TestPlatform`) | 08 |
| `src/eem_acc/stage3/analysis/data.py` | data unit ternormalisasi, pemasangan, kelengkapan | 08 |
| `src/eem_acc/stage3/analysis/stats.py` | uji sign-flip, interval t, MDD, bootstrap | 08 |
| `src/eem_acc/stage3/analysis/graphical.py` | prosedur grafis Bretz dkk. (2009), adjusted p | 08 |
| `src/eem_acc/stage3/analysis/endpoints.py` | hipotesis utama RQ1 dan RQ3 | 08 |
| `src/eem_acc/stage3/analysis/secondary.py` | analisis sekunder, mixed model | 08 |
| `src/eem_acc/stage3/analysis/descriptive.py` | lengan deskriptif, SP, tambahan RQ3 | 08 |
| `src/eem_acc/stage3/analysis/mechanism.py` | kebenaran/presisi catatan, recall retrieval | 08 |
| `src/eem_acc/stage3/analysis/report.py` | `primary.json`, hash kanonik, pin | 08 |

### Notebook, tool, eksperimen, konfigurasi

| Path | Fungsi |
|------|--------|
| `notebooks/00_setup.ipynb` | setup Colab |
| `notebooks/01_rq2.ipynb` | runner RQ2 |
| `notebooks/02_live.ipynb` | RQ2 dengan tampilan live |
| `notebooks/03_s30_feasibility.ipynb` | kelayakan S3.0 |
| `notebooks/04_stage3.ipynb` | pengecekan S3.3b |
| `notebooks/05_s34.ipynb` | rantai pilot S3.4 |
| `notebooks/06_s35.ipynb` | rantai uji S3.5 |
| `notebooks/07_rq1_followup.ipynb` | follow-up RQ1: arm DR pada 14 stream uji (Colab T4) |
| `notebooks/08_rq1_followup2.ipynb` | follow-up RQ1 kedua: arm DRC (lookup berbayar) pada 14 stream uji (Colab T4) |
| `tools/make_s30_notebook.py`, `tools/make_nb04.py`, `tools/make_nb05.py`, `tools/make_nb06.py`, `tools/make_nb07.py`, `tools/make_nb08.py` | generator notebook |
| `tools/build_section3_docx.py` | .docx Section III dari markdown |
| `tools/build_chapter4.py` | menyusun `docs/chapter4.md` (teks paper) dari draf bagian RQ2, RQ1/RQ3 dan RQ4 |
| `tools/build_ieee_full.py` | menyusun draft lengkap dalam format IEEE (`docs/paper_ieee_full/`) dengan `tools/ieee_full_filter.lua` (pandoc): tanpa pemotongan isi |
| `tools/build_ieee_paper.py` | menyusun versi IEEE 6 halaman (`docs/paper_ieee/`): referensi urut kutipan pertama, lalu `pdflatex`, cek jumlah halaman |
| `tools/build_paper_draft.py` | menyusun draft paper lengkap `docs/paper_draft.md`: Bab I-II proposal dengan patch yang tertunda diterapkan dan ditandai, Bab III-V, referensi, lampiran |
| `tools/fetch_test_models.py` | fixture GGUF kecil untuk test CPU |
| `tools/make_s31_evidence.py` | file bukti S3.1 |
| `tools/mutation_check.py` | membatalkan tiap perbaikan hasil review dan mengecek test menangkapnya |
| `tools/s35_dry_run.py`, `tools/s35_dev_check.py` | dry run analisis S3.5 |
| `experiments/run_rq2.py`, `experiments/analyze_rq2.py` | run RQ2 dan analisis Bab IV |
| `experiments/analyze_rq1_followup.py` | analisis follow-up RQ1: DR vs C0 (uji H-DR1), DR vs C2 (deskriptif) dan deskriptif lain |
| `experiments/analyze_rq1_followup2.py` | analisis follow-up RQ1 kedua: cek (prefix, mekanisme, identitas), DRC vs C0 (uji H-DRC1), DRC vs DR dan C2 (deskriptif) |
| `experiments/pilot_openrouter.py` | pilot biaya pada stream dev (C0 dan C2, atau DR dan DRC dengan `--conditions`) dengan DeepSeek V4.1 Flash, di laptop tanpa GPU |
| `experiments/run_api.py` | run pengembangan dengan model API (`setup`, `new`, `continue`, `status`); pengganti skrip pilot untuk run baru |
| `experiments/run_api_main.py` | eksperimen utama: `streams`, `start`, `continue`, `raise`, `status`, `close`, `void`; tidak ada pilihan di command line |
| `experiments/analyze_api_main.py` | analisisnya: cek file, uji H1, S1, S2 dengan kasus terburuk, interval, kesalahan berulang, langkah, biaya, run yang dibatalkan dan unit yang hilang; hasil bernomor; `check` tidak menampilkan skor |
| `experiments/run_rq2_followup.py`, `experiments/analyze_rq2_followup.py` | follow-up RQ2 (`docs/rq2_followup_design.md`): baseline adaptif, validasi window, regime baru; run dan analisis |
| `experiments/calibrate_server_profile.py`, `experiments/smoke_stage2.py` | alat bantu desain, smoke test (bukan hasil) |
| `configs/rq2_frozen.json` | konfigurasi ACC beku + margin dev |
| `configs/rq2_followup_selected.json` | seleksi follow-up RQ2 (hanya seed dev, di-commit sebelum file uji dibaca) |
| `configs/canary_prompts.json`, `configs/t4_pins.json`, `configs/s35_pins.json` | prompt canary, pin library |
| `configs/api_run.json` | pengaturan tetap run API: model, provider, batas harga, nilai EEM, checksum file |
| `configs/api_main_test.json` | isi eksperimen utama: stream dan sha256-nya, kondisi, batas, sakelar persetujuan |

### Teks paper dan bukti (bukan kode)

| Path | Isinya |
|------|--------|
| `docs/section3_revised.md` (+ `.docx`) | Section III Methodology, r8 (sesuai dengan kode Stage 3 yang dibekukan) |
| `docs/section4_eem_details.md` | rincian EEM yang dipindahkan dari Section III (aturan outcome update) |
| `docs/chapter4.md` | Bab IV (sudah dirakit; RQ1 dulu): bagian `docs/chapter4_a_setup.md` ... `chapter4_f_limitations.md`, catatan di `docs/chapter4_notes.md` |
| `docs/paper_draft.md` | draft paper lengkap (Bab I-V, referensi, lampiran) |
| `docs/paper_ieee/main.pdf` (+ `main.tex`, `refs.tex`) | paper IEEE 6 halaman (final setelah putaran review ketiga) |
| `docs/paper_ieee_full/main.pdf` | draf lengkap dalam format IEEE (tidak ada yang dipotong) |
| `docs/paper_ieee/response_to_reviewers.md` | surat tanggapan untuk review konferensi simulasi (`reviews/2026-12-1*-review*`) |
| `docs/rq2_followup_design.md`, `docs/rq1_followup_design.md`, `docs/rq1_followup2_design.md` | desain follow-up, masing-masing dikunci sebelum run-nya |
| `docs/evidence/review_analyses_2026-12-10/` | analisis post hoc untuk review (posisi, paparan ulang, lookup, power, ambang) |
| `docs/evidence/rq2_followup_2026-12-10/`, `docs/evidence/rq1_followup_2026-12-11/`, `docs/evidence/rq1_followup2_2026-12-12/` | hasil follow-up (RQ2 F1-F3, DR, DRC) |
| `docs/evidence/rq2_v2_analysis_2026-12-08/` | tabel, gambar, dan fakta tambahan RQ2 (dihitung ulang 2026-12-08) |
| `docs/evidence/s35_results_2026-12-09/` | RQ1/RQ3: `primary.json`, `full_T.json`, `full_S.json`, bundle akhir, skrip reproduksi |
| `docs/bimbingan/cheatsheet-bimbingan.md` | contekan untuk bimbingan dengan dosen pembimbing |
| `docs/reference_check.md`, `docs/section12_wording_patch.md` | pengecekan referensi dan patch kalimat Section I/II |

## 2. Cara menjalankan

```bash
git clone https://github.com/notanut/eem-acc-skripsi && cd eem-acc-skripsi
pip install -r requirements.txt -e .
pytest -q                                   # suite cepat (test GPU/LLM/Drive/Colab/notebook dikecualikan)
PYTHONPATH=src python experiments/run_rq2.py --phase dev --root /tmp/rq2   # bisa dilanjutkan; lalu select, test
```

Colab: buka notebook dari GitHub dengan link yang dipin ke commit, jalankan sel dari atas ke bawah; output berat masuk ke
`MyDrive/Skripsi/`. Notebook LLM butuh runtime T4.

## 3. Latihan (mudah -> sulit)

1. **ACC dengan tangan.** Pakai tabel di bab 03, hitung W setelah interval dengan F = 0,5 dari W = 40 (beta = 0.25).
   Cek dengan `next_window`. (Jawaban: floor(40 x 0,875) = 35.)
2. **Tanpa window.** Jalankan potongan kode bab 04 untuk `RATE-steady` dengan M = 96. Status mana yang dominan, 429 atau
   503? Kenapa?
3. **Ablasi.** Buat `S.acc_method(**fz, use_latency_branch=False)` untuk CAP-steady M = 32 dan bandingkan pelanggaran
   SLO-nya dengan ACC lengkap.
4. **Drift.** `sample_stream(1000, 'dev')['drift_schedule']`: sebutkan operasi mana yang drift dan jenisnya.
5. **EEM dengan tangan.** Panggil `leakcheck.last_working_change` dengan trigger yang mengirim `amount` dan sukses yang
   mengirim `total`. Kenapa nilainya tidak muncul di baris?
6. **Kondisi.** Jalankan `run_rq1_unit` untuk C0 dan C2 pada stream 1000 dengan `ScriptedBackend` (lihat
   `tests/test_s32_e2e.py`) dan bandingkan jumlah panggilan API. Ingat: ini cek plumbing, bukan bukti.
7. **Statistik.** Hitung p sign-flip satu sisi untuk d = (1, 2, 0, 3, -1) dengan mendaftar 16 pola yang tidak seri.
   (Jawaban: jumlah teramati 5; hanya jumlah 7, 5, 5 yang mencapainya, jadi p = 3/16 = 0,1875.)
8. **Graf.** Di graf RQ1, misalkan NI1 dan NI3 ditolak. Berapa level lokal S1 sekarang?
   (Jawaban: NI1 meneruskan seluruh 1/4-nya ke S1, jadi 0,025/4 = 0,00625; bobot NI3 pergi ke S3.)
9. **Baca sebuah keputusan.** Pilih D47 di `HANDOFF.md` dan jelaskan ke teman kenapa itu soal validitas, bukan
   kecepatan.
10. **Baca hasil sungguhan.** Buka `docs/evidence/s35_results_2026-12-09/primary.json`, cari `rq1.graph.steps`, dan
    jelaskan kenapa hanya satu langkah yang tercantum. (Jawaban: hanya p NI3 yang di bawah levelnya; setelah bobotnya
    pindah ke S3, tidak ada p lain yang di bawah level barunya, jadi prosedur berhenti.)

## 4. Glosarium

| Istilah | Arti |
|---------|------|
| AIMD | additive increase, multiplicative decrease (naik aditif, turun multiplikatif) |
| ACC | Adaptive Concurrency Controller (window W) |
| EEM | Execution Experience Memory (catatan dari error) |
| k_t | tuple error hasil parse (API_Name, Schema_Expected, Schema_Received, Error_Type) |
| note / catatan | k_t + refleksi + embedding + item outcome |
| baris outcome | "Last working change: ...", diff deterministik antara argumen gagal dan argumen sukses |
| drift pair | satu perubahan skema konkret pada satu operasi |
| stream | rangkaian 20 tugas di bawah satu set drift (unit RQ1 = satu kondisi pada satu stream) |
| unit | hasil terkecil: satu kondisi x satu stream (RQ1) atau satu sel x satu seed (RQ3) |
| sel terbebani (loaded cell) | (skenario, M) RQ2 yang beban tawarannya minimal 1,2 x kapasitas atau rate limit |
| goodput | panggilan sukses per detik |
| pelanggaran SLO | porsi 200/timeout yang lebih lambat dari 0,45 detik |
| laju overload (throttle) | porsi attempt yang berstatus 429/503/504/timeout |
| dev / test | seed untuk tuning vs seed untuk laporan |
| freeze | mengunci pilihan (konfigurasi, suite, analisis) sebelum data uji ada |
| epoch | state platform yang dikenali dari output canary |
| replay | menjalankan ulang unit dari cache output LLM-nya |
| re-pin / adopsi | memindahkan kampanye ke commit baru dan mempertahankan unit yang replay-nya identik |
| NI | non-inferiority (tidak lebih buruk lebih dari satu tugas per stream) |
| TOST | two one-sided tests (kesetaraan) |
| blinding | menyembunyikan hasil per kondisi selama fase uji berjalan |
| p yang disesuaikan graf | alpha terkecil di mana prosedur grafis akan menolak sebuah hipotesis; bandingkan dengan 0,025 |

## 5. FAQ

**Apakah EEM berhasil?** Sebagian. Di uji yang ditetapkan sebelumnya (bab 10), EEM non-inferior terhadap reflection RAG (C1)
tetapi tidak terbukti non-inferior terhadap agen tanpa memori (C0: 60 vs C2: 48 dari 280 tugas), dan tidak ada yang
ditolak di RQ3. Baris outcome deterministiknya akurat (100% setelah update), tetapi catatan yang benar hanya
di-retrieve sekitar separuh waktu, lalu sering diabaikan. Pilot dev sudah menunjukkan arah yang sama (C2 28/100 vs C0
38/100). Setelah review (simulasi), sekadar menampilkan docs terkini setelah gagal (DR) menyelesaikan 96 dari 280; kalau dihitung sebagai lookup
sungguhan (DRC), 73, dan itu tidak signifikan. Semuanya dilaporkan apa adanya.

**Apakah hasil negatif boleh untuk skripsi?** Boleh: analisisnya dikunci sebelum data, run-nya bisa direproduksi, dan
paper menyatakan dengan jelas apa yang terbukti dan apa yang tidak. Jawaban "tidak" yang jelas dari uji yang dirancang
dengan baik tetaplah sebuah hasil.

**Kenapa prosesnya banyak sekali (review, keputusan, freeze)?** Karena aturan pemilik skripsi mewajibkannya (HANDOFF
bagian 2) dan karena eksperimen LLM punya banyak derajat kebebasan tersembunyi. Proses inilah yang membuat angkanya
bisa dipercaya.

**Kenapa tidak memakai API berbayar seperti GPT-4?** Biaya (anggaran nol) dan reprodusibilitas (model lokal dengan build
tetap bisa di-replay; model yang di-host pihak lain bisa berubah diam-diam).

**Kenapa API sintetis?** Supaya ground truth setiap error diketahui (drift vs kesalahan agen) dan supaya drift serta
beban bisa dikendalikan. Paper menyatakan ini sebagai keterbatasan (drift-nya lebih padat daripada di API nyata).

**Mulai baca kode dari mana?** `acc/controller.py` (sekitar 150 baris) -> `agent/gateway.py` -> `stage3/agent/memory.py`
(`EEMStore`) -> `stage3/agent/loop.py` (`run_task`).

## 6. Keputusan yang sebaiknya diketahui lebih dulu

D2/D9 (Qwen lokal di T4), D12 (L_target), D15/D20 (aturan seleksi), D21 (horizon, timeout), D22 (kappa), D38 (504),
D40 (tanpa FastAPI, tanpa StableToolBench), D42 (kondisi), D43 (statistik), D46 (decoding bebas + fallback), D47 (KV cache
baru), D52 (anggaran 60 GPU-jam), D59 (margin NI), D63/D64 (selang-seling, blinding), D39/D86 (pool drift terpisah dan seimbang), D98
(query retrieval), D112/D113 (anggaran catatan, merge mempertahankan item), D123 (trigger per penulis), D192 (tidak ada
keputusan yang bergantung hasil setelah unblinding).

Berikutnya: [10. Hasil](10-hasil.md). Kembali ke [indeks](../README.md).
