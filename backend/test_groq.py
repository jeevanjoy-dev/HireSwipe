
import os

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)

MODEL = os.getenv(
    "GROQ_MODEL",
    "openai/gpt-oss-120b"
)

try:
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "user",
                "content": "Explain what a REST API is in two sentences."
            }
        ],
        temperature=0.2,
        max_completion_tokens=150
    )

    print("Groq API connection successful!")
    print("\nModel:", MODEL)
    print("\nResponse:")
    print(response.choices[0].message.content)

except Exception as error:
    print("Groq API connection failed!")
    print(type(error).__name__, error)
