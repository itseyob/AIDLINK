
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
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")


def get_model_name():
    """Return the configured Groq model identifier, including .env overrides."""
    _load_local_env()
    return os.getenv("GROQ_MODEL", MODEL)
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
        if not _openai_installed:
            raise RuntimeError("The OpenAI-compatible Python SDK is missing. Install the packages in requirements.txt.")
        raise RuntimeError("GROQ_API_KEY is missing. Add GROQ_API_KEY=... to Aidlink App/.env.")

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
            model=get_model_name(),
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
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "aidlink_request_analysis",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "summary": {"type": "string"},
                            "category": {"type": "string", "enum": ["Food", "Money", "Clothes"]},
                            "missing_info": {"type": "string"},
                            "donors": {"type": "string"},
                            "next_steps": {"type": "string"}
                        },
                        "required": ["summary", "category", "missing_info", "donors", "next_steps"],
                        "additionalProperties": False
                    }
                }
            },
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



def test_groq_connection():
    """Check whether the configured Groq key and model can answer a tiny request."""
    client = _client_or_none()
    if client is None:
        if not _openai_installed:
            raise RuntimeError("The openai Python package is missing. Install dependencies from requirements.txt.")
        raise RuntimeError("GROQ_API_KEY was not found. Add it to Aidlink App/.env.")
    try:
        response = client.chat.completions.create(
            model=get_model_name(),
            messages=[{"role": "user", "content": "Reply with exactly: AidLink AI connected."}],
            temperature=0,
            max_tokens=30,
        )
        answer = response.choices[0].message.content or ""
        if not answer.strip():
            raise RuntimeError("Groq returned an empty connection-test response.")
        return answer.strip()
    except Exception as exc:
        raise RuntimeError(
            f"Groq connection failed for model '{MODEL}'. "
            "Check that your key is valid and the model is available to your account. "
            f"Details: {exc}"
        ) from exc


def improve_request_description(description):
    """Improve clarity without inventing facts or changing the request's meaning."""
    client = _client_or_none()
    if client is None:
        raise RuntimeError("GROQ_API_KEY is missing or the OpenAI-compatible SDK is not installed.")
    try:
        response = client.chat.completions.create(
            model=get_model_name(),
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You edit descriptions for a community assistance request. "
                        "Rewrite the user's text to be clear, respectful, grammatical, "
                        "and easy for a donor to understand. Preserve every stated fact. "
                        "Do not invent quantities, names, dates, causes, diagnoses, "
                        "financial details, or urgency. Do not add contact information. "
                        "If a detail is unclear, leave it out rather than guessing. "
                        "Return only the improved description in the same language as "
                        "the original. Keep it concise and in first person where appropriate."
                    ),
                },
                {"role": "user", "content": description},
            ],
            temperature=0.2,
            max_tokens=450,
        )
        result = response.choices[0].message.content
        if not result or not result.strip():
            raise RuntimeError("The AI returned an empty improved description.")
        return result.strip()
    except Exception as exc:
        raise RuntimeError(f"Could not improve the description: {exc}") from exc


def chat_response(messages, user_role=None):
    """Return a conversational AidLink answer using Groq, tailored to the signed-in role."""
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
        "concise, and useful. "
        + (
            "The signed-in role is requester: explain how to submit and track requests, "
            "and how the AI description helper works. "
            if user_role == "requester" else
            "The signed-in role is donor: explain donor profiles, campaigns, contribution offers, "
            "and how to view personal contribution history. "
            if user_role == "donor" else
            "The signed-in role is administrator: explain request review, campaign management, "
            "user accounts, analytics, and AI request analysis. "
            if user_role == "admin" else ""
        )
    )

    response = client.chat.completions.create(
        model=get_model_name(),
        messages=[{"role": "system", "content": system_prompt}] + messages,
        temperature=0.5,
        max_tokens=700,
    )
    answer = response.choices[0].message.content
    if not answer:
        raise RuntimeError("Groq returned an empty response.")
    return answer.strip()
