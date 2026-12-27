"""Shared safety gates for P.A.B.L.O. desktop automation.

This is an explicit local opt-in switch, not user authentication. A real
multi-user authorization check must be tied to the LiveKit participant/session.
"""
import os


def desktop_control_enabled() -> bool:
    """Return True only when desktop automation was explicitly enabled."""
    value = os.getenv("PABLO_ENABLE_DESKTOP_CONTROL", "false")
    return value.strip().lower() in {"1", "true", "yes", "on"}


def desktop_control_block_message() -> str:
    return (
        "Desktop control is disabled. Set PABLO_ENABLE_DESKTOP_CONTROL=true "
        "in your local .env file only when you intend to allow computer control."
    )
