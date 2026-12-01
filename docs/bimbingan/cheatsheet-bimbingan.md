# Cheat sheet bimbingan: EEM + ACC

> Panduan dan script untuk menjelaskan skripsi ke dosen pembimbing.
> Status di file ini mengikuti `HANDOFF.md` per **2026-12-01** (commit `2f54c10`). **Update bagian 4 dulu sebelum
> bimbingan** kalau fase uji (notebook 06) sudah berjalan.
> Semua angka di sini berasal dari `HANDOFF.md` atau `docs/evidence/`. Hasil uji RQ1 dan RQ3 **belum ada**, jadi jangan
> pernah menyebut angka untuk keduanya.

---

## 0. Persiapan (H-1)

- [ ] Baca file ini sekali, lalu latih bagian 2 (script 5 menit) dengan suara keras.
- [ ] Cek progres terbaru di `HANDOFF.md` bagian 4 (baris paling bawah), lalu perbarui tabel di bagian 4 file ini.
- [ ] Siapkan di laptop/HP: diagram sistem (`docs/study-guide/id/01-gambaran-besar.md` bagian 3), satu gambar hasil
      RQ2 (`fig_rq2_frontier` atau `fig_rq2_timeseries` dari bundle analisis RQ2 yang pernah dikirim; bundle ini
      tidak ada di repo, jadi kalau hilang buat ulang dengan `experiments/analyze_rq2.py`), dan proposal PDF.
- [ ] Tulis 2-3 pertanyaan untuk dosen (bagian 8).
- [ ] Siapkan tempat untuk mencatat feedback (tanggal, poin, tindak lanjut).

---

## 1. Pembuka 30 detik (hafalkan)

> "Skripsi kami tentang agen AI yang memanggil API. Di sistem nyata ada dua masalah yang berbeda. Pertama, kontrak
> API bisa berubah, misalnya nama parameter diganti, sehingga agen terus mengulang kesalahan yang sama. Kedua, kalau
> banyak agen jalan bersamaan, server bisa kelebihan beban dan membalas 429 atau 503. Kami mengusulkan dua modul:
> **EEM**, memori yang membuat agen belajar dari error API sebelumnya, dan **ACC**, pengendali yang mengatur berapa
> banyak panggilan boleh berjalan bersamaan. Lalu kami uji masing-masing dan gabungannya."

---

## 2. Script 5 menit

### 2.1 Masalah (±1 menit)

1. **Schema drift** (masalah kognitif): parameter di-rename, tipe berubah, ada field wajib baru, endpoint dipindah.
   Dokumentasi yang dipegang agen jadi usang, panggilannya gagal (mis. 422), dan agen biasa mengulang kesalahannya.
2. **Overload** (masalah infrastruktur): banyak agen memanggil bersamaan, server membalas 429/503/504 atau jadi lambat
   dan melanggar SLO latensi.

Kalimat kunci: *"Dua kelas kegagalan ini kami pisahkan. Error overload (429/503/504/timeout) di-retry dan
dikendalikan ACC, dan tidak pernah direfleksikan EEM. Error non-transient (termasuk drift) dipelajari EEM dan bukan
sinyal overload bagi ACC."*

### 2.2 Solusi 1: EEM (Execution Experience Memory) (±1 menit)

Saat ada error non-transient (error yang tidak di-retry):
1. **Parse**: error diubah jadi tuple ringkas `k_t = (API_Name, Schema_Expected, Schema_Received, Error_Type)`.
2. **Refleksi**: LLM yang sama menulis satu instruksi perbaikan singkat (≤ 40 kata).
3. **Simpan dan ambil**: catatan disimpan di store bergaya Zettelkasten (catatan yang mirip saling di-link),
   di-merge kalau `(API_Name, Error_Type)` sama, lalu catatan paling relevan dimasukkan ke prompt berikutnya.

Nilai tambah yang khas: **"Last working change"**, yaitu baris yang dibuat **tanpa LLM** dari selisih argumen yang
gagal dengan argumen yang kemudian berhasil. Contoh: `'text' is now 'body' (string)`. Refleksi LLM itu tebakan,
sedangkan baris ini mencatat apa yang benar-benar berhasil.

Store dipakai **bersama** oleh semua agen. Konfigurasi yang dipilih di data dev lalu dibekukan:
**k = 5, k_s = 3, theta_link = 0.65**.

### 2.3 Solusi 2: ACC (Adaptive Concurrency Controller) (±1 menit)

Semua agen berbagi satu **window W**, yaitu jumlah maksimum panggilan yang sedang berjalan. Setiap `n_c` percobaan
(attempt, termasuk retry) selesai, W diperbarui dengan aturan **AIMD** (seperti TCP):
- ada 429/503/504/timeout, maka W **turun multiplikatif**;
- latensi p95 jelas di atas target (lebih dari pita toleransi epsilon), maka W **turun multiplikatif**;
- latensi sedikit di atas target (di dalam pita epsilon), maka W **ditahan**;
- sehat (p95 ≤ target), maka W **naik +1**.

Target kontrolnya sedikit di bawah SLO (`L_ctrl = kappa × L_target`, kappa = 0.8, L_target = 0,45 s), seperti tim SRE
yang memasang target internal lebih ketat dari target eksternal.

### 2.4 Cara membuktikan (±1,5 menit)

| RQ | Pertanyaan | Desain |
|----|------------|--------|
| RQ1 | Apakah EEM membantu pulih dari drift? | 1 agen LLM, 14 stream uji × 20 tugas. Uji utama: C2 (EEM) vs C0 (ReAct tanpa memori) dan C2 vs C1 (reflection RAG). C3 (EEM tanpa link) sekunder; C2-OU (tanpa outcome update) deskriptif, 5 stream |
| RQ2 | Apakah ACC melindungi API? | Server simulasi + agen terskrip (bukan LLM); 4 skenario × M ∈ {8, 32, 96}; dibandingkan dengan window tetap dan token bucket yang sudah dituning |
| RQ3 | Bagaimana keduanya bekerja bersama? | 4 agen LLM + 32 agen latar; {C0, C2} × {tanpa window, ACC}; 10 seed |
| RQ4 | Seberapa sensitif terhadap hiperparameter? | Grid dev ACC (243 konfigurasi) dan seleksi EEM (6 konfigurasi) |

Lingkungan:
- **API toko sintetis** (16 operasi, 31 template tugas, 6 jenis drift) supaya ground truth tiap error diketahui.
- **LLM gratis lokal**: Qwen2.5-7B-Instruct 4-bit (GGUF, llama-cpp-python) di GPU T4 Colab gratis.
- **Waktu virtual**: simulasi bisa diulang persis sama.

Disiplin eksperimen (poin yang biasanya disukai dosen):
- hiperparameter dipilih di **seed dev**, lalu **dibekukan** sebelum seed uji;
- kode analisis dibekukan dan dipublikasikan dulu (GitHub release `s35-freeze`) sebelum fase uji;
- fase uji **di-blind**: tidak ada yang melihat hasil per kondisi sampai fase selesai;
- statistik: uji sign-flip berpasangan eksak, non-inferiority lalu superiority, koreksi multiple testing (Holm untuk
  RQ2; prosedur grafis Bretz et al. 2009 untuk RQ1/RQ3, alpha 0,025 satu sisi).

### 2.5 Penutup (±30 detik)

> "Saat ini RQ2 sudah selesai dengan hasil yang mendukung ACC, dengan satu temuan yang berlawanan dengan ekspektasi.
> Pilot dan seleksi EEM juga sudah selesai, dan fase uji RQ1/RQ3 siap dijalankan. Ada beberapa hal yang ingin kami
> minta masukan Bapak/Ibu."

---

## 3. Hasil yang sudah ada: RQ2 (boleh dikutip)

Dari `HANDOFF.md` bagian 8 (seed uji 100-109, 3.960 run, konfigurasi dibekukan sebelum seed uji):

- **ACC adalah satu-satunya metode yang feasible di ke-8 sel terbebani** (SLO ≤ 5%, sukses ≥ 99%, throttle ≤ 10%).
  Window tetap dan token bucket terbaik hanya 6 dari 8. Sel paling ketat: CAP-steady M = 96, pelanggaran SLO 3,48%.
- Goodput ternormalisasi (ACC dikurangi baseline, 10 seed berpasangan, p = 0,002, Holm 0,0117):
  - vs window tetap W = 4: **+0,444**; vs token bucket 15/s: **+0,558**. Catatan: W = 4 dan 15/s adalah baseline
    global terbaik yang paling mendekati feasible (dipilih di dev, hanya 6/8 sel). Menang atas W = 4 sebagian memang
    mudah karena W = 4 sangat konservatif, jadi W = 24 dilaporkan berdampingan secara deskriptif. Siapkan jawaban
    kalau ditanya "kenapa W = 4?".
  - saat kapasitas turun (CAP-drop) vs W = 12: **+0,350**
  - CAP-steady dan CAP-burst: ACC sedikit **lebih rendah** (-0,069 dan -0,063) dari window tetap yang dituning untuk
    rezim itu. Ini **sesuai** dengan yang dipra-registrasi.
- **Temuan yang berlawanan dengan ekspektasi**: di RATE-steady, laju overload ACC **lebih tinggi** +0,073 vs W = 20.
  Dilaporkan apa adanya.
- Ablasi: tanpa cabang latensi hanya feasible di 1/8 sel, additive-only 0/8. Jadi cabang latensi dan penurunan
  multiplikatif itu esensial.
- Kelemahan yang ditemukan: *window inflation* (W naik sampai 128 saat permintaan rendah, sehingga setelah kapasitas
  turun ada lonjakan p95 ≈ 0,76 s), dan pemulihan setelah CAP-drop lebih lambat (median 9-10 s vs ≈ 5 s).

Kalimat kunci: *"ACC tidak selalu terbaik. Kelebihannya, ACC satu-satunya yang tetap aman di semua rezim tanpa perlu
tahu rezimnya lebih dulu."*

---

## 4. Progres (per 2026-12-01, update sebelum bimbingan)

| Bagian | Status |
|--------|--------|
| Bab I-III (Intro, Related Work, Methodology) | Ditulis di proposal. Revisi Section III r7 (ACC/RQ2) siap di `docs/Section_III_Methodology_revised.docx`; patch Section II di `docs/section2_patch.md`. Patch Section III r8 (outcome update EEM, lingkungan Stage 3, perbaikan kalimat ATCC) **belum ditulis**. Paper sendiri belum diedit |
| RQ2 (ACC) | **Selesai**, termasuk tabel dan gambar Bab IV |
| Uji kelayakan LLM di T4 (S3.0, S3.3) | Selesai |
| Pilot + seleksi EEM (S3.4) | **Selesai** (2026-11-27): terpilih cfg5; anggaran 57,56 dari 60 GPU-jam, tanpa pemotongan |
| Kode analisis RQ1/RQ3 | Selesai dan **dibekukan** (release `s35-freeze`, 2026-11-30). Kode fase S (lengan deskriptif) ditambahkan selama fase uji T, saat hasil masih di-blind (D212) |
| Fase uji RQ1/RQ3 (notebook 06) | **Berikutnya**: sekitar 9 sesi Colab |
| Abstract, Bab IV (RQ1/RQ3), Bab V | Belum (menunggu hasil uji) |

---

## 5. Yang harus disampaikan jujur (jangan disembunyikan)

1. **Di data dev, EEM belum terlihat unggul.** Di pilot, C2 menyelesaikan 28/100 tugas vs C0 38/100 (pilot memakai konfigurasi default k = 3, k_s = 2, bukan cfg5); di seleksi, keenam
   konfigurasi EEM berada dalam margin satu tugas per stream satu sama lain. Itu data dev; fase uji yang memutuskan, dan
   hasilnya akan dilaporkan apa pun itu.
   Cara menyampaikan: *"Kami sengaja tidak mengubah desain setelah melihat ini, supaya uji akhirnya tetap jujur."*
2. **Satu hasil RQ2 berlawanan dengan ekspektasi** (laju overload RATE-steady, lihat bagian 3).
3. **Klaim kebaruan dipersempit** setelah cek literatur (bagian 6).
4. **API-nya sintetis**: drift-nya lebih padat daripada API nyata. Ini sudah dicatat sebagai keterbatasan
   (`docs/stage3_design.md`) dan akan ditulis di paper.

---

## 6. Kontribusi: apa yang boleh dan tidak boleh diklaim

Dari `docs/novelty_check_2026-11-21.md` dan `docs/section2_patch.md` (R7).

**Jangan klaim sebagai baru:**
- memori refleksi dari error API (Reflexion, ExpeL, MemToolAgent);
- adaptasi terhadap drift dengan memperbarui pengetahuan pemakaian API (ToolEVO, ContDa);
- AIMD untuk panggilan API agen (HiveMind, AgentRM), termasuk dengan target latensi (HiveMind); AIMD terhadap target
  delay juga standar di overload control server (Breakwater);
- kappa (itu pilihan desain, bukan kontribusi).

**Yang bisa dipertahankan:**
1. **Sistem gabungan EEM + ACC** dan evaluasinya saat drift dan overload terjadi **bersamaan** (RQ3). Tidak ditemukan
   paper yang melakukan ini. Ini kontribusi utama.
2. **EEM** sebagai memori tanpa training (training-free) dengan unit per error (merge, link, outcome update
   deterministik, store bersama antar agen), diuji melawan baseline reflection-retrieval (C1). Siapkan prior art
   terdekat: modul tool-update **ToolEVO** (bedanya: ToolEVO fine-tune dan meringkas lewat LLM, sedangkan EEM
   deterministik per catatan error tanpa training) dan **G-Memory** (memori bersama antar agen, tapi per trajektori).
   Manfaat store bersama hanya diklaim kalau ada buktinya.
3. **ACC diterapkan ke lalu lintas tool-API agen** (HiveMind/AgentRM mengatur panggilan ke penyedia LLM, bukan tool),
   dengan perbandingan yang dipra-registrasi melawan batas statis yang sudah dituning (RQ2).

---

## 7. Antisipasi pertanyaan dosen

| Pertanyaan | Jawaban singkat |
|------------|-----------------|
| Bedanya dengan Reflexion? | Reflexion menyimpan refleksi teks per percobaan. EEM menyimpan catatan terstruktur per error (`k_t`), di-merge, di-link, dibagi antar agen, dan punya baris "Last working change" yang deterministik. Pembanding utamanya C1 (reflection RAG: refleksi teks bebas yang diambil berdasarkan kemiripan, tanpa `k_t`, merge, link, atau outcome update). Lengan gaya Reflexion (F, refleksi terakhir) hanya deskriptif. |
| Kenapa tidak pakai GPT-4 / API berbayar? | Biaya nol dan reprodusibilitas: model lokal dengan build tetap bisa di-replay persis, sedangkan model yang di-host pihak lain bisa berubah diam-diam. |
| Kenapa API sintetis, bukan benchmark publik? | ReliabilityBench memang menyuntikkan drift skema dan rate limit bersamaan, tapi untuk mengevaluasi agen yang sudah ada. Kami butuh model overload terkalibrasi yang sama dengan RQ2 (kapasitas, latensi, 503) dan penyebab setiap error yang diketahui (drift atau kesalahan agen), tanpa juri LLM berbayar (StableToolBench memakai GPT-4 sebagai evaluator dan simulator). |
| Kenapa RQ2 pakai agen terskrip, bukan LLM? | Supaya efek ACC terisolasi dan bisa ribuan run dengan biaya CPU saja. LLM masuk di RQ3. |
| Apa itu AIMD dan kenapa dipakai? | Additive Increase, Multiplicative Decrease: naik pelan saat sehat, turun cepat saat ada tanda overload. Ini aturan yang dipakai congestion control TCP (RFC 5681): mundur cepat saat ada tanda kongesti, lalu naik pelan. |
| Kenapa target kontrol di bawah SLO (kappa 0,8)? | Dengan kappa = 1, tidak ada konfigurasi ACC yang lolos batas SLO 5% di sel yang dibatasi kapasitas (terlihat saat kalibrasi). Estimasi p95 dari sampel kecil juga cenderung terlalu rendah. |
| Bagaimana mencegah tuning di data uji? | Seed dev dan seed uji terpisah; konfigurasi dibekukan dan di-commit sebelum seed uji; pool drift dev/uji terpisah; analisis dibekukan sebelum fase uji; fase uji di-blind. |
| Bagaimana kalau EEM ternyata tidak lebih baik? | Tetap dilaporkan. Analisis mekanisme (kebenaran catatan, presisi "Last working change", recall retrieval) akan menjelaskan kenapa, dan itu tetap kontribusi ilmiah. |
| Statistiknya apa? | Uji sign-flip berpasangan yang eksak (tanpa asumsi normalitas). RQ1: non-inferiority dulu (margin satu tugas per stream), baru superiority. Multiple testing: Holm (RQ2) dan prosedur grafis Bretz et al. 2009 (RQ1/RQ3, alpha 0,025 satu sisi). |
| Apa itu "goodput"? | Jumlah panggilan sukses per detik. Dipakai karena fungsi objektif J di paper tidak punya komponen throughput: kalau hanya J yang dioptimalkan, window akan mengecil terus. |
| Berapa lama sisa eksperimen? | Anggaran 60 GPU-jam; terpakai 11,41, proyeksi 46,15 (≈ 9 sesi Colab). |
| Apakah hasilnya bisa diulang? | Ya, dengan syarat: simulasi persis sama karena waktu virtual dan angka acak ber-kunci; output LLM identik di platform dan build yang sama (dicek dengan canary determinisme); dan dari replay cache semua analisis bisa diulang persis. Semua kode ada di GitHub. |

**Kalau tidak tahu jawabannya:** *"Itu poin yang bagus, Pak/Bu. Saya cek dulu dan saya kabari di bimbingan
berikutnya."* Lalu catat. Jangan mengarang.

---

## 8. Pertanyaan untuk dosen (pilih 2-3)

1. **Repo publik**: repo GitHub saat ini publik (keputusan D45: tetap publik sampai ditanyakan ke pembimbing). Apakah
   boleh tetap publik? Catatan: cek similarity bisa mendeteksi kecocokan dengan teks paper di repo sendiri.
2. **Desain eksperimen dan perubahan Section III**: proposal belum memuat desain eksperimen. Desain yang kami susun:
   API sintetis 16 operasi dalam waktu virtual, LLM lokal, RQ1-RQ4 dengan seed dev/uji terpisah. Ada juga perubahan
   dari Section III proposal: k = 3 menjadi k = 5 / k_s = 3 dengan link, target kontrol L_ctrl = kappa × L_target,
   sinyal overload 429/503/504/timeout (bukan hanya 429), pita toleransi (W ditahan), dan outcome update ("Last
   working change"). Apakah ini bisa diterima, dan perlu dimasukkan ke paper sekarang atau setelah hasil?
3. **Teks proposal yang perlu dikoreksi**: ATCC [18] ternyata concurrency control untuk transaksi database, jadi kalimat
   "extending adaptive transaction management paradigms [18], [28]" di Section III terlalu melebih-lebihkan. Boleh
   kami perbaiki?
4. **Klaim kontribusi**: apakah klaim yang dipersempit (bagian 6) sudah cukup untuk skripsi/paper?
5. **Target publikasi**: konferensi atau jurnal mana yang disarankan, dan kapan tenggatnya?
6. **Kalau hasil EEM negatif**: apakah Bapak/Ibu setuju hasil negatif dilaporkan dengan analisis mekanisme?

---

## 9. Istilah kunci (kalau ditanya)

| Istilah | Arti singkat |
|---------|--------------|
| Schema drift | Kontrak API berubah (nama/tipe parameter, field wajib, endpoint) tanpa dokumentasi agen ikut berubah |
| 429 / 503 / 504 | Terlalu banyak request / layanan tidak tersedia / gateway timeout: sinyal overload |
| SLO | Service Level Objective; di sini target latensi p95 = 0,45 s |
| Window W | Jumlah maksimum panggilan API yang boleh berjalan bersamaan |
| AIMD | Naik +1 saat sehat, turun multiplikatif saat overload/lambat |
| `k_t` | Tuple terstruktur dari error: nama API, skema yang diharapkan, skema yang dikirim, jenis error |
| Last working change | Baris deterministik: perubahan argumen yang membuat panggilan berikutnya berhasil |
| Non-inferiority | Membuktikan "tidak lebih buruk dari X lebih dari margin" sebelum menguji "lebih baik" |
| Dev / test seed | Data untuk tuning / data untuk uji akhir; tidak pernah dicampur |
| Blinding | Hasil per kondisi tidak dilihat selama fase uji berjalan |

---

## 10. Do and don't

**Do**
- Mulai dari masalah, baru solusi. Detail kode hanya kalau ditanya.
- Tunjukkan gambar, jangan hanya bicara.
- Sebut keterbatasan sebelum ditanya.
- Catat semua feedback, lalu konfirmasi ulang di akhir: "Jadi yang perlu kami kerjakan: 1, 2, 3, betul, Pak/Bu?"

**Don't**
- Jangan menyebut angka RQ1/RQ3 (belum ada).
- Jangan bilang "EEM terbukti lebih baik" atau "ACC selalu terbaik".
- Jangan mengklaim AIMD atau memori refleksi sebagai ide baru.
- Jangan membanjiri dosen dengan nomor keputusan (D1-D219). Cukup sebut kalau ditanya "kenapa begitu?".

---

Bacaan lanjut: `docs/study-guide/id/01-gambaran-besar.md` (gambaran 2 menit), `03-acc.md` bagian 6 dan `09-referensi.md`
bagian 5 (FAQ).
