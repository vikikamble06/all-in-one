"""Font detection and availability checker for Office-to-PDF conversion."""

import os
import platform
import re
import subprocess
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Dict, List, Set

# Generic/built-in theme placeholders that resolve dynamically in Office/LibreOffice
IGNORED_FONT_TOKENS = {
    "+mj-lt", "+mn-lt", "+mj-ea", "+mn-ea", "+mj-cs", "+mn-cs",
    "minor", "major", "", "none",
}


def _normalize_font_name(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").strip().lower())


def list_installed_fonts() -> Set[str]:
    """Return normalized names of installed system fonts (Windows & Linux/Docker)."""
    installed: Set[str] = set()

    # Linux / Docker via fontconfig
    if platform.system() != "Windows":
        try:
            proc = subprocess.run(
                ["fc-list", ":", "family"],
                capture_output=True, text=True, timeout=10, shell=False, check=False,
            )
            if proc.returncode == 0:
                for line in proc.stdout.splitlines():
                    for fam in line.split(","):
                        n = _normalize_font_name(fam)
                        if n:
                            installed.add(n)
        except Exception:
            pass
        return installed

    # Windows Registry font list + C:\Windows\Fonts filename stems
    try:
        import winreg
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts") as key:
                    count = winreg.QueryInfoKey(key)[1]
                    for i in range(count):
                        name, _, _ = winreg.EnumValue(key, i)
                        # Strip trailing "(TrueType)", "(OpenType)", weight suffixes
                        clean = re.sub(r"\s*\(.*?\)\s*$", "", name)
                        for part in clean.split("&"):
                            base = _normalize_font_name(part)
                            if base:
                                installed.add(base)
                                # Also index base family without Bold/Italic/Regular
                                stripped = re.sub(r"\b(bold|italic|regular|light|medium|semibold|black|condensed|narrow)\b", "", base)
                                stripped = _normalize_font_name(stripped)
                                if stripped:
                                    installed.add(stripped)
            except OSError:
                continue
    except Exception:
        pass

    fonts_dir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    if fonts_dir.exists():
        for p in fonts_dir.iterdir():
            if p.suffix.lower() in (".ttf", ".otf", ".ttc"):
                installed.add(_normalize_font_name(p.stem))
    return installed


def extract_document_fonts(input_path: Path) -> List[str]:
    """Extract font families declared inside DOCX/PPTX/XLSX OOXML archives without modifying the file."""
    ext = input_path.suffix.lower()
    if ext not in (".docx", ".pptx", ".xlsx"):
        return []

    found: Set[str] = set()
    try:
        with zipfile.ZipFile(input_path, "r") as zf:
            names = zf.namelist()
            targets = []
            if ext == ".docx":
                targets = [n for n in names if n in ("word/fontTable.xml", "word/styles.xml") or n.startswith("word/theme/")]
            elif ext == ".pptx":
                targets = [n for n in names if n.startswith("ppt/slides/") or n.startswith("ppt/theme/") or n.startswith("ppt/slideLayouts/")]
            elif ext == ".xlsx":
                targets = [n for n in names if n in ("xl/styles.xml",) or n.startswith("xl/theme/")]

            for entry in targets[:60]:
                try:
                    raw = zf.read(entry)
                    root = ET.fromstring(raw)
                except Exception:
                    continue
                for elem in root.iter():
                    tag = elem.tag.split("}")[-1]
                    if tag in ("font", "latin", "ea", "cs", "rFonts"):
                        for attr_key, attr_val in elem.attrib.items():
                            ak = attr_key.split("}")[-1]
                            if ak in ("name", "typeface", "ascii", "hAnsi", "cs", "eastAsia"):
                                val = (attr_val or "").strip()
                                if val and _normalize_font_name(val) not in IGNORED_FONT_TOKENS:
                                    found.add(val)
    except Exception:
        return []

    return sorted(found)


def check_document_fonts(input_path: Path) -> Dict[str, List[str]]:
    """Compare document fonts against installed system fonts and return found & missing lists."""
    declared = extract_document_fonts(input_path)
    if not declared:
        return {"declared_fonts": [], "available_fonts": [], "missing_fonts": []}

    installed = list_installed_fonts()
    available: List[str] = []
    missing: List[str] = []
    for font in declared:
        norm = _normalize_font_name(font)
        # Check exact match or substring family match (e.g., "calibri" inside "calibri light")
        if norm in installed or any(norm == inst or inst.startswith(norm + " ") for inst in installed):
            available.append(font)
        else:
            missing.append(font)

    return {
        "declared_fonts": declared,
        "available_fonts": available,
        "missing_fonts": missing,
    }

