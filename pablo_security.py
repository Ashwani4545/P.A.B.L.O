"""Shared safety gates for P.A.B.L.O. desktop automation.

These local opt-in switches are safety controls, not user authentication.
Multi-user authorization must be tied to verified LiveKit participant identity
and server-issued LiveKit access tokens before remote access is enabled.
"""
import os


def _env_flag(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


def desktop_control_enabled() -> bool:
    """Return True only when desktop automation was explicitly enabled."""
    return _env_flag("PABLO_ENABLE_DESKTOP_CONTROL")


def destructive_file_actions_enabled() -> bool:
    """Require a separate opt-in for rename and delete operations."""
    return _env_flag("PABLO_ALLOW_DESTRUCTIVE_FILE_ACTIONS")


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
}
