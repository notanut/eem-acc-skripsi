# 01. Gambaran besar

> Level: dasar. Target: setelah bab ini kamu bisa menjelaskan skripsi ini dalam dua menit.

## 1. Skripsi dalam satu paragraf

Judul: *"Learning from API Execution Experience: Self-Reflective Agentic AI with Adaptive Concurrency Control"*
(Bina Nusantara University). Sebuah **agen LLM** menyelesaikan tugas dengan memanggil **API** web (membuat pesanan,
membayar, mengirim). Di sistem nyata ada dua hal berbeda yang bisa salah:

1. **Kontrak API berubah** ("schema drift"): nama parameter diganti, tipenya berubah, muncul field wajib baru,
   endpoint dipindah. Dokumentasi yang dipegang agen jadi usang, dan panggilannya gagal dengan error seperti 422.
   Ini masalah *kognitif*: agen harus mempelajari kontrak yang baru.
2. **Server kelebihan beban (overload)**: banyak agen memanggil bersamaan, server menjawab 429 (terlalu banyak
   request), 503 (layanan tidak tersedia), atau jadi lambat. Ini masalah *infrastruktur*: harus ada yang membatasi
   berapa banyak panggilan yang sedang berjalan.

Skripsi ini mengusulkan satu modul untuk tiap masalah, lalu mengujinya sendiri-sendiri dan bersama-sama:

| Modul | Masalah | Ide dalam satu kalimat |
|-------|---------|------------------------|
| **EEM** - Execution Experience Memory | error kontrak API | Setelah error yang non-transient, tulis *catatan* (note) terstruktur yang singkat (apa yang gagal, apa yang diharapkan API, instruksi perbaikan), simpan di memori bersama, lalu tampilkan catatan yang paling relevan di prompt berikutnya. |
| **ACC** - Adaptive Concurrency Controller | overload | Pegang satu *window* global W = jumlah maksimum panggilan yang sedang berjalan. Perkecil secara multiplikatif saat ada sinyal overload (429/503/504/timeout) atau latensi tinggi; tambah +1 saat sehat (AIMD, seperti TCP). |

EEM dan ACC **tidak** berbagi sinyal apa pun saat berjalan. Keduanya menangani kelas kegagalan yang berbeda.
Kombinasinya diukur dengan eksperimen faktorial (RQ3).

## 2. Empat pertanyaan penelitian

| RQ | Pertanyaan | Cara menjawab | Status (2026-12-12) |
|----|------------|---------------|---------------------|
| RQ1 | Apakah EEM membantu pulih dari error kontrak API sepanjang rangkaian tugas? | Satu agen LLM, stream 20 tugas dengan drift, kondisi C0 (tanpa memori), C1 (reflection RAG), C2 (EEM), ... | **Selesai** (fase uji S3.5, 2026-12-09): EEM non-inferior terhadap reflection RAG (C1), **tidak** terbukti non-inferior terhadap tanpa memori (C0). Follow-up: menampilkan docs terkini setelah gagal (DR) mengalahkan C0; lookup berbayar (DRC) inconclusive; bab 10 |
| RQ2 | Apakah ACC melindungi API saat konkurensi tinggi? | Server simulasi + agen terskrip (bukan LLM), banyak seed | **Selesai**: hasil di `HANDOFF.md` bagian 8; follow-up dengan baseline adaptif, rezim baru, dan validasi window (bab 10 bagian 6.4) |
| RQ3 | Bagaimana EEM dan ACC bekerja bersama saat drift dan overload terjadi bersamaan? | 4 agen LLM + 32 agen latar terskrip pada server yang terbebani, {C0, C2} x {tanpa window, ACC} | **Selesai**: tidak ada hipotesis yang ditolak; ACC menghilangkan overload untuk setiap agen (deskriptif); bab 10 |
| RQ4 | Seberapa sensitif hasil terhadap hiperparameter? | ACC: grid dev RQ2 (243 konfigurasi). EEM: sweep seleksi S3.4 | ACC selesai, seleksi EEM selesai |

## 3. Seluruh sistem dalam satu gambar

```mermaid
flowchart LR
    subgraph Agents["M agen (LLM atau terskrip)"]
      A1[Agen 1] & A2[Agen 2] & A3[Agen M]
    end
    EEM[(Store EEM<br/>catatan bersama)]
    A1 <-->|ambil / simpan catatan| EEM
    A2 <--> EEM
    A3 <--> EEM
    A1 & A2 & A3 -->|panggilan API| GW[Gateway<br/>window W + retry]
    GW -->|attempt| SRV[Server tiruan<br/>429 / 503 / latensi<br/>+ schema drift]
    SRV -->|status, latensi| GW
    GW -->|setiap n_c hasil| ACC[Pengendali ACC<br/>update AIMD untuk W]
    ACC -->|W baru| GW
```

- **Gateway** memegang window W dan kebijakan retry. Status yang di-retry (408, 429, 500, 502, 503, 504, client
  timeout) tidak pernah sampai ke agen, kecuali jatah retry habis.
- Error **non-transient** (mis. validasi 422, route 404, 200 berisi payload error) langsung kembali ke agen:
  di situlah EEM bekerja.
- Semuanya berjalan dalam **waktu virtual** (bab 02): jam simulasi, sehingga uji beban 2 menit selesai dalam
  sepersekian detik dan bisa diulang persis sama.

## 4. Kenapa desain ini murah

Pemilik skripsi meminta "semurah mungkin". Maka:

- LLM-nya **model terbuka lokal yang gratis**: Qwen2.5-7B-Instruct, GGUF 4-bit, dijalankan dengan
  `llama-cpp-python` di GPU T4 Colab gratis (keputusan D2/D9).
- Eksperimen konkurensi (RQ2) memakai **agen terskrip**, bukan LLM, jadi ribuan run hanya butuh waktu CPU.
- Server API-nya **Python in-process**, bukan server HTTP sungguhan (D40). FastAPI sempat direncanakan lalu dibatalkan.
- Embedding memakai `all-MiniLM-L6-v2` di CPU.
- Kampanye uji LLM punya anggaran tetap sekitar **60 GPU-jam** di Colab (D52).

## 5. Bagaimana proyek dibangun (tahapan)

| Tahap | Isi | Lokasi |
|-------|-----|--------|
| 1 | Utilitas: seed, penulisan atomik, checkpoint, runner yang bisa dilanjutkan | `src/eem_acc/utils/` |
| 2 | RQ2: server waktu virtual, gateway, ACC, agen terskrip, dev/select/test, analisis | `src/eem_acc/{env,acc,agent}/`, `sim.py`, `scenarios.py`, `analysis.py` |
| S3.0 | Uji kelayakan di T4: model waktu, validitas JSON, determinisme | `stage3/feasibility.py`, notebook 03 |
| S3.1 | API suite sintetis dengan schema drift (16 operasi, 31 template tugas) | `stage3/apisuite/` |
| S3.2 | Loop agen, EEM, dan semua kondisi (RQ1); wiring RQ3 | `stage3/agent/`, `stage3/rq3.py` |
| S3.3 | Backend LLM nyata, replay cache, canary, runner, pengecekan Colab | `stage3/llm/`, notebook 04 |
| S3.4 | Rantai pilot otomatis: wording docs, pilot, budget gate, freeze, seleksi EEM | `stage3/s34*.py`, notebook 05 |
| S3.5 | Analisis yang dibekukan + rantai uji yang di-blind | `stage3/analysis/`, `stage3/s35.py`, notebook 06 |
| Paper | Bab IV, draf lengkap, paper IEEE 6 halaman (LaTeX), tiga putaran review konferensi simulasi (reviewer LLM; belum disubmit) | `docs/chapter4*.md`, `docs/paper_draft.md`, `docs/paper_ieee/` |
| Follow-up | Jawaban atas review: baseline adaptif RQ2 + rezim baru + validasi window; lengan RQ1 DR dan DRC | `acc/baselines.py`, `experiments/*followup*`, notebook 07-08 |

Setiap tahap memakai disiplin yang sama (`HANDOFF.md` bagian 2): **spec -> kode + test -> jalankan test -> review
independen -> prompt second opinion untuk LLM lain -> commit -> update HANDOFF**. Itu sebabnya folder `reviews/`
berisi ~110 file dan `HANDOFF.md` memuat lebih dari 200 keputusan bernomor (D1-D231). Kamu tidak perlu membaca
semuanya: bab 09 menunjukkan mana yang penting.

## 6. Tiga ide yang perlu diingat

1. **Pisahkan dua kelas kegagalan.** Overload di-retry dan dikendalikan (ACC); error kontrak dipelajari (EEM). Sebuah
   error itu *transient* (retry) atau *non-transient* (direfleksikan), tidak pernah keduanya.
2. **Determinisme di mana-mana.** Waktu virtual, angka acak ber-kunci (keyed), KV cache LLM yang baru tiap panggilan,
   replay cache, dan canary determinisme. Sebuah hasil bisa dibuat ulang bit demi bit.
3. **Putuskan sebelum melihat.** Hiperparameter dipilih pada seed dev dan dibekukan sebelum seed uji dijalankan; kode
   analisis dibekukan dan dipublikasikan (GitHub release `s35-freeze`) sebelum fase uji; fase uji di-blind.

Berikutnya: [02. Fondasi](02-fondasi.md). Buru-buru? Hasilnya ada di [bab 10](10-hasil.md).
