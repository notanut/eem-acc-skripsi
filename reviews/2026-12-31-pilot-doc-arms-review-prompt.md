# Review prompt: DR/DRC arms in the API pilot

Repo: https://github.com/notanut/eem-acc-skripsi. Files: experiments/pilot_openrouter.py, tests/test_openrouter_pilot.py,
src/eem_acc/stage3/agent/loop.py, docs/rq1_followup_design.md, docs/rq1_followup2_design.md.
The pilot gained --conditions so DR (free documentation refresh) and DRC (charged lookup) can run with
deepseek-v4.1-flash-1214 on development streams 1002-1006. C0 scored 78/100 and C2 99/100 there (code eb4d551,
providers not pinned). This is a development check, not a result.
Check: (1) do DR and DRC behave as in the study? (2) is comparing with the earlier C0/C2 runs valid? (3) are the
totals right and is the saved JSON enough to analyse? (4) can money be lost or test streams used? Report concrete
findings with a failure scenario, most severe first.
