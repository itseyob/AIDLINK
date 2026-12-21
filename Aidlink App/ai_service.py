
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
            error=str(e),
            language=language
        )



def chat_reply(message, history=None, role="requester", language="English", context="AidLink workspace"):
    """Return a role-aware AidLink chat response; fallback is clearly marked."""
    message = str(message or "").strip()
    if not message:
        raise ValueError("Please enter a message.")
    if len(message) > 3000:
        raise ValueError("Please keep each message under 3,000 characters.")

    language = "Amharic" if str(language).strip().lower() == "amharic" else "English"
    role = role if role in {"requester", "donor", "admin"} else "requester"
    client = _client_or_none()

    if client is None:
        if language == "Amharic":
            reply = (
                "እኔ AidLink ረዳት ነኝ። የድጋፍ ጥያቄ ለማቅረብ ወይም ለመከታተል "
                "ከሆነ የጠያቂ መለያዎን ይጠቀሙ። ለመርዳት ከሆነ የለጋሽ መገለጫ "
                "ያስቀምጡና ተስማሚ ጥያቄዎችን ይመልከቱ። የAI ምክሮች ሰው ማረጋገጥ "
                "ይፈልጋሉ። ይህ የአካባቢያዊ ማሳያ ምላሽ ነው፤ የቀጥታ AI አገልግሎት አልተገናኘም።"
            )
        else:
            reply = (
                "I'm AidLink Assistant. Requesters can create and track their own assistance "
                "requests, then review donor offers. Donors can save a profile, browse matching "
                "open requests, and send an offer. Administrators manage community records and "
                "reports. AI suggestions are advisory and must be reviewed by a person. "
                "This is a local demo reply because the live AI service is not configured."
            )
        return {"reply": reply, "_demo": True}

    system_prompt = (
        "You are AidLink Assistant inside a community assistance desktop app. "
        "The signed-in user's role is " + role + ". Current screen context: " + str(context)[:300] + ". Respond in " + language + ". "
        "Give clear, practical guidance about AidLink requests, donors, offers, campaigns, "
        "notifications, reports, profiles, account settings, and safe use of the app. "
        "AidLink supports three roles: requester, donor, and administrator. Requesters can "
        "create, edit or cancel eligible requests, track status, and review donor offers. "
        "Donors can create or update a donor profile, browse open requests that match supported "
        "categories and approximate location, and manage contribution offers. Administrators "
        "can review requests, manage users, campaigns, analytics, and reports. The supported "
        "assistance categories are Food, Money, and Clothes. Donor types may include individuals, "
        "organizations, and hotels. Guide users with numbered steps and name the relevant screen "
        "or button when known. If a feature is unavailable for their role, explain that clearly. "
        "Do not invent buttons, settings, records, or app capabilities. If unsure, say so and "
        "suggest contacting an administrator. Do not claim to access the database, "
        "verify identities, approve requests, transfer money, or perform actions. "
        "Never ask for passwords, private home addresses, bank details, or sensitive identity data. "
        "Encourage users to share only approximate locations. AI advice is not an approval."
    )
    messages = [{"role": "system", "content": system_prompt}]
    for item in (history or [])[-10:]:
        if not isinstance(item, dict) or item.get("role") not in {"user", "assistant"}:
            continue
        content = str(item.get("content") or "").strip()[:3000]
        if content:
            messages.append({"role": item["role"], "content": content})
    messages.append({"role": "user", "content": message})

    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            temperature=0.4,
            max_tokens=700,
        )
        answer = (response.choices[0].message.content or "").strip()
        if not answer:
            raise ValueError("The AI returned an empty response.")
        return {"reply": answer[:6000], "_demo": False}
    except Exception:
        if language == "Amharic":
            answer = "የቀጥታ AI አገልግሎት አሁን አልተገኘም። እባክዎ በኋላ ይሞክሩ፤ በዚህ ጊዜ የAidLink መደበኛ የጥያቄ፣ የለጋሽ እና የማሳወቂያ ገጾችን መጠቀም ይችላሉ።"
        else:
            answer = "The live AI service is temporarily unavailable. Please try again later. You can still use AidLink's normal request, donor, offer, and notification screens."
        return {"reply": answer, "_demo": True}
