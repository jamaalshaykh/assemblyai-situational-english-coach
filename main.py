from queue import Queue
from threading import Event, Lock, Thread
import time

from llm import generate_response
from tts import speak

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
TARGET_LANGUAGE = "en"
IDLE_TIMEOUT_SECONDS = 30


response_queue = Queue()
stop_event = Event()
activity_lock = Lock()
last_activity = time.monotonic()
speaking = False
# Counts queued items AND the item in translation/playback.
pending_responses = 0


def process_responses():
    global pending_responses, last_activity
    while True:
        text = response_queue.get()
        if text is None:
            response_queue.task_done()
            return
        try:
            translation = generate_response(text, TARGET_LANGUAGE)
            print(f"\n[ENGLISH TUTOR] {translation}")

            if not translation or not translation.strip():
                print("[VALIDATION] Empty LLM response. TTS skipped.")
                continue

            speak(translation, TARGET_LANGUAGE)
        except Exception as error:
            print(f"\n[RESPONSE ERROR] {error}")
        finally:
            with activity_lock:
                pending_responses -= 1
                last_activity = time.monotonic()
            response_queue.task_done()


Thread(target=process_responses, daemon=True).start()


# 1. Define event handlers

def on_begin(client, event):
    global last_activity
    with activity_lock:
        last_activity = time.monotonic()
    print(f"Session started: {event.id}")
    print("[MODEL] assemblyai-stt-3-7-realtime-agent")
    print("[LANGUAGE STEERING] Urdu + English")
    print("[TURN MODE] max_accuracy")
    print("[VAD THRESHOLD] 0.3")
    print("You can start speaking...")


def on_speech_started(client, event):
    global speaking, last_activity
    with activity_lock:
        speaking = True
        last_activity = time.monotonic()


def check_inactivity():
    with activity_lock:
        if not stop_event.is_set() and not speaking and not pending_responses:
            if time.monotonic() - last_activity >= IDLE_TIMEOUT_SECONDS:
                stop_event.set()
                print("[SESSION] Closed automatically due to inactivity")


def on_turn(client, event):
    global speaking, pending_responses, last_activity
    has_text = bool((event.transcript or "").strip())
    with activity_lock:
        if stop_event.is_set():
            return
        if has_text or (speaking and event.end_of_turn):
            speaking = not event.end_of_turn
            last_activity = time.monotonic()
        if has_text and event.end_of_turn:
            pending_responses += 1
            response_queue.put(event.transcript)
    if not has_text:
        return

    if event.end_of_turn:
        language = event.language_code or "unknown"
        confidence = event.language_confidence
        score = (
            f"{confidence:.1%}"
            if confidence is not None
            else "unknown"
        )

        print(f"\n[LANGUAGE] {language}")
        print(f"[CONFIDENCE] {score}")
        print(f"[TRANSCRIPT] {event.transcript}")
    else:
        print(f"\r[LIVE] {event.transcript}",
              end="", flush=True)


def on_terminated(client, event):
    stop_event.set()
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


# 4. Connect and stream continuously

try:
    client.connect(
        RealTimeParameters(
            speech_model="assemblyai-stt-3-7-realtime-agent",
            language_codes=["ur", "en"],
            language_detection=True,
            sample_rate=SAMPLE_RATE,
            mode="max_accuracy",
            vad_threshold=0.3,
        )
    )

    with activity_lock:
        last_activity = time.monotonic()
    while not stop_event.is_set():
        check_inactivity()
        if stop_event.is_set():
            break
        data = mic.read(CHUNK, exception_on_overflow=False)
        client.stream(data)

except KeyboardInterrupt:
    print("\nStopping...")

finally:
    with activity_lock:
        stop_event.set()
        response_queue.put(None)
    mic.stop_stream()
    mic.close()
    audio.terminate()
    client.disconnect(terminate=True)
