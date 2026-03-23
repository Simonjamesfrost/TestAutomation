"""
Diffs generated POM files against the existing selenium_project source tree.

Status values:
    NEW       — class doesn't exist yet in selenium_project
    MODIFIED  — class exists but generated content differs
    UNCHANGED — identical to what's already committed

The diff summary is written to output/pom_diff_manifest.json so engineers
can review what will change before copying files into selenium_project.
"""

from __future__ import annotations

import difflib
import json
from dataclasses import dataclass, asdict
from enum import Enum
from pathlib import Path

from utils.logger import get_logger

logger = get_logger(__name__)


class DiffStatus(str, Enum):
    NEW = "NEW"
    MODIFIED = "MODIFIED"
    UNCHANGED = "UNCHANGED"


@dataclass
class PomDiffResult:
    class_name: str
    filename: str
    status: DiffStatus
    existing_path: str | None
    output_path: str
    unified_diff: str | None  # Only populated for MODIFIED


def diff_against_existing(
    class_name: str,
    generated_code: str,
    output_path: str,
    selenium_src_root: str,
) -> PomDiffResult:
    """
    Compare generated_code against the existing file (if any) found by
    searching selenium_src_root recursively for {class_name}.java.
    """
    filename = f"{class_name}.java"

    # Search for existing file anywhere under selenium_src_root
    existing_files = list(Path(selenium_src_root).rglob(filename))
    existing_path = str(existing_files[0]) if existing_files else None

    if not existing_path:
        logger.info(f"{filename}: NEW")
        return PomDiffResult(
            class_name=class_name,
            filename=filename,
            status=DiffStatus.NEW,
            existing_path=None,
            output_path=output_path,
            unified_diff=None,
        )

    existing_code = Path(existing_path).read_text()

    if existing_code.strip() == generated_code.strip():
        logger.info(f"{filename}: UNCHANGED")
        return PomDiffResult(
            class_name=class_name,
            filename=filename,
            status=DiffStatus.UNCHANGED,
            existing_path=existing_path,
            output_path=output_path,
            unified_diff=None,
        )

    unified = "".join(
        difflib.unified_diff(
            existing_code.splitlines(keepends=True),
            generated_code.splitlines(keepends=True),
            fromfile=f"existing/{filename}",
            tofile=f"generated/{filename}",
            n=3,
        )
    )
    logger.info(f"{filename}: MODIFIED")
    return PomDiffResult(
        class_name=class_name,
        filename=filename,
        status=DiffStatus.MODIFIED,
        existing_path=existing_path,
        output_path=output_path,
        unified_diff=unified,
    )


def write_manifest(results: list[PomDiffResult], manifest_path: str) -> None:
    data = {
        "summary": {
            "new": sum(1 for r in results if r.status == DiffStatus.NEW),
            "modified": sum(1 for r in results if r.status == DiffStatus.MODIFIED),
            "unchanged": sum(1 for r in results if r.status == DiffStatus.UNCHANGED),
        },
        "files": [asdict(r) for r in results],
    }
    Path(manifest_path).parent.mkdir(parents=True, exist_ok=True)
    with open(manifest_path, "w") as f:
        json.dump(data, f, indent=2)
    logger.info(
        f"Manifest written to {manifest_path} — "
        f"{data['summary']['new']} new, "
        f"{data['summary']['modified']} modified, "
        f"{data['summary']['unchanged']} unchanged"
    )
