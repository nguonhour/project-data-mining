"""Acquire UCI Online Retail II and register it as an immutable raw snapshot."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import tempfile
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from inspect_workbook import inspect_workbook, sha256_file

DATASET_NAME = "UCI Online Retail II"
SOURCE_URL = "https://archive.ics.uci.edu/dataset/502/online+retail+ii"
DOWNLOAD_URL = "https://archive.ics.uci.edu/static/public/502/online%2Bretail%2Bii.zip"
DOI = "10.24432/C5CG6D"
LICENSE = "Creative Commons Attribution 4.0 International (CC BY 4.0)"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
ORIGINAL_FILENAME = "online_retail_II.xlsx"


def _copy_and_hash(source: Path, destination: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with source.open("rb") as input_stream, destination.open("xb") as output_stream:
        for block in iter(lambda: input_stream.read(1024 * 1024), b""):
            digest.update(block)
            output_stream.write(block)
            size += len(block)
    return digest.hexdigest(), size


def _download_official_workbook() -> tuple[tempfile.TemporaryDirectory[str], Path]:
    temporary = tempfile.TemporaryDirectory(prefix="retailinsight-uci-")
    root = Path(temporary.name)
    archive_path = root / "online_retail_ii.zip"
    request = urllib.request.Request(
        DOWNLOAD_URL,
        headers={"User-Agent": "RetailInsight dataset acquisition/1.0"},
    )
    with urllib.request.urlopen(request, timeout=120) as response, archive_path.open("wb") as output:
        shutil.copyfileobj(response, output)

    with zipfile.ZipFile(archive_path) as archive:
        matches = [
            member
            for member in archive.infolist()
            if not member.is_dir() and Path(member.filename).name.lower() == ORIGINAL_FILENAME.lower()
        ]
        if len(matches) != 1:
            raise ValueError(
                f"Expected one {ORIGINAL_FILENAME} in the official UCI archive; found {len(matches)}"
            )
        workbook_path = root / ORIGINAL_FILENAME
        with archive.open(matches[0]) as input_stream, workbook_path.open("xb") as output_stream:
            shutil.copyfileobj(input_stream, output_stream)
    return temporary, workbook_path


def acquire(workbook_path: Path, data_root: Path) -> tuple[Path, dict[str, Any], bool]:
    """Register workbook bytes under their content hash; never overwrite a snapshot."""
    source = workbook_path.expanduser().resolve(strict=True)
    if source.suffix.lower() != ".xlsx":
        raise ValueError(f"Expected an .xlsx workbook, received: {source.name}")

    data_root = data_root.expanduser().resolve()
    data_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="retailinsight-snapshot-") as staging_name:
        staged_workbook = Path(staging_name) / ORIGINAL_FILENAME
        digest, size = _copy_and_hash(source, staged_workbook)
        snapshot_dir = data_root / digest
        final_workbook = snapshot_dir / ORIGINAL_FILENAME
        manifest_path = snapshot_dir / "source_manifest.json"

        if snapshot_dir.exists():
            if not final_workbook.is_file():
                raise FileExistsError(
                    f"Snapshot directory exists without its immutable workbook: {snapshot_dir}"
                )
            if sha256_file(final_workbook) != digest:
                raise FileExistsError(
                    f"Existing snapshot content does not match its directory ID: {snapshot_dir}"
                )
            if not manifest_path.is_file():
                raise FileExistsError(
                    f"Existing snapshot has no manifest; refusing to rewrite it: {snapshot_dir}"
                )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if manifest.get("snapshot_id") != digest or manifest.get("sha256") != digest:
                raise FileExistsError(f"Existing manifest conflicts with snapshot ID: {manifest_path}")
            if manifest.get("file_size_bytes") != size:
                raise FileExistsError(f"Existing manifest size conflicts with workbook: {manifest_path}")
            return snapshot_dir, manifest, False

        sheet_details = inspect_workbook(staged_workbook)
        manifest: dict[str, Any] = {
            "dataset_name": DATASET_NAME,
            "source_url": SOURCE_URL,
            "download_url": DOWNLOAD_URL,
            "doi": DOI,
            "license": LICENSE,
            "license_url": LICENSE_URL,
            "acquisition_timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "original_filename": ORIGINAL_FILENAME,
            "file_size_bytes": size,
            "sha256": digest,
            "snapshot_id": digest,
            **sheet_details,
        }

        snapshot_dir.mkdir()
        try:
            final_workbook.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(staged_workbook, final_workbook)
            if sha256_file(final_workbook) != digest:
                raise IOError("Post-copy checksum mismatch; refusing to publish manifest")
            manifest_tmp = snapshot_dir / ".source_manifest.json.tmp"
            manifest_tmp.write_text(
                json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            manifest_tmp.replace(manifest_path)
        except Exception:
            # Leave any workbook that was successfully placed intact; never delete source bytes.
            raise
        return snapshot_dir, manifest, True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--workbook", type=Path, help="Register an existing original .xlsx file")
    source.add_argument(
        "--download", action="store_true", help="Download the official UCI ZIP and extract its workbook"
    )
    parser.add_argument("--data-root", type=Path, default=Path("data/raw"))
    args = parser.parse_args()

    temporary: tempfile.TemporaryDirectory[str] | None = None
    try:
        if args.workbook:
            workbook_path = args.workbook
        else:
            temporary, workbook_path = _download_official_workbook()
        snapshot_dir, manifest, created = acquire(workbook_path, args.data_root)
        print(json.dumps({"created": created, "snapshot_dir": str(snapshot_dir), **manifest}, indent=2, ensure_ascii=False))
    finally:
        if temporary is not None:
            temporary.cleanup()


if __name__ == "__main__":
    main()
