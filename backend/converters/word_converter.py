"""High-fidelity Word (DOC/DOCX) -> PDF converter using native rendering engines only."""

from pathlib import Path
from typing import Any, Callable, Dict, Optional

from converters.office_converter import convert_office_to_pdf

ProgressFn = Optional[Callable[[int, str], None]]


def convert_word_to_pdf(
    input_path: Path,
    output_dir: Path,
    options: Optional[Dict[str, Any]] = None,
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    if input_path.suffix.lower() not in (".doc", ".docx"):
        raise ValueError(f"Unsupported Word extension: '{input_path.suffix}'. Allowed: .doc, .docx")
    return convert_office_to_pdf(input_path, output_dir, kind="word", options=options, progress=progress)

