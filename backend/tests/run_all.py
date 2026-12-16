"""Run every backend check script; exit non-zero if any fails.

The checks use an in-memory SQLite database, fakeredis and stubbed AI/web providers,
so they need no services or API keys. Run from the backend folder:

    python tests/run_all.py
"""

import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
failed = []
for script in sorted(Path(__file__).parent.glob("check_*.py")):
    print(f"\n=== {script.name}", flush=True)
    result = subprocess.run([sys.executable, str(script)], cwd=BACKEND)
    if result.returncode != 0:
        failed.append(script.name)

print("\nFAILED: " + ", ".join(failed) if failed else "\nAll check scripts passed.")
sys.exit(1 if failed else 0)
