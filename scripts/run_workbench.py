"""Run the console entry point directly from a source checkout."""

import sys
from pathlib import Path


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from ap_workbench.cli.main import main

    raise SystemExit(main())
