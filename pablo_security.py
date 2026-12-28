"""Local-only security controls for P.A.B.L.O.

P.A.B.L.O is designed for one person on one trusted Windows account. It does
not implement an application login or multi-user authorization system.
"""
import os


# Only user-content locations are indexed; never crawl an entire drive.
USER_CONTENT_DIR_NAMES = ("Desktop", "Documents", "Downloads", "Pictures", "Music", "Videos")

# Opening a file delegates it to its Windows default application. Exclude
# scripts, installers, executables, shortcuts, and other active content.
SAFE_OPEN_EXTENSIONS = {
    ".pdf", ".txt", ".md", ".rtf", ".doc", ".docx", ".odt",
    ".xls", ".xlsx", ".csv", ".ppt", ".pptx",
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp",
    ".mp3", ".wav", ".m4a", ".flac", ".mp4", ".mkv", ".mov", ".avi",
}


def _env_flag(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


def desktop_control_enabled() -> bool:
    """Desktop automation is opt-in and disabled by default."""
    return _env_flag("PABLO_ENABLE_DESKTOP_CONTROL")


def destructive_file_actions_enabled() -> bool:
    """Rename/delete require a separate explicit opt-in."""
    return _env_flag("PABLO_ALLOW_DESTRUCTIVE_FILE_ACTIONS")


def user_content_directories():
    """Return existing, standard user-content folders without crawling drives."""
    home = os.path.expanduser("~")
    return [
        os.path.join(home, name)
        for name in USER_CONTENT_DIR_NAMES
        if os.path.isdir(os.path.join(home, name))
    ]


def safe_to_open_file(path: str) -> bool:
    """Allow passive user documents/media, never executable or script formats."""
    return os.path.splitext(path)[1].lower() in SAFE_OPEN_EXTENSIONS


def require_local_console(ctx) -> None:
    """Reject real LiveKit worker jobs; only the local CLI console is allowed."""
    is_fake_job = getattr(ctx, "is_fake_job", None)
    if not callable(is_fake_job) or not is_fake_job():
        raise RuntimeError(
            "P.A.B.L.O is configured for single-user local use only. "
            "Start it with 'lk agent console agent.py'. Remote LiveKit "
            "worker sessions are disabled."
        )


def desktop_control_block_message() -> str:
    return (
        "Desktop control is disabled. Set PABLO_ENABLE_DESKTOP_CONTROL=true "
        "in your local .env file only when you intend to allow computer control."
    )


def destructive_action_block_message() -> str:
    return (
        "Rename and delete operations are disabled. Set "
        "PABLO_ALLOW_DESTRUCTIVE_FILE_ACTIONS=true only if you explicitly "
        "want to permit destructive file operations."
    )
