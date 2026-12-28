import os
import subprocess
import sys
import logging
import asyncio
from fuzzywuzzy import process
from livekit.agents import function_tool
from pablo_security import (desktop_control_enabled, desktop_control_block_message, user_content_directories, safe_to_open_file)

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
            logger.info("Focused window: %s", window.title)
            return True
    logger.warning("No matching window was found to focus.")
    return False


async def index_files(base_dirs):
    file_index = []
    for base_dir in base_dirs:
        if not os.path.isdir(base_dir):
            continue
        for root, _, files in os.walk(base_dir):
            for filename in files:
                file_path = os.path.join(root, filename)
                if safe_to_open_file(file_path):
                    file_index.append({
                        "name": filename,
                        "path": file_path,
                        "type": "file",
                    })
    logger.info("Indexed %s files.", len(file_index))
    return file_index


async def search_file(query, index):
    choices = [item["name"] for item in index]
    if not choices:
        return None
    match = process.extractOne(query, choices)
    if not match:
        return None
    best_match, score = match
    logger.info("File search match score: %s", score)
    if score > 70:
        return next((item for item in index if item["name"] == best_match), None)
    return None


async def open_file(item):
    try:
        if os.name == "nt":
            os.startfile(item["path"])
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", item["path"]])
        await focus_window(item["name"])
        return f"Opened file: {item['name']}"
    except Exception:
        logger.exception("Failed to open selected file.")
        return "Could not open the selected file."


async def handle_command(command, index):
    item = await search_file(command, index)
    if item:
        return await open_file(item)
    logger.warning("Requested file was not found.")
    return "File not found."


@function_tool
async def Play_file(name: str) -> str:
    if not desktop_control_enabled():
        return desktop_control_block_message()
    folders_to_index = user_content_directories()
    if not folders_to_index:
        return "No standard user folders (Desktop, Documents, Downloads, Pictures, Music, Videos) were found."
    index = await index_files(folders_to_index)
    return await handle_command(name.strip(), index)
