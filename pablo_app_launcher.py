"""Safe discovery of explicitly approved desktop applications."""
import os
import shutil

# Application names are allowlisted. Paths are standard install locations,
# environment-expanded at runtime, or executable names resolved through PATH.
APP_MAPPINGS = {
    "notepad": ("notepad.exe",),
    "calculator": ("calc.exe",),
    "chrome": (
        "chrome.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe",
    ),
    "vlc": (
        "vlc.exe",
        r"C:\Program Files\VideoLAN\VLC\vlc.exe",
        r"C:\Program Files (x86)\VideoLAN\VLC\vlc.exe",
    ),
    "command prompt": ("cmd.exe",),
    "control panel": ("control.exe",),
    "paint": ("mspaint.exe",),
    "vs code": (
        "code.exe",
        r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe",
        r"%ProgramFiles%\Microsoft VS Code\Code.exe",
    ),
    "postman": (
        "Postman.exe",
        r"%LOCALAPPDATA%\Postman\Postman.exe",
        r"%ProgramFiles%\Postman\Postman.exe",
    ),
}


def resolve_app_command(app_title: str, which=shutil.which, environ=None):
    """Resolve an approved app via PATH or standard Windows install locations."""
    candidates = APP_MAPPINGS.get(app_title.lower().strip())
    if not candidates:
        return None

    environment = os.environ if environ is None else environ
    for candidate in candidates:
        expanded = os.path.expandvars(candidate)
        if environ is not None:
            for key, value in environment.items():
                expanded = expanded.replace("%" + key + "%", value)
        if os.name != "nt":
            expanded = expanded.replace(chr(92), os.sep)
        if os.path.isabs(expanded) and os.path.isfile(expanded):
            return expanded
        located = which(candidate)
        if located:
            return located
    return None
