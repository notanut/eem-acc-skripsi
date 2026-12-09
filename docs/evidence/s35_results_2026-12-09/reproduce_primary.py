"""Reproduce AP from the T export at the freeze commit (spec section 16, D210). Usage: python reproduce_primary.py <repo> <T dir> <out dir>"""
import json, sys
from pathlib import Path
repo, tdir, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
sys.path.insert(0, str(repo / "src"))
from eem_acc.stage3.analysis import data as D, report
from eem_acc.stage3.s35 import analysis_phase
index = json.loads((tdir / "units.json").read_text())
units = []
for e in index:
    assert e["status"] == "done", e
    r = json.loads((tdir / e["file"]).read_text())
    units.append(D.from_result({**r, "unit": {**r["unit"], "phase": analysis_phase(r["unit"]["phase"])}}))
prim = report.primary(units)
out.mkdir(parents=True, exist_ok=True)
sha = report.write(prim, out / "primary_reproduced.json")
rec = json.loads((tdir / "primary.json").read_text())
print("units", len(units))
print("hash reproduced", report.primary_hash(prim))
print("hash of the exported primary.json", report.primary_hash(rec))
print("sha256 reproduced", sha)
mm = report.float_mismatches(rec, prim)
print("float mismatches (rtol 1e-8):", len(mm), mm[:5])
print("versions", report.versions())
