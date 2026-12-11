"""notebooks/08_rq1_followup2.ipynb (RQ1 follow-up 2 arm DRC): generated from tools/make_nb08.py, guarded like
notebook 07, and its DRC units are the S3.5 T phase's C0 units with only the phase and the condition changed."""
import ast
import dataclasses
import fnmatch
import json
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))

import make_nb08 as NB8  # noqa: E402
from eem_acc.stage3 import s34 as S34  # noqa: E402
from eem_acc.stage3 import s35 as S35  # noqa: E402
from eem_acc.stage3.llm import runner as R  # noqa: E402

NB = REPO / "notebooks" / "08_rq1_followup2.ipynb"


def _code(nb):
    return ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]


def test_notebook_is_generated_from_the_tool():
    assert json.loads(NB.read_text()) == NB8.build()


def test_cells_compile_and_paths_point_to_follow_up_2():
    code = _code(json.loads(NB.read_text()))
    for src in code:
        ast.parse(src)
    setup = code[1]
    assert '"stage3" / "fu" / CHAIN_FILE' in setup and "08_rq1_followup2.ipynb" in setup and 'OUT = ROOT / "fu"' in setup
    assert "07_rq1_followup" not in setup and "06_s35" not in setup and "BLINDING" not in setup
    assert 'session_id="fu-drc"' in code[5]
    assert 'CHAIN_FILE = "fu_drc.json"' in code[0]


def test_drc_cell_checks_epoch_and_all_identities_before_running():
    c = _code(json.loads(NB.read_text()))[6]
    i_epoch, i_ident, i_run = c.index("SES.epoch != 0"), c.index("verify_replay"), c.index("RUN.run_phase")
    assert i_epoch < i_ident < i_run
    assert "len(ident) != 2 * len(SEEDS) or bad" in c and c.index("len(ident) != 2") < i_run
    # identity results count only at this commit (a re-pin re-checks them), and are stored with their commit
    assert 'if v.get("commit") == REPO_COMMIT}' in c and '"commit": REPO_COMMIT}' in c
    assert 'frozen_commit=S.data["stamp"]["commit"]' in c and 'FU_PHASE = "fu2-DRC"' in c
    assert "if REPIN or USER_DECISION:" in c and c.index("REPIN or USER_DECISION") < i_ident
    assert "retry_failed=first" in c and 'S.append("drc_runtimes", SES.runtime)' in c
    for f in NB8.PROVENANCE:
        assert repr(f) in c and (REPO / f).exists()


def test_end_cell_exports_drc_units_and_flushes_drive_before_ending():
    end = _code(json.loads(NB.read_text()))[7]
    assert end.index("flush_and_unmount") < end.index("runtime.unassign")
    assert end.index('os.path.ismount("/content/drive")') < end.index("zipfile.ZipFile(EXPORT")
    assert '"fu_drc_export.zip"' in end and '"units" / "fu2-DRC"' in end and '"fu2-DRC.json"' in end
    assert '"identity_commit": S.data.get("identity_commit")' in end and "DRC_STATE" in end
    assert '"repins": S.data.get("repins")' in end


def test_drc_units_equal_the_t_phase_c0_units_but_for_phase_and_condition():
    ev = json.loads(S35.S34_EVIDENCE.read_text())
    sett, cfg = S34.Settings(**ev["freeze"]["settings"]), ev["selection"]["params"]
    c0 = sorted((u for b in S35.t_blocks(sett, cfg) for u in b if u.rq == "rq1" and u.condition == "C0"),
                key=lambda u: u.seed)
    assert [u.seed for u in c0] == list(NB8.SEEDS)
    drc = [R.Unit("fu2-DRC", "rq1", "test", "rq1", s, "DRC", params=NB8.T_PARAMS) for s in NB8.SEEDS]
    for a, b in zip(c0, drc):
        assert dataclasses.replace(a, phase="fu2-DRC", condition="DRC") == b


def test_identity_globs_match_exactly_one_stored_unit_per_seed():
    names = [f"{e['unit']['phase']}/{e['file']}" for e in
             json.loads((REPO / "docs/evidence/s35_results_2026-12-09/T_units.json").read_text())]
    with zipfile.ZipFile(REPO / "docs/evidence/rq1_followup_2026-12-11/fu_dr_export.zip") as z:
        names += ["fu-DR/" + n.split("/", 1)[1] for n in z.namelist() if n.startswith("units/")]
    for seed in NB8.SEEDS:
        for pat in (NB8.C0_GLOB, NB8.DR_GLOB):
            hits = [n for n in names if fnmatch.fnmatch(n, pat.format(seed=seed)) and "discarded" not in n]
            assert len(hits) == 1, (pat, seed, hits)
