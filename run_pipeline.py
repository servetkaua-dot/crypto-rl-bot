from __future__ import annotations

import subprocess

STEPS = [
    ["python", "live_signal.py"],
    ["python", "execute_signal.py"],
]

def main():
    for step in STEPS:
        print("RUN:", " ".join(step))
        result = subprocess.run(step)
        if result.returncode != 0:
            raise SystemExit(result.returncode)

if __name__ == "__main__":
    main()
