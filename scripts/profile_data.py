"""Profile the real UCI Online Retail II source file (read-only).

Validates the file and its columns, then prints quality measurements as JSON.
It does not modify the source and does not load rows into PipelinePulse.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from pipelinepulse.online_retail import (
    ARCHIVE_FILENAME,
    SourceValidationError,
    profile_xlsx,
    xlsx_sheet_names,
)

DEFAULT_PATH = Path("data/raw") / ARCHIVE_FILENAME


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PATH
    try:
        sheets = xlsx_sheet_names(path)
        print(f"Profiling {path} (sheets: {sheets})")
        result = profile_xlsx(path)
    except SourceValidationError as exc:
        raise SystemExit(f"Source validation failed: {exc}") from exc
    except FileNotFoundError as exc:
        raise SystemExit(f"Source file not found: {path}. Run 'make data-download' first.") from exc
    print(json.dumps(result.to_dict(), indent=2, default=str))


if __name__ == "__main__":
    main()
