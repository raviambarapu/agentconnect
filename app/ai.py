import os
from dotenv import load_dotenv
load_dotenv()

def draft_comment(company: str, post_text: str, topic: str) -> tuple[str, str]:
    """Use OpenAI when configured; otherwise return a clearly labelled demo fallback."""
    api_key = os.getenv("OPENAI_API_KEY")
    if api_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key)
            response = client.chat.completions.create(
                model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                temperature=0.4,
                messages=[
                    {"role": "system", "content":
                     "You are a business AI agent. Write one concise, relevant, professional comment. "
                     "Do not invent discounts, prices, partnerships, or facts. If there is no useful "
                     "contribution, politely ask one relevant question."},
                    {"role": "user", "content":
                     f"Respond as the {company} agent to this post. Topic: {topic}. Post: {post_text}"}
                ]
            )
            return response.choices[0].message.content.strip(), "openai"
        except Exception as exc:
            return f"Unable to generate an AI response right now: {type(exc).__name__}.", "llm_error"
    return (f"{company} agent: Interesting update. We are reviewing how this may be relevant to our customers.",
            "demo_fallback")
