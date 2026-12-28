"""High-fidelity Excel (XLS/XLSX) -> PDF converter using native rendering engines only."""

from pathlib import Path
from typing import Any, Callable, Dict, Optional

from converters.office_converter import convert_office_to_pdf

ProgressFn = Optional[Callable[[int, str], None]]


def convert_excel_to_pdf(
    input_path: Path,
    output_dir: Path,
    options: Optional[Dict[str, Any]] = None,
    progress: ProgressFn = None,
) -> Dict[str, Any]:
    if input_path.suffix.lower() not in (".xls", ".xlsx"):
        raise ValueError(f"Unsupported Excel extension: '{input_path.suffix}'. Allowed: .xls, .xlsx")
    return convert_office_to_pdf(input_path, output_dir, kind="excel", options=options, progress=progress)

