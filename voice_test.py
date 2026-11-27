import speech_recognition as sr

# Create recognizer
recognizer = sr.Recognizer()

# Access microphone
mic = sr.Microphone()

print("🤖 Personal Assistant Started!")
print("Microphone is ready.")

with mic as source:
    print("Adjusting for background noise...")
    recognizer.adjust_for_ambient_noise(source, duration=2)

    print("\n🎤 Speak something...")
    audio = recognizer.listen(source)

print("Processing your voice...")

try:
    text = recognizer.recognize_google(audio)

    print("\nYou said:", text)

except sr.UnknownValueError:
    print("Sorry, I couldn't understand your voice.")

except sr.RequestError:
    print("Speech recognition service is unavailable.")