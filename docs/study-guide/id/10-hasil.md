# 10. Hasil: apa yang ditemukan eksperimen

> Level: semua level (baca bab 01, 05, dan 08 dulu untuk istilahnya). Sumber: `HANDOFF.md` bagian 8 (RQ2),
> `docs/chapter4.md` (Bab IV), `docs/evidence/s35_results_2026-12-09/` (RQ1/RQ3: `primary.json`,
> `full_T.json`, `full_S.json`, `s35_bundle.json`), dan untuk follow-up `docs/evidence/review_analyses_2026-12-10/`,
> `rq2_followup_2026-12-10/`, `rq1_followup_2026-12-11/`, `rq1_followup2_2026-12-12/`. Setiap angka di bawah disalin
> dari file-file itu. Interpretasi skripsi sendiri ada di Bab IV (`docs/chapter4.md`) dan paper 6 halaman
> (`docs/paper_ieee/main.pdf`); bab ini melaporkan fakta dan menjelaskan cara membacanya.

## 1. Apakah fase uji berjalan bersih?

| Pengecekan | Hasil |
|------------|-------|
| Unit yang dijalankan | T (primer): 101 dari 101 selesai; S (deskriptif): 70 dari 70 selesai; 0 gagal |
| Platform | 19 dari 19 canary lolos; semua unit di epoch platform 0 |
| Audit kebocoran | 0 temuan (tidak ada data tugas di catatan yang tersimpan) |
| Anggaran | Stage 3 memakai 54,90 dari 60 GPU-jam (dihitung sejak benchmark S3.3b; S3.4 memakai 11,41 di antaranya, jadi S3.5 sekitar 43,5); tidak ada unit terencana yang dipotong |
| Blinding | hasil per kondisi pertama kali terlihat di AP, setelah T lengkap |
| Reproduksi | `primary.json` dihitung ulang dari ekspor T pada commit freeze 22caee6, di environment yang dipin: hash primer dan sha256 file-nya identik (0 selisih floating-point) |

Jadi angka-angka di bawah adalah analisis yang ditetapkan sebelumnya atas desain yang lengkap, bukan hasil pilihan.

## 2. RQ1: apakah EEM membantu satu agen pulih dari schema drift?

14 stream uji (seed 2000-2013) x 20 tugas = **280 tugas per kondisi**.

| Kondisi | Terselesaikan | Sukses |
|---------|---------|--------|
| C0 ReAct, tanpa memori | 60 | 21,4% |
| C1 reflection RAG | 38 | 13,6% |
| **C2 EEM** | 48 | 17,1% |
| C3 EEM tanpa link | 45 | 16,1% |

Graf yang ditetapkan sebelumnya (bab 08 bagian 3), alpha = 0,025 satu sisi:

| Hipotesis | Estimasi (per stream) | p (mentah) | p (disesuaikan graf) | Ditolak? |
|-----------|-----------------------|------------|----------------------|----------|
| NI1: C2 tidak lebih buruk dari C0 lebih dari 1 tugas/stream | C2 - C0 = -0,043 (-0,9 tugas dari 20) | 0,449 | 0,449 | **tidak** |
| S1: C2 lebih baik dari C0 | sama | 0,943 | 0,943 | tidak |
| NI3: C2 tidak lebih buruk dari C1 lebih dari 1 tugas/stream | C2 - C1 = +0,036 (+0,7 tugas) | 0,0044 | 0,018 | **ya** |
| S3: C2 lebih baik dari C1 | sama | 0,115 | 0,230 | tidak |
| E2: panggilan API lebih sedikit dari C0 (tugas yang diselesaikan keduanya) | -0,82 panggilan per tugas | 0,021 | 0,064 | tidak |
| E4: panggilan API lebih sedikit dari C1 (tugas yang diselesaikan keduanya) | -0,53 panggilan per tugas | 0,016 | 0,063 | tidak |

Jalannya graf: p NI3 (0,0044) di bawah levelnya 0,025 x 1/4 = 0,00625, jadi NI3 ditolak dan bobotnya pindah ke S3
(bab 08: NI3 -> S3 dengan bobot 1). Tidak ada p lain yang di bawah level barunya, jadi prosedur berhenti.

**Yang boleh diklaim:** EEM non-inferior terhadap reflection RAG (C1): tidak lebih buruk lebih dari 1 tugas per stream.
EEM tidak terbukti *lebih baik* dari C1 (S3). **Yang tidak boleh:** EEM tidak terbukti non-inferior terhadap (apalagi
lebih baik dari) baseline tanpa memori C0, dan penghematan panggilan API tidak signifikan setelah koreksi
multiple testing. Baca baris E2/E4 dengan hati-hati: p nominal 0,02 di sini "tidak signifikan", karena graf hanya
memberinya level 0,00625. (E2 dan E4 memakai 12 dari 14 stream: stream yang kedua kondisinya tidak punya tugas yang
sama-sama terselesaikan tidak punya nilai; E2 tidak memakai 2003 dan 2009, E4 tidak memakai 2003 dan 2011.)

### Analisis sekunder (tanpa kontrol multiplisitas; deskriptif)

- **C1 vs C0:** reflection RAG menyelesaikan lebih sedikit tugas daripada tanpa memori: -0,079 per stream, sekitar
  -1,6 tugas dari 20 (p dua sisi = 0,024; sekunder, tanpa koreksi multiplisitas).
- **C3 vs C2 (link nyala/mati), TOST dengan margin 1 tugas/stream:** rata-rata -0,011, p_TOST = 0,029 > 0,025, jadi
  kesetaraan **tidak** terbukti (link tidak membuat perbedaan yang terlihat, tapi uji ini tidak bisa membuktikan bahwa
  link sama sekali tidak berpengaruh).
- **Biaya per tugas yang selesai:** C0 47 panggilan LLM dan 66 ribu token input; C2 105 panggilan dan 111 ribu token;
  C1 134 panggilan dan 125 ribu token. Lengan bermemori membuat sekitar 1,8x lebih banyak panggilan LLM per tugas
  (panggilan refleksi/catatan) dan juga menyelesaikan lebih sedikit tugas, sehingga biayanya 2-3x per tugas yang
  terselesaikan.
- **Rasio panggilan API pada tugas yang diselesaikan keduanya** (CI 95% bootstrap per stream): C2/C0 = 0,85
  [0,77; 0,95]; C2/C1 = 0,90 [0,84; 0,96].
- **Error per tugas:** format error 0 di semua kondisi; error drift C0 4,0, C1 5,7, C2 4,4, C3 4,35; error agen (id
  salah, aturan bisnis) C0 2,4, C1 2,0, C2 3,2, C3 3,4.
- **Mixed model:** tidak boleh dikutip menurut aturan D208 yang ditetapkan sebelumnya (fit MAP tidak konvergen).

## 3. Kenapa? Angka-angka mekanisme

Angka ini menunjukkan *apa yang dilakukan catatan EEM*, yang membantu menjelaskan tabel sukses. Semuanya dari
`full_T.json`, yaitu 14 stream primer (`full_S.json` mengulang kebenaran catatan, presisi catatan, paparan ulang, dan recall retrieval
dengan lengan S ditambahkan; nilai T-nya sama).

| Ukuran | C0 | C1 | C2 | C3 |
|--------|----|----|----|----|
| Panggilan pertama ke operasi yang drift langsung sukses, error informative | 0% (239) | 5,4% (185) | **15,1%** (212) | 14,1% (199) |
| sama, error terse | 0% (286) | 0% (244) | 4,0% (247) | 4,3% (257) |
| Paparan setelah yang pertama di sebuah stream yang panggilan pertamanya gagal dengan error drift | 99,3% | 95,7% | **81,5%** | 82,0% |
| Recall retrieval (top-k) | - | 0,51 | 0,65 | 0,67 |

(Jumlah paparan ada di dalam kurung.)

Kualitas catatan, C2:
- catatan yang **belum punya baris outcome** menyebut perubahan yang benar di 15% kasus (n = 1028); baris refleksi
  LLM-nya saja di 10%;
- catatan **saat outcome update** menyebutnya di **100%** (n = 178), baris LLM-nya saja di 56%; semua item "Last
  working change" milik drift yang aktif di operasi catatan itu (presisi utama, 88 item), 93% milik drift catatan itu
  sendiri;
- refleksi C1 menyebut perubahan yang benar di 15%. Dari 2.900 retrieval C1 yang mengembalikan minimal dua catatan, 95%
  berisi refleksi duplikat, dan rata-rata 45% slot sebuah retrieval adalah duplikat: memorinya dipenuhi salinannya
  sendiri.

Cara membaca: baris outcome yang deterministik itulah yang membuat catatan benar secara andal; refleksi LLM saja hanya
menyebut perubahannya di 10-15% catatan sebelum ada baris outcome. EEM memang
membuat agen lebih sering terhindar dari error drift yang berulang dibanding C0 (81,5% vs 99,3% masih gagal), tetapi
keuntungan itu tidak berubah menjadi lebih banyak tugas yang selesai. Bab IV harus menjelaskan celah ini; pemilahan
error di atas (error agen lebih banyak di C2) adalah salah satu tempat untuk mencari. Jangan sampaikan ini sebagai hal
yang sudah pasti.

## 4. Lengan deskriptif (stream 2000-2004, masing-masing 100 tugas)

R, A1, A2, AN, dan F dijalankan di fase S; baris C0, C1, C2, C3, dan C2-OU adalah unit T pada lima stream yang sama.

| Lengan | Sukses | Artinya |
|--------|--------|---------|
| **R** oracle docs (diberi docs terkini) | **67%** | drift adalah hambatan utamanya: dengan docs yang benar, model yang sama menyelesaikan 3x lebih banyak |
| C0 | 21% | baseline pada stream ini |
| C2 EEM | 20% | |
| C3 tanpa link | 19% | |
| A1 teks error mentah | 18% | |
| A2 refleksi template | 17% | |
| AN semua catatan | 17% | |
| C2-OU tanpa outcome update | 16% | |
| F refleksi FIFO | 15% | |
| C1 reflection RAG | 15% | |

Lima stream terlalu sedikit untuk diuji; selisih 1-5 poin di sini setara noise.

**Staleness probe** (5 stream 3000-3004, sebuah field di-rename dua kali): sukses sebelum / sesudah rename kedua adalah
0,14 / 0,28 untuk C0 maupun C2; C2 memperbarui catatan yang terdampak setelah re-drift di 4 dari 5 unit (2 di
antaranya menyebut nama barunya).

## 5. RQ3: EEM dan ACC bersama saat overload

10 seed uji (4000-4009) x 4 agen LLM x 5 tugas = **200 tugas per sel**, dengan 32 agen latar terskrip.

| Sel | Terselesaikan | Sukses |
|-----|---------|--------|
| C0 + ACC | 49 | 24,5% |
| C0 + tanpa window | 30 | 15,0% |
| C2 + ACC | 41 | 20,5% |
| C2 + tanpa window | 32 | 16,0% |

| Hipotesis | Estimasi | p (mentah) | p (disesuaikan) | Ditolak? |
|-----------|----------|------------|-----------------|----------|
| NI-R1: C2 tidak lebih buruk dari C0 dengan ACC (margin 1 tugas/seed) | -0,04 | 0,445 | 0,445 | tidak |
| S-R1: C2 lebih baik dari C0 dengan ACC | -0,04 | 0,889 | 0,889 | tidak |
| R2: ACC lebih baik dari tanpa window, di dalam C2 | +0,045 | 0,125 | 0,25 | tidak |

Graf tidak menolak apa pun. Interaksinya (apakah EEM mendapat untung lebih besar dengan ACC?) ditandai
**tidak informatif** oleh aturan lantai (floor) yang ditetapkan sebelumnya (kedua lengan tanpa window di bawah 20% sukses): keduanya di
15-16%.

Apa yang dilakukan ACC pada infrastruktur (deskriptif, rata-rata antar seed):

| | tanpa window | ACC |
|--|--------------|-----|
| Laju overload latar (429/503/timeout) | 0,75 | 0,00 |
| Laju pelanggaran SLO latar | 0,60 | 0,02 |
| Goodput latar (panggilan/detik) | 15,2-15,3 | 17,8-17,9 |
| Laju overload attempt LLM | 0,88-0,91 | 0,00 |
| Error drift yang terlihat per seed (C0 / C2) | 60,6 / 56,5 | 79,6 / 81,5 |

Baris terakhir adalah efek "overload menyembunyikan drift" yang diprediksi di bab 06: tanpa window, banyak panggilan
tidak pernah sampai ke validasi. Sel tambahan: C2 dengan window tetap W = 4 juga menghilangkan overload dan menyelesaikan
23% (goodput latar 19,2/detik), sedikit lebih tinggi dari C2 dengan ACC (+0,025 berpasangan): di rezim stabil yang satu
ini, window tetap yang dipilih dengan baik sama bagusnya, seperti di RQ2. Store privat per agen vs store bersama pada 5
seed yang sama: 19% vs 18% (+0,01, CI 95% -0,10 sampai 0,12), masih dalam noise. Run sensitivitas dengan LLM 3x lebih
cepat (5 seed) memberi R2 = +0,10 (CI 95% 0,01 sampai 0,19), hanya deskriptif.

**Yang boleh diklaim:** ACC menghilangkan overload untuk setiap agen, LLM maupun terskrip, dan sukses C0 naik dari 15%
ke 24,5% dengan ACC (deskriptif). **Yang tidak boleh:** uji primer R2 (di dalam C2) tidak signifikan; C2 tidak terbukti
non-inferior terhadap C0 saat ada ACC (NI-R1); dan di rezim stabil ini ACC tidak lebih baik dari window tetap yang
dipilih dengan baik.

## 6. Follow-up setelah review konferensi (simulasi) (2026-12-10 sampai 12-12)

Dua review konferensi simulasi (satu regional, satu ketat; prompt reviewer buatan penulis di
`reviews/2026-12-10-reviewer-prompt-*.md`, dijalankan di LLM lain; papernya belum disubmit) meminta tambahan, dalam
tiga putaran. Jawaban di bawah ini **di luar fase uji yang di-blind**. Bagian 6.1 adalah analisis post hoc atas log
yang sudah ada (tanpa desain, tanpa run baru); run follow-up di 6.2-6.4 masing-masing punya dokumen desain yang dikunci
sebelum run-nya, tetapi semuanya datang setelah unblinding, jadi bacalah sebagai bukti yang lebih lemah daripada
bagian 2-5 (bab 08 bagian 7 menjelaskan istilahnya).

### 6.1 Analisis eksploratori atas log yang sudah ada (`docs/evidence/review_analyses_2026-12-10/`, post hoc)

- **Dari mana keunggulan C0:** posisi 11-15 di stream memuat 11 dari 12 tugas keunggulan C0 atas C2 (di situ C0
  menyelesaikan 23, C2 12), tersebar di sekitar selusin template. Penyebabnya tidak ditemukan.
- **Kenapa catatan EEM tidak berubah menjadi tugas yang selesai** (356 paparan ulang C2): catatan yang benar tentang
  operasi itu sudah ada sebelum panggilan di 61,0%; kalau ada, catatan itu di-retrieve pada langkah tersebut di 49,8%;
  kalau catatan yang benar di-retrieve, panggilan pertama sukses di 54,6% (tanpa catatan itu, 2,8%). Jadi EEM sering
  sudah mempelajari perubahannya, tetapi catatan itu hanya ditampilkan sekitar separuh waktu, dan bahkan saat
  ditampilkan agen mengabaikannya di sekitar 45% kasus.
- **Lookup dokumentasi:** panggilan `get_api_docs` per tugas C0 1,04, C1 0,61, C2 0,34, C3 0,36. Lengan bermemori
  membaca docs terkini sekitar tiga kali lebih jarang daripada agen tanpa memori.
- **Power:** kalau C2 dan C0 sebenarnya setara, NI1 hanya punya power sekitar 18,5% pada levelnya (alpha/4) dan 38,9%
  pada 0,025. Jadi "tidak terbukti non-inferior" **bukan** berarti "terbukti lebih buruk".
- **Ambang RQ2:** dengan batas overload 5%, tidak ada metode yang feasible (sel terburuk ACC 7,29%); dengan batas
  7,5-15% dan batas SLO 5%, ACC beku adalah satu-satunya metode kunci yang feasible.

### 6.2 Follow-up RQ1: refresh dokumentasi (DR, `docs/evidence/rq1_followup_2026-12-11/`)

Idenya dari analisis lookup: setelah setiap error non-transient, tampilkan docs *terkini* dari operasi itu di
observasi (C0 + refresh; tanpa memori; bab 05 bagian 7). Model 7B yang sama, 14 stream uji yang sama.

| | DR | C0 | C2 | R (5 stream) |
|--|----|----|----|--------------|
| Terselesaikan | **96 dari 280 (34,3%)** | 60 (21,4%) | 48 (17,1%) | 67 dari 100 |
| Paparan ulang yang gagal | 99,1% | 99,3% | 81,5% | 10,8% |
| Tugas yang kehabisan langkah | 51,1% | 63,9% | 76,4% | 13% |
| Panggilan LLM per tugas terselesaikan | 27,9 | 47,3 | 104,5 | 10,2 |

- **H-DR1 (DR > C0) didukung:** +2,57 tugas per stream (CI 95% +1,20 sampai +3,94), p satu sisi = 0,0013.
  DR - C2 = +3,43 tugas per stream (deskriptif).
- DR tidak mencegah kegagalan pertama (99,1%, sama seperti C0); ia pulih di dalam tugas. EEM melakukan sebaliknya
  (lebih sedikit kegagalan pertama) dan itu tidak terbayar.
- **Catatan:** refresh-nya gratis (tanpa langkah, tanpa panggilan LLM, tanpa panggilan API). Estimasi kasar post hoc:
  kalau setiap refresh memakan satu langkah, 69 dari 96 tugas DR yang selesai masih muat dalam anggaran.

### 6.3 Follow-up RQ1 kedua: lookup berbayar (DRC, `docs/evidence/rq1_followup2_2026-12-12/`)

Untuk menjawab "refresh-nya gratis": lookup sekarang memakan satu langkah dan satu panggilan API (tanpa panggilan LLM),
terjadi sekali per operasi per tugas, dan muncul di riwayat sebagai langkah `get_api_docs` otomatis (bab 05 bagian 7).

| | DRC | DR (gratis) | C0 | C2 |
|--|-----|-------------|----|----|
| Terselesaikan (dari 280) | **73** | 96 | 60 | 48 |
| Kehabisan langkah | 65,4% | 51,1% | 63,9% | 76,4% |
| Panggilan LLM per tugas terselesaikan | 30,4 | 27,9 | 47,3 | 104,5 |

- **H-DRC1 (DRC > C0) tidak didukung:** +0,93 tugas per stream (CI 95% -0,24 sampai +2,09), p satu sisi = 0,071.
  Menurut aturan yang ditetapkan sebelumnya, ini *inconclusive* (belum dapat disimpulkan), bukan bukti bahwa DRC sama
  dengan C0.
- Deskriptif: DRC - DR = -1,64 dan DRC - C2 = +1,79 tugas per stream. Sekitar 64% keunggulan DR atas C0 hilang begitu
  lookup dikenai biaya; biaya, aturan sekali-per-operasi, dan bentuk riwayatnya tidak bisa dipisahkan di sini.
- Satu hal menarik untuk diceritakan: 81% lookup *buatan agen sendiri* di DRC menyalin teks thought otomatis kata demi
  kata. Modelnya meniru langkah-langkah paksa itu.

### 6.4 Follow-up RQ2 (`docs/evidence/rq2_followup_2026-12-10/`, desain di bab 04 bagian 9)

- **F1, baseline adaptif:** tidak satu pun dari 540 konfigurasi Gradient2 / Vegas / AIMD overload-only yang feasible di
  ke-8 sel dev terbebani (ACC: 56 dari 243). Yang paling mendekati mencapai 4, 5, dan 3 dari 8 sel uji; ACC mengalahkan
  tiap keluarga sebesar +0,080, +0,039, dan +0,084 goodput ternormalisasi (Holm p = 0,0059 masing-masing, nilai
  terkecil yang mungkin dengan 10 seed setelah Holm atas 3; p dua sisi mentah = 2/1024). Pelanggaran SLO di sel terburuk mereka 64,5%, 62,6%, dan 34,1% (ACC 3,5%):
  mereka tidak melihat SLO.
- **F2, empat rezim baru (seed baru 200-209):** ACC feasible di 7 dari 8 sel baru yang terbebani; ia gagal di
  N-RATE-low dengan M = 96 (overload 10,86% vs batas 10%; perilaku rate limit yang sama seperti RATE-steady). Berbeda
  dengan rezim asli, beberapa batas statis (window tetap W <= 8, token bucket <= 33/detik dan 50/detik) feasible di
  ke-8 sel baru, dengan skor lebih rendah (terbaik 0,807 vs ACC 0,964). Rezim-rezim ini lebih ringan.
- **F3, validasi window:** di event CAP-drop (M = 32), laju overload turun dari 13,7% ke 9,1% ("half") dan 4,6%
  ("limited"), Holm p = 0,0039 untuk keduanya; feasibility dan skor tidak berubah, waktu pemulihan tidak berubah
  (median 9 detik).

## 7. RQ2 dalam satu paragraf (sudah selesai lebih dulu, lihat bab 04)

Konfigurasi ACC yang dibekukan adalah satu-satunya metode yang feasible di ke-8 sel uji terbebani; ia mengalahkan
window tetap W = 4 dan token bucket 15/detik pada goodput ternormalisasi (+0,444, +0,558); window tetap yang dituning
untuk satu rezim bisa mengalahkannya di rezim itu (CAP-steady, CAP-burst); laju overload-nya di RATE-steady lebih
tinggi dari pembandingnya, berlawanan dengan ekspektasi yang ditetapkan sebelumnya. ACC membayar harga di sisi klien: latensi
end-to-end p95 10-22% di atas window oracle pada skenario yang dibatasi kapasitas dan 76% di atasnya pada RATE-steady
(`docs/chapter4_c_rq2.md`).

## 8. Ringkasan jujur untuk teman-temanmu

- ACC bekerja sebagai pengaman infrastruktur: di rezim RQ2 asli ia satu-satunya metode yang feasible di ke-8 sel
  terbebani, juga dibandingkan dengan tiga limiter adaptif (follow-up F1); di empat rezim baru yang lebih ringan ia
  bertahan di 7 dari 8 sel, sementara beberapa batas statis bertahan di ke-8 sel dengan goodput lebih rendah; di RQ3 ia
  menghilangkan overload untuk setiap agen, sama seperti window tetap yang dipilih dengan baik.
- Baris outcome EEM yang deterministik itu akurat (100% saat update), dan EEM tidak lebih buruk dari memori refleksi
  biasa lebih dari 1 tugas per stream (NI3), meski tidak terbukti lebih baik. Memori refleksi itu sendiri menyelesaikan
  lebih sedikit tugas daripada tanpa memori dalam perbandingan sekunder tanpa koreksi.
- Tetapi EEM **tidak** mengalahkan agen tanpa memori dalam sukses tugas, baik di RQ1 maupun saat overload di RQ3.
- Dengan docs yang benar (R), model yang sama menyelesaikan 67%: schema drift adalah bagian yang sulit, dan tidak ada
  desain memori yang menutup sebagian besar celah itu. Sekadar menampilkan docs terkini setelah gagal (DR, gratis)
  menyelesaikan 96 vs 60; begitu lookup dikenai biaya (satu langkah dan satu panggilan API, sekali per operasi; DRC),
  keuntungannya (73 vs 60) tidak lagi signifikan, walaupun DRC tetap menyelesaikan lebih banyak dari EEM (deskriptif).
  Kedua follow-up dijalankan setelah unblinding.
- NI1 di RQ1 punya power rendah (sekitar 18,5%), jadi "tidak terbukti non-inferior terhadap C0" bukan "terbukti lebih
  buruk".
- Hasil utama RQ1/RQ3 berasal dari analisis yang ditetapkan sebelumnya dan di-blind; RQ2 dari analisis yang ditetapkan
  sebelumnya pada seed yang disisihkan; follow-up ditetapkan sebelumnya tetapi dijalankan setelah unblinding. Semuanya
  pada API sintetis dengan model 7B, dilaporkan apa adanya.

## 9. Cek pemahaman

1. Kenapa E2 (p mentah = 0,021) bukan hasil yang signifikan?
2. Apa yang boleh kamu katakan dari "NI3 ditolak", dalam satu kalimat, dan apa yang tidak boleh?
3. Kenapa tabel RQ3 menunjukkan error drift *lebih banyak* dengan ACC daripada tanpa ACC?
4. Apa yang dikatakan angka 67% dari lengan R tentang letak kesulitannya?
5. Kenapa uji DR dan DRC merupakan bukti yang lebih lemah daripada NI3, walaupun masing-masing ditetapkan sebelumnya?
6. Di bagian 6.1, dari tiga langkah (belajar, retrieve, memakai), mana yang paling banyak merugikan EEM?

Kembali ke [indeks](../README.md).
