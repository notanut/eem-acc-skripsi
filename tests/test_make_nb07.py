"""notebooks/07_rq1_followup.ipynb (RQ1 follow-up arm DR): generated from tools/make_nb07.py, guarded like notebook 06,
and its DR units are the S3.5 T phase's C0 units with only the phase and the condition changed."""
import ast
import dataclasses
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))

import make_nb07 as NB7  # noqa: E402
from eem_acc.stage3 import s34 as S34  # noqa: E402
from eem_acc.stage3 import s35 as S35  # noqa: E402
from eem_acc.stage3.llm import runner as R  # noqa: E402

NB = REPO / "notebooks" / "07_rq1_followup.ipynb"


def _code(nb):
    return ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]


def test_notebook_is_generated_from_the_tool():
    assert json.loads(NB.read_text()) == NB7.build()


def test_cells_compile_and_paths_point_to_the_follow_up():
    code = _code(json.loads(NB.read_text()))
    for src in code:
        ast.parse(src)
    setup = code[1]
    assert '"stage3" / "fu" / CHAIN_FILE' in setup and "07_rq1_followup.ipynb" in setup and 'OUT = ROOT / "fu"' in setup
    assert "06_s35" not in setup and "BLINDING" not in setup
    assert 'session_id="fu-dr"' in code[5]
    assert 'CHAIN_FILE = "fu_dr.json"' in code[0]


def test_dr_cell_checks_epoch_and_identity_before_running():
    dr = _code(json.loads(NB.read_text()))[6]
    i_epoch, i_ident, i_run = dr.index("SES.epoch != 0"), dr.index("verify_replay"), dr.index("RUN.run_phase")
    assert i_epoch < i_ident < i_run
    assert 'frozen_commit=S.data["stamp"]["commit"]' in dr


def test_end_cell_flushes_drive_before_ending_the_runtime():
    end = _code(json.loads(NB.read_text()))[7]
    assert end.index("flush_and_unmount") < end.index("runtime.unassign")


def test_dr_units_equal_the_t_phase_c0_units_but_for_phase_and_condition():
    ev = json.loads(S35.S34_EVIDENCE.read_text())
    sett, cfg = S34.Settings(**ev["freeze"]["settings"]), ev["selection"]["params"]
    c0 = sorted((u for b in S35.t_blocks(sett, cfg) for u in b if u.rq == "rq1" and u.condition == "C0"),
                key=lambda u: u.seed)
    assert [u.seed for u in c0] == list(range(2000, 2014))
    dr = [R.Unit("fu-DR", "rq1", "test", "rq1", s, "DR", params=NB7.T_PARAMS) for s in range(2000, 2014)]
    for a, b in zip(c0, dr):
        assert dataclasses.replace(a, phase="fu-DR", condition="DR") == b


def test_identity_glob_matches_exactly_one_stored_c0_unit():
    import fnmatch
    names = [f"{e['unit']['phase']}/{e['file']}" for e in
             json.loads((REPO / "docs/evidence/s35_results_2026-12-09/T_units.json").read_text())]
    hits = [n for n in names if fnmatch.fnmatch(n, "s35-T-*/*-rq1-s2000-C0-p*.json") and "discarded" not in n]
    assert hits == ["s35-T-b01/s35-T-b01-rq1-s2000-C0-p666ada3c.json"]


def test_dr_cell_guards_retry_and_provenance():
    dr = _code(json.loads(NB.read_text()))[6]
    assert "if REPIN or USER_DECISION:" in dr and dr.index("REPIN or USER_DECISION") < dr.index("verify_replay")
    assert "retry_failed=first" in dr and 'S.append("dr_runtimes", SES.runtime)' in dr
    assert '"docs/rq1_followup_design.md", "experiments/analyze_rq1_followup.py"' in dr


def test_end_cell_checks_drive_and_exports_plan_and_session():
    end = _code(json.loads(NB.read_text()))[7]
    assert end.index('os.path.ismount("/content/drive")') < end.index("zipfile.ZipFile(EXPORT")
    assert 'z.write(plan, "plan.json")' in end and '"session.json"' in end
