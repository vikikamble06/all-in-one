"""Optional licensed Windows Microsoft Office native PDF export engine (PowerPoint, Word, Excel).

Runs inside an isolated subprocess with strict timeout so COM dialogs or crashes can never hang the FastAPI server.
"""

import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional


def _check_progid(progid: str) -> bool:
    if platform.system() != "Windows":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, progid):
            return True
    except Exception:
        return False


def detect_ms_office_apps() -> Dict[str, bool]:
    if platform.system() != "Windows":
        return {"word": False, "powerpoint": False, "excel": False}
    try:
        import win32com.client  # noqa: F401
    except ImportError:
        return {"word": False, "powerpoint": False, "excel": False}
    return {
        "word": _check_progid("Word.Application"),
        "powerpoint": _check_progid("PowerPoint.Application"),
        "excel": _check_progid("Excel.Application"),
    }


_WORKER_SCRIPT = r"""
import json, os, sys
from pathlib import Path

payload = json.loads(sys.argv[1])
kind = payload["kind"]
in_path = str(Path(payload["input_path"]).resolve())
out_path = str(Path(payload["output_path"]).resolve())
sheets = payload.get("sheets") or []
orientation = payload.get("orientation")

import pythoncom
import win32com.client

pythoncom.CoInitialize()
app = None
doc = None
try:
    if kind == "word":
        app = win32com.client.DispatchEx("Word.Application")
        app.Visible = False
        app.DisplayAlerts = 0  # wdAlertsNone
        # Open ReadOnly, do not update links, no dialogs
        doc = app.Documents.Open(
            FileName=in_path,
            ConfirmConversions=False,
            ReadOnly=True,
            AddToRecentFiles=False,
            Revert=False,
            Visible=False,
            OpenAndRepair=False,
        )
        # ExportAsFixedFormat preserves exact Word pagination, fonts, margins, headers/footers, hyperlinks, bookmarks
        # wdExportFormatPDF = 17, wdExportOptimizeForPrint = 0
        doc.ExportAsFixedFormat(
            OutputFileName=out_path,
            ExportFormat=17,
            OpenAfterExport=False,
            OptimizeFor=0,
            Range=0,
            Item=0,
            IncludeDocProps=True,
            KeepIRM=True,
            CreateBookmarks=1,
            DocStructureTags=True,
            BitmapMissingFonts=True,
            UseISO19005_1=False,
        )
        doc.Close(SaveChanges=False)
        doc = None

    elif kind == "powerpoint":
        app = win32com.client.DispatchEx("PowerPoint.Application")
        # PowerPoint cannot hide completely in some Office versions; WithWindow=False exports cleanly without UI popup
        doc = app.Presentations.Open(
            FileName=in_path,
            ReadOnly=-1,     # msoTrue
            Untitled=0,      # msoFalse
            WithWindow=0,    # msoFalse
        )
        # ppSaveAsPDF = 32 -> preserves exact slide size, fonts, charts, SmartArt, shapes, colors, backgrounds
        doc.SaveAs(out_path, 32)
        doc.Close()
        doc = None

    elif kind == "excel":
        app = win32com.client.DispatchEx("Excel.Application")
        app.Visible = False
        app.DisplayAlerts = False
        app.ScreenUpdating = False
        app.AskToUpdateLinks = False
        doc = app.Workbooks.Open(
            Filename=in_path,
            UpdateLinks=0,
            ReadOnly=True,
            IgnoreReadOnlyRecommended=True,
            AddToMru=False,
        )
        # Respect workbook print areas & page setup unless user explicitly overrides orientation
        if orientation in ("portrait", "landscape"):
            xl_orient = 1 if orientation == "portrait" else 2
            for ws in doc.Worksheets:
                try:
                    ws.PageSetup.Orientation = xl_orient
                except Exception:
                    pass
        if sheets:
            # Export only selected worksheets while keeping original sheet settings
            valid_names = [s.Name for s in doc.Worksheets]
            chosen = [s for s in sheets if s in valid_names]
            if not chosen:
                raise RuntimeError(f"Requested worksheets not found. Available: {', '.join(valid_names)}")
            doc.Worksheets(chosen).Select()
            app.ActiveSheet.ExportAsFixedFormat(Type=0, Filename=out_path, Quality=0, IncludeDocProperties=True, IgnorePrintAreas=False, OpenAfterPublish=False)
        else:
            # xlTypePDF = 0, xlQualityStandard = 0, IgnorePrintAreas=False preserves exact Excel print areas & breaks
            doc.ExportAsFixedFormat(
                Type=0,
                Filename=out_path,
                Quality=0,
                IncludeDocProperties=True,
                IgnorePrintAreas=False,
                OpenAfterPublish=False,
            )
        doc.Close(SaveChanges=False)
        doc = None
    else:
        raise ValueError(f"Unsupported Office kind: {kind}")

    print(json.dumps({"ok": True}))
finally:
    if doc is not None:
        try:
            doc.Close(SaveChanges=False)
        except Exception:
            pass
    if app is not None:
        try:
            app.Quit()
        except Exception:
            pass
    pythoncom.CoUninitialize()
"""


def convert_with_ms_office(
    kind: str,  # "word" | "powerpoint" | "excel"
    input_path: Path,
    output_path: Path,
    options: Optional[Dict[str, Any]] = None,
    timeout: int = 180,
) -> Dict[str, Any]:
    """Run licensed native Microsoft Office PDF export in an isolated subprocess."""
    opts = options or {}
    sheets_raw = opts.get("sheets")
    if isinstance(sheets_raw, str):
        sheets = [s.strip() for s in sheets_raw.split(",") if s.strip()]
    elif isinstance(sheets_raw, list):
        sheets = [str(s).strip() for s in sheets_raw if str(s).strip()]
    else:
        sheets = []

    payload = {
        "kind": kind,
        "input_path": str(input_path.resolve()),
        "output_path": str(output_path.resolve()),
        "sheets": sheets,
        "orientation": opts.get("orientation"),
    }

    try:
        proc = subprocess.run(
            [sys.executable, "-c", _WORKER_SCRIPT, json.dumps(payload)],
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"success": False, "engine": f"microsoft_{kind}", "error": f"Microsoft {kind.title()} export timed out after {timeout}s."}
    except Exception as exc:
        return {"success": False, "engine": f"microsoft_{kind}", "error": f"Failed to run Microsoft {kind.title()} exporter: {exc}"}

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or f"Exit code {proc.returncode}").strip()[:400]
        return {"success": False, "engine": f"microsoft_{kind}", "error": f"Microsoft {kind.title()} export failed: {err}"}

    if not output_path.exists() or output_path.stat().st_size == 0:
        return {"success": False, "engine": f"microsoft_{kind}", "error": f"Microsoft {kind.title()} did not produce an output PDF."}

    return {
        "success": True,
        "engine": f"microsoft_{kind}",
        "output_path": output_path,
        "warnings": [],
    }

