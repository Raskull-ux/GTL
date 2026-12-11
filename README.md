# GTL

Money piles app. Every dollar in gets split into piles in order every night (Harry first).

- index.html: current app (data key gtl3, stored on the phone only)
- legacy.html: the old GTL, kept as-is
- tests/smoke.py: run before every push (`pip install playwright`, `python -m playwright install chromium`, then `python3 tests/smoke.py`). It must print ALL PASS. Add a check for anything new.
