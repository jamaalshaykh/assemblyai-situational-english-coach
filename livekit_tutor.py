"""Minimal LiveKit Urdu-to-English tutor using AssemblyAI voice services."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import time
from uuid import uuid4

from dotenv import load_dotenv
from livekit.agents import Agent, AgentServer, AgentSession, JobContext, JobProcess, TurnHandlingOptions, cli
from livekit.plugins import assemblyai, openai, silero

from llm import MODEL, SYSTEM_PROMPT


load_dotenv()

logger = logging.getLogger("urdu-english-tutor")

AGENT_NAME = "urdu-english-tutor"
INACTIVITY_TIMEOUT_SECONDS = 30.0
STT_MODEL = "assemblyai-stt-3-7-realtime-agent"
STT_LANGUAGE_CODES = ["ur", "en"]
STT_MODE = "max_accuracy"
VAD_THRESHOLD = 0.3
TTS_VOICE = "aai-kyla"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"


class Tutor(Agent):
    def __init__(self) -> None:
        super().__init__(instructions=SYSTEM_PROMPT)


server = AgentServer()


def prewarm(proc: JobProcess) -> None:
    proc.userdata["vad"] = silero.VAD.load(activation_threshold=VAD_THRESHOLD)


server.setup_fnc = prewarm


@server.rtc_session(agent_name=AGENT_NAME)
async def entrypoint(ctx: JobContext) -> None:
    ctx.log_context_fields = {"room": ctx.room.name}

    stt_config = {
        "model": STT_MODEL,
        "language_codes": STT_LANGUAGE_CODES,
        "language_detection": True,
        "mode": STT_MODE,
        "vad_threshold": VAD_THRESHOLD,
    }
    logger.info("AssemblyAI STT configuration: %s", stt_config)
    print(f"[STT CONFIG] {stt_config}")

    session = AgentSession(
        stt=assemblyai.STT(
            **stt_config,
        ),
        llm=openai.LLM(
            model=MODEL,
            api_key=os.environ["GROQ_API_KEY"],
            base_url=GROQ_BASE_URL,
            temperature=0.2,
            max_completion_tokens=2048,
            reasoning_effort="low",
        ),
        tts=assemblyai.TTS(
            voice=TTS_VOICE,
            language="english",
        ),
        vad=ctx.proc.userdata["vad"],
        turn_handling=TurnHandlingOptions(
            turn_detection="stt",
            endpointing={"min_delay": 0},
            interruption={"mode": "vad", "resume_false_interruption": True},
        ),
        use_tts_aligned_transcript=True,
        user_away_timeout=None,
    )

    last_activity = time.monotonic()
    last_final_transcript_at: float | None = None
    user_state = "listening"
    agent_state = "listening"
    current_turn_id = ""

    def emit_telemetry(event_type: str, **payload) -> None:
        message = {
            "type": event_type,
            "turn_id": payload.pop("turn_id", current_turn_id or None),
            "timestamp": time.time(),
            **payload,
        }

        async def publish() -> None:
            with contextlib.suppress(Exception):
                await ctx.room.local_participant.publish_data(
                    json.dumps(message, ensure_ascii=False).encode("utf-8"),
                    reliable=True,
                    topic="coach.telemetry",
                )

        asyncio.create_task(publish())

    emit_telemetry(
        "config",
        stt=stt_config,
        tts={"voice": TTS_VOICE, "language": "english"},
        llm={"model": MODEL, "provider": "Groq"},
        inactivity_timeout_seconds=INACTIVITY_TIMEOUT_SECONDS,
    )

    def on_user_state_changed(event) -> None:
        nonlocal last_activity, user_state
        user_state = event.new_state
        emit_telemetry("state", state=event.new_state)
        if event.new_state == "speaking":
            last_activity = time.monotonic()
            print("[STATE] listening")

    def on_agent_state_changed(event) -> None:
        nonlocal last_activity, agent_state
        agent_state = event.new_state
        emit_telemetry("state", state=event.new_state)
        if event.new_state in {"thinking", "speaking"}:
            last_activity = time.monotonic()
        if event.old_state == "speaking" and event.new_state == "listening":
            if user_state == "speaking":
                print("[STATE] interrupted")
                emit_telemetry("interrupted", reason="user_speech")
        elif event.new_state == "thinking":
            print("[STATE] thinking")
        elif event.new_state == "speaking":
            print("[STATE] speaking")
        elif event.new_state == "listening":
            print("[STATE] listening")

    def on_user_input_transcribed(event) -> None:
        nonlocal last_activity, last_final_transcript_at, current_turn_id
        transcript = event.transcript.strip()
        if not transcript:
            return
        if event.is_final:
            current_turn_id = uuid4().hex
        last_activity = time.monotonic()
        label = "FINAL USER" if event.is_final else "LIVE USER"
        print(f"[{label}] {transcript}")
        emit_telemetry(
            "transcript",
            phase="final" if event.is_final else "partial",
            text=transcript,
            language=str(event.language) if event.language else None,
        )
        if event.is_final:
            last_final_transcript_at = time.monotonic()

    def on_conversation_item_added(event) -> None:
        nonlocal last_activity
        item = event.item
        if getattr(item, "role", None) != "assistant":
            return
        response = (getattr(item, "text_content", None) or "").strip()
        if not response:
            return
        last_activity = time.monotonic()
        print(f"[TUTOR] {response}")
        metrics = getattr(item, "metrics", {}) or {}
        emit_telemetry(
            "llm_response",
            text=response,
            model=MODEL,
            latency_ms=round((metrics.get("e2e_latency") or 0) * 1000, 1)
            if metrics.get("e2e_latency") is not None
            else None,
            metrics=metrics,
        )
        emit_telemetry(
            "tts",
            text=response,
            voice=TTS_VOICE,
            language="english",
            status="queued",
            synthesis_latency_ms=round((metrics.get("tts_node_ttfb") or 0) * 1000, 1)
            if metrics.get("tts_node_ttfb") is not None
            else None,
        )
        if last_final_transcript_at is not None:
            print(f"[LATENCY] {time.monotonic() - last_final_transcript_at:.3f}s")

    def on_false_interruption(event) -> None:
        print("[STATE] interruption recovered")
        emit_telemetry("interrupted", reason="false_interruption_recovered")

    def on_usage_updated(event) -> None:
        usage = getattr(event, "usage", None)
        if usage is not None:
            usage_payload = {
                "model_usage": [
                    item.model_dump() if hasattr(item, "model_dump") else vars(item)
                    for item in usage.model_usage
                ]
            }
            emit_telemetry("usage", usage=usage_payload)

    session.on("user_state_changed", on_user_state_changed)
    session.on("agent_state_changed", on_agent_state_changed)
    session.on("user_input_transcribed", on_user_input_transcribed)
    session.on("conversation_item_added", on_conversation_item_added)
    session.on("agent_false_interruption", on_false_interruption)
    session.on("session_usage_updated", on_usage_updated)

    async def inactivity_watchdog() -> None:
        while True:
            await asyncio.sleep(0.25)
            active = user_state == "speaking" or agent_state in {"thinking", "speaking"}
            if not active and time.monotonic() - last_activity >= INACTIVITY_TIMEOUT_SECONDS:
                print("[SESSION] Closed automatically due to inactivity")
                await session.aclose()
                return

    watchdog_task = asyncio.create_task(inactivity_watchdog())
    session_task = asyncio.create_task(session.start(agent=Tutor(), room=ctx.room))

    try:
        await asyncio.wait(
            {watchdog_task, session_task},
            return_when=asyncio.FIRST_COMPLETED,
        )
    finally:
        watchdog_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await watchdog_task
        if not session_task.done():
            session_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await session_task


if __name__ == "__main__":
    cli.run_app(server)
