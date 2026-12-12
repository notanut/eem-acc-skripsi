# 04. RQ2: simulator dan eksperimennya

> Level: menengah. Kode: `env/server.py`, `agent/scripted.py`, `sim.py`, `scenarios.py`, `metrics.py`,
> `analysis.py`, `rq2_report.py`, `rq2_figures.py`, `experiments/run_rq2.py`, `experiments/analyze_rq2.py`.
> Desain: `docs/rq2_design_v2.md` (keputusan D16-D38).

## 1. Kenapa disimulasikan?

RQ2 hanya bertanya "apakah ACC melindungi server?". Kecerdasan agen tidak relevan, jadi agennya berupa **loop
terskrip** (berpikir -> panggil -> ulangi). Dengan waktu virtual, satu run 120 detik selesai dalam kurang dari satu
detik, sehingga fase dev bisa mencoba 16.200 run dan fase uji 3.960 run di CPU biasa (fase uji butuh 28 menit).

## 2. Server tiruan (`env/server.py`)

Setiap request dicek dengan urutan ini:
1. **Rate limit** (token bucket, `rate_limit` token/detik, ukuran `burst`): tidak ada token -> **429** dengan
   `Retry-After`.
2. **Hard cap**: in-flight >= `hard_cap` -> **503**.
3. **Layanan**: latensi = `base_latency x noise x (1 + degradation x max(0, inflight/capacity - 1))`,
   dengan noise lognormal (`latency_sigma = 0.25`) yang ber-kunci untuk CRN.

**Capacity event** opsional menskalakan capacity dan hard_cap pada waktu tertentu (penurunan kapasitas di tengah run).
Penyederhanaan (terdokumentasi): latensi ditetapkan saat request tiba, dari beban pada saat itu.

| Rezim | capacity | hard_cap | rate limit | Yang diuji |
|-------|----------|----------|------------|------------|
| CAP_SMALL | 4 | 8 | 1000/detik (tidak mengikat) | latensi dan 503 |
| RATE | 48 | 96 | 100/detik, burst 20 | 429 |
| CAP_LARGE | 24 | 48 | 1000/detik | event drop / burst |

Umum: latensi dasar 0,2 detik, degradation 1,5, latensi error 0,02 detik, Retry-After 0,5 detik.

## 3. Skenario, beban, dan seed (`scenarios.py`)

| Skenario | Rezim | Event |
|----------|-------|-------|
| CAP-steady | CAP_SMALL | tidak ada |
| RATE-steady | RATE | tidak ada |
| CAP-drop | CAP_LARGE | kapasitas x 1/3 pada detik 40, kembali x 1 pada detik 80 |
| CAP-burst | CAP_LARGE | kedatangan tambahan open-loop, 80 panggilan/detik selama [40, 60) detik |

- Jumlah agen M di {8, 32, 96}; think time eksponensial dengan rata-rata 0,1 detik; start jitter 1 detik;
  **horizon T = 120 detik** (panggilan yang belum selesai di T dihitung tidak sukses); client timeout 1,0 detik;
  6 retry, backoff 0,1-4 detik.
- **Sel terbebani (loaded cells)** ditetapkan *a priori* dari beban yang ditawarkan (konkurensi yang ditawarkan
  `M x 0.2/(0.2+0.1)` ditambah burst, dibandingkan dengan capacity dan rate limit dengan margin 1,2): **8 dari 12 sel**
  (CAP-steady 8/32/96, RATE-steady 96, CAP-drop 32/96, CAP-burst 32/96). Sel yang tidak terbebani tidak bisa
  membedakan metode.
- Seed: **dev 0-4**, **uji 100-109** (tidak pernah dipakai untuk tuning).

## 4. Metode yang dibandingkan

| Keluarga | Varian |
|----------|--------|
| ACC | grid alpha, beta di {.25, .5, .75}, epsilon di {.05, .1, .2}, n_c di {8, 16, 32}, kappa di {.8, .9, 1.0} = **243 konfigurasi**; W0 = 8, W_min = 1, W_max = 128 |
| Window tetap | W di {1, 2, 4, 8, 12, 16, 20, 24, 32, 48, 64, 96} saat dev; 4, 16, 64 selalu dilaporkan |
| Token bucket (pacer klien) | 15 laju dari 10 sampai 130 /detik, burst 1 |
| Ablasi | tanpa cabang 429, tanpa cabang latensi, no decrease (di kode berlabel "additive only") |

## 5. Metrik (`metrics.py`)

Per run: goodput (panggilan sukses / horizon T = 120 detik), tingkat sukses panggilan (atas panggilan yang diminta sebelum
T - 20 detik, D28), laju overload ("throttle"), latensi server p50/p95/p99, **tingkat pelanggaran SLO** (porsi 200 dan
timeout yang lebih lambat dari 0,45 detik), latensi end-to-end (termasuk antrean gateway), panjang antrean, statistik
window, J dari Persamaan (1), serta jendela per event dan waktu pemulihan untuk CAP-drop/CAP-burst.

`J = success - lambda x rata-rata kelebihan latensi - gamma x laju overload` hanya **dilaporkan, tidak pernah
dioptimasi**: J tidak punya suku throughput, jadi tuning hanya pada J akan mengecilkan window sampai hampir nol (D15).

## 6. Protokol: dev -> select -> freeze -> test

```mermaid
flowchart LR
  D[dev: 5 seed x semua metode x 12 sel<br/>16.200 run] --> S[select: feasible di SETIAP sel terbebani<br/>SLO <= 5%, sukses >= 99%, overload <= 10%<br/>maksimalkan rata-rata goodput ternormalisasi]
  S --> F[freeze configs/rq2_frozen.json<br/>commit SEBELUM seed uji mana pun]
  F --> T[test: 10 seed x 33 metode<br/>3.960 run]
  T --> A[analisis: uji sign-flip berpasangan,<br/>Holm, TOST, gambar]
```

- **Goodput ternormalisasi** di sebuah sel = goodput / goodput terbaik dari metode yang *feasible* di sel itu (D19).
- Seri dalam 0,5% dari skor terbaik dipecah dengan pelanggaran SLO terendah, lalu overload terendah, lalu urutan khusus
  per keluarga.
- `experiments/run_rq2.py --phase dev|select|test` bisa dilanjutkan; `select` menolak kalau dev belum lengkap, `test`
  menolak tanpa konfigurasi beku.

Terpilih: **alpha 0.25, beta 0.25, epsilon 0.05, kappa 0.8, n_c 32**.

## 7. Hasil (seed uji, dari `HANDOFF.md` bagian 8)

- ACC yang dibekukan feasible di **ke-8** sel uji terbebani (paling ketat: CAP-steady M = 96, pelanggaran SLO 3,48%
  vs batas 5%). Tidak ada window tetap maupun laju token bucket yang feasible di ke-8 sel (terbaik: 6 dari 8).
- Perbandingan utama (ACC dikurangi baseline, 10 seed berpasangan; goodput ternormalisasi kecuali disebut lain;
  sign-flip eksak p = 0,002, setelah koreksi Holm 0,0117, kecuali dicatat lain di `HANDOFF.md`):
  - vs window tetap W = 4: **+0,444**; vs token bucket 15/detik: **+0,558**;
  - CAP-steady vs W = 4: -0,068 dan CAP-burst vs W = 24: -0,063 (ACC lebih rendah, **sesuai prediksi yang ditetapkan sebelumnya**: window
    tetap yang dituning untuk satu rezim bisa mengalahkan ACC di rezim itu);
  - CAP-drop vs W = 12: **+0,350** (adaptasi terbayar saat kapasitas berubah);
  - goodput RATE-steady vs W = 20: +0,008, setara dalam +-0,05 (TOST);
  - laju overload RATE-steady vs W = 20: **+0,073, ACC lebih tinggi. Ini bertentangan dengan ekspektasi yang
    ditetapkan sebelumnya** dan dilaporkan apa adanya.
- Ablasi (sel terbebani yang feasible dari 8): tanpa cabang 429 = 7, konfigurasi kappa = 1 terbaik = 5, konfigurasi
  beku dengan kappa = 1 = 3, tanpa cabang latensi = 1, no decrease = 0. Cabang latensi dan *adanya* penurunan itu esensial
  (varian "no decrease" tidak bisa menunjukkan bahwa penurunannya harus multiplikatif; Bab IV r3 membatasi klaimnya ke situ).
- Temuan untuk Bab IV: window inflation (kalau permintaan tidak memenuhi W, ACC terus menaikkannya sampai 128, sehingga
  setelah kapasitas turun ia butuh beberapa interval untuk menyusut: lonjakan p95 sekitar 0,76 detik); pemulihan
  setelah CAP-drop lebih lambat daripada window tetap (median 9-10 detik vs sekitar 5 detik) karena kenaikannya aditif.
- **Biaya sisi klien** (SLO dinilai dari latensi server, yang tidak mencakup antrean gateway): rata-rata antrean ACC
  berada dalam 6% dari antrean window oracle di CAP-steady dan CAP-burst, tetapi p95 end-to-end-nya 10-22% lebih tinggi
  di skenario yang dibatasi kapasitas dan 76% lebih tinggi di RATE-steady (setiap 429 menunggu Retry-After-nya). Tulisan
  lengkapnya: `docs/chapter4_c_rq2.md` (Bab IV, Bagian C; setup di `chapter4_a_setup.md`); bukti di `docs/evidence/rq2_v2_analysis_2026-12-08/`.

**Pelajaran untuk sidang:** ACC tidak "selalu terbaik". ACC adalah satu-satunya metode yang tetap feasible di *semua*
rezim tanpa tahu rezimnya lebih dulu; window tetap yang dituning untuk satu rezim bisa mengalahkannya di rezim itu tapi
gagal di rezim lain (matriks robustness di `analysis.robustness_matrix`).

## 8. Coba sendiri (ilustrasi, seed dev 0, bukan hasil skripsi)

```bash
PYTHONPATH=src python -c "
import json
from eem_acc import scenarios as S
from eem_acc.sim import run_scenario
fz = json.load(open('configs/rq2_frozen.json'))['acc']
for m in [S.acc_method(**fz), S.fixed_method(4), S.fixed_method(128)]:
    r = run_scenario(S.build('CAP-steady', 32, m, 0))['metrics']
    print(S.method_tag(m), round(r['goodput'], 1), r['call_success_rate'], round(r['slo_violation_rate'], 3),
          r['throttle_rate'], r['window_mean'])"
```

Output pada commit 6fafd2d:

| Metode | goodput (panggilan/detik) | sukses panggilan | pelanggaran SLO | laju overload | rata-rata W |
|--------|------|------|------|------|------|
| ACC (beku) | 18,1 | 1,000 | 0,028 | 0,00 | 4,6 |
| window tetap W = 4 | 19,3 | 1,000 | 0,001 | 0,00 | 4,0 |
| window tetap W = 128 ("tanpa window") | 15,3 | 0,856 | 0,605 | 0,75 | 128 |

Cara membacanya: tanpa window, 75% attempt adalah 503, rata-rata 3,4 attempt per panggilan, dan 60% panggilan yang
dilayani melanggar SLO. ACC menemukan window sekitar 4-5 dengan sendirinya; W = 4 sedikit lebih baik *di sini* karena
ia adalah oracle untuk rezim ini.

## 9. Follow-up RQ2 (setelah review konferensi simulasi)

Reviewer (simulasi) yang ketat bilang ACC hanya dibandingkan dengan limit *statis* yang di-tune pada skenario yang sama.
Follow-up ini (`docs/rq2_followup_design.md`, ditetapkan sebelum run yang valid) menanyakan tiga hal:

- **F1, baseline adaptif.** Tiga limiter sisi klien yang sudah dipublikasikan, diimplementasikan ulang di
  `acc/baselines.py` dari library Netflix concurrency-limits: *Gradient2* (membandingkan RTT jangka pendek dengan
  rata-rata jangka panjang; tidak melihat 429/503), *Vegas* (memperkirakan antrean dari RTT / RTT minimum; turun saat
  ada drop) dan *AIMD khusus overload* (dipotong saat 429/503/504/timeout, naik satu langkah kalau tidak, seperti
  limiter 429 di sisi klien). Masing-masing di-tune pada seed dev dengan budget kira-kira sama dengan ACC dan dipilih
  dengan aturan ACC.
- **F2, regime baru.** Empat konfigurasi server yang tidak dipakai untuk mendesain skenario (server ukuran menengah,
  rate limit rendah, kapasitas yang turun bertahap, server campuran), pada seed baru 200-209.
- **F3, validasi window.** Window ACC membengkak kalau permintaan tidak memenuhinya (bagian 7). Ide RFC 7661: hanya
  naik kalau window benar-benar dipakai. `ACCConfig.validation = "half"` naik hanya kalau minimal setengah window
  terpakai (atau ada panggilan yang harus menunggu); `"limited"` hanya kalau window penuh.

Dua kebiasaan aman di runner: setiap hasil membawa hash konfigurasi *dan* hash kode controller, jadi resume tidak
pernah mencampur hasil dari kode yang berbeda; dan file seleksi mencatat digest hasil dev yang dipakai.

Hasilnya (F1: tidak ada limiter adaptif yang feasible di ke-8 sel; F2: ACC 7 dari 8 sel baru; F3: overload saat event
13,7% -> 9,1% / 4,6%): [bab 10 bagian 6.4](10-hasil.md).

## 10. Cek pemahaman

1. Kenapa hanya 8 dari 12 sel yang "terbebani", dan kenapa itu diputuskan sebelum menjalankan eksperimen?
2. Kenapa goodput dinormalisasi per sel, bukan dirata-ratakan mentah?
3. Kenapa konfigurasi beku harus di-commit sebelum seed uji pertama?
4. Apa arti "overload ACC lebih tinggi di RATE-steady" untuk klaim di paper?
5. Kenapa limiter yang tidak tahu SLO, seperti Gradient2, tidak bisa feasible di CAP-steady, selama apa pun ia berjalan?

Berikutnya: [05. EEM](05-eem.md).
