"""Test runner behind `make test-pN`, `make test-integration`, `make test-all`. Owner: P1.
  run_member_tests.py contract pN      shared contract tests on your REAL class(es) + pN/tests
  run_member_tests.py integration pN   your REAL stages + mocks for the rest, over all seed clips
  run_member_tests.py all              everything real (STRICT implied)
STRICT=1 (env) turns skips into failures and requires pN/tests to contain tests.
"""
import glob
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core.registry import MEMBER_STAGES, STAGES  # noqa: E402


def pytest(args, env):
    return subprocess.call([sys.executable, "-m", "pytest", "-q", "-rs", *args], cwd=ROOT, env=env)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    member = (sys.argv[2] if len(sys.argv) > 2 else "").lower()
    env = os.environ.copy()
    env.pop("REAL", None)
    if mode == "contract":
        if member not in MEMBER_STAGES:
            sys.exit(f"member must be one of {sorted(MEMBER_STAGES)}")
        own = os.path.join(ROOT, member, "tests")
        has_own = bool(glob.glob(os.path.join(own, "**", "test_*.py"), recursive=True))
        if env.get("STRICT") == "1" and not has_own:
            sys.exit(f"STRICT: {member}/tests has no test_*.py. Write your own unit tests (see {member}/TODO.md).")
        if member == "p1":
            args = ["tests/harness"] + ([own] if has_own else [])
        else:
            env["CONTRACT_STAGES"] = ",".join(MEMBER_STAGES[member])
            args = ["tests/contract"] + ([own] if has_own else [])
        sys.exit(pytest(args, env))
    if mode == "integration":
        if member not in MEMBER_STAGES and member != "all":
            sys.exit("MEMBER must be p1|p2|p3|p4")
        env["MEMBER"] = member
        sys.exit(pytest(["tests/integration"], env))
    if mode == "all":
        env["STRICT"] = "1"
        env["MEMBER"] = "all"
        env["CONTRACT_STAGES"] = ",".join(STAGES)
        own = [os.path.join(ROOT, m, "tests") for m in MEMBER_STAGES if os.path.isdir(os.path.join(ROOT, m, "tests"))]
        sys.exit(pytest(["tests/harness", "tests/contract", "tests/integration", *own], env))
    sys.exit(__doc__)


if __name__ == "__main__":
    main()
