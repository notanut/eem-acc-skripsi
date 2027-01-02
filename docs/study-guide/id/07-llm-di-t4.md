# 07. Menjalankan LLM secara reprodusibel di T4 gratis

> Level: lanjut. Kode: `stage3/llm/*` (S3.3), `stage3/feasibility.py` (S3.0), notebook 03-06.
> Spec: `docs/s33_spec.md`, `docs/s33b_spec.md`; bukti: `docs/evidence/s33b_*`.

Syarat kerasnya: **sebuah hasil harus bisa dibuat ulang**, padahal Colab bisa mematikan runtime kapan saja, GPU bisa
berbeda, dan kampanye panjang butuh ~9 sesi. Bab ini menjelaskan caranya.

## 1. Model dan backend (`llama_backend.py`)

- **Qwen2.5-7B-Instruct, GGUF Q4_K_M**, lewat **llama-cpp-python 0.3.36** yang dikompilasi dengan CUDA untuk T4
  (sm_75); wheel dan model di-cache di Drive dengan pengecekan sha256.
- Chat template dirender **persis seperti llama-cpp-python membangunnya dari metadata GGUF** (`make_formatter`), lalu
  teksnya di-tokenisasi dan dikirim ke `create_completion` (D126). Jadi jumlah token dan kunci cache-nya tepat.
- **KV cache baru untuk setiap panggilan** (D47): output hanya bergantung pada prompt. Hasil S3.0: fresh 8/8 identik;
  dengan pemakaian ulang prefix, output berbeda di 5 dari 6 episode. Di RQ3, pemakaian ulang akan membuat output agen
  bergantung pada prompt siapa yang terakhir mengisi cache, yaitu pada jadwal: ini masalah validitas, bukan hanya
  reprodusibilitas.
- **Keamanan special token**: `prompts.neutral()` memecah string seperti `<|im_start|>` di dalam konten, sehingga teks
  pengguna tidak pernah bisa menjadi token kontrol.
- Satu objek `Llama` di balik lock dan penjaga re-entry (`BackendBusy`): sel Colab yang diinterupsi bisa meninggalkan
  proses generate yang masih berjalan di thread daemon.
- Tuas throughput yang dites di S3.3b sesi 2 (D53): snapshot KV untuk prefix statis 11,9% lebih cepat tapi sama dengan
  output fresh hanya di 51/60 panggilan -> **tidak dipakai** (D151); dua proses model di satu T4 tidak memberi
  percepatan dan memakan 10,9 GB VRAM -> **satu proses** (D152).

## 2. Embedding di CPU (`embed.py`, `embed_setup.py`)

`all-MiniLM-L6-v2` lewat sentence-transformers di CPU, satu thread, dinormalisasi dan dibulatkan. Torch CUDA bawaan
Colab gagal di-import pada sesi 1, jadi setup menginstal **build PyTorch khusus CPU** dengan versi yang dipin (D142),
mengunci jalur kode MKL/ATen/oneDNN supaya vektor tidak bergantung pada CPU VM (D143), menyimpan wheel dan model di
Drive dengan manifest sha256 (D144), dan mengecek **sha256 vektor probe** di setiap runtime (D146).

## 3. Replay cache per unit (`cache.py`)

Sebuah **unit** = satu kondisi pada satu stream (RQ1) atau satu sel pada satu seed (RQ3). Setiap output LLM dan
embedding yang dipakai unit ditambahkan ke `cache/<unit_id>.jsonl` (record ber-checksum, header berisi identitas
model/backend/embedder).

- **Kunci** = sha256 model, build llama.cpp, template yang dirender, grammar, parameter sampling, max_tokens, stop
  sequence, n_batch, dan prompt lengkap.
- **Resume lewat replay**: unit yang terputus dimulai lagi dari awal; output yang ada di cache diputar ulang seketika,
  simulasi deterministik sampai di state yang sama, lalu lanjut dengan panggilan baru.
- **Replay ketat**: cache miss sebelum ujung cache = `ReplayDivergence` (ada yang berubah), tidak pernah diam-diam
  membuat generasi baru. Record yang tersisa tak terpakai di akhir = `LeftoverRecords`.
- **Resume check**: saat resume, dua panggilan terakhir di cache dibuat ulang dan dibandingkan (D61).
- `verify_replay` menjalankan ulang unit yang sudah selesai murni dari cache-nya dan mengecek payload-nya identik:
  dipakai untuk *mengadopsi* hasil setelah re-pin kode (D166).

## 4. Canary determinisme dan epoch platform (`canary.py`)

Di awal setiap sesi, 8 prompt referensi (prompt nyata dari dev stream 1000, `configs/canary_prompts.json`) dibuat ulang
dan dibandingkan dengan output yang tersimpan; yang paling panjang dijalankan dua kali.
- Output sama -> sesi berada di **epoch platform** yang sudah dikenal (seluruh kampanye S3.5 tetap di epoch 0: 19 dari 19 canary lolos).
- Berbeda -> epoch baru didaftarkan; unit tidak pernah mencampur epoch; hasil dilaporkan per epoch (D56).
- Berbeda *di dalam* satu sesi -> sesi berhenti (D131).
- `fingerprint` = sha256 dari output referensi (mengenali platform walaupun `epochs.json` hilang).

## 5. Runner (`runner.py`), ledger, dan struktur Drive

```text
Skripsi/stage3/
  plans/<phase>.json           daftar unit satu fase (ditulis sekali)
  cache/<unit_id>.jsonl        replay cache (cache/archive/ untuk yang dibuang, tidak pernah dihapus)
  units/<phase>/<unit_id>.json hasil (payload deterministik + metadata run)
  manifest/, failures/, ledger/, canary/, lease.json, claims/
```

- **Lease + heartbeat**: runtime kedua pada folder yang sama ditolak selama lease masih segar.
- **Claim** (file O_EXCL) melindungi worker di satu VM (D133).
- **Kebijakan kegagalan**: exception umum di-retry dengan resume; dua unit berturut-turut gagal dengan error yang sama
  menghentikan run (D130); satu unit paling banyak 4 percobaan.
- **Ledger** (`ledger.py`): GPU-jam = waktu dinding runtime (Colab menghitung waktu setup dan idle juga), per boot VM,
  sehingga restart kernel tidak dihitung dua kali. Anggaran: **60 GPU-jam** untuk run Stage 3 (D52), dihitung sejak benchmark S3.3b; di akhir S3.5
  terpakai 54,90 (S3.4 11,41, S3.5 sekitar 43,5). Follow-up berada di luar anggaran itu: setelah DR
  total kampanye 58,3, setelah DRC (sekitar 2,3 GPU-jam) 60,6.
- **Scrub audit** (`audit.py`): setiap catatan, refleksi, k_t, dan teks mentah yang tersimpan dicari apakah memuat
  entitas tugas unit itu: pengecekan kebocoran pada teks LLM sungguhan.
- `fsio.py`: penulisan atomik, append yang di-fsync, pembacaan JSONL yang toleran terhadap baris terpotong (Drive FUSE
  bukan disk sungguhan).

## 6. Notebook (di-generate, bukan diedit manual)

| Notebook | Generator | Fungsi |
|----------|-----------|--------|
| `00_setup.ipynb` | - | mount Drive, clone/pull, instal, seed, jalankan test |
| `01_rq2.ipynb`, `02_live.ipynb` | - | run RQ2 (02 dengan tampilan live) |
| `03_s30_feasibility.ipynb` | `tools/make_s30_notebook.py` | S3.0: fit waktu, validitas JSON, determinisme |
| `04_stage3.ipynb` | `tools/make_nb04.py` | S3.3b: verifikasi, canary epoch 0, smoke run, kill paksa, benchmark |
| `05_s34.ipynb` | `tools/make_nb05.py` | rantai pilot S3.4 |
| `06_s35.ipynb` | `tools/make_nb06.py` | rantai uji S3.5 yang di-blind |
| `07_rq1_followup.ipynb` | `tools/make_nb07.py` | follow-up RQ1 DR: replay identitas satu unit C0 tersimpan, lalu 14 unit DR |
| `08_rq1_followup2.ipynb` | `tools/make_nb08.py` | follow-up RQ1 DRC: 28 replay identitas (C0 + DR), lalu 14 unit DRC |

Aturannya: notebook tipis, logikanya ada di Python yang sudah dites; sel setup mengecek bahwa sel yang berjalan sama
dengan notebook yang di-commit (D177); setiap serah terima memberi **link Colab yang dipin ke commit tertentu**; hasil
kembali sebagai bundle yang diunduh lalu diunggah ke chat (tidak ada token GitHub di Colab, D135).

## 7. Apa yang dibuktikan S3.0 dan S3.3b (file bukti)

- S3.0 (`docs/s30_feasibility_results.md`): model waktu di-fit, 20/20 balasan bebas adalah amplop yang valid,
  determinisme fresh-cache 8/8.
- S3.3b sesi 2 (`docs/evidence/s33b_session2_2026-11-25.json`): kill paksa di tengah unit -> run yang terputus sama
  dengan referensi (131/131 panggilan LLM, embedding, payload, retrieval); kill tepat setelah hasil ditulis -> dihitung
  selesai, identik; audit 0 temuan; 0 format error; 3,10 detik per panggilan fresh.
- Fase uji S3.5 (`docs/evidence/s35_results_2026-12-09/`): 101 unit T + 70 unit S selesai, 0 gagal, 19/19 canary,
  0 temuan audit, ledger Stage 3 di 54,90 dari 60 GPU-jam, dijalankan dalam beberapa sesi di dua akun Colab. `primary.json` dihitung ulang dari
  ekspor pada commit freeze dengan hash yang identik. Satu gangguan yang diketahui dan tidak diperbaiki: sel terakhir
  notebook 06 melepas runtime 20 detik setelah bundle diunduh, sehingga unduhan zip T/S yang besar terpotong; file itu
  diambil dari Drive sebagai gantinya.

## 8. Model API di laptop (`api_runner.py`, `api_text.py`, `experiments/run_api.py`)

Run berikutnya memakai model API lewat OpenRouter, jadi tidak ada GPU, replay cache, atau hasil yang persis berulang.
Penggantinya (aturan dan perintah: `docs/api_runs.md`):

- **Satu provider.** Model yang sama dari perusahaan berbeda bisa berperilaku berbeda, jadi satu provider ditetapkan dan
  balasan dari provider lain menghentikan run.
- **Unit dan melanjutkan run.** Seperti bagian 5, satu unit adalah satu kondisi pada satu stream. Filenya ditulis sekaligus
  saat unit selesai; unit yang belum selesai diulang dari task pertama, karena memori EEM bergantung pada semua task
  sebelumnya.
- **Biaya.** Satu baris ditulis sebelum dan sesudah tiap request. Request yang biayanya tidak diketahui dihitung dengan
  biaya tertinggi yang mungkin, dan request hanya dikirim jika biaya itu masih muat di bawah batas.
- **Karakter rusak.** Setengah emoji di dalam balasan diganti sebelum dibaca agen, karena bisa menghentikan program.
- **Kode yang sama.** Run hanya bisa dilanjutkan dengan kode, pengaturan, dan versi library yang sama.
- **Alat teks.** Tokenizer DeepSeek menghitung token, dan MiniLM (bagian 2) membuat embedding catatan, seperti studi Qwen.

**Eksperimen utama** (`api_main.py`, `experiments/run_api_main.py`, `experiments/analyze_api_main.py`; langkah: `docs/api_main.md`) menambah
aturan, karena stream ujinya hanya bisa dipakai sekali:

- Yang dijalankan tertulis di `configs/api_main_test.json`, bukan diketik. Uji hanya mulai jika sudah disetujui di sana dan commit-nya ada
  di GitHub. `start test` tidak mengirim apa pun: perintah ini menulis catatan yang harus di-push dulu. `continue test` adalah langkah
  yang berbayar.
- Kelima kondisi berjalan dalam urutan seimbang: tiap kondisi sama sering di tiap posisi, jadi jam berjalan tidak menguntungkan siapa pun.
- Tidak ada skor atau biaya per kondisi yang ditampilkan. Saat run ditutup, sha256 tiap file dipublikasikan, baru setelah itu analisis
  membuka filenya. sha256 tiap unit juga dicatat saat unit itu selesai. Jadi memilih atau mengubah file setelah melihat hasil akan
  ketahuan.
- Jika ada unit yang hilang, uji juga dihitung seolah-olah EEM mendapat hasil terburuk di sana, dan p value yang lebih buruk yang dipakai.
  Aturan ini ketat: dalam simulasi, satu unit C2 yang hilang menurunkan peluang hasil utama didukung dari 0,94 menjadi 0,08 jika C2
  sebenarnya menyelesaikan 90% dan C0 78,5%.
- Karena itu kehilangan unit dibuat jarang. Stream baru hanya mulai jika masih ada minimal $0.15 dan lebih dari 2 jam, stream yang sudah
  mulai selalu boleh diselesaikan kecuali batas biaya tercapai (penutupan karena tujuh hari habis ditolak selama 24 jam jika stream itu belum
  selesai), dan satu unit boleh diulang lima
  kali setelah error teknis. Ctrl+C dan mati listrik dihitung terpisah, sampai dua puluh kali.
- "Provider sudah tidak ada" baru menjadi alasan menutup run setelah penolakan yang sama jenisnya di minimal 3 percobaan berturut-turut
  selama minimal 24 jam. Hanya 404, error server, dan balasan dari provider atau model lain yang dihitung, karena 400 atau 403 bisa
  disebabkan oleh satu prompt.
- Setiap awal, pembatalan, penutupan, dan analisis dari uji dan run lanjutannya meninggalkan catatan di `docs/evidence/api_main/`.
  Uji yang dibatalkan bisa diulang sekali, dan hanya dengan kode yang berubah. Catatan yang dihapus dari GitHub tetap ditemukan lewat
  riwayatnya. Laporan mencantumkan run yang dibatalkan dan menyebut tiap unit yang hilang beserta
  alasannya. Ini meninggalkan jejak, tetapi tidak bisa mencegah orang yang memang ingin curang di komputernya sendiri.
- Run lanjutan dengan batas langkah lebih besar diputuskan (ya atau tidak) saat uji ditutup, sebelum analisis. Setelah jawaban tidak,
  run itu tidak bisa dimulai. Setelah jawaban ya, run itu harus ditutup sebelum uji dianalisis, atau laporan memuat alasannya. Setelah
  analisis itu, run lanjutan tidak bisa dimulai, dilanjutkan, ditutup, atau dibatalkan, jadi hasil uji tidak bisa memengaruhinya.

## 9. Cek pemahaman

1. Kenapa "KV cache baru per panggilan" adalah syarat *validitas* di RQ3?
2. Apa bedanya canary yang tidak cocok antar sesi dengan yang tidak cocok di dalam satu sesi?
3. Kenapa cache miss di tengah replay dianggap error, bukan generasi baru?
4. Kenapa GPU-jam dihitung sejak boot VM, bukan sejak panggilan LLM pertama?
5. Eksperimen utama: kenapa run lanjutan harus diputuskan sebelum analisis, dan kenapa stream yang sudah mulai boleh selesai setelah tenggat?

Berikutnya: [08. Statistik, analisis beku, dan rantai uji](08-statistik-dan-rantai.md).
