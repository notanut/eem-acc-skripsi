# 02. Fondasi yang perlu dikuasai

> Level: dasar. Lewati bagian yang sudah kamu pahami. Setiap bagian ditutup dengan lokasi ide itu di kode.

## 1. Kode status HTTP yang dipakai di proyek ini

| Kode | Arti | Yang dilakukan gateway | Sinyal overload (f_j = 1)? | Sampel latensi? |
|------|------|------------------------|---------------------------|-----------------|
| 200 | OK | kembalikan ke agen | tidak | **ya** |
| 200 + `{"status": "error"}` | error "diam" (silent) | kembalikan ke agen (EEM bekerja) | tidak | ya |
| 400 / 404 / 410 / 422 | bad request, route tidak ada, operasi dihapus, error validasi | kembalikan ke agen (EEM bekerja) | tidak | tidak |
| 408 | request timeout | retry | tidak | tidak |
| 429 | too many requests (rate limit) | retry, hormati `Retry-After` | **ya** | tidak |
| 500 / 502 | error server / bad gateway | retry | tidak | tidak |
| 503 | service unavailable (overload) | retry | **ya** | tidak |
| 504 | gateway timeout | retry | **ya** (D38) | tidak |
| client timeout | klien menyerah setelah `T_out` | retry (request baru) | **ya** | ya, dihitung sebesar `T_out` |

Di kode, ketiga himpunan ini adalah konstanta di `src/eem_acc/status.py`:

```python
CLIENT_TIMEOUT = -1                              # sengaja bukan status HTTP
OVERLOAD = (429, 503, 504, CLIENT_TIMEOUT)       # f_j = 1
RETRYABLE = (408, 429, 500, 502, 503, 504, CLIENT_TIMEOUT)
LATENCY_SAMPLE = (200, CLIENT_TIMEOUT)
```

## 2. Konkurensi, latensi, throughput, goodput

- **In-flight / outstanding**: panggilan yang sudah dikirim dan belum dijawab.
- **Latensi**: waktu dari kirim sampai jawaban. Kita memakai persentil: **p95** = 95% panggilan lebih cepat dari ini.
- **SLO** (service level objective): janji seperti "latensi p95 <= 0,45 detik". Di sini `L_target = 0.45 s`
  (1,5 x p95 server tanpa beban, yaitu 0,303 detik, D12).
- **Throughput**: panggilan per detik. **Goodput**: panggilan *sukses* per detik (metrik utama RQ2).
- **Little's law** (intuisi): in-flight = laju x latensi. Kalau server lambat, makin banyak panggilan menumpuk, dan
  server makin lambat. Window membatasi jumlah in-flight dan memutus lingkaran ini.

## 3. AIMD dalam satu menit

Additive Increase, Multiplicative Decrease, aturan yang dipakai TCP untuk congestion window-nya:
- tidak ada masalah -> W = W + 1 (menjajaki kapasitas tambahan pelan-pelan);
- ada masalah -> W = W x (1 - sesuatu) (mundur dengan cepat).

AIMD konvergen ke pembagian yang adil dan stabil, dan bereaksi cepat terhadap overload. ACC menerapkannya ke panggilan
API (bab 03).

## 4. asyncio Python, event loop, dan **waktu virtual**

- `async def f(): ...` mendefinisikan *coroutine*. `await asyncio.sleep(0.2)` menjedanya dan memberi giliran ke
  coroutine lain.
- **Event loop** menjalankan semua coroutine; saat semuanya menunggu, ia tidur sampai timer berikutnya.
- **Waktu virtual** (`src/eem_acc/env/vtime.py`): event loop khusus yang `time()`-nya berupa variabel. Saat semua
  coroutine menunggu, alih-alih benar-benar tidur, jamnya **melompat** ke timer berikutnya. Jadi 120 detik lalu lintas
  API simulasi selesai dalam kurang dari satu detik, dan urutan event hanya bergantung pada seed.

```python
class VirtualClockEventLoop(asyncio.SelectorEventLoop):
    def time(self) -> float:
        return self._vtime          # jam simulasi
# _VirtualSelector.select(timeout): self._loop._vtime += timeout, lalu polling dengan timeout 0
```

- Aturan: di dalam loop virtual, jangan pernah melakukan I/O sungguhan (socket, subprocess). Panggilan LLM memblokir
  loop, jadi waktu virtual berhenti selama GPU bekerja; setelah itu agen "dibebani" waktu LLM yang **dimodelkan**
  (bab 06).
- `run_virtual(coro)` juga bisa dipakai di Jupyter/Colab yang sudah punya loop berjalan: simulasinya dijalankan pada
  loop baru di thread pekerja.

## 5. Seed, determinisme, dan common random numbers (CRN)

- **Seed** mengunci generator angka acak sehingga sebuah run bisa diulang persis.
- **Common random numbers**: ketika dua metode (misal ACC vs window tetap W = 4) dijalankan dengan seed yang sama,
  *panggilan logis yang sama* seharusnya mendapat noise server acak yang *sama*, sehingga perbedaan hasil berasal dari
  metodenya, bukan keberuntungan.
- RNG biasa merusak ini: kalau ACC menunda sebuah panggilan, semua undian berikutnya bergeser. Solusinya adalah
  **undian ber-kunci** (`src/eem_acc/keyed.py`): `KeyedNormals(seed).get(agent, k)` mengembalikan undian ke-k dari
  aliran milik agen `agent`, apa pun urutan panggilannya. Noise server dikunci dengan (agen, indeks panggilan, nomor
  admisi), jitter backoff dengan (agen, indeks panggilan, indeks retry).
- `stage3/apisuite/streams.py` memakai substream bernama `random.Random(f"{seed}:{component}")`, sehingga mengubah satu
  knob tidak pernah mengacak ulang bagian lain.

## 6. Agen LLM, ReAct, dan aksi JSON

- **ReAct**: model bergantian *thought* -> *action* -> *observation*. Di sini setiap langkah adalah satu objek JSON:

```json
{"thought": "Next I call create_order.", "action": "create_order", "args": {"customer_id": "C-1", "items": [...]}}
```

- Observasinya adalah respons API, misalnya `Observation: 422 {"detail": [...]}`.
- **Greedy decoding** (temperature 0): model selalu memilih token paling mungkin, jadi prompt yang sama menghasilkan
  output yang sama (pada platform yang sama; bab 07).
- **Decoding dengan grammar**: llama.cpp bisa memaksa output mengikuti grammar (di sini: amplop JSON). Lebih lambat
  (~64% lebih lama per token output), jadi hanya dipakai sebagai fallback kalau balasan bebas tidak bisa di-parse (D46).
- **Token dan konteks**: model membaca paling banyak `n_ctx = 8192` token. Setiap panggilan mengecek
  prompt + max_tokens masih muat.

## 7. Embedding dan cosine similarity

- **Embedding** memetakan teks ke vektor; makna mirip -> arah mirip.
- **Cosine similarity** = cos(sudut) antara dua vektor, di rentang [-1, 1]. Di sini vektor dinormalisasi dan nilai
  cosine dibulatkan ke 1e-6 dengan tie-break berdasarkan id catatan, sehingga retrieval identik saat replay.
- Run sungguhan memakai `all-MiniLM-L6-v2` (384 dimensi) di CPU. Test CPU memakai embedder bag-of-words ber-hash yang
  deterministik (`stage3/agent/backend.py: BagOfWordsEmbedder`).
- **RAG** (retrieval-augmented generation): ambil top-k teks tersimpan yang paling mirip lalu masukkan ke prompt.

## 8. Statistik yang akan kamu temui

| Istilah | Arti sederhana | Lokasi |
|---------|----------------|--------|
| split dev / test | tuning di seed dev, laporan di seed uji yang baru | di mana-mana |
| perbandingan berpasangan | bandingkan dua metode pada seed/stream yang sama, lalu lihat selisihnya | RQ1-RQ3 |
| uji sign-flip (permutasi) | jika "tidak ada efek", setiap selisih berpasangan sama mungkinnya bertanda + atau -; hitung berapa dari 2^n pola tanda yang rata-ratanya minimal sebesar yang teramati | `analysis.py`, `stage3/analysis/stats.py` |
| uji satu sisi | H1 berbunyi "lebih baik", bukan sekadar "berbeda" | RQ1, RQ3 |
| non-inferiority (NI) | "tidak lebih buruk lebih dari margin" (di sini: satu tugas per stream) | RQ1, RQ3 |
| TOST | dua uji satu sisi: "setara dalam +-margin" | RQ2, C3 vs C2 |
| multiple testing | banyak uji -> kendalikan family-wise error | Holm (RQ2), prosedur grafis (RQ1/RQ3) |
| interval t 95% | rata-rata +- t x SD / sqrt(n) | dilaporkan, tidak dipakai untuk memutuskan |

Bab 08 menjelaskan masing-masing secara mendalam.

## 9. Kebiasaan engineering yang dipakai di seluruh proyek

- **Penulisan atomik** (`utils/atomic.py`): tulis ke file sementara lalu `os.replace`, sehingga crash tidak pernah
  meninggalkan file setengah jadi.
- **Checkpoint / resume** (`utils/checkpoint.py`, `utils/runner.py`): job panjang menyimpan hasil per unit dan
  checkpoint ber-checksum; menjalankan ulang perintah yang sama akan melanjutkan.
- **Cap versi**: `SIM_VERSION`, `PARSER_VERSION`, `PROMPT_VERSION`, versi suite, dan commit kode disimpan di setiap
  hasil, sehingga hasil dari kode yang berbeda tidak pernah tercampur.
- **Marker pytest**: test `gpu`, `llm`, `drive`, `colab`, `notebook` dikeluarkan dari suite cepat (`pyproject.toml`).

Berikutnya: [03. ACC](03-acc.md).
