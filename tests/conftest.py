import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# Tests are offline and deterministic: never read .env, never inherit REAL from the shell.
os.environ.pop("REAL", None)
