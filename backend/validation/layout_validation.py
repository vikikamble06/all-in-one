"""Combined post-conversion validation report generator."""

from pathlib import Path
from typing import Any, Dict

from validation.text_comparison import compare_document_text


def build_validation_report(source_path: Path, output_path: Path) -> Dict[str, Any]:
    text_cmp = compare_document_text(source_path, output_path)
    warnings = []
    cov = text_cmp.get("text_coverage_percent")
    if cov is not None and cov < 80.0:
        warnings.append(
            f"Text retention estimate is {cov}%. Verify output visually in the preview window before downloading."
        )
    return {
        "text_comparison": text_cmp,
        "warnings": warnings,
    }

