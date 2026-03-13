"""Classification result dataclass."""

from dataclasses import dataclass
from pathlib import Path


@dataclass
class ClassificationResult:
    """Result of a file classification."""
    file_path: Path
    category: str
    reason: str
