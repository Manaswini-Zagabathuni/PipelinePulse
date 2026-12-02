"""Download the real UCI Online Retail II dataset from the official source.

Fetches the official .zip, extracts ``online_retail_II.xlsx`` into ``data/raw/``.
It never overwrites an existing file without ``--force``, embeds no credentials,
and fails with a clear message (including manual-download instructions) if the
official source is unavailable.
"""

from __future__ import annotations

import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from pipelinepulse.online_retail import (
    ARCHIVE_FILENAME,
    CITATION,
    DOWNLOAD_URL,
    LICENSE,
    OFFICIAL_URL,
)

RAW_DIR = Path("data/raw")
_CHUNK = 1 << 20  # 1 MiB


def download(force: bool = False) -> Path:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    target = RAW_DIR / ARCHIVE_FILENAME
    if target.exists() and not force:
        size_mb = target.stat().st_size / 1e6
        print(f"{target} already exists ({size_mb:.1f} MB). Use --force to re-download.")
        return target

    zip_path = RAW_DIR / "online_retail_ii.zip"
    print(f"Downloading from official source: {DOWNLOAD_URL}")
    try:
        with urllib.request.urlopen(DOWNLOAD_URL, timeout=120) as response:
            total = int(response.headers.get("Content-Length", 0))
            downloaded = 0
            with zip_path.open("wb") as out:
                while True:
                    chunk = response.read(_CHUNK)
                    if not chunk:
                        break
                    out.write(chunk)
                    downloaded += len(chunk)
                    if total:
                        print(f"\r  {downloaded / 1e6:6.1f} / {total / 1e6:.1f} MB", end="")
            print()
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SystemExit(
            f"Download failed from the official source ({DOWNLOAD_URL}): {exc}\n"
            f"Manual download: open {OFFICIAL_URL}, download the dataset, and place "
            f"'{ARCHIVE_FILENAME}' into {RAW_DIR}/."
        ) from exc

    try:
        with zipfile.ZipFile(zip_path) as archive:
            member = next((n for n in archive.namelist() if n.lower().endswith(".xlsx")), None)
            if member is None:
                raise SystemExit(
                    f"Downloaded archive did not contain an .xlsx: {archive.namelist()}"
                )
            with archive.open(member) as src, target.open("wb") as dst:
                dst.write(src.read())
    finally:
        zip_path.unlink(missing_ok=True)

    print(f"Saved {target} ({target.stat().st_size / 1e6:.1f} MB)")
    print(f"License: {LICENSE}")
    print(f"Please cite: {CITATION}")
    return target


def main() -> None:
    download(force="--force" in sys.argv[1:])


if __name__ == "__main__":
    main()
