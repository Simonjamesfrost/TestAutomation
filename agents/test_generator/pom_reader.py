"""
Reads generated or existing Java POM files and extracts public method signatures
to give the test generator accurate context on what actions are available.

Uses regex rather than a full Java parser — sufficient for the POM pattern
where all public methods are at the top level of the class.
"""

from __future__ import annotations

import re
from pathlib import Path

from .schema import PomMethod, PomSummary

_PUBLIC_METHOD_RE = re.compile(
    r"public\s+"
    r"(?!class\b|interface\b|enum\b)"  # exclude class/interface/enum declarations
    r"(\w[\w<>, \[\]]*?)\s+"           # return type
    r"(\w+)\s*"                        # method name
    r"\(([^)]*)\)",                    # parameters
)

_PACKAGE_RE = re.compile(r"^\s*package\s+([\w.]+)\s*;", re.MULTILINE)
_CLASS_RE = re.compile(r"public\s+class\s+(\w+)")


def _parse_pom_file(path: Path) -> PomSummary | None:
    code = path.read_text(encoding="utf-8")

    class_match = _CLASS_RE.search(code)
    if not class_match:
        return None
    class_name = class_match.group(1)

    package_match = _PACKAGE_RE.search(code)
    package = package_match.group(1) if package_match else "com.yourcompany.pages"

    methods = []
    for m in _PUBLIC_METHOD_RE.finditer(code):
        return_type = m.group(1).strip()
        method_name = m.group(2).strip()
        params = m.group(3).strip()

        # Skip constructor (same name as class)
        if method_name == class_name:
            continue

        methods.append(
            PomMethod(
                name=method_name,
                signature=f"{return_type} {method_name}({params})",
            )
        )

    return PomSummary(class_name=class_name, package=package, methods=methods)


def load_pom_summaries(
    pom_dirs: list[str],
    filter_classes: list[str] | None = None,
) -> list[PomSummary]:
    """
    Load POM summaries from one or more directories.

    Args:
        pom_dirs: Directories to search for .java files.
        filter_classes: If given, only load POMs whose class name is in this list.
    """
    summaries = []
    for dir_path in pom_dirs:
        for java_file in Path(dir_path).rglob("*.java"):
            summary = _parse_pom_file(java_file)
            if summary is None:
                continue
            if filter_classes and summary.class_name not in filter_classes:
                continue
            summaries.append(summary)
    return summaries


def build_pom_prompt_block(summaries: list[PomSummary]) -> str:
    """Format all POM summaries into a readable block for the LLM prompt."""
    if not summaries:
        return "No POM classes available yet. Add // TODO: needs POM comments."
    return "\n\n".join(s.to_prompt_block() for s in summaries)
