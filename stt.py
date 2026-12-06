import os
import pyaudio
from dotenv import load_dotenv

from assemblyai.streaming.v3 import (
    RealTimeTranscriber,
    RealTimeTranscriberOptions,
    RealTimeParameters,
    RealTimeEvents,
)

load_dotenv()

SAMPLE_RATE = 16000
CHUNK = 800

SPEECH_MODEL = "assemblyai-stt-3-7-realtime-agent"
LANGUAGE_CODES = ["ur"]
TURN_MODE = "max_accuracy"
VAD_THRESHOLD = 0.3


# 1. Event handlers

def on_begin(client, event):
    print(f"Session started: {event.id}")
    print(f"[MODEL] {SPEECH_MODEL}")
    print(f"[LANGUAGE STEERING] {LANGUAGE_CODES}")
    print(f"[TURN MODE] {TURN_MODE}")
    print(f"[VAD THRESHOLD] {VAD_THRESHOLD}")
    print("\nListening...")


def on_speech_started(client, event):
    print("\n[STATE] Speech detected")


def on_turn(client, event):

    transcript = (event.transcript or "").strip()

    if not transcript:
        return

    if event.end_of_turn:

        language = event.language_code or "unknown"
        confidence = event.language_confidence

        score = (
            f"{confidence:.1%}"
            if confidence is not None
            else "unknown"
        )

        print("\n[STATE] End of turn detected")
        print(f"[LANGUAGE] {language}")
        print(f"[CONFIDENCE] {score}")
        print(f"[TRANSCRIPT] {transcript}")

        if any(
            "\u0900" <= char <= "\u097f"
            for char in transcript
        ):
            print("[SCRIPT WARNING] Devanagari detected")

        print("\n[STATE] Listening")

    else:
        print(f"\r[LIVE] {transcript}",
              end="", flush=True)


def on_terminated(client, event):
    print("\nAssemblyAI session closed.")


def on_error(client, error):
    print(f"\n[ERROR] {error}")


# 2. Configure AssemblyAI

client = RealTimeTranscriber(
    RealTimeTranscriberOptions(),
    api_key=os.environ["ASSEMBLYAI_API_KEY"],
)

client.on(RealTimeEvents.Begin, on_begin)
client.on(RealTimeEvents.SpeechStarted, on_speech_started)
client.on(RealTimeEvents.Turn, on_turn)
client.on(RealTimeEvents.Termination, on_terminated)
client.on(RealTimeEvents.Error, on_error)


# 3. Configure microphone

audio = pyaudio.PyAudio()

mic = audio.open(
    format=pyaudio.paInt16,
    channels=1,
    rate=SAMPLE_RATE,
    input=True,
    frames_per_buffer=CHUNK,
)


# 4. Connect and stream

try:
    client.connect(
        RealTimeParameters(
            speech_model=SPEECH_MODEL,
            language_codes=LANGUAGE_CODES,
            language_detection=True,
            sample_rate=SAMPLE_RATE,
            mode=TURN_MODE,
            vad_threshold=VAD_THRESHOLD,
        )
    )

    while True:
        data = mic.read(
            CHUNK,
            exception_on_overflow=False
        )

        client.stream(data)

except KeyboardInterrupt:
    print("\nStopping...")

finally:
    mic.stop_stream()
    mic.close()
    audio.terminate()
    client.disconnect(terminate=True)