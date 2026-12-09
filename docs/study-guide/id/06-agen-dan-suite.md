# 06. Loop agen, API suite, kondisi, dan RQ3

> Level: lanjut. Kode: `stage3/agent/loop.py` (Algorithm 1), `stage3/agent/prompts.py`, `stage3/agent/scripted.py`,
> `stage3/apisuite/*` (S3.1), `stage3/rq3.py` (S3.2b). Spec: `docs/s31_spec.md`, `docs/s32_spec.md`,
> `docs/s32b_spec.md`.

## 1. API suite sintetis (S3.1)

Kenapa tidak memakai benchmark publik? StableToolBench butuh GPT-4 sebagai juri/simulator (tidak gratis), dan tidak ada
benchmark terbit yang menyediakan schema drift yang bisa dikendalikan **sekaligus** ground truth 429/503 (keputusan
D1, D40). Jadi proyek ini membangun API toko sendiri, murni Python, bisa dites di CPU.

**16 operasi** dalam tiga domain (`apisuite/ops.py`):

| Domain | Operasi |
|--------|---------|
| pelanggan / pesanan / pembayaran | `find_customer`, `get_cart`, `create_order`, `get_order`, `pay_order`, `refund_payment`, `cancel_order` |
| inventori / pengiriman | `search_products`, `check_stock`, `reserve_stock`, `create_shipment`, `track_shipment` |
| tiket dukungan | `create_ticket`, `update_ticket`, `add_comment`, `list_tickets` |

Ditambah dua tool: `get_api_docs(operation)` (mengembalikan skema **terkini**; satu panggilan API seperti biasa) dan
`finish(summary)`.

Dokumentasinya berupa teks biasa (`apisuite/docs.py`), contohnya:

```text
create_order - Create an order for a customer.
  customer_id      required  identifier
  items            required  array of objects:
    sku            required  identifier
    qty            required  integer
  shipping_method  required  enum: standard | express
  returns: order_id, total
```

**Pipeline request** (`apisuite/suite.py`, `ApiSuite.execute`):

```mermaid
flowchart TD
  C[panggil op_id, args] --> R{route ada?}
  R -- id lama dari operasi yang pindah --> M[404 atau 410 'Use new_id'<br/>truth: drift]
  R -- tidak dikenal --> U[404<br/>truth: kesalahan agen]
  R -- ok --> V[validator ketat, key ekstra ditolak<br/>item drift didahulukan]
  V -- error framework --> E422[422 atau 400<br/>truth: drift atau agen]
  V -- aspek yang drift secara diam --> S200["200 {status: error}<br/>truth: silent_drift"]
  V -- valid --> B[kanonikalisasi args ke bentuk terdokumentasi<br/>aturan bisnis + eksekusi]
  B --> OK[body 200] & B4[404 resource / 4xx aturan bisnis<br/>truth: agen]
```

Setiap respons membawa tag ground truth (`Truth`): `ok`, `drift`, `silent_drift`, atau `agent`. EEM **tidak pernah
membacanya**; hanya analisis yang membacanya.

- **Validator ketat** (`schema.py`): meniru item error pydantic v2 (`type`, `loc`, `msg`) tanpa menggemakan input,
  sehingga body error tidak pernah membawa nilai entitas (D72).
- **Dua gaya error** per (stream, operasi), setengah-setengah: *informative* (422 gaya FastAPI yang menyebut nama
  field) atau *terse* (`400 Bad Request`). Hasil dilaporkan per gaya.
- **Idempotensi** (D68): panggilan retry dengan `(agent, k)` yang sama mendapat respons pertama yang tersimpan,
  sehingga retry gateway tidak pernah mengeksekusi dua kali.
- **World** (`world.py`): pelanggan, produk, pesanan, pembayaran, pengiriman, tiket; setiap tugas punya entitasnya
  sendiri plus pengecoh yang mirip (D67, D77, D78).

### Schema drift (`apisuite/drift.py`)

Sebuah **pair** = satu perubahan konkret pada satu operasi. Jenisnya:

| Jenis | Contoh |
|-------|--------|
| rename | `text` -> `body` (juga di dalam array: `items[].qty`) |
| type | field integer menjadi string |
| new_required | `confirm` (boolean) sekarang wajib |
| enum | `card` -> `CARD` |
| moved | `search_products` -> `find_products` (404 untuk gaya terse, 410 dengan penunjuk untuk gaya informative) |
| silent | perubahan rename/type/new_required/enum yang dilaporkan sebagai HTTP 200 + `{"status": "error"}` (tidak pernah moved, D71) |

58 pair dasar + 16 pair silent dibagi menjadi **pool dev dan pool uji yang terpisah (disjoint)** (D86), jadi drift di
fase uji tidak pernah terlihat saat tuning. Sebuah stream membuat **8 dari 16 operasi drift, 2 di antaranya dua kali**
(10 pair), diterapkan sebelum tugas 0; dokumentasi agen tetap **versi lama**. `OpView` / `canonicalize`
menerjemahkan antara skema terkini dan skema terdokumentasi, sehingga logika bisnis tidak pernah bergantung pada drift.

### Template, stream, dan checker

- **31 template tugas** (`templates.py`), masing-masing 2-6 panggilan dengan ketergantungan data (cari pelanggan ->
  keranjang -> pesanan -> bayar -> kirim). `solve()` adalah policy referensi terhadap skema terdokumentasi; oracle
  menerjemahkannya ke skema terkini, dan panjang jejaknya adalah `min_calls` (D75).
- **Stream** (`streams.py`): 20 tugas; penempatan konstruktif sehingga setiap operasi yang drift muncul minimal 3 kali
  di 15 posisi pertama, yang pertama di posisi 0-6 (D70). Rentang seed: RQ1 dev 1000-1999, RQ1 uji 2000-2999,
  SP 3000-3099, RQ3 uji 4000-4099, RQ3 dev 5000-5099.
- **Sukses** = tugas memanggil `finish` **dan** semua sub-goal terpenuhi di state world akhir (`oracle.check`).
- **MaxSteps** = `min_calls + 1 (finish) + 6`, ditetapkan a priori, tidak dituning.
- `oracle.py` juga punya `DocsOnlyAPI` (apa yang bisa dilakukan agen sempurna yang membaca docs) dan `NaiveAPI`
  (bentuk terdokumentasi, drift terlihat): batas kewajaran untuk suite.

## 2. Loop agen (`loop.py`, Algorithm 1)

`Agent.run_task(inst)` untuk setiap langkah sampai MaxSteps:

1. **Retrieve** catatan dengan query = state text + nama tool; render (kosong untuk C0).
2. **Susun pesan** (`prompts.build_messages`): system = aturan + docs + kalimat tentang docs-tool; user = bagian memori
   + tugas; lalu trajektori sebagai giliran assistant/user yang bergantian.
3. **Context guard**: kalau token prompt + max_tokens + 4 > 8192, berhenti dengan alasan `context_overflow`.
4. **Generate** aksi (decoding bebas, `max_tokens = 320`), bebankan waktu LLM yang dimodelkan
   `t_llm = a + b_in x n_in + b_out x n_out` lewat `asyncio.sleep` (waktu virtual).
5. **Parse** (`feasibility.parse_action`): setelah membuang satu code fence pembungkus, balasan harus tepat satu objek
   JSON dengan key `thought`, `action`, `args`. Kalau tidak: **satu kali** regenerasi dengan grammar amplop JSON
   (D46). Masih tidak valid -> observasi `invalid action format` (dihitung satu langkah, tanpa panggilan API).
6. `finish` -> berhenti. Selain itu, kirim lewat `DirectDispatcher` (RQ1) atau `GatewayDispatcher` (RQ3).
7. Observasi:
   - transient (jatah retry habis): pemberitahuan `TRANSIENT`, tanpa catatan;
   - sukses: `Observation: 200 <json, dipotong di 1500 karakter>`; `memory.on_success` (outcome update);
   - error: `Observation: <status> <body, dipotong di 400>`; `_on_error`: parse k_t, scrub, refleksi,
     `memory.on_error`; teks catatan **ditambahkan** ke observasi (error mentah tidak pernah disembunyikan).

Konstanta waktu LLM yang diukur di T4 (D49): a = 0, b_in = 0,99 ms/token, b_out = 44,6 ms/token (bebas);
1,09 dan 70,5 ms untuk panggilan dengan grammar. Karena waktu dimodelkan dari jumlah token, GPU yang lambat tidak pernah
mendistorsi beban API, dan replay tetap deterministik.

**Kalimat docs-tool** (D94): empat varian W1-W4 untuk kalimat tentang `get_api_docs`; pilot S3.4 memilih varian yang
memaksimalkan sukses dev **C0** (W1), supaya baseline sekuat mungkin.

### Backend terskrip (`agent/scripted.py`)
Policy berbasis aturan yang "memerankan" LLM di CPU: ia memutar ulang `solve` milik template terhadap observasi yang ada
di prompt, dengan strategi `naive`, `docs`, `memory`, `prompt_docs`. Dengan ini seluruh pipeline bisa dites tanpa GPU.
Angkanya hanya **pengecekan plumbing, bukan bukti**.

## 3. Kondisi RQ1 (satu agen, tanpa overload)

Perbandingan utama: **C2 vs C0** dan **C2 vs C1** (bab 05 berisi semua lengan). Fase primer (T) menjalankan blok
2 stream RQ1 (C0-C3, ditambah C2-OU pada 5 stream pertama) yang diselingi 1 seed RQ3 (D63). Lengan deskriptif lainnya
(F, AN, R, A1, A2, SP, tambahan RQ3) dijalankan sesudahnya dalam tier (fase S), diurutkan sehingga kalau anggaran
habis, unit yang paling tidak penting yang hilang lebih dulu (urutan kebalikan dari daftar pemotongan). **Staleness
probe (SP)** me-rename sebuah field ber-enum sekali lagi di tengah stream (mis. check_stock `warehouse` -> `depot` di
awal, `depot` -> `site` di titik tengah; SP hanya me-rename field enum, D69) untuk melihat apakah catatan yang usang
merugikan.

Desain uji (dibekukan): 14 stream uji RQ1 (seed 2000-2013) x 20 tugas; urutan kondisi diacak dengan seed di dalam
setiap stream.

## 4. RQ3: EEM dan ACC bersama (`rq3.py`)

```mermaid
flowchart LR
  L["4 agen LLM<br/>masing-masing 5 tugas, mulai setelah warm-up 20 s"] --> G
  B["32 agen latar terskrip<br/>(beban RQ2 CAP-steady M=32)"] --> G
  G["Gateway RQ2<br/>window: ACC beku / tanpa (W=128) / W=4"] --> S["SemanticServer = MockServer<br/>+ suite S3.1 untuk request LLM"]
```

- Sel primer: {C0, C2} x {tanpa window, ACC} pada 10 seed uji (4000-4009). C2 dengan window tetap W = 4 adalah sel
  deskriptif yang dijalankan belakangan di tier S (dan yang pertama dipotong kalau anggaran kurang). Store EEM dipakai
  bersama oleh 4 agen LLM dan di-reset per seed.
- `SemanticServer` pertama-tama menerapkan jalur kapasitas RQ2 (429/503/latensi); hanya request LLM yang diterima yang
  sampai ke semantik API. 4xx semantik kembali setelah 0,02 detik (D107).
- Panggilan latar hanya sebagai beban (D110); metrik infrastruktur dihitung atas lalu lintas latar (D117), metrik LLM
  atas attempt LLM di jalur kapasitas (D122); S3.5 juga melaporkan metrik RQ2 untuk kedua jenis lalu lintas (D206).
- Dijalankan sampai setiap agen LLM selesai, dibatasi `T_max = 3600 s` virtual; tugas yang belum selesai = gagal.
- **Overload menyembunyikan drift**: panggilan yang jatah retry-nya habis tidak pernah sampai ke validasi, sehingga
  tanpa window bisa muncul lebih sedikit error drift (dan catatan). Dihitung per sel.
- Manipulation check pada data dev RQ2 (CAP-steady, M = 32): tanpa window -> sukses panggilan 0,854, laju overload
  0,747; ACC -> 1,000. Jadi ACC bisa mengubah sukses tugas LLM.

## 5. Cek pemahaman

1. Kenapa `get_api_docs` dihitung sebagai panggilan API dan satu langkah?
2. Apa yang terjadi kalau balasan bebas dibungkus code fence ```json?
3. Kenapa waktu LLM *dimodelkan*, bukan diukur?
4. Kenapa stream dev dan uji mengambil drift dari pool yang terpisah?

Hasil uji RQ1 dan RQ3: [bab 10](10-hasil.md).

Berikutnya: [07. Menjalankan LLM secara reprodusibel di T4](07-llm-di-t4.md).
