"""Unified PDF reconstruction orchestrator routing to PDF-to-Word, PDF-to-Excel, or PDF-to-PowerPoint."""

from pathlib import Path
from typing import Any, Callable, Dict, Optional

from converters.pdf_to_excel import convert_pdf_to_excel
from converters.pdf_to_powerpoint import convert_pdf_to_powerpoint
from converters.pdf_to_word import convert_pdf_to_word

ProgressFn = Optional[Callable[[int, str], None]]


def reconstruct_pdf_to(
    target: str,  # "word" | "excel" | "powerpoint"
    input_path: Path,
    output_dir: Path,
    options: Optional[Dict[str, Any]] = None,
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    if target == "word":
        return convert_pdf_to_word(input_path, output_dir, options=options, progress=progress)
    if target == "excel":
        return convert_pdf_to_excel(input_path, output_dir, options=options, progress=progress)
    if target == "powerpoint":
        return convert_pdf_to_powerpoint(input_path, output_dir, options=options, progress=progress)
    raise ValueError(f"Unsupported reconstruction target: '{target}'")

