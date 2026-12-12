# 03. ACC: pengendali konkurensi AIMD

> Level: menengah. Kode: `src/eem_acc/acc/controller.py` (sekitar 150 baris), `src/eem_acc/agent/gateway.py`.
> Paper: Section III-C, Algorithm 2 (`docs/section3_revised.md`).

## 1. Idenya

Semua M agen berbagi **satu window W**: paling banyak W attempt boleh outstanding (sudah dikirim, belum dijawab atau
timeout). Setiap `n_c` attempt yang selesai membentuk satu **interval kontrol**. Di akhir setiap interval, pengendali
hanya melihat attempt dari interval itu dan memperbarui W:

```mermaid
flowchart TD
    S[Interval n_c attempt selesai] --> F{F > 0 ?<br/>ada 429/503/504/timeout}
    F -- ya --> MD1["W = max(W_min, floor(W (1 - beta F)))<br/>(overload: turun multiplikatif)"]
    F -- tidak --> N{ada sampel latensi?<br/>200 atau timeout}
    N -- tidak --> H1[tahan W]
    N -- ya --> L{dL > epsilon ?}
    L -- ya --> MD2["W = max(W_min, floor(W (1 - alpha dL)))<br/>(lambat: turun multiplikatif)"]
    L -- tidak --> G{dL <= 0 ?}
    G -- ya --> AI["W = min(W + 1, W_max)<br/>(sehat: naik aditif)"]
    G -- tidak --> H2["tahan W (pita toleransi 0 < dL <= epsilon)"]
```

## 2. Dua sinyalnya

- **Laju overload** `F = (jumlah attempt di interval dengan status di OVERLOAD) / n_c`.
- **Degradasi latensi** `dL = (p95 dari sampel latensi interval - L_ctrl) / L_ctrl`, di mana sampel latensi adalah
  attempt HTTP 200 dan client timeout (dihitung sebesar `T_out`), dan `L_ctrl = kappa x L_target`.

Kenapa `kappa < 1` (D22)? Tiga alasan, semuanya ada di paper:
1. Dengan kappa = 1, pita toleransi (L_target, (1+epsilon) L_target] berada *di atas* SLO: pengendali akan santai
   menahan W padahal SLO dilanggar.
2. p95 yang diestimasi dari hanya 8-32 nilai cenderung terlalu rendah (untuk n_c = 16, rata-rata minimal 1/17 = 5,9%
   attempt melebihi p95 sampel), jadi membidik estimasinya tepat di SLO tidak menjaga pelanggaran di 5%.
3. Kenaikan aditif "menjajaki" melewati titik lutut kapasitas server, dan interval yang mendeteksinya sebagian berisi
   attempt yang lebih lama.

Jadi pengendali membidik sedikit *di bawah* SLO, seperti tim SRE yang memasang target internal lebih ketat dari target
eksternal.

## 3. Kodenya, baris demi baris

```python
def next_window(self, w, f, dl):
    c = self.cfg
    if c.use_throttle_branch and f > 0:                              # 1. overload
        if not c.multiplicative_decrease:
            return w                                                 #    (ablasi "no decrease")
        return max(c.w_min, math.floor(w * (1.0 - c.beta * f) + _FLOOR_EPS))
    if c.use_latency_branch and dl is None:                          # 2. tidak ada sampel latensi: tahan
        return w
    if c.use_latency_branch and dl > c.epsilon:                      # 3. terlalu lambat
        if not c.multiplicative_decrease:
            return w
        return max(c.w_min, math.floor(w * (1.0 - c.alpha * dl) + _FLOOR_EPS))
    if (not c.use_latency_branch) or dl <= 0:                        # 4. sehat
        return min(w + 1, c.w_max) if self._may_grow(w) else w   # _may_grow: selalu True kecuali validation dinyalakan
    return w                                                         # 5. pita toleransi
```

Hal yang perlu diperhatikan:
- **`_FLOOR_EPS = 1e-9`**: `12 * (1 - 0.5 * 25/30)` secara matematis 7, tapi dihitung sebagai `6.999999999999999`;
  tanpa epsilon, `floor` akan memberi 6.
- **Flag membuat baseline dan ablasi cukup dengan satu kelas**: `use_throttle_branch=False` (ablasi tanpa 429),
  `use_latency_branch=False` (ablasi tanpa latensi), `multiplicative_decrease=False` (ablasi "no decrease": kedua cabang penurunan menahan W, jadi window hanya naik
  atau tetap; sampai 2026-12-09 namanya "additive only" dan `rq2_report.py` masih memakai label itu),
  `frozen=True` (window tetap W = w0), dan sejak follow-up RQ2 `validation="half"` / `"limited"` (hanya naik kalau
  window benar-benar terpakai; bab 04 bagian 9; default `"none"` mempertahankan perilaku yang dibekukan).
- **Tidak ada nilai default hiperparameter**: `ACCConfig` memaksa kamu memberikan alpha, beta, epsilon, n_c, w0,
  w_min, w_max, dan l_target, karena semuanya keputusan eksperimen.
- `record(status, latency, now)` menambahkan ke buffer interval; saat buffer berisi `n_c` entri, ia menghitung F dan
  dL, memperbarui W (kecuali frozen), mengosongkan buffer, dan menambahkan `(t, W, F, dL)` ke `trace`.
- `state_dict()` / `load_state_dict()` membuat pengendali bisa di-checkpoint.

## 4. Contoh perhitungan (konfigurasi yang dibekukan)

Konfigurasi yang dipilih di seed dev dan dibekukan sebelum seed uji RQ2 mana pun (`configs/rq2_frozen.json`):
alpha = 0.25, beta = 0.25, epsilon = 0.05, kappa = 0.8, n_c = 32; tetap W0 = 8, W_min = 1, W_max = 128;
L_target = 0,45 detik, jadi **L_ctrl = 0,36 detik**. Mulai dari W = 20:

| Interval | F | p95 | dL = (p95 - 0,36)/0,36 | Cabang | W baru |
|----------|---|-----|------------------------|--------|--------|
| 4 dari 32 attempt bernilai 503 | 0,125 | berapa pun | - | overload: floor(20 x (1 - 0,25 x 0,125)) = floor(19,375) | **19** |
| tanpa overload | 0 | 0,45 s | 0,25 > 0,05 | lambat: floor(20 x (1 - 0,25 x 0,25)) = floor(18,75) | **18** |
| tanpa overload | 0 | 0,37 s | 0,028 (di (0; 0,05]) | pita toleransi | **20** |
| tanpa overload | 0 | 0,30 s | -0,167 | sehat | **21** |
| hanya error 4xx | 0 | tidak ada | None | tidak ada bukti | **20** |

Kamu bisa mengecek sendiri angka-angka ini:

```bash
PYTHONPATH=src python -c "
from eem_acc.acc.controller import ACCConfig, ACCController
c = ACCController(ACCConfig(alpha=.25, beta=.25, epsilon=.05, kappa=.8, n_c=32,
                            w0=20, w_min=1, w_max=128, l_target=.45))
print(c.next_window(20, 4/32, 0.1), c.next_window(20, 0, 0.25),
      c.next_window(20, 0, (0.37-0.36)/0.36), c.next_window(20, 0, (0.30-0.36)/0.36), c.next_window(20, 0, None))"
# -> 19 18 20 21 20
```

## 5. Gateway: tempat window ditegakkan

`src/eem_acc/agent/gateway.py` mengimplementasikan Algorithm 2 (`DispatchWithRetry`).

- **`SlotPool`**: semaphore penghitung yang batasnya bisa berubah saat berjalan. Antrean dilayani FIFO. `acquire()`
  mengembalikan batas dan okupansi *saat slot diberikan* (dicatat per attempt). Menurunkan batas tidak membatalkan
  attempt yang sedang berjalan; hanya menghentikan pemberian slot baru sampai cukup banyak yang selesai.
- **`Gateway.call(request)`**, per panggilan logis:
  1. tunggu slot (dan, untuk baseline token bucket, tunggu pacer);
  2. kirim dengan client timeout `T_out` (1,0 detik di RQ2). Saat timeout, klien menyerah tapi server tetap bekerja
     (task-nya "ditinggalkan" dan dibatalkan di akhir run);
  3. catat attempt dan panggil `controller.record(...)`; kalau W berubah, `slots.set_limit(W)`;
  4. **baru kemudian** lepaskan slot. Urutan ini penting: penyusutan langsung berlaku untuk slot yang sedang dilepas
     (kalau tidak, slot itu akan diberikan lagi dengan batas lama). Karena asyncio hanya berpindah tugas di `await`,
     langkah 3-4 bersifat atomik, sehingga buffer interval bersama aman tanpa lock;
  5. kalau status tidak ada di `RETRYABLE`, kembalikan ke agen; kalau jatah retry masih ada, tidur selama
     `max(Retry-After, backoff)` **tanpa memegang slot**, lalu retry.
- **Backoff**: `min(cap, base x 2^k) x (0.5 + 0.5 u)` dengan u undian uniform ber-kunci (jitter). RQ2:
  6 retry, base 0,1 detik, cap 4 detik.
- **`TokenBucketPacer`** (GCRA): baseline token bucket di sisi klien: paling banyak `rate` attempt per detik.

## 6. Keputusan desain yang harus bisa kamu pertahankan

| Pertanyaan yang mungkin diajukan penguji | Jawaban (keputusan) |
|----|----|
| Kenapa timeout dianggap sinyal overload? | Timeout, sama seperti 429/503, berarti server tidak sanggup melayani tepat waktu; TCP juga memperlakukan retransmission timeout sebagai kongesti (D21, RFC 5681). |
| Kenapa 504 sinyal overload tapi bukan sampel latensi? | 504 adalah proxy yang melaporkan upstream timeout (D38); latensinya adalah timeout proxy, bukan pengukuran server. |
| Kenapa W ditahan saat interval tidak punya sampel latensi? | Tidak ada bukti ke arah mana pun; sebelum D30 interval seperti ini justru menaikkan W. |
| Kenapa interval tidak tumpang tindih? | Setiap attempt dihitung sekali; tidak ada penghitungan ganda. |
| Kenapa paling banyak satu penurunan multiplikatif per interval? | Stabilitas AIMD; cabang overload diprioritaskan di atas cabang latensi. |
| Kenapa W_max = 128 di RQ2? | Cukup besar untuk dianggap "tak terbatas" bagi M <= 96 agen (`UNCONSTRAINED_W` di `scenarios.py`); sel "tanpa window" di RQ3 adalah window tetap W = 128 (`rq3.method_for`). |

## 7. Cek pemahaman

1. Dengan beta = 0.25, berapa penurunan overload terbesar dalam satu langkah? (F = 1 -> W x 0,75.)
2. Kenapa cabang latensi memakai `>` epsilon, sedangkan cabang sehat memakai `<=` 0?
3. Jelaskan kenapa melepas slot *setelah* `set_limit` itu penting.
4. Kombinasi flag apa yang menghasilkan baseline "window tetap W = 16"? (`frozen=True, w0=16`.)

Berikutnya: [04. Simulasi RQ2](04-rq2-simulasi.md).
