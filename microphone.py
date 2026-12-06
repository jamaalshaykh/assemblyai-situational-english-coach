
import pyaudio
import wave

FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 16000
CHUNK = 1024
RECORD_SECONDS = 5

audio = pyaudio.PyAudio()

stream = audio.open(
    format=FORMAT,
    channels=CHANNELS,
    rate=RATE,
    input=True,
    frames_per_buffer=CHUNK
)

print("Recording... Speak now!")

frames = []

for _ in range(int(RATE / CHUNK * RECORD_SECONDS)):
    data = stream.read(CHUNK)
    frames.append(data)

stream.stop_stream()
stream.close()
sample_width = audio.get_sample_size(FORMAT)
audio.terminate()

with wave.open("test_audio.wav", "wb") as file:
    file.setnchannels(CHANNELS)
    file.setsampwidth(sample_width)
    file.setframerate(RATE)
    file.writeframes(b"".join(frames))

print("Recording saved as test_audio.wav")

