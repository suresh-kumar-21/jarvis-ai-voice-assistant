from datetime import datetime
import speech_recognition as sr
import subprocess
import shutil
import os
import webbrowser
import requests
import pyaudio
import numpy as np
import time
from collections import deque
from openwakeword.model import Model
from datetime import datetime
import speech_recognition as sr
import re
import xml.etree.ElementTree as ET

# =========================================================
# INITIALIZATION
# =========================================================

recognizer = sr.Recognizer()
conversation_history = []
# Shared microphone information for speech interruption
microphone_stream = None
speech_threshold_global = 220
# =========================================================
# WAKE WORD CONFIGURATION
# =========================================================

MODEL_PATH = os.path.join(
    os.path.dirname(__file__),
    "venv", "lib", "python3.14", "site-packages",
    "openwakeword", "resources", "models",
    "hey_jarvis_v0.1.onnx"
)

if not os.path.exists(MODEL_PATH):
    raise FileNotFoundError(
        f"Wake word model not found: {MODEL_PATH}"
    )

wake_model = Model(wakeword_model_paths=[MODEL_PATH])

WAKE_THRESHOLD = 0.10
WAKE_WINDOW_FRAMES = 3
WAKE_REQUIRED_HITS = 1

AUDIO_RATE = 16000
AUDIO_CHUNK = 1280
CHANNELS = 1

WAKE_COOLDOWN = 2

COMMAND_TIMEOUT = 8
COMMAND_MAX_DURATION = 10
SILENCE_DURATION = 1.0

# =========================================================
# VOICE RESPONSE
# =========================================================

# Global speech process
tts_process = None

# Global speech process
tts_process = None


# Global speech process
tts_process = None
interrupt_frames = []
interrupt_speech_started = False
interrupt_silence_chunks = 0


# Global speech process
tts_process = None

interrupt_frames = []
interrupt_speech_started = False
interrupt_silence_chunks = 0


def speak(text):

    global tts_process
    global interrupt_frames
    global interrupt_speech_started
    global interrupt_silence_chunks

    print("🤖 Assistant:", text)

    if not shutil.which("espeak-ng"):
        print("Text-to-speech is not installed.")
        return

    try:

        interrupt_frames = []
        interrupt_speech_started = False
        interrupt_silence_chunks = 0

        tts_process = subprocess.Popen(
            ["espeak-ng", text],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

        if microphone_stream is None:
            tts_process.wait()

        else:
            print("🔍 Interrupt listener activated")

            while tts_process.poll() is None:
                monitor_speech_for_interrupt()

        tts_process.wait()

    except Exception as error:
        print("Speech error:", error)

    finally:
        tts_process = None
# =========================================================
# APPLICATION LAUNCHER
# =========================================================

def launch_app(app, *args):
    try:
        executable = shutil.which(app)

        if executable is None:
            speak(f"{app} is not installed or unavailable.")
            return False

        subprocess.Popen([executable, *args])
        return True

    except Exception as error:
        print("Launch error:", error)
        speak("Sorry, I couldn't open that application.")
        return False


# =========================================================
# AI CONVERSATION ENGINE
# =========================================================

def ask_ai(question):
    print("🧠 Thinking...")

    url = "http://localhost:11434/api/chat"

    system_message = {
        "role": "system",
        "content": (
            "You are a helpful personal laptop assistant. "
            "Give simple, clear, conversational answers. "
            "Keep answers short because they will be spoken aloud. "
            "Answer in around 2 to 4 sentences."
        )
    }

    messages = (
        [system_message]
        + conversation_history
        + [{"role": "user", "content": question}]
    )

    data = {
        "model": "gemma3:1b",
        "messages": messages,
        "stream": False
    }

    try:
        response = requests.post(
            url,
            json=data,
            timeout=120
        )

        response.raise_for_status()

        answer = response.json()["message"]["content"].strip()

        conversation_history.append(
            {"role": "user", "content": question}
        )

        conversation_history.append(
            {"role": "assistant", "content": answer}
        )

        if len(conversation_history) > 10:
            del conversation_history[:-10]

        speak(answer)

    except requests.exceptions.ConnectionError:
        speak("I cannot connect to my AI brain.")

    except requests.exceptions.Timeout:
        speak("My response is taking too long.")

    except Exception as error:
        print("AI Error:", error)
        speak("Sorry, I encountered an error.")
def get_india_news():
    url = (
        "https://news.google.com/rss/search?"
        "q=India+news&hl=en-IN&gl=IN&ceid=IN:en"
    )

    try:
        response = requests.get(
            url,
            timeout=15,
            headers={"User-Agent": "Mozilla/5.0"}
        )

        response.raise_for_status()

        root = ET.fromstring(response.content)
        items = root.findall(".//item")

        headlines = []

        for item in items[:5]:
            title = item.findtext("title")

            if title:
                headlines.append(title)

        if not headlines:
            speak("I couldn't find any news headlines.")
            return

        speak("Here are the latest India news headlines.")

        for index, headline in enumerate(headlines, start=1):
            print(f"Headline {index}: {headline}")
            speak(f"Headline {index}. {headline}")

    except Exception as error:
        print("News error:", error)
        speak("Sorry, I couldn't retrieve the news right now.")

# =========================================================
# COMMAND ENGINE
#
# Return values:
# "continue" = remain in active command mode
# "standby"  = return to wake-word detection
# "exit"     = completely close the program
# =========================================================

def execute_command(command):

    command = command.lower().strip()

    print("Processing command:", command)

    # -----------------------------------------------------
    # STOP ACTIVE SESSION
    # -----------------------------------------------------

    if command in [
        "stop assistant",
        "stop listening",
        "go to standby",
        "standby mode",
        "sleep assistant"
    ]:

        speak("Stopping active session. Returning to standby.")
        return "standby"

    # -----------------------------------------------------
    # COMPLETELY EXIT
    # -----------------------------------------------------

    if command in [
        "exit assistant",
        "shutdown assistant",
        "quit assistant",
        "close assistant"
    ]:

        speak("Goodbye. Assistant shutting down.")
        return "exit"

    # -----------------------------------------------------
    # OPEN VS CODE
    # -----------------------------------------------------

    elif any(phrase in command for phrase in [
        "open vscode",
        "open vs code",
        "launch code",
        "open code editor",
        "start coding"
    ]):

        if launch_app("code"):
            speak("Opening Visual Studio Code.")

    # -----------------------------------------------------
    # OPEN TERMINAL
    # -----------------------------------------------------

    elif any(phrase in command for phrase in [
        "open terminal",
        "launch terminal",
        "start terminal"
    ]):

        if launch_app("x-terminal-emulator"):
            speak("Opening terminal.")

    # -----------------------------------------------------
    # OPEN FILE MANAGER
    # -----------------------------------------------------

    elif any(phrase in command for phrase in [
        "open files",
        "open file manager",
        "show my files",
        "open folders"
    ]):

        if launch_app("nautilus"):
            speak("Opening file manager.")

    # -----------------------------------------------------
    # OPEN BROWSER
    # -----------------------------------------------------

    elif any(phrase in command for phrase in [
        "open browser",
        "open chrome",
        "open google",
        "launch browser",
        "search the internet"
    ]):

        try:
            webbrowser.open("https://www.google.com")
            speak("Opening your browser.")

        except Exception as error:
            print("Browser error:", error)
            speak("Sorry, I couldn't open the browser.")

    # -----------------------------------------------------
    # OPEN PROJECT
    # -----------------------------------------------------

    elif any(phrase in command for phrase in [
        "open python project",
        "open assistant project",
        "open my project"
    ]):

        project_path = os.path.expanduser(
            "~/Documents/personal_assistant"
        )

        if os.path.exists(project_path):

            if launch_app("code", project_path):
                speak("Opening my personal assistant project.")

        else:
            speak("I couldn't find my project folder.")

    # -----------------------------------------------------
    # GREETINGS
    # -----------------------------------------------------

    elif command in [
        "hello",
        "hi",
        "hey",
        "hello assistant",
        "hey assistant"
    ]:

        speak("Hello! How can I help you?")

    # -----------------------------------------------------
    # HOW ARE YOU
    # -----------------------------------------------------

    elif "how are you" in command:

        speak("I am running perfectly. Ready to help you.")

    # -----------------------------------------------------
    # NAME
    # -----------------------------------------------------

    elif "your name" in command:

        speak("I am your personal laptop assistant.")

        # -----------------------------------------------------
    # NEWS
    # -----------------------------------------------------

    elif any(word in command for word in [
        "news",
        "headlines",
        "latest updates",
        "latest news",
        "breaking news"
    ]):

        get_india_news()
    # -----------------------------------------------------
    # TIME
    # -----------------------------------------------------

    elif re.search(r"\btime\b", command):
        current_time = datetime.now().strftime("%I:%M %p")
        speak(f"The current time is {current_time}")

    # -----------------------------------------------------
    # DATE
    # -----------------------------------------------------

    elif re.search(r"\b(date|today|day)\b", command):
        current_date = datetime.now().strftime("%d %B %Y")
        speak(f"Today's date is {current_date}")

    # -----------------------------------------------------
    # JOKE
    # -----------------------------------------------------

    elif "joke" in command:

        speak(
            "Why did the computer go to the doctor? "
            "Because it had a virus!"
        )

    # -----------------------------------------------------
    # AI FALLBACK
    # -----------------------------------------------------

    else:

        ask_ai(command)

    return "continue"


# =========================================================
# AUDIO HELPERS
# =========================================================

def calculate_volume(frame):

    if len(frame) == 0:
        return 0

    return int(
        np.sqrt(
            np.mean(frame.astype(np.float32) ** 2)
        )
    )


def calibrate_microphone(stream):

    print("Calibrating background noise...")

    noise_levels = []

    for _ in range(12):

        audio_data = stream.read(
            AUDIO_CHUNK,
            exception_on_overflow=False
        )

        frame = np.frombuffer(
            audio_data,
            dtype=np.int16
        )

        noise_levels.append(calculate_volume(frame))

    ambient_noise = int(np.mean(noise_levels))

    speech_threshold = max(
        ambient_noise * 1.8,
        220
    )

    print("Ambient volume:", ambient_noise)
    print("Command speech threshold:", speech_threshold)

    return speech_threshold


def clear_audio_buffer(stream, chunks_to_discard=10):

    try:

        for _ in range(chunks_to_discard):

            stream.read(
                AUDIO_CHUNK,
                exception_on_overflow=False
            )

    except Exception as error:

        print("Audio buffer clearing warning:", error)


# =========================================================
# COMMAND RECORDING
# =========================================================

def capture_command(stream, speech_threshold):

    print("\n🎤 Listening for your command...")

    recorded_frames = []

    speech_started = False
    silence_chunks = 0

    # Keep a small pre-buffer so the beginning of the
    # command is not accidentally cut off.
    pre_buffer = deque(maxlen=5)

    max_chunks = int(
        COMMAND_MAX_DURATION * AUDIO_RATE / AUDIO_CHUNK
    )

    timeout_chunks = int(
        COMMAND_TIMEOUT * AUDIO_RATE / AUDIO_CHUNK
    )

    silence_limit = max(
        1,
        int(SILENCE_DURATION * AUDIO_RATE / AUDIO_CHUNK)
    )

    for chunk_number in range(max_chunks):

        audio_data = stream.read(
            AUDIO_CHUNK,
            exception_on_overflow=False
        )

        frame = np.frombuffer(
            audio_data,
            dtype=np.int16
        )

        volume = calculate_volume(frame)

        # Before speech begins, maintain pre-buffer.
        if not speech_started:

            pre_buffer.append(audio_data)

            if volume >= speech_threshold:

                speech_started = True

                print("Speech detected!")

                # Include previous audio frames.
                recorded_frames.extend(pre_buffer)

                pre_buffer.clear()

        else:

            recorded_frames.append(audio_data)

            if volume < speech_threshold:
                silence_chunks += 1

            else:
                silence_chunks = 0

            if silence_chunks >= silence_limit:
                break

        # Command timeout.
        if not speech_started and chunk_number >= timeout_chunks:

            print("No command detected.")
            return None

    if not recorded_frames:
        return None

    audio_bytes = b"".join(recorded_frames)

    return sr.AudioData(
        audio_bytes,
        AUDIO_RATE,
        2
    )


# =========================================================
# COMMAND RECOGNITION
# =========================================================

def recognize_command(command_audio):

    try:

        print("Processing speech...")

        command = recognizer.recognize_google(
            command_audio,
            language="en-IN"
        )

        print("You:", command)

        return command

    except sr.UnknownValueError:

        print("Speech recognition could not understand audio.")
        speak("Sorry, I couldn't understand.")

        return None

    except sr.RequestError as error:

        print("Speech recognition service error:", error)

        speak("Speech recognition service is unavailable.")

        return None

    except Exception as error:

        print("Recognition error:", error)

        speak("Sorry, something went wrong.")

        return None


# =========================================================
# ACTIVE COMMAND MODE
# =========================================================
# =========================================================
# SPEECH INTERRUPTION DETECTOR
# =========================================================

def monitor_speech_for_interrupt():
    print("🎧 Monitor called")
    global tts_process
    global microphone_stream
    global speech_threshold_global
    global interrupt_frames
    global interrupt_speech_started
    global interrupt_silence_chunks

    print("MIC STREAM:", microphone_stream)
    if microphone_stream is None:
        return

    if tts_process is None or tts_process.poll() is not None:
        return

    try:
        audio_data = microphone_stream.read(
            AUDIO_CHUNK,
            exception_on_overflow=False
        )

    except Exception as error:
        print("Interrupt microphone error:", error)
        return

    frame = np.frombuffer(audio_data, dtype=np.int16)
    volume = calculate_volume(frame)

    silence_limit = max(
        1,
        int(SILENCE_DURATION * AUDIO_RATE / AUDIO_CHUNK)
    )

    # Detect when the user starts speaking
    if not interrupt_speech_started:

        if volume >= speech_threshold_global:
            interrupt_speech_started = True
            interrupt_frames.append(audio_data)

            print("🎤 Interrupt voice detected!")
        return

    # Continue collecting the user's voice
    interrupt_frames.append(audio_data)

    if volume < speech_threshold_global:
        interrupt_silence_chunks += 1
    else:
        interrupt_silence_chunks = 0

    # Wait until the user finishes speaking
    if interrupt_silence_chunks < silence_limit:
        return

    # Prepare captured audio
    audio_bytes = b"".join(interrupt_frames)

    command_audio = sr.AudioData(
        audio_bytes,
        AUDIO_RATE,
        2
    )

    # Reset capture state
    interrupt_frames = []
    interrupt_speech_started = False
    interrupt_silence_chunks = 0

    try:

        print("Checking for interruption...")

        command = recognizer.recognize_google(
            command_audio,
            language="en-IN"
        ).lower().strip()

        print("During speech:", command)

        interrupt_phrases = [
            "stop speaking",
            "jarvis stop",
            "stop talking",
            "stop voice",
            "stop assistant",
            "interrupt"
        ]

        if any(phrase in command for phrase in interrupt_phrases):

            if tts_process is not None and tts_process.poll() is None:

                print("🛑 Speech interrupted!")

                tts_process.terminate()

    except sr.UnknownValueError:
        pass

    except sr.RequestError:
        print("Interrupt recognition service unavailable.")

    except Exception as error:
        print("Interrupt detection error:", error)
def active_mode(stream, speech_threshold):

    print("\n" + "=" * 45)
    print("🔓 ACTIVE SESSION")
    print("You can give multiple commands.")
    print("Say 'Stop assistant' to return to standby.")
    print("Say 'Exit assistant' to close Jarvis.")
    print("=" * 45)

    speak("Access granted. Yes, I'm listening.")
    clear_audio_buffer(stream, chunks_to_discard=10)

    while True:

        # Listen for the next command.
        command_audio = capture_command(
            stream,
            speech_threshold
        )

        # If no speech is detected, remain active.
        if command_audio is None:

            print("Still in active mode. Listening again...")
            continue

        command = recognize_command(command_audio)

        if command is None:
            continue

        # Execute command.
        result = execute_command(command)

        # User requested standby.
        if result == "standby":

            clear_audio_buffer(
                stream,
                chunks_to_discard=12
            )

            return "standby"

        # User requested full shutdown.
        elif result == "exit":

            return "exit"

        # Continue the active session.
        else:

            clear_audio_buffer(
                stream,
                chunks_to_discard=8
            )

            print("\n🔄 Ready for your next command.")

            # Do not say wake word again.
            # Just keep listening.


# =========================================================
# MAIN PROGRAM
# =========================================================

def main():

    speak("Personal assistant started.")
    speak("Say Hey Jarvis when you need me.")

    audio = pyaudio.PyAudio()

    stream = None

    running = True

    last_activation = 0

    wake_scores = deque(
        maxlen=WAKE_WINDOW_FRAMES
    )

    try:

        stream = audio.open(
            rate=AUDIO_RATE,
            channels=CHANNELS,
            format=pyaudio.paInt16,
            input=True,
            frames_per_buffer=AUDIO_CHUNK
        )

        speech_threshold = calibrate_microphone(stream)
        global microphone_stream, speech_threshold_global

        microphone_stream = stream
        speech_threshold_global = speech_threshold

        print("\nWake sensitivity:", WAKE_THRESHOLD)

        print(
            "Wake confirmation:",
            WAKE_REQUIRED_HITS,
            "hits in",
            WAKE_WINDOW_FRAMES,
            "frames"
        )

        print("\n🤖 Assistant is ready!")

        print("Listening for 'Hey Jarvis'...")

        # =================================================
        # STANDBY MODE
        # =================================================

        while running:

            audio_data = stream.read(
                AUDIO_CHUNK,
                exception_on_overflow=False
            )

            frame = np.frombuffer(
                audio_data,
                dtype=np.int16
            )

            volume = calculate_volume(frame)

            predictions = wake_model.predict(frame)

            score = (
                max(predictions.values())
                if predictions
                else 0.0
            )

            current_time = time.monotonic()

            wake_scores.append(score)

            wake_hits = sum(
                s >= WAKE_THRESHOLD
                for s in wake_scores
            )

            print(
                f"\rVolume: {volume:5d} | "
                f"Wake score: {score:.3f} | "
                f"Hits: {wake_hits}/{WAKE_REQUIRED_HITS}",
                end="",
                flush=True
            )

            # Wake confirmation.
            if (
                len(wake_scores) == WAKE_WINDOW_FRAMES
                and wake_hits >= WAKE_REQUIRED_HITS
                and current_time - last_activation >= WAKE_COOLDOWN
            ):

                last_activation = current_time

                wake_scores.clear()

                print("\n\n🔔 HEY JARVIS DETECTED!")

                print(f"Confidence: {score:.3f}")

                # Currently wake-word based.
                # Speaker verification will be added
                # in a separate milestone.
                clear_audio_buffer(
                    stream,
                    chunks_to_discard=5
                )

                # Enter continuous active mode.
                result = active_mode(
                    stream,
                    speech_threshold
                )

                if result == "exit":

                    running = False

                elif result == "standby":

                    wake_scores.clear()

                    clear_audio_buffer(
                        stream,
                        chunks_to_discard=12
                    )

                    print("\n🔇 Returning to standby.")

                    print("Listening for 'Hey Jarvis'...")

    except KeyboardInterrupt:

        speak("Assistant stopped.")

    except Exception as error:

        print("\nUnexpected error:", error)

        speak("Something went wrong.")

    finally:

        if stream is not None:

            try:

                if stream.is_active():
                    stream.stop_stream()

                stream.close()

            except Exception as error:

                print("Stream cleanup error:", error)

        audio.terminate()

        print("Audio resources released.")


# =========================================================
# START PROGRAM
# =========================================================

if __name__ == "__main__":
    main()