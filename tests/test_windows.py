"""The simulator must give the same times on Windows as on Linux (see eem_acc/__init__.py)."""
import asyncio
import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from eem_acc.env.vtime import VirtualClockEventLoop, run_virtual

ROOT = Path(__file__).resolve().parents[1]


def test_the_virtual_clock_has_linux_precision():
    loop = VirtualClockEventLoop()
    try:
        assert loop._clock_resolution <= 1e-9
    finally:
        loop.close()


def test_events_close_together_keep_their_own_time():
    seen = {}

    async def at(t):
        await asyncio.sleep(t)
        seen[t] = asyncio.get_running_loop().time()

    async def main():
        await asyncio.gather(*(at(t) for t in (1.0, 1.005, 1.01)))
    run_virtual(main())
    assert all(abs(seen[t] - t) < 1e-6 for t in seen) and len(seen) == 3


def test_other_event_loops_are_left_alone():
    import time
    loop = asyncio.SelectorEventLoop()
    try:
        assert loop._clock_resolution == time.get_clock_info("monotonic").resolution
    finally:
        loop.close()


def test_reloading_the_package_does_not_break_the_clock():
    code = ("import importlib, asyncio, eem_acc; importlib.reload(eem_acc); importlib.reload(eem_acc)\n"
            "from eem_acc.env.vtime import run_virtual\nrun_virtual(asyncio.sleep(1)); print('ok')")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60,
                       env={**__import__("os").environ, "PYTHONPATH": str(ROOT / "src")})
    assert r.stdout.strip() == "ok", r.stderr[-500:]


@pytest.mark.parametrize("export", ["rq1_followup_2026-12-11/fu_dr_export.zip", "rq1_followup2_2026-12-12/fu_drc_export.zip"])
def test_files_still_match_the_checksums_in_the_follow_up_plans(export):
    """The plans were written on Linux; a checkout that changes line endings would fail here."""
    with zipfile.ZipFile(ROOT / "docs" / "evidence" / export) as z:
        plan = json.loads(z.read(next(n for n in z.namelist() if n.endswith("plan.json"))))
    pins = plan["meta"]["sha256"]
    assert pins and {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in pins} == pins


def test_the_frozen_acc_file_has_its_committed_bytes():
    assert hashlib.sha256((ROOT / "configs" / "rq2_frozen.json").read_bytes()).hexdigest().startswith("9de908e7a45e6158")
