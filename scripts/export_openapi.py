"""Export the HTTP contract without loading any workbench data or web assets."""

import argparse
import json
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="write UTF-8 JSON to a file instead of stdout")
    args = parser.parse_args()

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from ap_workbench.server.app import create_app

    payload = json.dumps(create_app(offline=True).openapi(), ensure_ascii=False, indent=2) + "\n"
    if args.output is None:
        sys.stdout.buffer.write(payload.encode("utf-8"))
    else:
        args.output.write_bytes(payload.encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
