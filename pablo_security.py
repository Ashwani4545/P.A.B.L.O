"""Local-only security controls for P.A.B.L.O."""
import os
from pathlib import Path


USER_CONTENT_DIR_NAMES = ("Desktop", "Documents", "Downloads", "Pictures", "Music", "Videos")
SAFE_OPEN_EXTENSIONS = {
    ".pdf", ".txt", ".md", ".rtf", ".doc", ".docx", ".odt",
    ".xls", ".xlsx", ".csv", ".ppt", ".pptx",
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp",
    ".mp3", ".wav", ".m4a", ".flac", ".mp4", ".mkv", ".mov", ".avi",
}


def _env_flag(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


def desktop_control_enabled() -> bool:
    return _env_flag("PABLO_ENABLE_DESKTOP_CONTROL")


def destructive_file_actions_enabled() -> bool:
    return _env_flag("PABLO_ALLOW_DESTRUCTIVE_FILE_ACTIONS")


def confirm_desktop_action(action: str, details: str = "") -> bool:
    """Require local approval for every model-requested desktop action."""
    if os.name != "nt":
        return False

    dialog_root = None
    try:
        import tkinter as tk
        from tkinter import messagebox

        dialog_root = tk.Tk()
        dialog_root.withdraw()
        dialog_root.attributes("-topmost", True)
        detail_text = details.strip() if isinstance(details, str) else ""
        message = (
            "P.A.B.L.O is requesting this local desktop action:\\n\\n"
            f"{action}\\n\\n"
            f"Details: {detail_text or '(none supplied)'}\\n\\n"
            "Only approve this if it matches the action you just requested.\\n"
            "Search results, webpages, and assistant-generated suggestions are not authorization."
        )
        approved = messagebox.askyesno(
            "Confirm P.A.B.L.O desktop action",
            message,
            icon="warning",
            default=messagebox.NO,
            parent=dialog_root,
        )
        return approved is True
    except Exception:
        # No GUI, no confirmation: fail closed.
        return False
    finally:
        if dialog_root is not None:
            try:
                dialog_root.destroy()
            except Exception:
                pass


def confirm_destructive_action(action: str, target_path: str) -> bool:
    """Require a local Windows Yes/No confirmation; fail closed if unavailable."""
    if os.name != "nt":
        return False

    dialog_root = None
    try:
        import tkinter as tk
        from tkinter import messagebox

        dialog_root = tk.Tk()
        dialog_root.withdraw()
        dialog_root.attributes("-topmost", True)
        approved = messagebox.askyesno(
            "Confirm P.A.B.L.O file operation",
            f"P.A.B.L.O is requesting permission to {action}:\n\n"
            f"{target_path}\n\nDo you want to continue?",
            icon="warning",
            default=messagebox.NO,
            parent=dialog_root,
        )
        return approved is True
    except Exception:
        # A missing display, unavailable Tk installation, or dialog failure
        # must never silently authorize a destructive filesystem operation.
        return False
    finally:
        if dialog_root is not None:
            try:
                dialog_root.destroy()
            except Exception:
                pass


def user_content_directories():
    """Return existing standard user-content folders, not whole-drive roots."""
    home = Path.home()
    return [
        str(home / name)
        for name in USER_CONTENT_DIR_NAMES
        if (home / name).is_dir()
    ]


def safe_user_content_path(path: str, roots=None, *, must_exist: bool = True):
    """Return a canonical path only when it remains inside an approved root.

    resolve() follows symlinks/junctions before the containment check, so a
    link inside Documents that targets another drive or private folder is
    rejected. Non-existing destinations are allowed only for safe creation
    or rename operations whose parent already exists inside an approved root.
    """
    try:
        candidate = Path(os.path.abspath(Path(path).expanduser()))
        if must_exist and not candidate.exists():
            return None
        approved_roots = user_content_directories() if roots is None else roots
        for root in approved_roots:
            root_path = Path(os.path.abspath(Path(root).expanduser()))
            if not root_path.is_dir() or root_path.is_symlink() or (
                callable(getattr(root_path, "is_junction", None)) and root_path.is_junction()
            ):
                continue
            try:
                if os.path.commonpath(
                    [os.path.normcase(str(root_path)), os.path.normcase(str(candidate))]
                ) != os.path.normcase(str(root_path)):
                    continue
                relative = candidate.relative_to(root_path)
                current = root_path
                unsafe_link = False
                for part in relative.parts:
                    current = current / part
                    if current.is_symlink() or (
                        callable(getattr(current, "is_junction", None)) and current.is_junction()
                    ):
                        unsafe_link = True
                        break
                if unsafe_link:
                    continue
                resolved_root = root_path.resolve(strict=True)
                resolved = candidate.resolve(strict=must_exist)
                if os.path.commonpath(
                    [os.path.normcase(str(resolved_root)), os.path.normcase(str(resolved))]
                ) == os.path.normcase(str(resolved_root)):
                    return resolved
            except (ValueError, OSError, RuntimeError):
                continue
    except (OSError, RuntimeError, ValueError):
        return None
    return None


def safe_to_open_file(path: str, roots=None) -> bool:
    """Allow passive document/media formats only inside approved user folders."""
    return (
        Path(path).suffix.lower() in SAFE_OPEN_EXTENSIONS
        and safe_user_content_path(path, roots=roots, must_exist=True) is not None
        and Path(path).is_file()
    )


def require_local_console(ctx) -> None:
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
