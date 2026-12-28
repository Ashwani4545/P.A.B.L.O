"""Local-only security controls for P.A.B.L.O.

P.A.B.L.O is designed for one person on one trusted Windows account. It does
not implement an application login or multi-user authorization system.
"""
import os


def _env_flag(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


def desktop_control_enabled() -> bool:
    """Desktop automation is opt-in and disabled by default."""
    return _env_flag("PABLO_ENABLE_DESKTOP_CONTROL")


def destructive_file_actions_enabled() -> bool:
    """Rename/delete require a separate explicit opt-in."""
    return _env_flag("PABLO_ALLOW_DESTRUCTIVE_FILE_ACTIONS")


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
