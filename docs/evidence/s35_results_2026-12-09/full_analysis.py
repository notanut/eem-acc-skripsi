"""full_T and full_S at the freeze commit (spec section 16). Usage: python full_analysis.py <repo> <T dir> <S dir> <out dir>"""
import json, sys
from pathlib import Path
repo, tdir, sdir, out = (Path(a) for a in sys.argv[1:5])
sys.path.insert(0, str(repo / "src"))
from eem_acc.stage3.analysis import data as D, report
from eem_acc.stage3.s35 import analysis_phase


def load(d):
    idx = json.loads((d / "units.json").read_text())
    res = []
    for e in idx:
        if e.get("status") != "done":
            print("not done:", e)
            continue
        r = json.loads((d / e["file"]).read_text())
        res.append(D.from_result({**r, "unit": {**r["unit"], "phase": analysis_phase(r["unit"]["phase"])}}))
    return res, idx


T, _ = load(tdir)
S, sidx = load(sdir)
print("T", len(T), "S", len(S), "S index", len(sidx))
print(report.check_pins(strict=True, expect_scipy="1.16.3"))
ft = report.full_T(T, strict_pins=True, expect_scipy="1.16.3")
fs = report.full_S(T + S, strict_pins=True, expect_scipy="1.16.3")
out.mkdir(parents=True, exist_ok=True)
print("full_T sha256", report.write(ft, out / "full_T.json"))
print("full_S sha256", report.write(fs, out / "full_S.json"))
