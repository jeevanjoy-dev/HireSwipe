
from app.services.llm_service import generate_response


try:
    response = generate_response(
        messages=[
            {
                "role": "system",
                "content": "You are an AI assistant helping with resume analysis."
            },
            {
                "role": "user",
                "content": "Explain why resume skill extraction is important in a recruitment platform in two sentences."
            }
        ],
        temperature=0.2,
        max_completion_tokens=200
    )

    print("LLM service working successfully!")
    print("\nGenerated response:\n")
    print(response)

except Exception as error:
    print("LLM service test failed!")
    print(type(error).__name__, error)
