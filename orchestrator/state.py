"""
Pipeline state schema — the single object that flows through every node
in the LangGraph pipeline.
"""

from __future__ import annotations

from typing import TypedDict, Optional


class PipelineState(TypedDict):
    # Input config
    sut_profile: str             # Path to SUT YAML profile
    specs_dir: str               # Path to user stories directory
    package_pages: str           # Java package for POMs
    package_tests: str           # Java package for test classes
    pom_dirs: list[str]          # Directories to search for existing POMs

    # Intermediate artefact paths (populated by agents as pipeline runs)
    crawl_map_path: Optional[str]
    pom_output_dir: str
    test_output_dir: str

    # Human review gates
    poms_approved: bool          # Set to True by human after reviewing output/page_objects/
    tests_approved: bool         # Set to True by human after reviewing output/test_cases/

    # Status tracking
    current_step: str
    errors: list[str]
    completed_steps: list[str]
