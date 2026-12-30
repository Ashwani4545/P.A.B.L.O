import os
import subprocess
import logging
import sys
import asyncio
from pathlib import Path
from fuzzywuzzy import process
from pablo_app_launcher import APP_MAPPINGS, resolve_app_command
from pablo_security import (
    desktop_control_enabled, desktop_control_block_message,
    destructive_file_actions_enabled, destructive_action_block_message,
    confirm_desktop_action, confirm_destructive_action,
    user_content_directories, safe_to_open_file, safe_user_content_path,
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
        if safe_user_content_path(base_dir) is None:
            continue
        for root, dirs, files in os.walk(base_dir, followlinks=False):
            dirs[:] = [
                name for name in dirs
                if not (Path(root) / name).is_symlink()
                and safe_user_content_path(str(Path(root) / name)) is not None
            ]
            for directory in dirs:
                item_index.append({"name": directory, "path": str(Path(root) / directory), "type": "folder"})
            for filename in files:
                file_path = str(Path(root) / filename)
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
        safe_path = safe_user_content_path(path)
        if safe_path is None or not safe_path.is_dir():
            return False
        if os.name == "nt":
            os.startfile(str(safe_path))
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(safe_path)])
        await focus_window(safe_path.name)
        return True
    except Exception:
        logger.exception("Failed to open folder.")
        return False


async def play_file(path):
    try:
        safe_path = safe_user_content_path(path)
        if safe_path is None or not safe_to_open_file(str(safe_path)):
            return False
        if os.name == "nt":
            os.startfile(str(safe_path))
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(safe_path)])
        await focus_window(safe_path.name)
        return True
    except Exception:
        logger.exception("Failed to open file.")
        return False


async def create_folder(path):
    try:
        safe_path = safe_user_content_path(path, must_exist=False)
        if safe_path is None or not safe_user_content_path(str(safe_path.parent)):
            return "Folder creation is restricted to approved user folders."
        if safe_user_content_path(str(safe_path.parent)) is None or safe_path.exists():
            return "Folder already exists or its parent is outside approved folders."
        safe_path.mkdir(exist_ok=False)
        return f"Folder created: {safe_path.name}"
    except Exception:
        logger.exception("Folder creation failed.")
        return "Folder creation failed."


async def rename_item(old_path, new_path):
    try:
        source = safe_user_content_path(old_path)
        destination = safe_user_content_path(new_path, must_exist=False)
        if source is None or destination is None or not safe_user_content_path(str(destination.parent)):
            return "Rename is restricted to items inside approved user folders."
        if source == destination or safe_user_content_path(str(source.parent)) is None:
            return "Rename source and destination must be distinct paths inside approved folders."
        if destination.exists() or destination.is_symlink():
            return "An item with that name already exists."
        if not confirm_destructive_action("rename this item", f"{source} -> {destination}"):
            return "Rename cancelled; local confirmation was not approved."
        # Revalidate after the dialog, immediately before the filesystem mutation.
        if safe_user_content_path(str(source)) is None or safe_user_content_path(str(destination.parent)) is None:
            return "Rename is restricted to items inside approved user folders."
        if destination.exists() or destination.is_symlink():
            return "An item with that name already exists."
        source.rename(destination)
        return f"Renamed item to {destination.name}"
    except Exception:
        logger.exception("Rename failed.")
        return "Rename failed."


async def delete_item(path):
    try:
        target = safe_user_content_path(path)
        if target is None:
            return "Delete is restricted to items inside approved user folders."
        if target.is_dir() and any(target.iterdir()):
            return "Only empty folders can be deleted."
        if not confirm_destructive_action("delete this item", str(target)):
            return "Delete cancelled; local confirmation was not approved."
        # Revalidate after the dialog, immediately before the filesystem mutation.
        target = safe_user_content_path(str(target))
        if target is None:
            return "Delete is restricted to items inside approved user folders."
        if target.is_dir():
            target.rmdir()
        else:
            target.unlink()
        return f"Deleted: {target.name}"
    except Exception:
        logger.exception("Delete failed.")
        return "Delete failed."


@function_tool
async def open(app_title: str) -> str:
    if not desktop_control_enabled():
        return desktop_control_block_message()
    app_title = app_title.lower().strip()
    if not confirm_desktop_action("launch an application", f"Application: {app_title}"):
        return "Desktop action cancelled; local confirmation was not approved."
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
    requested_title = window_title.strip()
    if not requested_title or len(requested_title) > 120:
        return "Please provide an exact window title (maximum 120 characters)."
    if not confirm_desktop_action("send a close request to a window", f"Exact window title: {requested_title}"):
        return "Desktop action cancelled; local confirmation was not approved."
    closed = False

    def enum_handler(hwnd, _):
        nonlocal closed
        actual_title = win32gui.GetWindowText(hwnd).strip()
        if win32gui.IsWindowVisible(hwnd) and actual_title.casefold() == requested_title.casefold():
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
    # Rename/delete have a second, target-specific confirmation after resolution.
    if "rename" not in command_lower and "delete" not in command_lower:
        if not confirm_desktop_action("perform a filesystem request", command[:2000]):
            return "Desktop action cancelled; local confirmation was not approved."

    if "create folder" in command_lower:
        folder_name = command_lower.replace("create folder", "", 1).strip()
        if not folder_name or os.path.basename(folder_name) != folder_name or folder_name in {".", ".."}:
            return "Please provide a simple folder name, not a path."
        documents_dir = next((p for p in folders_to_index if Path(p).name.lower() == "documents"), None)
        if not documents_dir:
            return "The Documents folder was not found."
        return await create_folder(str(Path(documents_dir) / folder_name))

    if "rename" in command_lower:
        if not destructive_file_actions_enabled():
            return destructive_action_block_message()
        parts = command_lower.replace("rename", "", 1).strip().split("to", 1)
        if len(parts) == 2:
            item = await search_item(parts[0].strip(), index, "folder")
            if item:
                new_name = parts[1].strip()
                if not new_name or os.path.basename(new_name) != new_name or new_name in {".", ".."}:
                    return "Please provide a simple new folder name."
                return await rename_item(item["path"], str(Path(item["path"]).parent / new_name))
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
        if item and await open_folder(item["path"]):
            return f"Opened folder: {item['name']}"
        return "Folder not found or outside approved user folders."

    item = await search_item(command, index, "file")
    if item and safe_to_open_file(item["path"]):
        if await play_file(item["path"]):
            return f"Opened file: {item['name']}"
    return "No matching item was found."
