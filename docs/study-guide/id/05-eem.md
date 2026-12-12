# 05. EEM: Execution Experience Memory (memori pengalaman eksekusi)

> Level: menengah sampai lanjut. Kode: `stage3/agent/parser.py` (k_t), `stage3/agent/memory.py` (store),
> `stage3/apisuite/leakcheck.py` (baris outcome), `stage3/agent/scrub.py`, `stage3/agent/prompts.py`.
> Paper: Section III-B (sejak patch r8, 2026-12-05, juga menjelaskan parser deterministik, scrub, dan outcome
> update sebagai langkah 4; `docs/section3_patch_r8.md`). Desain: `docs/stage3_design.md` bagian 6, `docs/s32_spec.md`.

## 1. Idenya dalam tiga tahap

Saat panggilan API gagal dengan error **non-transient** (yang tidak di-retry gateway: 4xx selain 408/429, seperti
error validasi, 404/410, dan error aturan bisnis 409; 5xx selain 500/502/503/504; atau HTTP 200 berisi payload error):

```mermaid
flowchart LR
  E["error e_t = (status, body)"] --> P["1. parse -> k_t =<br/>(API_Name, Schema_Expected,<br/>Schema_Received, Error_Type)"]
  P --> R["2. refleksi: LLM yang sama menulis<br/>satu instruksi perbaikan c_t (<= 40 kata)"]
  R --> S["3. simpan catatan n = (c_t, k_t, z)<br/>merge / link / retrieve"]
  S --> Q[prompt berikutnya: top-k catatan<br/>di bawah 'Notes from earlier API errors:']
```

Error yang di-retry (429, 503, timeout, ...) **tidak pernah** membuat catatan. Kalau jatah retry habis, agen melihat
`"the API is temporarily unavailable ..."` dan langkah itu tidak membuat catatan.

## 2. Tahap 1: parser k_t (`parser.py`)

Parser deterministik (tanpa LLM) mengubah error menjadi tuple ringkas. Contoh nyata dari run dev terskrip
(ilustrasi):

```text
Call:        add_comment {"ticket_id": "T-7525", "text": "The refund has been issued.", "public": true}
Observation: 422 {"detail": [{"type": "missing", "loc": ["body", "body"], "msg": "Field required"},
                             {"type": "extra_forbidden", "loc": ["body", "text"], "msg": "Extra inputs are not permitted"}]}
k_t.render(): add_comment (missing_field): expected body: missing; text: not allowed;
              sent ticket_id: string, text: string, public: boolean
```

- `Error_Type` berasal dari kode `type` gaya pydantic (`missing` -> `missing_field`, `extra_forbidden` ->
  `unknown_field`, `int_type` -> `type_error`, `enum` -> `enum_error`, ...), atau dari error route
  (`route_not_found` untuk 404 biasa, `operation_removed` untuk 410 dengan penunjuk), atau `silent_error` untuk 200
  berisi `{"status": "error"}`, atau `bad_request` untuk `400 Bad Request` yang singkat (terse); id yang salah memberi `resource_not_found` dan
  aturan bisnis yang dilanggar memberi `business_rule`.
- `Schema_Received` mencantumkan **key dan tipe JSON** yang dikirim, tidak pernah nilai entitas (D99). Nilai enum hanya
  ditampilkan kalau memang nilai skema.
- Dengan gaya error terse, parser tidak tahu apa yang diharapkan: `expected unknown`. Itulah kasus sulit yang realistis.
- Keterbatasan yang dinyatakan (desain `docs/stage3_design.md` bagian 6): parser dan format error ditulis oleh penulis
  yang sama, sehingga parsing akurat "by construction".

## 3. Tahap 2: refleksi

`prompts.reflection_messages` meminta: *"A call to an API operation failed. Write one imperative instruction of at
most 40 words that tells how to fix the call next time. Reply with the instruction only."* Prompt-nya berisi tugas,
panggilan yang gagal, dan render k_t (lengan EEM) atau error mentah (C1/F). Di-decode secara greedy, `max_tokens = 60`
(D58).

**Scrubbing (D92)**: sebelum refleksi masuk ke store *bersama*, nilai tugas (id pesanan, email, nama produk, jumlah
uang) diganti placeholder seperti `<order_id>` (`scrub.py`). Kalau tidak, data satu tugas akan bocor ke prompt tugas
lain. Kosakata skema (nilai enum, nama operasi, boolean) dibiarkan.

## 4. Tahap 3: store (`EEMStore` di `memory.py`)

### Merge
Kuncinya `(API_Name, Error_Type)`. Error baru dengan kunci yang sudah ada **memperbarui** catatan itu alih-alih
menambah duplikat: k_t lebih baru, refleksi lebih baru, trigger argument baru, terbuka lagi. Item outcome lama
dipertahankan tetapi ditandai *possibly outdated* (mungkin usang) (D113).

### Link (Zettelkasten)
Setiap catatan punya embedding `z = Emb(reflection || k_t)`. Setelah setiap create/merge, catatan itu ditautkan ke
semua catatan lain yang `cosine(z, z') > theta_link`.

### Retrieve
Di setiap langkah, query-nya `q_t = Emb(state_text || nama tool)`, dengan state text berisi instruksi, aksi terakhir
beserta key argumennya, dan 200 karakter pertama observasi terakhir (D98).

```python
ranked = sorted(notes, key=lambda n: (-sim[n.id], n.id))
chosen = ranked[:k_s]                                    # seed
neigh = sorted({tetangga ter-link dari seed} - chosen, key=(-sim, id))
tambahkan tetangga sampai k catatan; lalu isi dari `ranked` sampai k (D98)
```

Konfigurasi EEM yang dibekukan setelah seleksi S3.4: **k = 5, k_s = 3, theta_link = 0.65** (`cfg5`).

### Anggaran catatan (D112)
Setiap catatan yang dirender paling banyak **120 token** (tokenizer Qwen): k_t <= 30, baris outcome <= 40, refleksi
mendapat sisanya (<= 60). Jadi bagian memori paling banyak k x 120 token (kecuali AN, yang
menampilkan semua catatan).

## 5. Outcome update: "Last working change" (bagian yang paling sering bikin bingung)

Refleksi adalah *tebakan* LLM. EEM juga mencatat apa yang **benar-benar berhasil**, secara deterministik (tanpa LLM):

1. Catatan menyimpan argumen panggilan yang gagal (**trigger argument**-nya) dan berstatus **open**.
2. Saat agen yang sama, di tugas yang sama, kemudian sukses memanggil operasi itu, trigger argument di-**diff**
   dengan argumen yang sukses, dibaca terhadap skema yang *terdokumentasi* (lama).
3. Hasil diff menjadi satu baris, misalnya (output nyata `leakcheck.last_working_change`):

```text
trigger {"ticket_id": .., "text": "hi", "public": true}  sukses {"ticket_id": .., "body": "hi", "public": true}
-> Last working change: 'text' is now 'body' (string)

trigger {"order_id": .., "reason": "customer_request"}  sukses {.., "reason": "customer_request", "confirm": true}
-> Last working change: 'confirm' added (boolean) = true
```

Aturan perlindungan kebocoran (alasan kodenya panjang):
- nilai dari key yang di-rename tidak pernah dicatat (`amount` -> `total` akan membawa jumlah uang);
- nilai identifier (`*_id`) tidak pernah dicatat;
- nilai field wajib baru hanya dicatat kalau berupa skalar yang tidak muncul di trigger (drift pool membatasi field
  semacam ini ke enum, boolean, atau konstanta);
- perubahan enum dicatat sebagai remap `"card" -> "CARD"` (D102);
- untuk operasi yang pindah, id operasi baru dicatat;
- panggilan yang identik, atau yang hanya berubah nilainya, **tidak** menghasilkan baris (D76), kecuali remap enum
  (di atas, D102) dan nilai baru dari field yang disebut oleh error catatan itu sendiri (D85).

Namanya "Last working change", bukan "verified fix": panggilannya berhasil, tapi belum terbukti bahwa diff itulah
penyebabnya.

### Possibly outdated (mungkin usang)
Kalau error baru yang *menandakan drift* mengenai operasi X (D114), semua catatan lain tentang X tetap menyimpan
barisnya tetapi ditandai **(possibly outdated)**. Pada sukses berikutnya di X (agen mana pun), setiap item dicek ulang
terhadap argumen yang sukses; item yang tidak berlaku lagi dibuang. Error logika biasa (id salah) tidak pernah menghapus
pelajaran yang benar.

### Alias untuk operasi yang pindah (D115)
Body 410 berbunyi `"Use 'find_products'"`. EEM mencatat `find_products -> search_products` sebagai alias yang ia
**amati** sendiri (EEM tidak pernah membaca ground truth suite, second opinion M2), sehingga sukses `find_products`
berikutnya menutup catatan tentang `search_products` dan mencatat perpindahannya.

### Store bersama, trigger per penulis (D123)
Di RQ3, empat agen berbagi satu store. Setiap (agen, tugas) yang menulis ke sebuah catatan menyimpan trigger argument
miliknya sendiri, jadi merge oleh agen 2 tidak menghilangkan outcome agen 1 yang masih tertunda.

## 6. Seperti apa catatan di prompt

Ilustrasi dari policy terskrip (dev stream 1000, `C2`), setelah outcome update:

```text
Notes from earlier API errors:
- add_comment (missing_field): expected body: missing; text: not allowed; sent ticket_id: string, text: string,
  public: boolean. Fix: Use the parameter names and types that add_comment expects now.
  Last working change: 'text' is now 'body' (string)

Task: ...
```

(Di prompt sebenarnya satu catatan = satu baris; di sini dipecah ke beberapa baris agar mudah dibaca. Policy terskrip menulis kalimat
perbaikan yang generik; refleksi Qwen yang asli spesifik terhadap error-nya.)

## 7. Varian memori (kondisi)

Semuanya memakai satu interface (`Memory`: `retrieve`, `render`, `on_error`, `on_success`), dibuat lewat
`make_memory(condition, ...)`:

| Kondisi | Kelas | Bedanya dengan C2 |
|---------|-------|-------------------|
| C0 ReAct, R oracle docs | `Memory` | tanpa memori sama sekali |
| C1 Reflection RAG | `ReflectionList` | refleksi dari error mentah, tanpa k_t, tanpa merge, tanpa link, tanpa baris outcome |
| F FIFO | `FifoReflections` | k refleksi terakhir, tanpa retrieval |
| **C2 EEM** | `EEMStore` | metode yang diusulkan |
| C3 flat | `EEMStore(links=False)` | tanpa link: top-k biasa |
| AN all notes | `EEMStore(all_notes=True)` | semua catatan ditampilkan, tanpa retrieval |
| A1 raw | `EEMStore(mode="a1", outcome=False)` | menyimpan teks error mentah yang sudah di-scrub, tanpa refleksi |
| A2 template | `EEMStore(mode="a2")` | "Fix the arguments of X as stated above." sebagai ganti refleksi LLM |
| C2-OU | `EEMStore(outcome=False)` | tanpa outcome update (Section III r7 versi awal) |
| DR doc refresh (follow-up) | `Memory` + `REFRESH_*` in `agent/loop.py` | tanpa memori; setelah error non-transien pada sebuah operasi, observasi juga menampilkan dokumentasi *terkini* operasi itu |
| DRC charged lookup (follow-up 2) | `Memory` + `LOOKUP_*` in `agent/loop.py` | tanpa memori; setelah error non-transien pertama pada sebuah operasi dalam satu tugas, langkah berikutnya adalah panggilan `get_api_docs` otomatis (satu langkah, satu panggilan API, tanpa panggilan LLM) yang tampil di riwayat seperti lookup agen sendiri |

C2 - C1 mengukur struktur EEM **dan** outcome update sekaligus; C2-OU memisahkan kontribusi outcome update.

DR ditambahkan setelah review konferensi simulasi (`docs/rq1_followup_design.md`, notebook 07): kalau agen langsung melihat
skema terkini setiap kali panggilan gagal, apakah ia mengalahkan EEM? DR tidak memakai langkah maupun panggilan LLM,
jadi ia baseline yang cukup kuat untuk strategi "refresh dokumentasi"; C0-C3 tidak berubah (satu unit C0 yang
tersimpan di-replay dulu sebelum DR dijalankan).

DRC (`docs/rq1_followup2_design.md`, notebook 08) menjawab keberatan reviewer bahwa refresh DR gratis. Lookup kini
memakai satu langkah dan satu panggilan API, hanya sekali per operasi per tugas, dan tampil di riwayat sebagai giliran
asisten `{"thought": "[automatic] documentation lookup after the error", "action": "get_api_docs", ...}`. Variabel
"pending" di `run_task` membuat lookup memakai langkah *berikutnya* dari loop, sehingga memakai anggaran seperti
langkah lain; jika error terjadi di langkah terakhir, tidak ada lookup. Sebelum DRC dijalankan, notebook 08 me-replay
ke-14 unit C0 dan ke-14 unit DR yang tersimpan, dan `tests/test_rq1_followup2_drc.py` membandingkan C0-C3, R dan DR
dengan kode tempat unit DR dijalankan.

## 8. Cek pemahaman

1. Kenapa baris outcome bukan bagian dari embedding `z`? (Supaya retrieval tidak berubah karena outcome; desain
   bagian 6.)
2. Berikan contoh ketika mencatat sebuah nilai akan membocorkan data tugas.
3. Kenapa `merge` mempertahankan item lama alih-alih menghapusnya?
4. Dengan k = 5 dan k_s = 3, paling banyak berapa catatan yang bisa berasal dari link? (2, lalu diisi dari ranking.)

Hasil DR dan DRC: bab 10 bagian 6.2-6.3 (DR 96 vs C0 60 dari 280; DRC 73, tidak signifikan).

Bagaimana kinerja catatan di uji sungguhan? Bab 10 bagian 3: saat outcome update, catatan C2 menyebut perubahan
yang benar di 100% kasus; sebelum ada baris outcome, baris refleksi LLM saja hanya menyebutnya di 10%.

Berikutnya: [06. Loop agen dan API suite](06-agen-dan-suite.md).
