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
import re
import xml.etree.ElementTree as ET
import json
import urllib.parse


# =========================================================
# INITIALIZATION
# =========================================================

recognizer = sr.Recognizer()
conversation_history = []

microphone_stream = None
speech_threshold_global = 220


# =========================================================
# WAKE WORD CONFIGURATION
# =========================================================

MODEL_PATH = os.path.join(
    os.path.dirname(__file__),
    "venv",
    "lib",
    "python3.14",
    "site-packages",
    "openwakeword",
    "resources",
    "models",
    "hey_jarvis_v0.1.onnx"
)

if not os.path.exists(MODEL_PATH):
    raise FileNotFoundError(
        f"Wake word model not found: {MODEL_PATH}"
    )

wake_model = Model(
    wakeword_model_paths=[MODEL_PATH]
)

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

def speak(text):

    if not text:
        return

    text = str(text)

    print("🤖 Assistant:", text)

    subprocess.run(
        [
            "espeak-ng",
            "-v", "en-us",
            "-s", "165",
            "-p", "45",
            text
        ],
        check=False
    )


# =========================================================
# AI CONFIGURATION
# =========================================================

OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_MODEL = "gemma3:1b"


# =========================================================
# APPLICATIONS
# =========================================================

APP_COMMANDS = {

    "vscode": ["code"],
    "visual studio code": ["code"],
    "vs code": ["code"],
    "code editor": ["code"],

    "terminal": ["x-terminal-emulator"],

    "files": ["nautilus"],
    "file manager": ["nautilus"],

    "calculator": ["gnome-calculator"],

    "settings": ["gnome-control-center"],

    "text editor": ["gedit"],
}


APP_ALIASES = {

    "code": "vscode",
    "vscode": "vscode",
    "vs code": "vscode",
    "visual studio code": "vscode",
    "code editor": "vscode",

    "terminal": "terminal",

    "files": "files",
    "file manager": "files",
    "nautilus": "files",

    "calculator": "calculator",

    "settings": "settings",

    "text editor": "text editor",
    "gedit": "text editor",
}


# =========================================================
# FOLDERS
# =========================================================

FOLDERS = {

    "home": os.path.expanduser("~"),

    "downloads": os.path.expanduser("~/Downloads"),

    "documents": os.path.expanduser("~/Documents"),

    "desktop": os.path.expanduser("~/Desktop"),

    "python projects": os.path.expanduser(
        "~/Documents/python projects"
    ),

    "jarvis project": os.path.expanduser(
        "~/Documents/personal_assistant"
    ),

    "personal assistant project": os.path.expanduser(
        "~/Documents/personal_assistant"
    ),
}


# =========================================================
# GEMMA SYSTEM PROMPT
# =========================================================

SYSTEM_PROMPT = """
You are Jarvis, an intelligent personal assistant running on Ubuntu.

Understand natural language.

Decide what the user wants.

You can either:
1. Answer conversationally.
2. Perform one action.
3. Perform multiple actions in sequence.

Return ONLY valid JSON.

FORMAT:

{
    "actions": [
        {
            "action": "chat",
            "target": "",
            "query": "",
            "value": ""
        }
    ],
    "response": "Your short conversational response"
}

AVAILABLE ACTIONS:

chat
open_url
launch_app
close_app
open_folder
google_search
youtube_search
find_file
time
date
news
battery
wifi
volume_up
volume_down
volume_set
brightness_up
brightness_down

=========================================================
WEBSITE ACTIONS
=========================================================

Open YouTube:
action = open_url
target = https://www.youtube.com

Open Google:
action = open_url
target = https://www.google.com

Open Gmail:
action = open_url
target = https://mail.google.com

Open GitHub:
action = open_url
target = https://github.com

=========================================================
APPLICATION ACTIONS
=========================================================

Open VS Code:
action = launch_app
target = vscode

Open terminal:
action = launch_app
target = terminal

Open calculator:
action = launch_app
target = calculator

Open file manager:
action = launch_app
target = files

Open settings:
action = launch_app
target = settings

Open text editor:
action = launch_app
target = text editor

=========================================================
CLOSE APPLICATIONS
=========================================================

Close VS Code:
action = close_app
target = vscode

Close Chrome:
action = close_app
target = chrome

Close Firefox:
action = close_app
target = firefox

Close terminal:
action = close_app
target = terminal

Close YouTube:
action = close_app
target = youtube

=========================================================
SEARCH
=========================================================

Google search:
action = google_search
query = search terms

YouTube search:
action = youtube_search
query = search terms

=========================================================
FOLDERS
=========================================================

Open Downloads:
action = open_folder
target = downloads

Open Documents:
action = open_folder
target = documents

Open Desktop:
action = open_folder
target = desktop

Open Home:
action = open_folder
target = home

Open Python projects:
action = open_folder
target = python projects

Open Jarvis project:
action = open_folder
target = jarvis project

=========================================================
SYSTEM ACTIONS
=========================================================

Find a file:
action = find_file
query = filename

Time:
action = time

Date:
action = date

News:
action = news

Battery:
action = battery

Wi-Fi:
action = wifi

Increase volume:
action = volume_up

Decrease volume:
action = volume_down

Set volume:
action = volume_set
value = percentage

Increase brightness:
action = brightness_up

Decrease brightness:
action = brightness_down

=========================================================
MULTIPLE ACTIONS
=========================================================

User: Open YouTube and search for Verilog tutorials.

Actions:
1. open_url -> https://www.youtube.com
2. youtube_search -> Verilog tutorials

User: Search Google for embedded jobs and open VS Code.

Actions:
1. google_search -> embedded jobs
2. launch_app -> vscode

User: Tell me the time and battery level.

Actions:
1. time
2. battery

User: Open my Python project in VS Code.

Actions:
1. open_folder -> python projects
2. launch_app -> vscode

=========================================================
CONVERSATION
=========================================================

For greetings, explanations, questions, jokes, and normal
conversation, use chat.

Be friendly and conversational.

Keep spoken answers short.

=========================================================
IMPORTANT RULES
=========================================================

- Use only the available actions.
- Never invent Python functions.
- Never generate shell commands.
- Never execute arbitrary terminal commands.
- Never delete files.
- Never install software.
- Never send emails or messages.
- Never purchase anything.
- Never perform sensitive operations without confirmation.
- If an action is unavailable, say it is not supported.
- Do not claim an action succeeded unless it was executed.
- Return valid JSON only.
"""


# =========================================================
# APPLICATION LAUNCHER
# =========================================================

def launch_app(app_name):

    app_name = app_name.lower().strip()

    app_name = APP_ALIASES.get(
        app_name,
        app_name
    )

    if app_name not in APP_COMMANDS:

        return False, f"{app_name} is not configured."

    command = APP_COMMANDS[app_name]

    executable = shutil.which(command[0])

    if not executable:

        return False, f"{app_name} is not installed."

    try:

        subprocess.Popen(
            [executable, *command[1:]]
        )

        return True, f"Opening {app_name}."

    except Exception as error:

        print("Launch error:", error)

        return False, "I couldn't open that application."


# =========================================================
# OPEN WEBSITE
# =========================================================

def open_website(url):

    url = str(url).strip()

    if not url.startswith(("https://", "http://")):

        return False, "I can only open normal websites."

    try:

        webbrowser.open(url)

        return True, "Opening website."

    except Exception as error:

        print("Website error:", error)

        return False, "I couldn't open that website."


# =========================================================
# SEARCH
# =========================================================

def search_web(query, platform="google"):

    query = str(query).strip()

    if not query:

        return False, "What should I search for?"

    if platform == "youtube":

        url = (
            "https://www.youtube.com/results?search_query="
            + urllib.parse.quote(query)
        )

    else:

        url = (
            "https://www.google.com/search?q="
            + urllib.parse.quote(query)
        )

    return open_website(url)


# =========================================================
# OPEN FOLDER
# =========================================================

def open_folder(folder_name):

    folder_name = str(folder_name).lower().strip()

    path = FOLDERS.get(folder_name)

    if path is None:

        candidate = os.path.abspath(
            os.path.expanduser(folder_name)
        )

        home = os.path.abspath(
            os.path.expanduser("~")
        )

        if candidate.startswith(home):

            path = candidate

    if not path or not os.path.isdir(path):

        return False, "I couldn't find that folder."

    try:

        subprocess.Popen(
            ["nautilus", path]
        )

        return True, "Opening folder."

    except Exception as error:

        print("Folder error:", error)

        return False, "I couldn't open that folder."


# =========================================================
# FIND FILE
# =========================================================

def find_file(query):

    query = str(query).lower().strip()

    if not query:

        return False, "Tell me the name of the file."

    roots = [

        os.path.expanduser("~/Documents"),

        os.path.expanduser("~/Downloads"),

        os.path.expanduser("~/Desktop"),
    ]

    matches = []

    for root in roots:

        if not os.path.isdir(root):
            continue

        for current, folders, files in os.walk(root):

            folders[:] = [

                folder for folder in folders

                if not folder.startswith(".")
            ]

            for filename in files:

                if query in filename.lower():

                    matches.append(
                        os.path.join(current, filename)
                    )

                    if len(matches) >= 5:
                        break

            if len(matches) >= 5:
                break

        if len(matches) >= 5:
            break

    if not matches:

        return False, "I couldn't find that file."

    print("\nFiles found:")

    for index, path in enumerate(matches, start=1):

        print(f"{index}. {path}")

    if len(matches) == 1:

        subprocess.Popen(
            [
                "nautilus",
                "--select",
                matches[0]
            ]
        )

        return True, "I found the file and opened its location."

    return True, (
        "I found several matching files. "
        "Their locations are displayed in the terminal."
    )


# =========================================================
# SYSTEM INFORMATION
# =========================================================

def get_time():

    return datetime.now().strftime("%I:%M %p")


def get_date():

    return datetime.now().strftime(
        "%A, %d %B %Y"
    )


def get_battery():

    try:

        devices = subprocess.check_output(
            ["upower", "-e"],
            text=True,
            timeout=5
        )

        battery = next(
            (
                item.strip()

                for item in devices.splitlines()

                if "battery" in item.lower()
            ),
            None
        )

        if not battery:

            return False, "I couldn't find battery information."

        details = subprocess.check_output(
            ["upower", "-i", battery],
            text=True,
            timeout=5
        )

        match = re.search(
            r"percentage:\s*(.+)",
            details
        )

        if match:

            return True, (
                "Your battery is at "
                + match.group(1)
            )

        return False, "I couldn't read the battery level."

    except Exception as error:

        print("Battery error:", error)

        return False, "Battery information is unavailable."


def get_wifi():

    try:

        output = subprocess.check_output(
            [
                "nmcli",
                "-t",
                "-f",
                "WIFI,STATE",
                "general"
            ],
            text=True,
            timeout=5
        )

        return True, "Network status: " + output.strip()

    except Exception as error:

        print("Wi-Fi error:", error)

        return False, "I couldn't check the network."


# =========================================================
# VOLUME CONTROL
# =========================================================

def change_volume(direction):

    if not shutil.which("pactl"):

        return False, "Volume control is unavailable."

    amount = (
        "5%+"
        if direction == "up"
        else "5%-"
    )

    try:

        subprocess.run(
            [
                "pactl",
                "set-sink-volume",
                "@DEFAULT_SINK@",
                amount
            ],
            check=True,
            timeout=5
        )

        if direction == "up":

            return True, "Volume increased."

        return True, "Volume decreased."

    except Exception as error:

        print("Volume error:", error)

        return False, "I couldn't change the volume."


def set_volume(value):

    try:

        value = max(
            0,
            min(100, int(value))
        )

        subprocess.run(
            [
                "pactl",
                "set-sink-volume",
                "@DEFAULT_SINK@",
                f"{value}%"
            ],
            check=True,
            timeout=5
        )

        return True, f"Volume set to {value} percent."

    except Exception as error:

        print("Volume error:", error)

        return False, "I couldn't set the volume."


# =========================================================
# BRIGHTNESS
# =========================================================

def change_brightness(direction):

    if not shutil.which("brightnessctl"):

        return False, (
            "Brightness control is currently unavailable. "
            "Brightnessctl is not installed."
        )

    amount = (
        "5%+"
        if direction == "up"
        else "5%-"
    )

    try:

        subprocess.run(
            ["brightnessctl", "set", amount],
            check=True,
            timeout=5
        )

        if direction == "up":

            return True, "Brightness increased."

        return True, "Brightness decreased."

    except Exception as error:

        print("Brightness error:", error)

        return False, "I couldn't change brightness."


# =========================================================
# NEWS
# =========================================================

def get_india_news():

    url = (
        "https://news.google.com/rss/search?"
        "q=India+news&hl=en-IN&gl=IN&ceid=IN:en"
    )

    try:

        response = requests.get(
            url,
            timeout=15,
            headers={
                "User-Agent": "Mozilla/5.0"
            }
        )

        response.raise_for_status()

        root = ET.fromstring(response.content)

        items = root.findall(".//item")

        headlines = []

        for item in items:

            title = item.findtext("title")

            if title and title not in headlines:

                headlines.append(title)

            if len(headlines) >= 5:
                break

        if not headlines:

            return False, "I couldn't find headlines."

        print("\nIndia news:")

        for index, headline in enumerate(
            headlines,
            start=1
        ):

            print(f"{index}. {headline}")

        speak("Here are the latest India news headlines.")

        for index, headline in enumerate(
            headlines,
            start=1
        ):

            speak(
                f"Headline {index}. {headline}"
            )

        return True, "News finished."

    except Exception as error:

        print("News error:", error)

        return False, "I couldn't retrieve the news."


# =========================================================
# CLOSE APPLICATION
# =========================================================

def close_app(app_name):

    if not shutil.which("wmctrl"):

        return False, (
            "Window closing is unavailable. "
            "Please install wmctrl."
        )

    app_name = str(app_name).lower().strip()

    # Match application names and window classes.
    aliases = {

        "youtube": ["youtube"],

        "chrome": [
            "google-chrome",
            "chrome"
        ],

        "google chrome": [
            "google-chrome",
            "chrome"
        ],

        "firefox": [
            "firefox"
        ],

        "vscode": [
            "code",
            "visual studio code"
        ],

        "vs code": [
            "code",
            "visual studio code"
        ],

        "visual studio code": [
            "code",
            "visual studio code"
        ],

        "terminal": [
            "terminal",
            "gnome-terminal",
            "x-terminal"
        ],

        "calculator": [
            "calculator"
        ],

        "files": [
            "nautilus",
            "files"
        ],

        "file manager": [
            "nautilus",
            "files"
        ],

        "settings": [
            "settings",
            "gnome-control-center"
        ],
    }

    search_terms = aliases.get(
        app_name,
        [app_name]
    )

    try:

        windows = subprocess.check_output(
            ["wmctrl", "-lx"],
            text=True,
            timeout=5
        )

        matches = []

        for line in windows.splitlines():

            parts = line.split(None, 3)

            if len(parts) < 3:
                continue

            window_id = parts[0]

            window_class = parts[2].lower()

            window_title = (
                parts[3].lower()
                if len(parts) > 3
                else ""
            )

            combined = (
                window_class + " " + window_title
            )

            if any(
                term in combined
                for term in search_terms
            ):

                matches.append(window_id)

        if not matches:

            return False, (
                f"I couldn't find {app_name} open."
            )

        for window_id in matches:

            subprocess.run(
                [
                    "wmctrl",
                    "-ic",
                    window_id
                ],
                check=True,
                timeout=5
            )

        return True, f"Closing {app_name}."

    except Exception as error:

        print("Close error:", error)

        return False, "I couldn't close that window."


# =========================================================
# ACTION EXECUTION ENGINE
# =========================================================

def execute_action(
    action,
    target="",
    query="",
    value=""
):

    action = str(action).lower().strip()

    target = str(target).strip()

    query = str(query).strip()

    # -----------------------------------------------------
    # CHAT
    # -----------------------------------------------------

    if action == "chat":

        return True, "Chat"

    # -----------------------------------------------------
    # OPEN WEBSITE
    # -----------------------------------------------------

    elif action == "open_url":

        return open_website(target)

    # -----------------------------------------------------
    # APPLICATION
    # -----------------------------------------------------

    elif action == "launch_app":

        return launch_app(target)

    # -----------------------------------------------------
    # CLOSE APPLICATION
    # -----------------------------------------------------

    elif action == "close_app":

        return close_app(target)

    # -----------------------------------------------------
    # FOLDER
    # -----------------------------------------------------

    elif action == "open_folder":

        return open_folder(target)

    # -----------------------------------------------------
    # SEARCH
    # -----------------------------------------------------

    elif action == "google_search":

        return search_web(query, "google")

    elif action == "youtube_search":

        return search_web(query, "youtube")

    # -----------------------------------------------------
    # FIND FILE
    # -----------------------------------------------------

    elif action == "find_file":

        return find_file(query)

    # -----------------------------------------------------
    # TIME
    # -----------------------------------------------------

    elif action == "time":

        return True, "It is " + get_time()

    # -----------------------------------------------------
    # DATE
    # -----------------------------------------------------

    elif action == "date":

        return True, "Today is " + get_date()

    # -----------------------------------------------------
    # NEWS
    # -----------------------------------------------------

    elif action == "news":

        return get_india_news()

    # -----------------------------------------------------
    # BATTERY
    # -----------------------------------------------------

    elif action == "battery":

        return get_battery()

    # -----------------------------------------------------
    # WIFI
    # -----------------------------------------------------

    elif action == "wifi":

        return get_wifi()

    # -----------------------------------------------------
    # VOLUME
    # -----------------------------------------------------

    elif action == "volume_up":

        return change_volume("up")

    elif action == "volume_down":

        return change_volume("down")

    elif action == "volume_set":

        return set_volume(value)

    # -----------------------------------------------------
    # BRIGHTNESS
    # -----------------------------------------------------

    elif action == "brightness_up":

        return change_brightness("up")

    elif action == "brightness_down":

        return change_brightness("down")

    # -----------------------------------------------------
    # UNSUPPORTED
    # -----------------------------------------------------

    return False, (
        f"The action '{action}' is currently unsupported."
    )


# =========================================================
# AI COMMAND ENGINE
# =========================================================

def ask_ai(question):

    print("\n🧠 Gemma is thinking...")

    messages = [

        {
            "role": "system",
            "content": SYSTEM_PROMPT
        }

    ] + conversation_history[-10:] + [

        {
            "role": "user",
            "content": question
        }
    ]

    data = {

        "model": OLLAMA_MODEL,

        "messages": messages,

        "stream": False,

        "format": "json",

        "options": {
            "temperature": 0.1
        }
    }

    try:

        # -------------------------------------------------
        # ASK GEMMA
        # -------------------------------------------------

        response = requests.post(
            OLLAMA_URL,
            json=data,
            timeout=120
        )

        response.raise_for_status()

        raw = response.json()["message"]["content"]

        print("\n========== GEMMA PLAN ==========")

        print(raw)

        print("===============================")

        plan = json.loads(raw)

        response_text = plan.get(
            "response",
            ""
        )

        actions = plan.get(
            "actions",
            []
        )

        # -------------------------------------------------
        # SUPPORT OLD SINGLE-ACTION FORMAT
        # -------------------------------------------------

        if not actions and "action" in plan:

            actions = [

                {
                    "action": plan.get(
                        "action",
                        "chat"
                    ),

                    "target": plan.get(
                        "target",
                        ""
                    ),

                    "query": plan.get(
                        "query",
                        ""
                    ),

                    "value": plan.get(
                        "value",
                        ""
                    )
                }
            ]

        # -------------------------------------------------
        # VALIDATE ACTION LIST
        # -------------------------------------------------

        if not isinstance(actions, list):

            print("Invalid actions format.")

            speak(
                "I couldn't understand the action plan."
            )

            return

        # -------------------------------------------------
        # SAVE CONVERSATION
        # -------------------------------------------------

        conversation_history.append({

            "role": "user",

            "content": question
        })

        conversation_history.append({

            "role": "assistant",

            "content": response_text
        })

        if len(conversation_history) > 20:

            del conversation_history[:-20]

        # -------------------------------------------------
        # NORMAL CHAT
        # -------------------------------------------------

        if not actions:

            speak(
                response_text or "I'm listening."
            )

            return

        # -------------------------------------------------
        # EXECUTE ACTIONS
        # -------------------------------------------------

        results = []

        failures = []

        for item in actions:

            if not isinstance(item, dict):
                continue

            action = item.get(
                "action",
                "chat"
            )

            target = item.get(
                "target",
                ""
            )

            query = item.get(
                "query",
                ""
            )

            value = item.get(
                "value",
                ""
            )

            print("\nExecuting action:", action)

            # Chat entries are not executable tools.
            if action == "chat":
                continue

            success, result = execute_action(
                action,
                target,
                query,
                value
            )

            print(
                "ACTION RESULT:",
                success,
                result
            )

            results.append(
                (success, result)
            )

            if not success:

                failures.append(result)

        # -------------------------------------------------
        # SPEAK RESULTS
        # -------------------------------------------------

        if response_text:

            speak(response_text)

        elif results:

            for success, result in results:

                speak(result)

        # Report failures so the AI doesn't claim success.
        for failure in failures:

            speak(failure)

    # -----------------------------------------------------
    # ERRORS
    # -----------------------------------------------------

    except requests.exceptions.ConnectionError:

        print("Ollama connection error.")

        speak(
            "I can't connect to Gemma. "
            "Please check Ollama."
        )

    except requests.exceptions.Timeout:

        print("Gemma timeout.")

        speak(
            "Gemma is taking too long to respond."
        )

    except json.JSONDecodeError:

        print("Invalid JSON from Gemma.")

        speak(
            "I couldn't understand the action plan."
        )

    except Exception as error:

        print("AI error:", error)

        speak(
            "Sorry, something went wrong."
        )


# =========================================================
# COMMAND ENGINE
# =========================================================

def execute_command(command):

    command = command.lower().strip()

    print(
        "Processing command:",
        command
    )

    # -----------------------------------------------------
    # STANDBY
    # -----------------------------------------------------

    if command in [

        "stop assistant",
        "stop listening",
        "go to standby",
        "standby mode",
        "sleep assistant"
    ]:

        speak(
            "Returning to standby."
        )

        return "standby"

    # -----------------------------------------------------
    # EXIT
    # -----------------------------------------------------

    if command in [

        "exit assistant",
        "shutdown assistant",
        "quit assistant",
        "close assistant"
    ]:

        speak("Goodbye.")

        return "exit"

    # -----------------------------------------------------
    # EVERYTHING ELSE -> GEMMA
    # -----------------------------------------------------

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
            np.mean(
                frame.astype(np.float32) ** 2
            )
        )
    )


def calibrate_microphone(stream):

    print(
        "Calibrating background noise..."
    )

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

        noise_levels.append(
            calculate_volume(frame)
        )

    ambient_noise = int(
        np.mean(noise_levels)
    )

    speech_threshold = max(
        ambient_noise * 1.8,
        220
    )

    print(
        "Ambient volume:",
        ambient_noise
    )

    print(
        "Command speech threshold:",
        speech_threshold
    )

    return speech_threshold


def clear_audio_buffer(
    stream,
    chunks_to_discard=10
):

    try:

        for _ in range(chunks_to_discard):

            stream.read(
                AUDIO_CHUNK,
                exception_on_overflow=False
            )

    except Exception as error:

        print(
            "Audio buffer warning:",
            error
        )


# =========================================================
# COMMAND RECORDING
# =========================================================

def capture_command(
    stream,
    speech_threshold
):

    print(
        "\n🎤 Listening for your command..."
    )

    recorded_frames = []

    speech_started = False

    silence_chunks = 0

    pre_buffer = deque(
        maxlen=5
    )

    max_chunks = int(
        COMMAND_MAX_DURATION
        * AUDIO_RATE
        / AUDIO_CHUNK
    )

    timeout_chunks = int(
        COMMAND_TIMEOUT
        * AUDIO_RATE
        / AUDIO_CHUNK
    )

    silence_limit = max(
        1,
        int(
            SILENCE_DURATION
            * AUDIO_RATE
            / AUDIO_CHUNK
        )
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

        print(
            f"\rMic volume: {volume} | "
            f"Threshold: {speech_threshold}",
            end="",
            flush=True
        )

        # -------------------------------------------------
        # WAIT FOR SPEECH
        # -------------------------------------------------

        if not speech_started:

            pre_buffer.append(
                audio_data
            )

            if volume >= speech_threshold:

                speech_started = True

                print(
                    "\nSpeech detected!"
                )

                recorded_frames.extend(
                    pre_buffer
                )

                pre_buffer.clear()

        # -------------------------------------------------
        # RECORD SPEECH
        # -------------------------------------------------

        else:

            recorded_frames.append(
                audio_data
            )

            if volume < speech_threshold:

                silence_chunks += 1

            else:

                silence_chunks = 0

            if silence_chunks >= silence_limit:

                break

        # -------------------------------------------------
        # TIMEOUT
        # -------------------------------------------------

        if (
            not speech_started
            and chunk_number >= timeout_chunks
        ):

            print(
                "\nNo command detected."
            )

            return None

    if not recorded_frames:

        return None

    audio_bytes = b"".join(
        recorded_frames
    )

    return sr.AudioData(
        audio_bytes,
        AUDIO_RATE,
        2
    )


# =========================================================
# SPEECH RECOGNITION
# =========================================================

def recognize_command(command_audio):

    try:

        print(
            "Processing speech..."
        )

        command = recognizer.recognize_google(
            command_audio,
            language="en-IN"
        )

        print(
            "You:",
            command
        )

        return command

    except sr.UnknownValueError:

        print(
            "Speech recognition could not understand audio."
        )

        speak(
            "Sorry, I couldn't understand."
        )

        return None

    except sr.RequestError as error:

        print(
            "Speech recognition error:",
            error
        )

        speak(
            "Speech recognition service is unavailable."
        )

        return None

    except Exception as error:

        print(
            "Recognition error:",
            error
        )

        speak(
            "Sorry, something went wrong."
        )

        return None


# =========================================================
# ACTIVE MODE
# =========================================================

def active_mode(
    stream,
    speech_threshold
):

    print("\n" + "=" * 45)

    print(
        "🔓 ACTIVE SESSION"
    )

    print(
        "You can give multiple commands."
    )

    print(
        "Say 'Stop assistant' to return to standby."
    )

    print(
        "Say 'Exit assistant' to close Jarvis."
    )

    print("=" * 45)

    speak(
        "Access granted. Yes, I'm listening."
    )

    clear_audio_buffer(
        stream,
        chunks_to_discard=10
    )

    while True:

        command_audio = capture_command(
            stream,
            speech_threshold
        )

        # No speech
        if command_audio is None:

            print(
                "Still in active mode. Listening again..."
            )

            continue

        command = recognize_command(
            command_audio
        )

        if command is None:

            continue

        result = execute_command(
            command
        )

        # Return to standby
        if result == "standby":

            clear_audio_buffer(
                stream,
                chunks_to_discard=12
            )

            return "standby"

        # Exit program
        elif result == "exit":

            return "exit"

        # Continue listening
        else:

            clear_audio_buffer(
                stream,
                chunks_to_discard=8
            )

            print(
                "\n🔄 Ready for your next command."
            )


# =========================================================
# MAIN PROGRAM
# =========================================================

def main():

    speak(
        "Personal assistant started."
    )

    speak(
        "Say Hey Jarvis when you need me."
    )

    audio = pyaudio.PyAudio()

    stream = None

    running = True

    last_activation = 0

    wake_scores = deque(
        maxlen=WAKE_WINDOW_FRAMES
    )

    try:

        # -------------------------------------------------
        # OPEN MICROPHONE
        # -------------------------------------------------

        stream = audio.open(
            rate=AUDIO_RATE,
            channels=CHANNELS,
            format=pyaudio.paInt16,
            input=True,
            frames_per_buffer=AUDIO_CHUNK
        )

        speech_threshold = calibrate_microphone(
            stream
        )

        global microphone_stream
        global speech_threshold_global

        microphone_stream = stream

        speech_threshold_global = (
            speech_threshold
        )

        print(
            "\nWake sensitivity:",
            WAKE_THRESHOLD
        )

        print(
            "Wake confirmation:",
            WAKE_REQUIRED_HITS,
            "hits in",
            WAKE_WINDOW_FRAMES,
            "frames"
        )

        print(
            "\n🤖 Assistant is ready!"
        )

        print(
            "Listening for 'Hey Jarvis'..."
        )

        # =================================================
        # STANDBY LOOP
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

            volume = calculate_volume(
                frame
            )

            predictions = wake_model.predict(
                frame
            )

            score = (
                max(predictions.values())
                if predictions
                else 0.0
            )

            current_time = time.monotonic()

            wake_scores.append(
                score
            )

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

            # -------------------------------------------------
            # WAKE WORD DETECTED
            # -------------------------------------------------

            if (

                len(wake_scores)
                == WAKE_WINDOW_FRAMES

                and wake_hits
                >= WAKE_REQUIRED_HITS

                and current_time
                - last_activation
                >= WAKE_COOLDOWN

            ):

                last_activation = (
                    current_time
                )

                wake_scores.clear()

                print(
                    "\n\n🔔 HEY JARVIS DETECTED!"
                )

                print(
                    f"Confidence: {score:.3f}"
                )

                clear_audio_buffer(
                    stream,
                    chunks_to_discard=5
                )

                result = active_mode(
                    stream,
                    speech_threshold
                )

                # -------------------------------------------------
                # EXIT
                # -------------------------------------------------

                if result == "exit":

                    running = False

                # -------------------------------------------------
                # RETURN TO STANDBY
                # -------------------------------------------------

                elif result == "standby":

                    wake_scores.clear()

                    clear_audio_buffer(
                        stream,
                        chunks_to_discard=12
                    )

                    print(
                        "\n🔇 Returning to standby."
                    )

                    print(
                        "Listening for 'Hey Jarvis'..."
                    )

    except KeyboardInterrupt:

        speak(
            "Assistant stopped."
        )

    except Exception as error:

        print(
            "\nUnexpected error:",
            error
        )

        speak(
            "Something went wrong."
        )

    finally:

        # -------------------------------------------------
        # CLEANUP
        # -------------------------------------------------

        if stream is not None:

            try:

                if stream.is_active():

                    stream.stop_stream()

                stream.close()

            except Exception as error:

                print(
                    "Stream cleanup error:",
                    error
                )

        audio.terminate()

        print(
            "Audio resources released."
        )


# =========================================================
# START PROGRAM
# =========================================================

if __name__ == "__main__":

    main()