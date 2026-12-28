"""High-fidelity PowerPoint (PPT/PPTX) -> PDF converter using native rendering engines only."""

from pathlib import Path
from typing import Any, Callable, Dict, Optional

from converters.office_converter import convert_office_to_pdf

ProgressFn = Optional[Callable[[int, str], None]]


def convert_powerpoint_to_pdf(
    input_path: Path,
    output_dir: Path,
    options: Optional[Dict[str, Any]] = None,
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    if input_path.suffix.lower() not in (".ppt", ".pptx"):
        raise ValueError(f"Unsupported PowerPoint extension: '{input_path.suffix}'. Allowed: .ppt, .pptx")
    return convert_office_to_pdf(input_path, output_dir, kind="powerpoint", options=options, progress=progress)

