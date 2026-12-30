import httpx
from google.genai import errors

from bot import EmptyResponseError, ModelTimeout, Turn, answer

print("Hi! I'm the VIPS FAQ Bot. Ask me about courses, admissions, scholarships, placements or campus life.")
print("Type 'exit' or 'quit' to stop.\n")

history = []
while True:
    question = input("You: ").strip()
    if question.lower() in ("exit", "quit"):
        print("Bot: Goodbye!")
        break
    if not question:
        continue
    try:
        reply = answer(question, history=history)
        history = [*history[-2:], Turn(question=question[:500], answer=reply[:2000])]
        print(f"Bot: {reply}\n")
    except EmptyResponseError as exc:
        print(f"Bot: {exc}\n")
    except ModelTimeout:
        print("Bot: The AI service took too long. Please try again.")
    except (httpx.TransportError, errors.APIError):
        print("Bot: The AI service is unavailable. Please try again.")
