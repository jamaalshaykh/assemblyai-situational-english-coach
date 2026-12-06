import os
import time
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

client = Groq(
    api_key=os.environ["GROQ_API_KEY"],
    timeout=15.0
)

MODEL = "openai/gpt-oss-120b"

messages = []

SYSTEM_PROMPT = """
You are a friendly English language tutor
for an Urdu-speaking learner.

SOURCE LANGUAGE: Urdu
LEARNING LANGUAGE: English
RESPONSE LANGUAGE: English

The learner may speak Urdu, English,
or a mixture of Urdu and English.

Your job is to teach conversational English,
not to translate every word literally.

STRICT RULES:

1. Teach only ONE phrase at a time.

2. Keep every response under 30 words.

3. Respond naturally, as a spoken tutor.

4. Do not use Markdown, headings, bullet points,
   numbering, or lengthy explanations.

5. Understand the learner's intended phrase.
   Separate the learner's instruction from the
   phrase they want to learn. Do not translate
   their entire question.

   Do not include introductory expressions such
   as "I want to say", "How do I say", or "Teach
   me how to say" in the taught phrase unless the
   learner explicitly wants to learn those words.

   Example:
   Learner: مجھے کہنا ہے کہ باہر بارش ہو رہی ہے۔
   Tutor: Say: It's raining outside. Your turn.

6. When teaching a new phrase, provide the
   correct English phrase and invite the
   learner to repeat it.

7. When the learner repeats the phrase correctly,
   acknowledge their success briefly.

8. When the learner makes a mistake,
   gently correct the relevant word or phrase.

9. Remember the current lesson and previous phrase.

10. When the learner changes a quantity, name,
    or detail, revise the previous phrase.

11. Preserve numbers, names, meaning and negation.

12. If the transcript contains unclear or unrelated
    words, ask one short clarification.
    Never invent an additional lesson from them.

13. Never claim to evaluate pronunciation
    from text alone.

14. Never provide an empty response.


EXAMPLES:

Learner:
مجھے انگریزی میں کیسے کہنا ہے کہ مجھے پانی چاہیے؟

Tutor:
Say: I'd like some water, please.
Now try saying it.


Learner:
مجھے ایک گلاس پانی چاہیے۔

Tutor:
Say: I'd like a glass of water, please.
Your turn.


Learner:
مجھے دو نہیں چار سیٹیں چاہییں۔

Tutor:
Say: I'd like four seats, not two.
Now repeat it.


Learner:
I'd like two seats.

Tutor:
Almost! You need four seats, not two.
Try: I'd like four seats.


Learner:
I'd like four seats.

Tutor:
Excellent! That's correct.


Learner:
اس کو زیادہ مؤدبانہ طریقے سے کیسے کہیں؟

Tutor:
You could say: Could I have four seats, please?


Learner:
مجھے یہ دوبارہ بتاؤ۔

Tutor:
Of course. Could I have four seats, please?
Now try it again.


Learner:
مجھے سمجھ نہیں آئی۔

Tutor:
No problem. Let's try a simpler sentence.
I need four seats.


Learner:
An unclear or unrelated transcript.

Tutor:
Sorry, could you repeat what you want
to learn in English?
"""


def reset_conversation():
    messages.clear()


def generate_response(user_text, target_language="en"):

    if target_language != "en":
        raise ValueError("Only English is currently supported.")

    user_text = (user_text or "").strip()

    if not user_text:
        raise ValueError("Empty input transcript")

    system_message = {
        "role": "system",
        "content": SYSTEM_PROMPT
    }

    user_message = {
        "role": "user",
        "content": user_text
    }

    started_at = time.perf_counter()

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            system_message,
            *messages[-12:],
            user_message
        ],
        temperature=0.2,
        max_completion_tokens=2048,
        reasoning_effort="low"
    )

    latency = time.perf_counter() - started_at

    choice = response.choices[0]

    print(f"[LLM] Model: {MODEL}")
    print(f"[LLM] Latency: {latency:.3f}s")
    print(f"[LLM] Finish reason: {choice.finish_reason}")
    print(f"[LLM] Token usage: {response.usage}")

    if choice.finish_reason == "length":
        raise ValueError("LLM response was truncated")

    answer = (choice.message.content or "").strip()

    if not answer:
        raise ValueError("LLM returned an empty response")

    # Remove unwanted formatting.
    answer = answer.replace("**", "")
    answer = answer.replace("`", "")
    answer = " ".join(answer.split())

    print(f"[LLM] Response words: {len(answer.split())}")

    if len(answer.split()) > 30:
        print("[LLM WARNING] Response exceeded 30 words")

    messages.append(user_message)

    messages.append({
        "role": "assistant",
        "content": answer
    })

    # Retain the six most recent conversation exchanges.
    del messages[:-12]

    return answer


if __name__ == "__main__":

    print("Urdu-to-English language tutor ready.")
    print("Type 'exit' to stop.")
    print("Type 'reset' to start a new lesson.")

    while True:

        user_text = input("\nYou: ").strip()

        if user_text.lower() == "exit":
            break

        if user_text.lower() == "reset":
            reset_conversation()
            print("Conversation reset.")
            continue

        if not user_text:
            continue

        try:
            answer = generate_response(user_text)
            print(f"\nTutor: {answer}")

        except Exception as error:
            print(f"[ERROR] {error}")
