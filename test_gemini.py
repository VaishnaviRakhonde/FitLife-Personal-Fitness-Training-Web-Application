from dotenv import load_dotenv
from google import genai
import os

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

try:
    client = genai.Client(api_key=api_key)

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents="You are FitLife AI, a friendly fitness assistant. Introduce yourself in two sentences."
    )

    print("\n========== FITLIFE AI RESPONSE ==========\n")
    print(response.text)
    print("\n========== TEST COMPLETED ===============")

except Exception as e:
    print("\nGemini Error:", e)