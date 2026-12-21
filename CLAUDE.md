# KTools

Fusion 360 Python add-in for FTC team 23346. Read `design/HANDOFF.md` before changing anything; keep it
current when you finish a piece of work, and put new specs or decisions in `design/`.

- Tests: `python3 -m pytest -q tests`, then `python3 tools/check_dialogs.py` and `cd tools && python3 check_live.py`.
- Fusion cannot run in agent sessions; say clearly what was only tested outside Fusion.
- Dialog hover text lives in `commands/help_text.py`; regenerate `design/SETTINGS.md` with `python3 tools/make_docs.py`.
- Regenerate `design/review/review.html` with `python3 tools/review_page.py` after any dialog change.
