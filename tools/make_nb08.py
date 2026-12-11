"""Build notebooks/08_rq1_followup2.ipynb: the RQ1 follow-up 2 arm DRC on the Colab T4 (docs/rq1_followup2_design.md).

Cells 0-6 are notebook 07's settings, setup, wheel, model, load and open cells, with the session file
`stage3/fu/fu_drc.json` and the session id `fu-drc`. Cell 7 stops unless the canary keeps S3.5's platform epoch,
replays all 14 stored C0 test units and all 14 stored DR units at this commit (identity checks, no generation), then
runs the 14 DRC units (resumable). Cell 8 writes the export (`stage3/fu/fu_drc_export.zip`), downloads it and ends
the runtime.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import make_nb04 as NB4  # noqa: E402
import make_nb07 as NB7  # noqa: E402

MD_INTRO = """# 08 - RQ1 follow-up 2: the charged-lookup arm DRC (Stage 3)

Runs the arm DRC of `docs/rq1_followup2_design.md` on the 14 RQ1 test streams with the S3.5 platform
(Qwen2.5-7B-Instruct 4-bit, the same wheel, sampling and embedder): C0 plus, after the first non-transient error on an
operation in a task, an automatic documentation lookup that costs one step and one API call. About 10-13 minutes per
stream, so about 2.5-3.5 GPU-hours in one or two Colab sessions; every session continues where the last one stopped.

**Every session:** Runtime -> Change runtime type -> **T4 GPU**; open this notebook from the commit-pinned link in the
chat; **Run all**. Keep the tab open. If the runtime is lost, reconnect (T4) and Run all again.

Before the first DRC unit the notebook replays all 14 stored C0 test units and all 14 stored DR units at this commit
(a few minutes, no generation): each must reproduce its stored result exactly (the DRC code changed nothing for C0
or DR). It stops with a PAUSE line if one fails or if the canary says the platform differs from S3.5's. At the end
of each session the last cell downloads `fu_drc_export.zip` (also on Drive, `Skripsi/stage3/fu/`): upload it to the
chat once all 14 units are done (the progress line says so).

**Settings (cell 0)** change only when the chat says so."""

SETTINGS = NB7.SETTINGS.replace('CHAIN_FILE = "fu_dr.json"', 'CHAIN_FILE = "fu_drc.json"')
assert 'CHAIN_FILE = "fu_drc.json"' in SETTINGS


def setup_cell() -> str:
    s = NB7.setup_cell()
    a, b = '"notebooks" / "07_rq1_followup.ipynb"', '"notebooks" / "08_rq1_followup2.ipynb"'
    assert s.count(a) >= 1, a
    s = s.replace(a, b)
    assert "07_rq1_followup" not in s
    return s


def open_cell() -> str:
    s = NB7.open_cell()
    a = 'session_id="fu-dr"'
    assert a in s, a
    return s.replace(a, 'session_id="fu-drc"')


T_PARAMS = NB7.T_PARAMS
SEEDS = tuple(range(2000, 2014))
C0_GLOB = "s35-T-*/*-rq1-s{seed}-C0-p*.json"         # the stored S3.5 T-phase C0 units (one per seed)
DR_GLOB = "fu-DR/fu-DR-rq1-s{seed}-DR-p*.json"        # the stored DR units (one per seed)
PROVENANCE = ("docs/rq1_followup2_design.md", "experiments/analyze_rq1_followup2.py",
              "docs/evidence/rq1_followup_2026-12-11/step_budget.csv")

DRC = """# 7) The DRC units (docs/rq1_followup2_design.md): platform epoch, identity checks, then 14 units (re-run to continue)
from eem_acc.stage3 import s35 as S35
from eem_acc.stage3.llm import runner as R
from eem_acc.stage3.llm.cache import read_header
from eem_acc.stage3.llm.llama_backend import key_source_from_header, LlamaTokenizer
import hashlib
FU_PHASE = "fu2-DRC"
T_PARAMS = @T_PARAMS@
SEEDS = @SEEDS@
GLOBS = {"C0": @C0_GLOB@, "DR": @DR_GLOB@}
assert not IN_COLAB or os.path.ismount("/content/drive"), "Drive is not mounted (the session ended): Run all"
DRC_STATE, DRC_OUT = None, None
if REPIN or USER_DECISION:
    DRC_STATE = "PAUSE: notebook 08 has no re-pin and no user decisions (design section 3): reset cell 0, ask in the chat"
elif STOP:
    DRC_STATE = f"PAUSE: {STOP}"
elif SES.epoch != 0:                                     # design section 3: the platform must be S3.5's
    DRC_STATE = f"PAUSE: the canary started epoch {SES.epoch} (the platform differs from S3.5's): ask in the chat"
else:
    try:
        VOCAB = Llama(model_path=str(MODEL_PATHS[0]), vocab_only=True, verbose=False)
        # unit id -> {"ok", "commit"}: every stored C0 and DR unit replays identically at THIS commit (an entry from
        # another commit, e.g. after a re-pin, is checked again)
        ident = {k: v for k, v in S.data.get("identity", {}).items() if v.get("commit") == REPO_COMMIT}
        for cond, pat in GLOBS.items():
            for seed in SEEDS:
                hits = sorted(p for p in (ROOT / "units").glob(pat.format(seed=seed)) if "discarded" not in p.name)
                if len(hits) != 1:
                    raise RuntimeError(f"expected one stored {cond} unit for seed {seed}, found {len(hits)}: "
                                       "ask in the chat")
                ph, uid = hits[0].parent.name, hits[0].stem
                if uid in ident:
                    continue
                ks = key_source_from_header(read_header(ROOT / "cache" / f"{uid}.jsonl"), VOCAB)
                ident[uid] = {"ok": bool(R.verify_replay(ROOT, ph, uid, ks, LlamaTokenizer(ks))), "commit": REPO_COMMIT}
                S.save("identity", ident)
        bad = sorted(u for u, v in ident.items() if not v["ok"])
        print(f"identity checks (stored C0 and DR units replay at this commit): {len(ident) - len(bad)}/{len(ident)} ok")
        if len(ident) != 2 * len(SEEDS) or bad:
            DRC_STATE = f"PAUSE: stored units do not replay identically at this commit {bad}: ask in the chat"
        else:
            if S.data.get("identity_commit") != REPO_COMMIT:
                S.save("identity_commit", REPO_COMMIT)
            units = [R.Unit(FU_PHASE, "rq1", "test", "rq1", seed, "DRC", params=T_PARAMS) for seed in SEEDS]
            if not (ROOT / "plans" / f"{FU_PHASE}.json").exists():
                sha = {f: hashlib.sha256((Path(REPO_DIR) / f).read_bytes()).hexdigest() for f in @PROVENANCE@}
                R.write_plan(ROOT, FU_PHASE, units, version=1, frozen_commit=S.data["stamp"]["commit"],
                             meta={"design": "docs/rq1_followup2_design.md", "sha256": sha})
            first = SES.runtime not in S.data.get("drc_runtimes", [])       # failed units: retried once per runtime
            if first:
                S.append("drc_runtimes", SES.runtime)
            DRC_OUT = RUN.run_phase(FU_PHASE, retry_failed=first)
            DRC_STATE = f"{DRC_OUT['done']}/{DRC_OUT['total']} DRC units done, {DRC_OUT['failed']} failed"
    except KeyboardInterrupt:
        DRC_STATE = "INTERRUPTED (finished units are kept; Run all continues)"
    except Exception as e:
        print(">>>", S35.show_error(e, ROOT), "<<<")
        DRC_STATE = f"ERROR: {type(e).__name__}: {e}"
print(">>>", DRC_STATE, "<<<")"""


def end_cell() -> str:
    s = NB7.END
    reps = [("all DR units finished so far", "all DRC units finished so far"),
            ('OUT / "fu_dr_export.zip"', 'OUT / "fu_drc_export.zip"'),
            ('(ROOT / "units" / "fu-DR")', '(ROOT / "units" / "fu2-DRC")'),
            ('ROOT / "plans" / "fu-DR.json"', 'ROOT / "plans" / "fu2-DRC.json"'),
            ('globals().get("DR_STATE")', 'globals().get("DRC_STATE")'),
            ('"identity": S.data.get("identity")', '"identity": S.data.get("identity"), '
                                                   '"identity_commit": S.data.get("identity_commit"), '
                                                   '"repins": S.data.get("repins")'),
            ("of 14 DR units", "of 14 DRC units"),
            ('"/content/fu_dr_export.zip"', '"/content/fu_drc_export.zip"')]
    for a, b in reps:
        assert s.count(a) >= 1, a
        s = s.replace(a, b)
    assert "fu-DR" not in s and "fu_dr_" not in s and "DR_STATE" not in s.replace("DRC_STATE", "")
    return s


def build() -> dict:
    wheel = NB4.s30_cell("Install llama-cpp-python")
    setup, opn, end = setup_cell(), open_cell(), end_cell()
    drc = (DRC.replace("@T_PARAMS@", repr(T_PARAMS)).replace("@SEEDS@", repr(SEEDS))
           .replace("@C0_GLOB@", repr(C0_GLOB)).replace("@DR_GLOB@", repr(DR_GLOB))
           .replace("@PROVENANCE@", repr(PROVENANCE)))
    others = [MD_INTRO, setup, wheel, NB4.MODEL, NB4.LOAD, opn, drc, end]
    nb_version = hashlib.sha256(json.dumps([SETTINGS] + others).encode()).hexdigest()[:12]
    cells = [NB4.cell(MD_INTRO, "markdown"), NB4.cell(SETTINGS.replace("@NB_VERSION@", nb_version)), NB4.cell(setup),
             NB4.cell(wheel), NB4.cell(NB4.MODEL), NB4.cell(NB4.LOAD), NB4.cell(opn), NB4.cell(drc), NB4.cell(end)]
    return {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"gpuType": "T4", "provenance": []},
                                         "kernelspec": {"display_name": "Python 3", "name": "python3"},
                                         "language_info": {"name": "python"}},
            "nbformat": 4, "nbformat_minor": 0}


if __name__ == "__main__":
    out = ROOT / "notebooks" / "08_rq1_followup2.ipynb"
    out.write_text(json.dumps(build(), indent=1, ensure_ascii=False) + "\n")
    print(out)
