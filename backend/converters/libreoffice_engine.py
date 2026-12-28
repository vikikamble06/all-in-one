"""LibreOffice Headless conversion engine with isolated per-job user profiles."""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, Any, Optional


def find_libreoffice_binary() -> Optional[str]:
    for name in ("soffice", "libreoffice"):
        found = shutil.which(name)
        if found:
            return found
    for candidate in (
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
        "/usr/bin/libreoffice",
        "/usr/bin/soffice",
    ):
        if os.path.exists(candidate):
            return candidate
    return None


def convert_with_libreoffice(
    input_path: Path,
    output_dir: Path,
    timeout: int = 180,
) -> Dict[str, Any]:
    """Convert DOC/DOCX/PPT/PPTX/XLS/XLSX to PDF using an isolated LibreOffice headless profile."""
    soffice = find_libreoffice_binary()
    if not soffice:
        return {"success": False, "engine": "libreoffice", "error": "LibreOffice binary is not installed."}

    output_dir.mkdir(parents=True, exist_ok=True)
    # Create an isolated temporary UserInstallation profile so concurrent conversions never collide
    with tempfile.TemporaryDirectory(prefix="lo_profile_") as profile_dir:
        profile_uri = Path(profile_dir).resolve().as_uri()
        cmd = [
            soffice,
            f"-env:UserInstallation={profile_uri}",
            "--headless",
            "--nologo",
            "--nodefault",
            "--norestore",
            "--nolockcheck",
            "--invisible",
            "--convert-to",
            "pdf",
            "--outdir",
            str(output_dir.resolve()),
            str(input_path.resolve()),
        ]
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                shell=False,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {"success": False, "engine": "libreoffice", "error": f"LibreOffice conversion timed out after {timeout}s."}
        except Exception as exc:
            return {"success": False, "engine": "libreoffice", "error": f"Failed to launch LibreOffice: {exc}"}

        expected_pdf = output_dir / f"{input_path.stem}.pdf"
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or f"Exit code {proc.returncode}").strip()[:400]
            return {"success": False, "engine": "libreoffice", "error": f"LibreOffice failed: {err}"}

        if not expected_pdf.exists() or expected_pdf.stat().st_size == 0:
            return {"success": False, "engine": "libreoffice", "error": "LibreOffice exited cleanly but did not produce an output PDF."}

        return {
            "success": True,
            "engine": "libreoffice",
            "output_path": expected_pdf,
            "warnings": [],
        }

