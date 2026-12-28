import os
import subprocess
import shutil
import logging
import sys
import asyncio
from fuzzywuzzy import process
from pablo_security import (
    desktop_control_enabled,
    desktop_control_block_message,
    destructive_file_actions_enabled,
    destructive_action_block_message,
    user_content_directories,
    safe_to_open_file,
)

try:
    from livekit.agents import function_tool
except ImportError:
    def function_tool(func):
        return func

try:
    import win32gui
    import win32con
except ImportError:
    win32gui = None
    win32con = None

try:
    import pygetwindow as gw
except ImportError:
    gw = None

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Application discovery uses PATH and standard Windows install locations.
# No developer-specific user profile paths are hard-coded.
APP_MAPPINGS = {
    "notepad": ("notepad.exe",),
    "calculator": ("calc.exe",),
    "chrome": (
        "chrome.exe",
        r"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
        r"C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe",
        r"%LOCALAPPDATA%\\Google\\Chrome\\Application\\chrome.exe",
    ),
    "vlc": (
        "vlc.exe",
        r"C:\\Program Files\\VideoLAN\\VLC\\vlc.exe",
        r"C:\\Program Files (x86)\\VideoLAN\\VLC\\vlc.exe",
    ),
    "command prompt": ("cmd.exe",),
    "control panel": ("control.exe",),
    "paint": ("mspaint.exe",),
    "vs code": (
        "code.cmd",
        "code.exe",
        r"%LOCALAPPDATA%\\Programs\\Microsoft VS Code\\Code.exe",
        r"%ProgramFiles%\\Microsoft VS Code\\Code.exe",
    ),
    "postman": (
        "Postman.exe",
        r"%LOCALAPPDATA%\\Postman\\Postman.exe",
        r"%ProgramFiles%\\Postman\\Postman.exe",
    ),
}


def resolve_app_command(app_title: str):
    """Resolve an approved application without shell parsing or user-specific paths."""
    candidates = APP_MAPPINGS.get(app_title.lower().strip())
    if not candidates:
        return None

    for candidate in candidates:
        expanded = os.path.expandvars(candidate)
        if os.path.isabs(expanded) and os.path.isfile(expanded):
            return expanded
        located = shutil.which(candidate)
        if located:
            return located
    return None



async def focus_window(title_keyword: str) -> bool:
    if not gw:
        logger.warning("pygetwindow is unavailable.")
        return False
    await asyncio.sleep(1.5)
    title_keyword = title_keyword.lower().strip()
    for window in gw.getAllWindows():
        if title_keyword in window.title.lower():
            if window.isMinimized:
                window.restore()
            window.activate()
            return True
    return False


async def index_items(base_dirs):
    item_index = []
    for base_dir in base_dirs:
        for root, dirs, files in os.walk(base_dir):
            for directory in dirs:
                item_index.append({"name": directory, "path": os.path.join(root, directory), "type": "folder"})
            for filename in files:
                file_path = os.path.join(root, filename)
                if safe_to_open_file(file_path):
                    item_index.append({"name": filename, "path": file_path, "type": "file"})
    logger.info("Indexed %s filesystem items.", len(item_index))
    return item_index


async def search_item(query, index, item_type):
    filtered = [item for item in index if item["type"] == item_type]
    choices = [item["name"] for item in filtered]
    if not choices:
        return None
    match = process.extractOne(query, choices)
    if not match:
        return None
    best_match, score = match
    logger.info("Filesystem query matched an item with score %s.", score)
    if score > 70:
        return next((item for item in filtered if item["name"] == best_match), None)
    return None


async def open_folder(path):
    try:
        if os.name == "nt":
            os.startfile(path)
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", path])
        await focus_window(os.path.basename(path))
    except Exception:
        logger.exception("Failed to open folder.")


async def play_file(path):
    try:
        if os.name == "nt":
            os.startfile(path)
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", path])
        await focus_window(os.path.basename(path))
    except Exception:
        logger.exception("Failed to open file.")


async def create_folder(path):
    try:
        os.makedirs(path, exist_ok=True)
        return f"Folder created: {path}"
    except Exception as exc:
        logger.exception("Folder creation failed.")
        return f"Folder creation failed: {exc}"


async def rename_item(old_path, new_path):
    try:
        os.rename(old_path, new_path)
        return f"Renamed item to {new_path}"
    except Exception as exc:
        logger.exception("Rename failed.")
        return f"Rename failed: {exc}"


async def delete_item(path):
    try:
        if os.path.isdir(path):
            os.rmdir(path)
        else:
            os.remove(path)
        return f"Deleted: {path}"
    except Exception as exc:
        logger.exception("Delete failed.")
        return f"Delete failed: {exc}"


@function_tool
async def open(app_title: str) -> str:
    if not desktop_control_enabled():
        return desktop_control_block_message()
    app_title = app_title.lower().strip()
    if app_title == "settings":
        if os.name != "nt":
            return "Windows Settings is available only on Windows."
        try:
            os.startfile("ms-settings:")
            return "Opened Windows Settings."
        except Exception:
            logger.exception("Windows Settings launch failed.")
            return "Could not launch Windows Settings."

    app_command = resolve_app_command(app_title)
    if not app_command:
        if app_title in APP_MAPPINGS:
            return f"{app_title} was not found in standard install locations or PATH."
        return "That application is not in the approved application list."
    try:
        subprocess.Popen([app_command], shell=False)
        focused = await focus_window(app_title)
        return f"Opened {app_title}." if focused else f"Launched {app_title}; window focus was unavailable."
    except Exception:
        logger.exception("Application launch failed.")
        return f"Could not launch {app_title}."


@function_tool
async def close(window_title: str) -> str:
    if not desktop_control_enabled():
        return desktop_control_block_message()
    if not win32gui:
        return "Window closing is supported only on Windows."
    closed = False

    def enum_handler(hwnd, _):
        nonlocal closed
        if win32gui.IsWindowVisible(hwnd) and window_title.lower() in win32gui.GetWindowText(hwnd).lower():
            win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
            closed = True

    win32gui.EnumWindows(enum_handler, None)
    return f"Close request sent for {window_title}." if closed else "No matching window found."


@function_tool
async def folder_file(command: str) -> str:
    if not desktop_control_enabled():
        return desktop_control_block_message()
    folders_to_index = user_content_directories()
    if not folders_to_index:
        return "No standard user folders (Desktop, Documents, Downloads, Pictures, Music, Videos) were found."
    index = await index_items(folders_to_index)
    command_lower = command.lower()

    if "create folder" in command_lower:
        folder_name = command_lower.replace("create folder", "", 1).strip()
        if not folder_name or os.path.basename(folder_name) != folder_name:
            return "Please provide a simple folder name, not a path."
        documents_dir = os.path.join(os.path.expanduser("~"), "Documents")
        os.makedirs(documents_dir, exist_ok=True)
        return await create_folder(os.path.join(documents_dir, folder_name))

    if "rename" in command_lower:
        if not destructive_file_actions_enabled():
            return destructive_action_block_message()
        parts = command_lower.replace("rename", "", 1).strip().split("to", 1)
        if len(parts) == 2:
            item = await search_item(parts[0].strip(), index, "folder")
            if item:
                new_name = parts[1].strip()
                if not new_name or os.path.basename(new_name) != new_name:
                    return "Please provide a simple new folder name."
                return await rename_item(item["path"], os.path.join(os.path.dirname(item["path"]), new_name))
        return "Rename command is invalid or item was not found."

    if "delete" in command_lower:
        if not destructive_file_actions_enabled():
            return destructive_action_block_message()
        item = await search_item(command, index, "folder") or await search_item(command, index, "file")
        if item:
            return await delete_item(item["path"])
        return "Item to delete was not found."

    if "folder" in command_lower or "open folder" in command_lower:
        item = await search_item(command, index, "folder")
        if item:
            await open_folder(item["path"])
            return f"Opened folder: {item['name']}"
        return "Folder not found."

    item = await search_item(command, index, "file")
    if item and safe_to_open_file(item["path"]):
        await play_file(item["path"])
        return f"Opened file: {item['name']}"
    return "No matching item was found."
