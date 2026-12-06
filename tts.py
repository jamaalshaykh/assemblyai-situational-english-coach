
import os
import assemblyai as aai
import winsound
from dotenv import load_dotenv

load_dotenv()

tts = aai.TextToSpeech(
    api_key=os.environ["ASSEMBLYAI_API_KEY"]
)


TTS_LANGUAGES = {
    "en": ("english", "aai-kyla"),
}


def speak(text, target_language="en"):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("TTS requires non-empty text")

    language, voice_id = TTS_LANGUAGES[target_language]

    response = tts.synthesize(
        text,
        aai.TTSConfig(
            voice_id=voice_id,
            language=language,
            container=aai.TTSContainer.wav,
        ),
    )

    winsound.PlaySound(
        response.audio,
        winsound.SND_MEMORY
    )


if __name__ == "__main__":

    print("Generating English speech...")

    speak("I would like a table for four, please.")

    print("Playback completed.")
