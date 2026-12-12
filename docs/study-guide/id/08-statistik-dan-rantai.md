# 08. Statistik, analisis beku, dan rantai uji

> Level: lanjut. Kode: `analysis.py` (uji RQ2), `stage3/analysis/*` (S3.5 Part 1), `stage3/s34.py`,
> `stage3/s34_platform.py`, `stage3/s35.py`. Spec: `docs/stage3_design.md` bagian 8, `docs/s34_spec.md`,
> `docs/s35_spec.md`.

## 1. Uji sign-flip berpasangan yang eksak (andalan utama)

Situasinya: n unit berpasangan (seed atau stream); untuk masing-masing ada selisih d_i = metode - pembanding.
Hipotesis nol: tidak ada efek, sehingga setiap d_i sama mungkinnya bernilai +|d_i| atau -|d_i| (simetris terhadap 0).

Prosedur: hitung rata-rata teramati; balik tanda dengan semua 2^n cara; **p = porsi pola tanda yang rata-ratanya >=
rata-rata teramati** (satu sisi). Eksak, tanpa asumsi normalitas. Nilai nol (seri) tidak mengubah apa pun, jadi p
terkecil yang mungkin dicapai adalah 2^-(jumlah selisih yang tidak nol).

Contoh kecil: d = (+2, +1, +3). Ada 8 pola. Hanya (+,+,+) yang mencapai rata-rata 2, jadi p = 1/8 = 0,125. Dengan 10 seed
yang semuanya positif, p = 1/1024 ~ 0,001 satu sisi; versi dua sisi menghitung |rata-rata| dan memberi 2/1024 ~ 0,002
(nilai yang dilaporkan RQ2).

Kode: `analysis.sign_flip_test` (dua sisi, RQ2), `stage3/analysis/stats.sign_flip_one_sided` (RQ1/RQ3).

## 2. Non-inferiority (NI) dengan hitungan bilangan bulat

RQ1 per stream: C2 menyelesaikan s_2 dari 20 tugas, C0 menyelesaikan s_0. Margin = **satu tugas per stream** (D59).
- Nilai superioritas: `(s_2 - s_0) / 20`, H1: rata-rata > 0.
- Nilai NI: `(s_2 - s_0 + 1) / 20`, H1: rata-rata > 0. Jadi "C2 tepat satu tugas lebih buruk" bernilai tepat 0, sebuah
  seri (review M7).

Kenapa bilangan bulat? Kalau dihitung dari hitungan, "tepat satu tugas lebih buruk" bernilai tepat 0 (seri yang
diabaikan uji). Mengurangkan margin float seperti 0,05 dari selisih float bisa menyisakan angka kecil yang tidak nol
dan mengubah seri menjadi bertanda.

**TOST** (two one-sided tests): setara = hipotesis "lebih buruk lebih dari m" dan "lebih baik lebih dari m" sama-sama
ditolak. Dipakai untuk goodput RQ2 RATE-steady (margin 0,05) dan C3 vs C2 (satu tugas per stream).

## 3. Multiple testing (banyak uji sekaligus)

- Endpoint utama RQ2: **Holm** step-down.
- RQ1 dan RQ3: **prosedur grafis** dari Bretz, Maurer, Brannath, dan Posch (2009) (`graphical.py`).
  Setiap hipotesis punya bobot (bagian dari alpha = 0,025 satu sisi); saat satu hipotesis ditolak, bobotnya mengalir
  lewat sisi graf ke hipotesis lain.

Graf RQ1 (`graphical.rq1_graph`):

```mermaid
flowchart LR
  NI1["NI1 C2 vs C0 sukses<br/>w = 1/4"] -->|1| S1["S1 superioritas<br/>w = 0"]
  NI3["NI3 C2 vs C1 sukses<br/>w = 1/4"] -->|1| S3["S3 superioritas<br/>w = 0"]
  E2["E2 panggilan API lebih sedikit vs C0<br/>w = 1/4"]
  E4["E4 panggilan API lebih sedikit vs C1<br/>w = 1/4"]
  S1 -->|1/3| E2 & NI3 & E4
  S3 -->|1/3| E4 & NI1 & E2
  E2 -->|1/3| NI1 & NI3 & E4
  E4 -->|1/3| NI1 & NI3 & E2
```

Jadi superioritas hanya diuji setelah non-inferiority terbukti (urutan tetap), dan keberhasilan di mana pun meneruskan
alpha. E2/E4 membandingkan rata-rata panggilan API pada tugas yang **diselesaikan oleh kedua** kondisi di stream itu.

Graf RQ3: NI-R1 (C2 vs C0 dengan ACC, w = 1/2) -> S-R1 (w = 0) -> R2 (ACC vs tanpa window di dalam C2, w = 1/2) ->
NI-R1.

Validasi sebelum freeze: bobot sama + transisi penuh menghasilkan Holm; setiap urutan penolakan memberi himpunan yang
sama; adjusted p-value dari closed test; dan contoh-contoh di paper aslinya (Gambar 2, 4, 9, 10, 12) direproduksi di
`tests/data/bmbp09_examples.json` (dengan catatan salah ketik di paper).

## 4. Apa lagi yang dilaporkan (di luar graf)

`secondary.py`: C1 vs C0, TOST C3 vs C2, biaya per tugas yang selesai, kurva belajar per posisi di stream, pemilahan
error (format error, MaxSteps habis, error drift vs error agen), porsi panggilan ke operasi yang drift, rasio jumlah
dengan bootstrap per stream, dan mixed model (statsmodels, random intercept silang untuk stream dan template; hanya
dikutip kalau konvergen dengan bersih, D208).
`descriptive.py`: lengan deskriptif vs C2, staleness probe, store privat vs bersama, sensitivitas LLM 3x lebih cepat.
`mechanism.py`: *kenapa* metodenya bekerja: kebenaran catatan terhadap ground truth drift, presisi item "Last working
change", recall retrieval, paparan berulang, dan penumpukan duplikat di C1.

## 5. Rantai pilot S3.4 (selesai 2026-11-27)

`s34.Chain` adalah state machine yang dijalankan notebook 05; ia hanya berhenti di jeda yang sudah ditetapkan sebelumnya.

```mermaid
flowchart LR
  A[A wording docs<br/>W1-W4 pada C0] --> B[B pilot C0, C2<br/>aturan switch, penerimaan,<br/>tangga rekalibrasi]
  B --> C[C cek wiring RQ3]
  C --> D[D budget gate]
  D --> E[E FREEZE suite + prompt]
  E --> F[F seleksi EEM<br/>6 konfigurasi x 4 stream dev]
  F --> D2[D gate lagi] --> G[G selesai]
```

Hasil (`docs/evidence/s34_chain_2026-11-27.json`): wording **W1**; sukses pilot C0 0,380 diterima; tidak ada switch
decoding yang terpicu (fallback ~0,1%, truncation 0); keenam konfigurasi EEM berada dalam satu tugas per stream satu sama
lain (selesai dari 80: 18, 20, 19, 17, 18, 17), sehingga tie-break yang ditetapkan sebelumnya (panggilan API lebih sedikit)
memilih **cfg5: k = 5, k_s = 3, theta_link = 0.65**; gate akhir 11,41 jam terpakai + 46,15 jam proyeksi = 57,56 dari 60
jam, tanpa pemotongan, 20 tugas per stream.

Mesin yang perlu diketahui: log rantai yang hanya-tulis-sekali dengan fingerprint; sel `USER_DECISION` / `EXPECT_LOG`
untuk menjawab jeda; re-pin ke commit tertentu dan **adopsi lewat replay** (unit yang sudah selesai hanya dipertahankan
kalau replay-nya identik di bawah kode baru); jeda `Z` setiap kali kode perilaku yang dibekukan berubah.

## 6. S3.5: freeze, blinding, dan rantai uji (selesai 2026-12-09)

1. **Part 1 - analisis ditulis dan dibekukan lebih dulu.** Semua kode di atas sudah dites unit, di-dry-run pada unit
   sintetis dan pada payload dev S3.4 yang nyata, di-commit, lalu dipublikasikan sebagai GitHub release
   **`s35-freeze`** sebelum unit uji mana pun dijalankan. Hash file protokol ada di catatan freeze.
2. **Part 2 - rantainya** (`s35.TestChain`, notebook 06):
   - **P** preflight: input S3.4 dicek terhadap file bukti, freeze, rencana (plan);
   - **T** blok primer `s35-T-b01..b08` (selang-seling D63) dengan cek anggaran per blok;
   - **H** cek anggaran serah terima; **W** gerbang setelah H yang menahan AP sampai kode untuk S dibekukan. Kode itu
     ditulis selama T, saat hasil masih di-blind, dan masuk lewat re-pin yang disetujui pemilik skripsi (D212);
   - **AP** analisis primer: `primary.json` + hash kanoniknya, diekspor agar bisa direproduksi secara independen;
   - **S** tier deskriptif `s35-S-t01..t11`, satu cek anggaran per tier (spesifikasi bagian 33). Setelah AP setiap
     jawaban otomatis atau wajib, karena hasil primer sudah terlihat:
     - unit yang gagal dicoba ulang sekali di runtime baru; gagal kedua kali (`SX`) dapat satu percobaan lagi setelah
       "gerbang mulai"; gagal ketiga kali diterima sebagai gagal (`SA`);
     - runner yang berhenti (halt) mengakhiri sesi dan menandai signature error-nya (D199); signature yang sama
       menghentikan dua sesi berturut-turut membuat S berakhir setelah tier yang sedang berjalan (D201);
     - perbaikan kode setelah AP harus menyebut apa yang diperbaiki (`REPIN_FOR`), tidak boleh menyentuh analisis,
       data protokol, atau kode rantai (D203), dan setiap unit yang sudah selesai harus tetap replay identik (D197);
       kalau tidak, perbaikan itu ditolak dan di-revert. Revert tidak menjalankan ulang apa pun: unit selesai yang
       tidak replay identik di commit revert tetap disimpan dan diekspor sebagai `kept_unverified` (D226);
     - "stall" (S tidak bisa berlanjut, mis. instalasi rusak) boleh diperbaiki kapan saja dengan perbaikan khusus
       lingkungan (`REPIN_FOR = 'stall:...'`, D228). Kalau perbaikan itu ditolak, S berhenti permanen hanya bila
       rantai sendiri mencatat stall-nya (`ST`: runtime gagal mulai, atau error sebelum unit mana pun berjalan);
       interupsi tidak pernah dihitung (D229). Jadi tidak ada yang bisa menghentikan S sesuka hati setelah melihat
       hasil. Selama revert wajib, re-pin lain langsung ditolak tanpa dinilai, jadi tidak memakan apa pun (D230);
   - **G** akhir: ekspor S dan jumlah GPU-jam yang terpakai.
3. **Blinding** (D64, D189): selama T dan S berjalan, tampilan live dan bundle hanya menunjukkan progres, anggaran,
   epoch, dan status canary, tidak pernah sukses per kondisi. Tidak ada analisis sela. Berhenti lebih awal hanya karena
   perhitungan anggaran (D179).
4. **Tidak ada keputusan setelah unblinding yang boleh bergantung pada hasil** (D192): T final di AP; perbaikan
   sesudahnya hanya boleh untuk crash dan hanya kalau setiap unit yang sudah selesai masih replay identik (D197).

Kenapa seketat ini? Proyek ini punya banyak pilihan yang bisa dituning (wording, batas token, k, ambang, urutan
pemotongan...). Melihat hasil uji sekali saja sudah bisa membuatnya bocor ke keputusan-keputusan itu. Freeze + blinding
membuat p-value RQ1/RQ3 jujur.

**Bagaimana akhirnya.** T menyelesaikan 8/8 blok dan AP tercatat; S berjalan sampai akhir (70/70 unit, tanpa
pemotongan anggaran); 0 unit gagal. Kode T di-re-pin sekali selama T, saat masih blind, untuk menambahkan kode S (D212,
commit 65ba21e; paket analisis tidak berubah sejak freeze). `primary.json` lalu dihitung ulang di luar Colab dari ekspor
T pada commit freeze dengan hash yang identik. Di graf RQ1 hanya NI3 yang ditolak (p = 0,0044 di bawah 0,00625; bobotnya
lalu pindah ke S3, yang tetap tidak ditolak); graf RQ3 tidak menolak apa pun. Angka dan cara membacanya ada di
[bab 10](10-hasil.md).

## 7. Kata-kata yang penting: pre-specified, konfirmatori, eksploratori, data-suggested

Paper ini memilih kata-kata tersebut dengan hati-hati, dan reviewer akan mengeceknya.

| Kata | Artinya di sini | Contoh |
|------|-----------------|--------|
| **pre-specified** (ditetapkan sebelumnya) | hipotesis, margin, alpha, dan kode analisis dikunci dalam file yang di-commit sebelum run atau hasil yang diuji dihasilkan (untuk follow-up, setelah data lain sudah dilihat: lihat *data-suggested*). Paper memakai *pre-specified*, bukan *pre-registered*, karena tidak ada yang didaftarkan ke registri publik seperti OSF; analisis S3.5 dibekukan dan dipublikasikan sebagai GitHub release `s35-freeze` pada 30 November 2026 | graf RQ1/RQ3, konfigurasi RQ2 yang dibekukan dan analisis pra-uji (commit 8988ece dan fa00421, 14 Nov), H-DR1, H-DRC1, uji follow-up RQ2 |
| **konfirmatori** | uji yang ditetapkan sebelumnya dan hasilnya dihitung sebagai bukti untuk atau melawan sebuah klaim | NI1, NI3, S1, S3, E2, E4; NI-R1, S-R1, R2; endpoint primer RQ2; H-DR1, H-DRC1; uji F1/F3 |
| **deskriptif** | angka yang dilaporkan untuk membantu pemahaman, tanpa klaim; p value, kalau ditampilkan, hanya menunjukkan besarnya | lengan di stream 2000-2004, DR vs C2, tabel infrastruktur RQ3 |
| **eksploratori / post hoc** | analisis yang terpikir setelah melihat data | `docs/evidence/review_analyses_2026-12-10/` (blok posisi 11-15, rincian paparan ulang, power NI1) |
| **data-suggested** | uji yang ditetapkan sebelumnya tetapi *idenya* muncul dari melihat data uji, dan dijalankan pada data yang blinding-nya sudah dibuka | DR dan DRC: dirancang setelah analisis lookup dokumentasi, dijalankan pada 14 stream uji yang sama |
| **inconclusive** (belum dapat disimpulkan) | uji yang tidak menolak; itu tidak menunjukkan kebalikannya | H-DRC1 (p = 0,071); NI1 (power rendah, sekitar 18,5%) |

Pegangan sederhana untuk teman-temanmu: klaim terkuat bertumpu pada hasil konfirmatori fase RQ1/RQ3 yang di-blind
(bab 10 bagian 2 dan 5) dan pada RQ2 (seed yang disisihkan); follow-up hanya mendukung klaim dengan syaratnya
(abstrak paper menyebutnya dengan cara itu); selebihnya menjelaskan.

## 8. Cek pemahaman

1. Dengan 10 seed yang 3 di antaranya seri, berapa p sign-flip satu sisi terkecil yang mungkin? (2^-7 = 0,0078.)
2. Kenapa S1 mulai dengan bobot 0?
3. Kenapa endpoint panggilan API memakai "diselesaikan oleh keduanya", dan bias apa yang mungkin muncul?
4. "Adopsi lewat replay" melindungi dari apa?

Berikutnya: [09. Referensi](09-referensi.md).
