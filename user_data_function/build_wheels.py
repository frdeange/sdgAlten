"""Build .whl files for all custom local packages.

Run from the workspace root:
    python build_wheels.py

Output:
    dist/excel-1.0.0-py3-none-any.whl
    dist/validators-1.0.0-py3-none-any.whl
    dist/onelake-1.0.0-py3-none-any.whl

Upload these .whl files via Fabric Library Management before publishing.
"""

import subprocess
import sys
from pathlib import Path

PACKAGES = ["excel", "validators", "onelake"]
DIST_DIR = Path("dist")


def main():
    DIST_DIR.mkdir(exist_ok=True)
    for pkg in PACKAGES:
        print(f"\n--- Building {pkg} ---")
        subprocess.check_call(
            [
                sys.executable, "-m", "pip", "wheel",
                f"./{pkg}",
                "--no-deps",
                "--wheel-dir", str(DIST_DIR),
            ]
        )
    print(f"\nDone. Wheel files are in {DIST_DIR.resolve()}/")
    for whl in sorted(DIST_DIR.glob("*.whl")):
        print(f"  {whl.name}")


if __name__ == "__main__":
    main()
