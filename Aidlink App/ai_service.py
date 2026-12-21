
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


def _client_or_none():
    """Return a Groq client using the OpenAI SDK, or None."""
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


def _demo_analysis(description, category, error=None, language="English"):
    """Return a clearly labelled local fallback in the selected language."""
    is_amharic = str(language).strip().lower() == "amharic"
    short_description = description[:120] + ("..." if len(description) > 120 else "")

    if is_amharic:
        summary = f"ጠያቂው {category} ድጋፍ ይፈልጋል። የተጻፈው መግለጫ፦ {short_description}"
        missing = []
        if len(description) < 40:
            missing.append("ስለ ሁኔታውና ሰዎች ብዛት ተጨማሪ መረጃ")
        missing.extend(["ለመገናኘት የሚያስችል ደህንነቱ የተጠበቀ ዘዴ", "የሚፈለገው ትክክለኛ መጠን"])
        donor_map = {
            "Food": "የአካባቢ ምግብ ቤቶች፣ ሆቴሎችና የማህበረሰብ ድርጅቶች",
            "Money": "ግለሰብ ለጋሾችና የማህበረሰብ ድርጅቶች",
            "Clothes": "የልብስ መደብሮች፣ ትምህርት ቤቶችና የማህበረሰብ ማዕከላት",
        }
        missing_text = "፤ ".join(missing)
        next_steps = "1. የጎደለውን መረጃ ያረጋግጡ። 2. ጥያቄውን በሰው ይከልሱ። 3. ተስማሚ ለጋሾችን ያገናኙና የጥያቄውን ሁኔታ ያዘምኑ።"
    else:
        summary = (f"The requester needs {category.lower()} assistance. "
                   f"Their description: \"{short_description}\"")
        missing = []
        if len(description) < 40:
            missing.append("More detail about the situation and number of people")
        missing.extend(["A safe contact method", "Specific quantity or amount needed"])
        donor_map = {
            "Food": "local restaurants, hotels, food banks, organizations",
            "Money": "individual donors, NGOs, community organizations",
            "Clothes": "clothing stores, schools, community centers",
        }
        missing_text = "; ".join(missing)
        next_steps = ("1. Collect the missing information. "
                      "2. Have a person review the request. "
                      "3. Connect suitable donors and update the request status.")

    if error:
        summary = (summary + (" [AI service unavailable; local fallback used.]" if not is_amharic
                             else " [የAI አገልግሎት አልተገኘም፤ አካባቢያዊ አማራጭ ተጠቅሟል።]"))

    return {
        "summary": summary,
        "category": category if category in ("Food", "Money", "Clothes") else "Food",
        "missing_info": missing_text,
        "donors": donor_map.get(category, "local community members and organizations"),
        "next_steps": next_steps,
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


def analyze_request(full_name, category, location, description, language="English"):
    """
    Analyze an AidLink request using Groq.

    Returns:
      summary, category, missing_info, donors,
      next_steps, _demo
    """

    language = "Amharic" if str(language).strip().lower() == "amharic" else "English"
    client = _client_or_none()

    if client is None:
        return _demo_analysis(description, category, language=language)

    system_prompt = (
        "You are an assistant for AidLink, a community aid platform. "
        "Help understand community assistance requests. "
        "You MUST NOT approve requests or claim anyone is verified. "
        "Return one valid JSON object only, with exactly these five keys: "
        "summary, category, missing_info, donors, next_steps. "
        "Every value MUST be a non-empty string. Never omit a key, use null, "
        "or return an empty string. "
        "summary: give a concise, factual summary of the request. "
        "category: use exactly Food, Money, or Clothes, following the user's "
        "chosen category unless the description clearly shows a mismatch. "
        "missing_info: list details that would help assess or fulfill the request; "
        "if no details are missing, say 'No essential details are missing'. "
        "donors: suggest suitable donor types, not unverified named organizations. "
        "next_steps: give two or three practical, safe next steps. "
        "Do not approve requests, claim anyone is verified, or invent facts. "
        "Write all human-readable field values in " + language + ". Preserve the category field as exactly Food, Money, or Clothes. "
        "Do not add Markdown fences or text outside the JSON object."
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
            max_tokens=700,
            response_format={"type": "json_object"},
        )

        raw = response.choices[0].message.content

        if not raw:
            raise ValueError("The AI returned an empty response.")

        raw = _strip_markdown_fences(raw)
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("The AI response was not a JSON object.")

        required = ("summary", "category", "missing_info", "donors", "next_steps")
        missing_fields = [
            key for key in required
            if not isinstance(data.get(key), str) or not data[key].strip()
        ]
        if missing_fields:
            raise ValueError(
                "The AI response had missing or empty fields: "
                + ", ".join(missing_fields)
            )

        result_category = data["category"].strip()
        if result_category not in ("Food", "Money", "Clothes"):
            result_category = category

        return {
            "summary": data["summary"].strip(),
            "category": result_category,
            "missing_info": data["missing_info"].strip(),
            "donors": data["donors"].strip(),
            "next_steps": data["next_steps"].strip(),
            "_demo": False,
        }

    except Exception as e:
        return _demo_analysis(
            description,
            category,
            error=str(e)
        )
