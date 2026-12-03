"""Build notebooks/06_s35.ipynb: the S3.5 blinded test chain on the Colab T4 (docs/s35_spec.md r5, section 17).

Cells 0-6 are notebook 05's settings, setup (cell check D177, pinned commit, REPIN), wheel, model, load and open cells,
with the chain file `stage3/s35/chain.json` and the session id `s35`; cell 7 runs `s35.TestChain`; cell 8 hands out
the primary results once AP is recorded (and only then); cell 9 writes and downloads the blinded bundle (D189).
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import make_nb04 as NB4  # noqa: E402
import make_nb05 as NB5  # noqa: E402

MD_INTRO = """# 06 - S3.5: the blinded test chain (Stage 3)

Runs the S3.5 test chain of `docs/s35_spec.md`: preflight -> the primary test blocks (RQ1 C0-C3 and C2-OU, RQ3 2x2)
-> the hand-over budget check -> the primary analysis -> the descriptive tiers. It takes about 9 Colab sessions; every
session continues where the last one stopped.

**Every session:** Runtime -> Change runtime type -> **T4 GPU**; open this notebook from the commit-pinned link in the
chat; **Run all**. Keep the tab open. If the runtime is lost, reconnect (T4) and Run all again.

**Blinding (D64, D195): until the chat says the test phase is over, do not open anything under
`Skripsi/stage3/s35` or `Skripsi/stage3/units`, nor the ledger.** Only the bundle is uploaded. The notebook prints only progress by block, whether the next block fits, and
the pauses. GPU-hours appear only at a budget pause and at the end of the primary part.

**The chain stops by itself** when a rule hands the decision to the user (a PAUSE line), when units failed once (a
RETRY line: the next session retries them in a fresh runtime), or when it is done. Either way the last cell downloads
`s35_bundle.json` (also on Drive, `Skripsi/stage3/s35/s35_bundle.json`): upload it to the chat.

**Settings (cell 0)** change only when the chat says so."""

SETTINGS = NB5.SETTINGS.replace("(spec section 11)", "(s35 spec section 14)").replace(
    "RELEASE_RUNTIME = True ",
    "REPIN_FOR = None              # after AP, with REPIN: what the re-pin fixes - an error signature, 'stall:<cause>' or "
    "'revert' (section 12)\nCLOSE_OUT = False             # True only when the chat says so: then run cell 0 and the last "
    "cell alone (section 16)\nRELEASE_RUNTIME = True ")
assert "REPIN_FOR = None" in SETTINGS and "CLOSE_OUT = False" in SETTINGS

BLIND_RULE = """
print("BLINDING (D64, D195): during the test phase do not open anything under stage3/s35 or stage3/units on Drive, "
      "nor the ledger; upload only the bundle")"""


def setup_cell() -> str:
    s = NB5.setup_cell()
    reps = [('sess_file = Path(DRIVE_ROOT) / "stage3" / "s34" / CHAIN_FILE',
             'sess_file = Path(DRIVE_ROOT) / "stage3" / "s35" / CHAIN_FILE'),
            ('"notebooks" / "05_s34.ipynb"', '"notebooks" / "06_s35.ipynb"'),
            ("the S3.4 chain's pinned commit", "the S3.5 chain's pinned commit"),
            ('OUT = ROOT / "s34"', 'OUT = ROOT / "s35"'),
            ('"the S3.4 chain was started at another commit', '"the S3.5 chain was started at another commit'),
            ('_SETTING_NAMES = ("USER_DECISION", "EXPECT_LOG", "REPIN", "RELEASE_RUNTIME")',
             '_SETTING_NAMES = ("USER_DECISION", "EXPECT_LOG", "REPIN", "REPIN_FOR", "CLOSE_OUT", "RELEASE_RUNTIME")'),
            ("# cell 0: only the four settings may change", "# cell 0: only the settings may change")]
    for a, b in reps:
        assert a in s, a
        s = s.replace(a, b)
    assert "s34" not in s and "S3.4" not in s and "05_" not in s, "an S3.4 reference is left in the setup cell"
    return s + BLIND_RULE


def open_cell() -> str:
    s = NB5.OPEN
    for a, b in (('"S3.4 runs on the Colab T4 only"', '"S3.5 runs on the Colab T4 only"'),
                 ('session_id="s34"', 'session_id="s35"'),
                 ('''        import traceback
        traceback.print_exc()
        SES, STOP = None, f"the runtime did not start: {type(e).__name__}: {e}"''',
                  '''        from eem_acc.stage3 import s35 as S35
        SES, STOP = None, f"the runtime did not start: {S35.show_error(e, ROOT)}"   # D215
        STOP_ERR = e                                     # D227: its type decides whether it is a stall'''),
                 ('print(f">>> PAUSE: {STOP}: the chain', 'print(f">>> PAUSE: {S35.redact(STOP)}: the chain'),
                 ('        S.append("allowed_epochs", SES.epoch)\n',
                  '        S.append("allowed_epochs", SES.epoch)\n'
                  '    if SES.epoch != 0 and SES.epoch not in S.data.get("allowed_epochs", []) and any(\n'
                  '            e["step"] == "AP" for e in S.data.get("log", [])):   # section 14: after AP, automatic\n'
                  '        S.append("allowed_epochs", SES.epoch)\n'
                  '        S.append("auto_epochs", {"epoch": SES.epoch, "runtime": SES.runtime})\n'
                  '        print(">>> the canary started a new epoch: allowed automatically after AP (section 14) <<<")\n'),
                 ('STOP = None                                              # a reason to stop',
                  'from eem_acc.stage3 import s35 as S35\nSTOP_ERR = None\nSTOP = None                                              # a reason to stop')):
        assert a in s, a
        s = s.replace(a, b)
    return s


CHAIN = """# 7) The S3.5 test chain (re-run this cell to continue after an interruption in the same runtime)
from eem_acc.stage3 import s35 as S35
from eem_acc.stage3.llm.cache import read_header
from eem_acc.stage3.llm.llama_backend import key_source_from_header, LlamaTokenizer

def replay_tools(u):                                     # verify_replay's key source: the unit's cache header
    ks = key_source_from_header(read_header(RUN.cache_path(u)), VOCAB)
    return ks, LlamaTokenizer(ks)

def stall(e=None, kind="start"):                         # D227: after AP, a session that could not start an S unit
    CH.note_stall(e) if CH is not None else S35.note_stall(S, kind, e)

assert not IN_COLAB or os.path.ismount("/content/drive"), "Drive is not mounted (the session ended): Run all"
CHAIN_STATE, CH = None, None
if STOP:
    CHAIN_STATE = f"PAUSE: {STOP}"
    stall(STOP_ERR)                                      # the runtime did not start, or the D146 kernel probe
else:
    try:
        VOCAB = Llama(model_path=str(MODEL_PATHS[0]), vocab_only=True, verbose=False)
        PF = S35.TestPlatform(ROOT, RUN, REPO_COMMIT, replay_tools, verified=S.data.get("verified"))
        CH = PF.make_chain(S, SES.runtime, repin_for=REPIN_FOR if REPIN else None)   # inputs frozen in s35.py
        if USER_DECISION and USER_DECISION.get("action") != "allow_epoch":
            CH.apply_user_decision(USER_DECISION, EXPECT_LOG)
        CHAIN_STATE = CH.run()
    except S35.ChainRetry as e:                          # no pause; the next session retries in a fresh runtime
        CHAIN_STATE = f"RETRY: {e}"
    except S35.ChainPause as e:
        CHAIN_STATE = f"PAUSE: {e}"
    except Exception as e:                               # never skip the bundle or leave the heartbeat on
        print(">>>", S35.show_error(e, ROOT), "<<<")  # D215: type and redacted message; traceback on Drive
        CHAIN_STATE = f"ERROR: {type(e).__name__}: {e}"
        stall(e, "error")                                # a chain rule (ChainHalt) is never a stall
    except KeyboardInterrupt as e:
        CHAIN_STATE = "INTERRUPTED (the units already finished are kept; Run all continues the chain)"
        stall(e, "interrupt")
print(">>>", S35.redact(CHAIN_STATE), "<<<")
if CH is not None and CH.freeze() is not None:
    print("progress (as of the last completed block or tier, D189, D195):", CH.progress())"""

ANALYSIS = """# 8) The primary results: only once the chain has recorded AP (spec section 16); before that nothing is shown
from eem_acc.stage3 import s35 as S35
try:                                                     # never skip the bundle cell (review M2)
    AP = next((e for e in S.data.get("log", []) if e["step"] == "AP"), None)
    if AP is None:
        print("AP is not due yet: the primary results stay blind")
    else:
        print("AP recorded: primary hash", AP["primary_hash"], "| numpy/scipy", AP["versions"])
        if IN_COLAB:
            import shutil
            from google.colab import files
            LOCAL_T = shutil.copy(ROOT / "s35" / "export" / "T.zip", "/content/s35_export_T.zip")
            files.download(LOCAL_T)                      # upload it to the chat with the bundle
            if any(e["step"] == "G" for e in S.data.get("log", [])) and (ROOT / "s35" / "export" / "S.zip").exists():
                LOCAL_S = shutil.copy(ROOT / "s35" / "export" / "S.zip", "/content/s35_export_S.zip")
                files.download(LOCAL_S)                  # S's end (section 16): the descriptive export
except Exception as e:
    print(">>>", S35.show_error(e, ROOT), "<<<")      # D215: type and redacted message; traceback on Drive
    print(">>> the export was not downloaded; it is on Drive: stage3/s35/export/T.zip <<<")"""

END = """# 9) End of session: per-unit replay checks and audit, stop the heartbeat, write and download the blinded bundle
import hashlib
from eem_acc.stage3 import s35 as S35
assert not IN_COLAB or os.path.ismount("/content/drive"), "Drive is not mounted (the session ended): Run all"
VERIFIED = dict(S.data.get("verified", {}))              # every finished unit, once, kept across sessions
try:
    if globals().get("PF") is not None:
        VERIFIED = PF.verify_finished(VERIFIED)
        S.save("verified", VERIFIED)
except Exception as e:                                   # the bundle is still written
    print(">>>", S35.show_error(e, ROOT), "<<<")      # D215: type and redacted message; traceback on Drive
    CHAIN_STATE = f"{globals().get('CHAIN_STATE')} | verify: {type(e).__name__}: {e}"
PROGRESS, SETTLED = {}, None                             # None: the verify totals are unknown, not zero
try:
    if globals().get("CH") is not None and CH.freeze() is not None:
        SETTLED = CH.settled_ids()
except Exception as e:
    print(">>>", S35.show_error(e, ROOT), "<<<")
try:
    if globals().get("CH") is not None and CH.freeze() is not None:
        PROGRESS = CH.progress()
except Exception as e:
    PROGRESS = {"error": S35.show_error(e, ROOT)}
finally:
    if globals().get("SES") is not None:
        SES.close()
bundle = S35.blinded_bundle(S.data, globals().get("CHAIN_STATE"), REPO_COMMIT, PROGRESS, VERIFIED,
                            chain_sha256=hashlib.sha256((OUT / CHAIN_FILE).read_bytes()).hexdigest(), settled=SETTLED)
LOG_FP = bundle["log_fingerprint"]                       # the chat quotes it in EXPECT_LOG
BUNDLE = OUT / "s35_bundle.json"                          # the canonical copy, on Drive
BUNDLE.write_text(json.dumps(bundle, indent=1, default=str))
print("bundle:", BUNDLE, "| state:", bundle["state"], "| log:", LOG_FP)
if IN_COLAB:
    import shutil
    from google.colab import drive, files
    LOCAL_BUNDLE = shutil.copy(BUNDLE, "/content/s35_bundle.json")     # the download reads the VM's local copy
    FLUSHED = False
    try:
        drive.flush_and_unmount()                        # block until Drive has every write
        FLUSHED = True
        print("Drive flushed: every write of this session is on Drive (cells 6-9 now need Run all from the top)")
    except Exception as e:
        print(f">>> Drive did not flush ({type(e).__name__}: {e}): the runtime is NOT ended; wait a few minutes, "
              "then end it yourself (Runtime -> Disconnect and delete runtime) <<<")
    files.download(LOCAL_BUNDLE)
if IN_COLAB and RELEASE_RUNTIME and FLUSHED:
    time.sleep(20)                                       # the browser fetches the download
    from google.colab import runtime
    runtime.unassign()"""


CLOSE = """# 10) Close-out (section 16): ONLY when the chat says so. Set CLOSE_OUT = True in cell 0, then run cell 0 and this
# cell alone (no GPU, nothing installed): the S export and the GPU-hours at S's end, from Drive as they stand
if CLOSE_OUT:
    import json, os, subprocess, sys
    from pathlib import Path
    from google.colab import drive, files
    drive.mount("/content/drive")
    REPO_DIR, ROOT = "/content/eem-acc-skripsi", Path("/content/drive/MyDrive/Skripsi") / "stage3"
    PINNED = json.loads((ROOT / "s35" / CHAIN_FILE).read_text())["stamp"]["commit"]
    if not os.path.isdir(os.path.join(REPO_DIR, ".git")):
        subprocess.run(["git", "clone", "-q", "https://github.com/notanut/eem-acc-skripsi.git", REPO_DIR], check=True)
    subprocess.run(["git", "fetch", "-q", "origin"], cwd=REPO_DIR, check=True)
    subprocess.run(["git", "checkout", "-q", "--detach", PINNED], cwd=REPO_DIR, check=True)
    sys.path.insert(0, os.path.join(REPO_DIR, "src"))
    from eem_acc.stage3 import s35 as S35
    print("close-out:", S35.close_out(ROOT))
    files.download(str(ROOT / "s35" / "export" / "S.zip"))
    files.download(str(ROOT / "s35" / "closeout.json"))"""


def build() -> dict:
    wheel = NB4.s30_cell("Install llama-cpp-python")
    setup, opn = setup_cell(), open_cell()
    others = [MD_INTRO, setup, wheel, NB4.MODEL, NB4.LOAD, opn, CHAIN, ANALYSIS, END, CLOSE]
    nb_version = hashlib.sha256(json.dumps([SETTINGS] + others).encode()).hexdigest()[:12]
    cells = [NB4.cell(MD_INTRO, "markdown"), NB4.cell(SETTINGS.replace("@NB_VERSION@", nb_version)), NB4.cell(setup),
             NB4.cell(wheel), NB4.cell(NB4.MODEL), NB4.cell(NB4.LOAD), NB4.cell(opn), NB4.cell(CHAIN),
             NB4.cell(ANALYSIS), NB4.cell(END), NB4.cell(CLOSE)]
    return {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"gpuType": "T4", "provenance": []},
                                         "kernelspec": {"display_name": "Python 3", "name": "python3"},
                                         "language_info": {"name": "python"}},
            "nbformat": 4, "nbformat_minor": 0}


if __name__ == "__main__":
    out = ROOT / "notebooks" / "06_s35.ipynb"
    out.write_text(json.dumps(build(), indent=1, ensure_ascii=False) + "\n")
    print(out)
