# S3.5 results (2026-12-09)

- `s35_bundle.json`: the final blinded bundle (state `done`, log fingerprint `26:97414555439c`; 101 T units and 70 S
  units done, 0 failed; 19 canaries passed; 0 audit hits).
- `primary.json`: from the T export (written on Colab at AP). `reproduce_primary.py` re-computes it from the T export at
  the freeze commit (22caee6; `src/eem_acc/stage3/analysis/` is identical at 65ba21e and HEAD) in the pinned
  environment (`configs/s35_pins.json`, scipy 1.16.3 as recorded): primary hash
  `fe1f1f20b788f213c8bd04149cf362cc5d76837189e5f5053c9fd302db11b01d` and sha256
  `4d7f092778b8eca2aa42e7e82f411c40ec6d9cc257ad2350ad18d7883be9c417` both reproduced; 0 float mismatches.
- `full_T.json`, `full_S.json`: `full_analysis.py` at the freeze commit, same environment, pins checked strictly
  (sha256 bd0367fc... and f7e22c4b...).
- `T_units.json`, `S_units.json`: the unit indexes of the two exports. The exports themselves (98 MB and 64 MB of unit
  payloads) are not in the repository; the user keeps `T.zip` and `S.zip` (Drive: `Skripsi/stage3/s35/export/`).

Commands (from a checkout of 22caee6, pinned venv):

    python reproduce_primary.py <repo@22caee6> <T export dir> <out dir>
    python full_analysis.py <repo@22caee6> <T export dir> <S export dir> <out dir>
