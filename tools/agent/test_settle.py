"""python test_settle.py — the answered() rule."""
from agent import answered

a, b = "2026-12-16T11:00:00+00:00", "2026-12-16T15:00:00+00:00"
assert answered(a, b) is True
assert answered(b, a) is False          # they wrote again after his answer: still open
assert answered(None, b) is False
assert answered(a, None) is False
print("ok")
