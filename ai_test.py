import requests

OLLAMA_URL = "http://localhost:11434/api/generate"

data = {
    "model": "gemma3:1b",
    "prompt": "Explain Python in 3 simple sentences.",
    "stream": False
}

print("Connecting to AI...")

try:
    response = requests.post(
        OLLAMA_URL,
        json=data,
        timeout=120
    )

    response.raise_for_status()

    result = response.json()

    print("\n🤖 AI Response:")
    print(result["response"])

except requests.exceptions.ConnectionError:
    print("Could not connect to Ollama. Is Ollama running?")

except requests.exceptions.Timeout:
    print("AI response timed out.")

except Exception as error:
    print("Error:", error)