# Cheat sheet bimbingan: EEM + ACC (versi hasil akhir)

> Panduan dan script untuk menjelaskan skripsi ke dosen pembimbing. Versi ini ditulis **2026-12-09**, setelah semua
> eksperimen selesai (RQ1-RQ4) dan draft paper lengkap dirakit (`docs/paper_draft.md`).
> Semua angka berasal dari Bab IV (`docs/chapter4.md`) dan buktinya (`docs/evidence/`). Jangan menyebut angka yang
> tidak ada di file ini atau di Bab IV.

---

## 0. Persiapan (H-1)

- [ ] Baca file ini sekali, lalu latih bagian 2 (script 5 menit) dengan suara keras.
- [ ] Bawa draft paper (`paper_draft.docx`), dan siapkan 3 gambar di laptop/HP:
      `fig_rq2_frontier.png` (RQ2), `fig_rq1_position.png` (RQ1), `fig_rq3_cells.png` (RQ3).
- [ ] Pilih 3-4 pertanyaan untuk dosen dari bagian 9 (yang paling penting: **framing hasil EEM yang negatif**).
- [ ] Siapkan tempat mencatat feedback (tanggal, poin, tindak lanjut).

---

## 1. Pembuka 30 detik (hafalkan)

> "Skripsi kami tentang agen AI yang memanggil API. Ada dua masalah: kontrak API bisa berubah sehingga panggilan agen
> gagal, dan kalau banyak agen jalan bersamaan server bisa kelebihan beban. Kami mengusulkan dua modul: **EEM**, memori
> yang membuat agen belajar dari error API sebelumnya, dan **ACC**, pengendali jumlah panggilan yang berjalan bersamaan.
> Eksperimennya sudah selesai, dengan uji yang dipra-registrasi dan di-blind. Hasilnya: **ACC berhasil** melindungi
> API, sedangkan **EEM tidak terbukti membantu** model 7B kami. Kami ingin diskusi cara menyajikan hasil ini."

---

## 2. Script 5 menit

### 2.1 Masalah (±45 detik)

1. **Schema drift**: parameter di-rename, tipe berubah, ada field wajib baru, endpoint dipindah. Dokumentasi agen jadi
   usang dan panggilannya ditolak server.
2. **Overload**: banyak agen memanggil bersamaan, server membalas 429/503/504 atau jadi lambat dan melanggar SLO.

Kalimat kunci: *"Dua kelas kegagalan ini dipisah. Error overload di-retry dan dikendalikan ACC, tidak pernah
direfleksikan EEM. Error non-transient (termasuk drift) dipelajari EEM dan bukan sinyal overload bagi ACC."*

### 2.2 EEM (±45 detik)

Saat ada error non-transient: (1) error di-parse jadi tuple `k_t`; (2) LLM menulis satu instruksi perbaikan singkat;
(3) catatan disimpan di store bersama (di-merge per `(API_Name, Error_Type)`, di-link kalau mirip) dan catatan yang
relevan dimasukkan ke prompt. Setelah panggilan berikutnya berhasil, baris **"last working change"** ditulis **tanpa
LLM** dari selisih argumen yang gagal dan yang berhasil. Konfigurasi: k = 5, k_s = 3, theta_link = 0,65.

### 2.3 ACC (±45 detik)

Satu **window W** untuk semua agen (jumlah panggilan yang boleh berjalan bersamaan, retry termasuk). Setiap `n_c`
percobaan selesai, W diperbarui dengan **AIMD**: ada 429/503/504/timeout atau p95 jelas di atas target, W turun
multiplikatif; sedikit di atas target, W ditahan; sehat, W naik +1. Target kontrol di bawah SLO:
`L_ctrl = kappa × L_target`, kappa = 0,8, L_target = 0,45 s.

### 2.4 Cara membuktikan (±1 menit)

| RQ | Pertanyaan | Desain |
|----|------------|--------|
| RQ1 | Apakah EEM membantu pulih dari drift? | 1 agen LLM, 14 stream uji × 20 tugas; C0 (tanpa memori), C1 (reflection retrieval), C2 (EEM), C3 (EEM tanpa link) + lengan deskriptif di 5 stream |
| RQ2 | Apakah ACC melindungi API? | Server simulasi + agen terskrip; 4 skenario × M ∈ {8, 32, 96}; vs window tetap dan token bucket yang dituning; seed uji 100-109 |
| RQ3 | Bagaimana keduanya bersama? | 4 agen LLM + 32 agen terskrip di CAP-steady; {C0, C2} × {tanpa window, ACC}; 10 seed |
| RQ4 | Seberapa sensitif terhadap hiperparameter? | Grid dev ACC (243 konfigurasi) dan sweep EEM (6 konfigurasi) |

Disiplin: hiperparameter dipilih di seed dev lalu dibekukan; kode analisis dibekukan (release `s35-freeze`) sebelum
fase uji; fase uji **di-blind** dan berjalan otomatis (19 runtime Colab, 54,9 GPU-jam total, sekitar 43,5 di fase
uji); analisis utama bisa direproduksi **persis sama** (hash identik) dari hasil yang diekspor.

### 2.5 Hasil dan penutup (±1,5 menit)

> "ACC adalah satu-satunya metode yang memenuhi semua batas di 8 sel terbebani (4 skenario server). EEM tidak lebih baik dari agen
> tanpa memori: 48 lawan 60 dari 280 tugas. Sebelum ada panggilan yang berhasil, hanya 14,8% catatan EEM
> yang menyebut perubahan yang benar. Agen yang langsung diberi dokumentasi terbaru menyelesaikan
> sekitar tiga kali lebih banyak tugas, jadi celahnya besar. Di RQ3, dengan ACC kedua agen menyelesaikan lebih banyak
> tugas, tapi uji pra-registrasinya tidak signifikan, dan untuk EEM window tetap 4 sama baiknya (deskriptif). Kami ingin minta masukan cara framing hasil ini di paper."

---

## 3. Hasil RQ2 (ACC)

- **ACC satu-satunya metode yang feasible di 8/8 sel terbebani** (SLO ≤ 5%, sukses ≥ 99%, overload ≤ 10%). Window
  tetap dan token bucket global yang paling mendekati feasible hanya 6/8 (di seed dev).
- Perbandingan utama (10 seed berpasangan, Holm; selisih goodput ternormalisasi, ACC dikurangi baseline):

| Perbandingan | Selisih | Hasil |
|---|---|---|
| P1a vs window tetap W = 4 (global) | +0,444 | sesuai ekspektasi |
| P1b vs token bucket 15/s (global) | +0,558 | sesuai ekspektasi |
| P2 CAP-steady vs W = 4 | −0,068 | sesuai (ACC sedikit kalah, sudah diprediksi) |
| P2 CAP-burst vs W = 24 | −0,063 | sesuai (sudah diprediksi) |
| P2 CAP-drop vs W = 12 | **+0,350** | sesuai |
| P2 RATE-steady vs W = 20 | +0,008 | ekuivalen (TOST) |
| P2 RATE-steady laju overload vs W = 20 | +0,073 (ACC 7,3%) | **berlawanan dengan ekspektasi** |

- Catatan jujur: P1 hampir pasti menang karena baseline global harus sangat kecil (W ≈ 4) supaya aman di CAP-steady.
  Perbandingan yang informatif adalah P2 (vs window terbaik untuk tiap skenario) dan leave-one-scenario-out
  (konfigurasi yang dipilih tanpa satu skenario tetap feasible di skenario itu, 4/4).
- Kenapa RATE-steady berlawanan: AIMD menemukan rate limit **dengan melampauinya**, jadi ada 429 (7,3%, masih di bawah
  batas 10%) dan p95 end-to-end lebih tinggi (1,76 s vs 1,00 s).
- Ablasi (seed uji): tanpa cabang latensi 1/8 sel feasible; tanpa cabang overload 7/8 (gagal di RATE-steady, 50,3%
  429); **tanpa penurunan sama sekali** 0/8; kappa = 1 hanya 3/8. Catatan: ablasi "tanpa penurunan" hanya menunjukkan
  bahwa penurunan diperlukan, **bukan** bahwa penurunan multiplikatif lebih baik daripada aditif.
- Kelemahan: *window inflation* saat permintaan rendah, dan pemulihan setelah kapasitas kembali lebih lambat.

Kalimat kunci: *"ACC tidak selalu terbaik. Kelebihannya, ACC satu-satunya yang tetap aman di semua rezim tanpa tahu
rezimnya lebih dulu."*

---

## 4. Hasil RQ1, RQ3, RQ4

### RQ1 (EEM, 14 stream × 20 tugas)

| Kondisi | Selesai / 280 |
|---|---|
| C0, ReAct tanpa memori | **60** (21,4%) |
| C1, reflection retrieval | 38 (13,6%) |
| C2, EEM | 48 (17,1%) |
| C3, EEM tanpa link | 45 (16,1%) |

- Uji pra-registrasi: **hanya NI3 yang ditolak** (EEM non-inferior terhadap C1; p = 0,004, adjusted 0,018). Tapi C1
  sendiri lebih buruk dari C0, jadi artinya "EEM tidak lebih buruk dari kondisi yang lebih buruk dari tanpa memori".
- **NI1 tidak terbukti** (EEM vs tanpa memori: rata-rata 0,86 tugas lebih sedikit per stream, p = 0,449).
- Di tugas yang diselesaikan keduanya, EEM memakai lebih sedikit panggilan API (E2: 0,82 lebih sedikit, p = 0,021;
  E4 vs C1: 0,53, p = 0,016), tapi setelah koreksi prosedur grafis tidak signifikan (adjusted 0,064 dan 0,0625).
- Daya uji: dengan 14 stream, selisih terkecil yang bisa dideteksi (MDD) sekitar **dua tugas per stream**.
- Mekanisme (deskriptif):
  - Kunjungan ulang ke operasi yang drift: panggilan pertama gagal di 99,3% (C0) vs 81,5% (C2). Jadi EEM memang
    belajar sedikit.
  - Sebelum ada panggilan yang berhasil, hanya 14,8% catatan EEM yang menyebut perubahan yang benar. Setelah outcome
    update, 178 dari 178 benar (by construction), dan di akhir stream 72% catatan benar.
  - Tapi per tugas, C2 bertemu lebih banyak error drift (4,43 vs 4,01), lebih sering kehabisan langkah (76,4% vs
    63,9%), dan per tugas yang selesai memakai 2,2× panggilan LLM dan 1,7× token input.
  - **Oracle** (agen yang melihat dokumentasi terbaru): 67% vs C0 21% (5 stream, deskriptif). Tidak ada varian memori
    yang melewati C0.
- Tiga penjelasan yang mungkin (tidak diuji): manfaat per kejadian terlalu kecil; catatan sering salah saat dipakai;
  prompt tambahan mengganggu model 7B.

### RQ3 (EEM + ACC di bawah beban, 10 seed × 20 tugas)

| Sel | Selesai / 200 | Overload agen LLM |
|---|---|---|
| C0 tanpa window | 30 | 88,1% |
| C0 + ACC | 49 | 0,0% |
| C2 tanpa window | 32 | 90,6% |
| C2 + ACC | 41 | 0,0% |
| C2 + window tetap W = 4 (deskriptif) | 46 | 0,0% |

- **Tidak ada hipotesis yang ditolak**: NI-R1 (EEM vs C0 di bawah ACC) p = 0,445; R2 (ACC vs tanpa window, di dalam
  EEM) +0,045 per seed, p = 0,125.
- ACC melindungi API: overload agen LLM turun dari ~90% ke 0%, goodput agen latar naik dari 15,2 ke 17,8 calls/s.
- Interaksi tidak informatif: sukses tanpa window (0,15 dan 0,16) di bawah ambang 0,2 yang dipra-registrasi.
- Catatan: di CAP-steady, window tetap W = 4 sama baiknya atau lebih baik dari ACC (konsisten dengan P2 RQ2).

### RQ4 (sensitivitas, data dev)

- ACC: 56 dari 243 konfigurasi feasible, **semuanya kappa = 0,8** (nilai terendah di grid); kappa = 0,7 (hanya di
  boundary check) juga feasible. Skor turun saat alpha naik (0,952 ke 0,895); beta, epsilon, n_c mengubahnya paling
  banyak sekitar 0,02. Feasibility paling bergantung pada **kappa**; kappa = 0,9 tidak pernah
  feasible walaupun pita toleransinya sudah di bawah SLO.
- EEM: keenam konfigurasi menyelesaikan 17-20 dari 80 tugas. Sweep ini tidak memberi tanda bahwa konfigurasi lain
  (dalam rentang itu) akan mengubah hasil RQ1, tapi hanya 4 stream dan tidak mencakup k = 1.

---

## 5. Progres (per 2026-12-09)

| Bagian | Status |
|--------|--------|
| Semua eksperimen (RQ1-RQ4) | **Selesai** |
| Bab I-II | Patch wording r3 dan patch Section II r4 sudah diterapkan di draft (ditandai **[Δ ...]**), menunggu review |
| Bab III | Revisi r8 selesai |
| Bab IV (Hasil) | Selesai (A-F, RQ1 dulu), menunggu review |
| Abstract, Bab V, judul | Draft r1 (provisional, menunggu masukan framing dari dosen) |
| Lampiran A-E | Draft r1 |
| Referensi | [1]-[30] dikoreksi, [31]-[41] baru; penomoran ulang saat format akhir |
| Draft paper lengkap | `docs/paper_draft.md` (+ docx) |

---

## 6. Yang harus disampaikan jujur

1. **EEM tidak membantu** model 7B di setup ini (48 vs 60). Ini disampaikan di awal, bukan disembunyikan.
   Cara menyampaikan: *"Kami tidak mengubah desain atau analisis setelah melihat hasil; semuanya dibekukan dan
   di-blind. Jadi hasil negatif ini bisa dipercaya."*
2. **Di data dev sudah ada tanda**: pilot C2 28/100 vs C0 38/100. Desain sengaja tidak diubah.
3. **Prompt dituning untuk C0** (wording tool dokumentasi dipilih untuk memaksimalkan C0). Ini menguntungkan C0 dan
   ditulis sebagai keterbatasan.
4. **Satu hasil RQ2 berlawanan** dengan ekspektasi (overload RATE-steady).
5. **Satu deviasi**: re-pin setelah blok 5 untuk menambah langkah fase deskriptif; tidak mengubah kode agen, memori,
   API, atau analisis.
6. **Keterbatasan**: satu model 7B 4-bit, API sintetis dengan drift padat (61-70% panggilan ke operasi yang drift),
   waktu LLM dimodelkan, 14 stream uji.

---

## 7. Kontribusi setelah hasil: apa yang boleh diklaim

**Jangan klaim:**
- "EEM meningkatkan keberhasilan tugas" (tidak terbukti);
- AIMD, memori refleksi, atau kappa sebagai ide baru (HiveMind, Breakwater, Reflexion, ToolEVO, MemToolAgent);
- "ACC selalu terbaik".

**Bisa dipertahankan:**
1. **ACC untuk lalu lintas tool-API agen**, dengan perbandingan pra-registrasi melawan batas statis yang dituning: satu
   window AIMD yang aman di semua rezim tanpa tahu rezimnya (RQ2), dan tetap melindungi API saat ada agen LLM (RQ3).
2. **Evaluasi pra-registrasi dan di-blind** atas memori error API, dengan pemeriksaan mekanisme yang membedakan "tidak
   belajar" dari "belajar tapi tidak terpakai". Hasil negatif ini informatif: celahnya besar (oracle ~3×), dan
   memori tidak menutupnya.
3. **Evaluasi gabungan** drift + overload sekaligus (RQ3), yang sepengetahuan kami belum ada di literatur.
4. **Implikasi praktis**: beri agen skema terbaru secara langsung (apakah cukup hanya saat operasi gagal belum diuji);
   kendalikan konkurensi berdasarkan latensi, bukan hanya 429.

---

## 8. Antisipasi pertanyaan dosen

| Pertanyaan | Jawaban singkat |
|------------|-----------------|
| Kenapa EEM gagal? | Desain tidak bisa memastikan penyebabnya. Tiga kemungkinan: manfaat per kejadian kecil (panggilan pertama EEM ke operasi drift hanya berhasil 15,1% dengan error informatif, 4,0% dengan error singkat), catatan sering salah sebelum ada keberhasilan (hanya 14,8% benar), atau prompt yang lebih panjang mengganggu model 7B. |
| Jadi skripsinya gagal? | Tidak. Pertanyaannya dijawab dengan uji yang jujur dan bisa direproduksi. ACC berhasil; EEM tidak, dan kami bisa menunjukkan di mana ia belajar (catatan benar setelah sukses, lebih sedikit kegagalan berulang) dan di mana tidak cukup. |
| Kenapa tidak dituning ulang supaya EEM menang? | Itu akan merusak validitas uji (tuning di data uji). Semua konfigurasi dibekukan sebelum fase uji. Sweep dev menunjukkan keenam konfigurasi EEM hampir sama (17-20/80), jadi tidak ada tanda bahwa konfigurasi lain di rentang itu mengubah kesimpulan (tapi sweep hanya 4 stream). |
| Mungkin modelnya terlalu kecil? | Mungkin; itu keterbatasan utama dan saran penelitian lanjutan. Klaim kami hanya tentang model 7B ini, bukan tentang memori secara umum. |
| Bedanya dengan Reflexion? | EEM menyimpan catatan terstruktur per error (`k_t`), di-merge, di-link, dibagi antar agen, dengan baris "last working change" deterministik. Pembanding langsungnya C1 (reflection retrieval), yang bahkan lebih buruk dari C0. Ini searah dengan ReliabilityBench (ReAct mengalahkan Reflexion saat stres), walaupun C1 berbeda dari Reflexion (C1 mengambil refleksi dari tugas lain). |
| Kenapa W = 4 sebagai baseline? Mudah dikalahkan. | Itu baseline global yang paling mendekati feasible (dipilih di dev). Kami mengakui P1 hampir pasti menang; yang informatif P2 (vs window terbaik per skenario) dan leave-one-scenario-out. |
| Kenapa RQ2 pakai agen terskrip? | Supaya efek ACC terisolasi dan bisa ribuan run dengan biaya CPU. Agen LLM diuji di RQ3. |
| Kenapa kappa 0,8? | Dengan kappa = 1 pita toleransi berada di atas SLO. Di data dev tidak ada konfigurasi kappa 0,9 atau 1,0 yang feasible (kappa 0,9 pun gagal, terutama di CAP-steady), dan di seed uji kappa = 1 melanggar SLO di CAP-steady. |
| Apa itu AIMD? | Naik pelan (+1) saat sehat, turun cepat (multiplikatif) saat ada tanda overload, seperti congestion control TCP. |
| Statistiknya apa? | Uji sign-flip berpasangan eksak; non-inferiority dulu baru superiority; Holm (RQ2) dan prosedur grafis Bretz et al. (RQ1/RQ3, alpha 0,025 satu sisi). |
| Hasilnya bisa diulang? | Ya: simulasi persis sama (waktu virtual, seed), output LLM di-cache per unit, dan analisis utama direproduksi dengan hash identik. |
| Kenapa API sintetis? | Supaya penyebab tiap error diketahui (drift atau kesalahan agen) dan model overload sama dengan RQ2, tanpa juri LLM berbayar. |

**Kalau tidak tahu jawabannya:** *"Poin yang bagus, Pak/Bu. Saya cek dulu dan kabari di bimbingan berikutnya."*
Lalu catat. Jangan mengarang.

---

## 9. Pertanyaan untuk dosen (pilih 3-4)

1. **Framing hasil EEM yang negatif** (paling penting): judul draft sekarang "Learning from API Execution Experience?
   An Evaluation of ..." (proposal + tanda tanya). Apakah Bapak/Ibu setuju paper diposisikan sebagai evaluasi, dengan
   ACC sebagai hasil positif dan EEM sebagai hasil negatif yang dianalisis?
2. **Pilihan judul**: tiga opsi ada di draft (Abstract dan judul masih provisional).
3. **Urutan Bab IV** (sudah kami ubah: RQ1 dulu, lalu RQ2, RQ3, RQ4, dengan satu bagian setup). Apakah Bapak/Ibu
   setuju? Motivasi studi gabungan di Pendahuluan juga kami ganti: bukan lagi "unified framework", tapi temuan bahwa
   overload menyembunyikan drift (tanpa window, error drift yang teramati 56,5-60,6 per run, dengan ACC 79,6-81,5; ini hanya ilustrasi dari
   server simulasi, bukan hasil uji).
4. **Format akhir**: template IEEE konferensi atau format Binus? Target publikasi dan tenggatnya?
5. **Repo publik**: repo GitHub saat ini publik. Boleh tetap publik? (Kalimat terakhir Abstract, "We release ...",
   hanya dipertahankan kalau repo publik.)
6. **Panjang paper**: Bab IV cukup panjang (tabel I-XI, 5 gambar). Bagian mana yang dipindah ke lampiran?

---

## 10. Istilah kunci

| Istilah | Arti singkat |
|---------|--------------|
| Schema drift | Kontrak API berubah tanpa dokumentasi agen ikut berubah |
| 429 / 503 / 504 | Terlalu banyak request / layanan tidak tersedia / gateway timeout: sinyal overload |
| SLO | Target latensi p95 = 0,45 s |
| Window W | Jumlah maksimum panggilan API yang berjalan bersamaan |
| Goodput ternormalisasi | Panggilan sukses per detik, dibagi goodput metode feasible terbaik di dev |
| Non-inferiority | "Tidak lebih buruk dari X lebih dari margin" (di sini satu tugas per stream) |
| MDD | Selisih terkecil yang bisa dideteksi dengan jumlah stream/seed yang ada |
| Oracle (R) | Agen yang melihat dokumentasi terbaru; batas atas yang ingin dicapai memori |
| Blinding | Hasil per kondisi tidak dilihat selama fase uji, sampai analisis utama dijalankan |

---

## 11. Do and don't

**Do**
- Sampaikan hasil negatif EEM di awal, dengan tenang. Hasil negatif yang diuji dengan jujur tetap kontribusi.
- Tunjukkan gambar (frontier RQ2, posisi RQ1, sel RQ3).
- Sebut keterbatasan sebelum ditanya.
- Akhiri dengan konfirmasi: "Jadi yang perlu kami kerjakan: 1, 2, 3, betul, Pak/Bu?"

**Don't**
- Jangan bilang "EEM sedikit membantu" atau "hampir signifikan". EEM menyelesaikan lebih sedikit tugas dari C0.
- Jangan bilang "ACC selalu terbaik" (kalah tipis di CAP-steady dan CAP-burst).
- Jangan menyebut "ACC meningkatkan sukses agen LLM" sebagai hasil terbukti (RQ3 tidak signifikan).
- Jangan membanjiri dosen dengan nomor keputusan (D1-D231). Sebut hanya kalau ditanya "kenapa begitu?".

---

Bacaan lanjut: `docs/paper_draft.md` (draft lengkap), `docs/chapter4.md` (Bab IV), `docs/study-guide/id/`
(panduan belajar, bab 10 berisi hasil).
