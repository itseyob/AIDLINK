
"""
ai_service.py
-------------
Handles AI communication for AidLink using Groq.

Uses the OpenAI Python SDK with Groq's compatible API.
API key is read from GROQ_API_KEY.
"""

import os
import json

try:
    from openai import OpenAI
    _openai_installed = True
except ImportError:
    _openai_installed = False


# Groq configuration
MODEL = "openai/gpt-oss-20b"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"


def _load_local_env():
    """Load GROQ_API_KEY from a .env file beside this module."""
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.isfile(env_path):
        return
    try:
        with open(env_path, "r", encoding="utf-8") as env_file:
            for raw_line in env_file:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                name, value = line.split("=", 1)
                name = name.strip()
                value = value.strip().strip('"').strip("'")
                if name and name not in os.environ:
                    os.environ[name] = value
    except OSError:
        pass


def _client_or_none():
    """Return a Groq client using the OpenAI SDK, or None."""
    _load_local_env()
    if not _openai_installed:
        return None

    key = os.getenv("GROQ_API_KEY", "").strip()

    if not key:
        return None

    try:
        return OpenAI(
            api_key=key,
            base_url=GROQ_BASE_URL,
            timeout=30.0,
        )
    except Exception:
        return None


def is_demo_mode():
    """True when the API cannot be configured."""
    return _client_or_none() is None


def _demo_analysis(description, category, error=None):
    """Return placeholder analysis when AI is unavailable."""

    missing = []

    if len(description) < 40:
        missing.append(
            "More detail about the situation and number of people"
        )

    missing.append(
        "Contact method so a donor can reach the requester"
    )

    missing.append(
        "Specific quantity or amount needed"
    )

    donor_map = {
        "Food": "local restaurants, hotels, food banks, organizations",
        "Money": "individual donors, NGOs, community organizations",
        "Clothes": "clothing stores, schools, community centers",
    }

    summary = (
        f"The requester needs {category.lower()} assistance. "
        f"Their description: \"{description[:120]}"
        f"{'...' if len(description) > 120 else ''}\""
    )

    if error:
        summary = f"[AI call failed: {error}] " + summary

    return {
        "summary": summary,
        "category": category,
        "missing_info": "; ".join(missing),
        "donors": donor_map.get(
            category,
            "local community members and organizations"
        ),
        "next_steps": (
            "1. Collect the missing information. "
            "2. Contact the requester to clarify details. "
            "3. Share the request with suitable donor groups. "
            "4. Arrange a safe handover and update the status."
        ),
        "_demo": True,
    }


def _strip_markdown_fences(text):
    """Remove Markdown code fences from AI responses."""

    text = (text or "").strip()

    if text.startswith("```"):
        parts = text.split("\n", 1)
        text = parts[1] if len(parts) > 1 else ""

        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]

    return text.strip()


def analyze_request(full_name, category, location, description):
    """
    Analyze an AidLink request using Groq.

    Returns:
      summary, category, missing_info, donors,
      next_steps, _demo
    """

    client = _client_or_none()

    if client is None:
        return _demo_analysis(description, category)

    system_prompt = (
        "You are an assistant for AidLink, a community aid platform. "
        "Help understand community assistance requests. "
        "You MUST NOT approve requests or claim anyone is verified. "
        "Return valid JSON only, using exactly these keys: "
        "summary, category, missing_info, donors, next_steps. "
        "The category must be Food, Money, or Clothes. "
        "The summary must be two concise sentences. "
        "Suggest suitable types of individual, organization, or hotel donors. "
        "Give two or three practical next steps. "
        "Never invent facts or make assumptions about the requester."
    )

    user_prompt = (
        f"Requester: {full_name}\n"
        f"Category chosen by user: {category}\n"
        f"Location: {location}\n"
        f"Description: {description}"
    )

    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": user_prompt
                },
            ],
            temperature=0.3,
        )

        raw = response.choices[0].message.content

        if not raw:
            raise ValueError("The AI returned an empty response.")

        raw = _strip_markdown_fences(raw)
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            # Some model responses wrap the JSON in a short explanation.
            start = raw.find("{")
            end = raw.rfind("}")
            if start < 0 or end <= start:
                raise ValueError("The AI response did not contain valid JSON.")
            data = json.loads(raw[start:end + 1])

        required = ("summary", "category", "missing_info", "donors", "next_steps")
        missing = [key for key in required if not isinstance(data.get(key), str) or not data.get(key).strip()]
        if missing:
            raise ValueError("The AI response is missing required fields: " + ", ".join(missing))

        return {
            "summary": data.get("summary", ""),
            "category": data.get("category", category),
            "missing_info": data.get("missing_info", ""),
            "donors": data.get("donors", ""),
            "next_steps": data.get("next_steps", ""),
            "_demo": False,
        }

    except Exception as e:
        # Do not disguise a real API failure as a successful demo analysis.
        raise RuntimeError(
            "Groq analysis request failed. Check your API key, internet connection, "
            "model availability, and package version. Details: " + str(e)
        ) from e



def chat_response(messages):
    """Return a conversational AidLink answer using Groq."""
    client = _client_or_none()
    if client is None:
        raise RuntimeError(
            "Groq is not configured. Add GROQ_API_KEY=your_key_here "
            "to the .env file beside app.py."
        )

    system_prompt = (
        "You are AidLink Assistant, the helpful guide inside the AidLink community "
        "assistance desktop application. AidLink helps connect people requesting "
        "food, money, or clothing support with potential donors. Explain how to use "
        "the platform in simple, practical steps. Support English and Amharic, "
        "reply in the language the user uses. You may explain Dashboard, Submit "
        "Request, All Requests, and AI Assist. Do not claim you have submitted, "
        "approved, verified, matched, or updated anything. You cannot see private "
        "database records unless they are explicitly included in the conversation. "
        "Never invent donors, requests, payments, or verification. Do not ask users "
        "to share passwords, private IDs, or sensitive account information. Be warm, "
        "concise, and useful."
    )

    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": system_prompt}] + messages,
        temperature=0.5,
        max_tokens=700,
    )
    answer = response.choices[0].message.content
    if not answer:
        raise RuntimeError("Groq returned an empty response.")
    return answer.strip()
