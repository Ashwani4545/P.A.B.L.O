from dotenv import load_dotenv

# Load local credentials before importing tools or initializing model plugins.
load_dotenv()

from livekit import agents
from livekit.agents import AgentSession, Agent, RoomInputOptions
from livekit.plugins import google, noise_cancellation

from pablo_prompts import behavior_prompts, Reply_prompts
from pablo_google_search import google_search, get_current_datetime
from pablo_get_whether import get_weather
from pablo_window_CTRL import open, close, folder_file
from pablo_file_opner import Play_file, read_local_document, summarize_local_document, prepare_document_question, ask_document_follow_up, clear_document_follow_up_context
from keyboard_mouse_CTRL import (
    move_cursor_tool,
    mouse_click_tool,
    scroll_cursor_tool,
    type_text_tool,
    press_key_tool,
    swipe_gesture_tool,
    press_hotkey_tool,
    control_volume_tool,
)
from pablo_security import require_local_console


class Assistant(Agent):
    def __init__(self) -> None:
        super().__init__(
            instructions=behavior_prompts,
            tools=[
                google_search,
                get_current_datetime,
                get_weather,
                open,
                close,
                folder_file,
                Play_file,
                read_local_document,
                summarize_local_document,
                prepare_document_question,
                ask_document_follow_up,
                clear_document_follow_up_context,
                move_cursor_tool,
                mouse_click_tool,
                scroll_cursor_tool,
                type_text_tool,
                press_key_tool,
                press_hotkey_tool,
                control_volume_tool,
                swipe_gesture_tool,
            ],
        )


async def entrypoint(ctx: agents.JobContext):
    # Fail closed: the assistant must run in LiveKit's local console mode.
    # This rejects normal LiveKit worker jobs and prevents remote room users
    # from invoking local desktop-control tools.
    require_local_console(ctx)

    session = AgentSession(
        llm=google.beta.realtime.RealtimeModel(voice="Charon")
    )

    await session.start(
        room=ctx.room,
        agent=Assistant(),
        room_input_options=RoomInputOptions(
            noise_cancellation=noise_cancellation.BVC(),
            video_enabled=False,
            # Do not replay microphone audio captured before the local session is ready.
            pre_connect_audio=False,
        ),
    )

    await ctx.connect()
    await session.generate_reply(instructions=Reply_prompts)


if __name__ == "__main__":
    agents.cli.run_app(
        agents.WorkerOptions(
            entrypoint_fnc=entrypoint,
            agent_name="pablo",
        )
    )
