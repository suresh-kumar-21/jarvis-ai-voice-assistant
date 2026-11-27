import pyaudio
import numpy as np
import time
import os

from openwakeword.model import Model

# Get the existing model
MODEL_PATH = os.path.join(
    os.path.dirname(__file__),
    "venv/lib/python3.14/site-packages/openwakeword/resources/models/hey_jarvis_v0.1.onnx"
)

print("Loading Hey Jarvis model...")

model = Model(
    wakeword_model_paths=[MODEL_PATH]
)

print("Wake-word model loaded successfully!")

# Audio settings
RATE = 16000
CHANNELS = 1
CHUNK = 1280  # 80 ms audio
THRESHOLD = 0.5

# Initialize microphone
audio = pyaudio.PyAudio()

stream = audio.open(
    rate=RATE,
    channels=CHANNELS,
    format=pyaudio.paInt16,
    input=True,
    frames_per_buffer=CHUNK
)

print("\nListening for 'Hey Jarvis'...")
print("Say Hey Jarvis near your microphone.")
print("Press Ctrl+C to stop.\n")

last_activation = 0

try:
    while True:

        # Capture microphone audio
        audio_data = stream.read(
            CHUNK,
            exception_on_overflow=False
        )

        # Convert audio to NumPy array
        frame = np.frombuffer(
            audio_data,
            dtype=np.int16
        )

        # Detect wake word
        predictions = model.predict(frame)

        score = max(predictions.values())

        # Trigger detection
        current_time = time.monotonic()

        if score >= THRESHOLD and current_time - last_activation >= 2:

            print("\n🔔 HEY JARVIS DETECTED!")
            print(f"Confidence: {score:.3f}")

            last_activation = current_time

        time.sleep(0.01)

except KeyboardInterrupt:
    print("\nWake-word detector stopped.")

finally:
    stream.stop_stream()
    stream.close()
    audio.terminate()