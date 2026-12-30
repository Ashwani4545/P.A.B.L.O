"""Resolve only explicitly approved desktop applications from trusted locations."""
import os
import shutil
from pathlib import Path

APP_MAPPINGS = {
    "notepad": (r"%SystemRoot%\System32\notepad.exe", "notepad.exe"),
    "calculator": (r"%SystemRoot%\System32\calc.exe", "calc.exe"),
    "chrome": (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe",
        "chrome.exe",
    ),
    "vlc": (
        r"C:\Program Files\VideoLAN\VLC\vlc.exe",
        r"C:\Program Files (x86)\VideoLAN\VLC\vlc.exe",
        "vlc.exe",
    ),
    "control panel": (r"%SystemRoot%\System32\control.exe", "control.exe"),
    "paint": (r"%SystemRoot%\System32\mspaint.exe", "mspaint.exe"),
    "vs code": (
        r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe",
        r"%ProgramFiles%\Microsoft VS Code\Code.exe",
        "code.exe",
    ),
    "postman": (
        r"%LOCALAPPDATA%\Postman\Postman.exe",
        r"%ProgramFiles%\Postman\Postman.exe",
        "Postman.exe",
    ),
}


def _expand_candidate(candidate, environment):
    expanded = candidate
    for key, value in environment.items():
        expanded = expanded.replace("%" + key + "%", value)
    if os.name == "nt":
        expanded = os.path.expandvars(expanded)
    else:
        expanded = expanded.replace(chr(92), os.sep)
    return expanded


def _trusted_executable(path, expected_name, environment):
    """Reject shell wrappers, name mismatches, and executables outside trusted roots."""
    try:
        resolved = Path(path).resolve(strict=True)
        if not resolved.is_file() or resolved.name.casefold() != expected_name.casefold():
            return None
        if os.name == "nt":
            if resolved.suffix.casefold() != ".exe":
                return None
            trusted_roots = [
                environment.get("SystemRoot", r"C:\Windows"),
                environment.get("ProgramFiles", r"C:\Program Files"),
                environment.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                environment.get("LOCALAPPDATA", ""),
            ]
            for root in trusted_roots:
                if not root:
                    continue
                try:
                    resolved_root = Path(root).resolve()
                    if os.path.commonpath(
                        [os.path.normcase(str(resolved)), os.path.normcase(str(resolved_root))]
                    ) == os.path.normcase(str(resolved_root)):
                        return str(resolved)
                except (OSError, ValueError):
                    continue
            return None
        if not os.access(str(resolved), os.X_OK):
            return None
        return str(resolved)
    except (OSError, RuntimeError, ValueError):
        return None


def resolve_app_command(app_title: str, which=shutil.which, environ=None):
    """Resolve an allowlisted app only from standard install or trusted PATH locations."""
    candidates = APP_MAPPINGS.get(app_title.lower().strip())
    if not candidates:
        return None
    environment = os.environ if environ is None else environ

    for candidate in candidates:
        expanded = _expand_candidate(candidate, environment)
        if os.path.isabs(expanded):
            resolved = _trusted_executable(expanded, os.path.basename(expanded), environment)
            if resolved:
                return resolved
            continue
        located = which(candidate)
        if located:
            resolved = _trusted_executable(located, candidate, environment)
            if resolved:
                return resolved
    return None
