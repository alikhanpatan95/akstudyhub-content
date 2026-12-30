import datetime
import json
import os
import re
from zoneinfo import ZoneInfo
from google import genai
from google.genai import types

DATA_FILE = "ak-data.json"
TODAY = datetime.datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d")

PROMPT = f"""Generate today's ({TODAY}) daily current affairs edition for Andhra Pradesh competitive exams, strictly aligned to the latest APPSC Group 1 & Group 2 syllabus.

Use Google Search to gather 6 verified news stories from the past 24 hours prioritizing:
1. Andhra Pradesh state news, schemes, economy, industrial parks, governance, agriculture
2. Indian Polity, Economy, Supreme Court/Parliament, and Society
3. Science & Tech (ISRO/DRDO), Environment, International Relations, Sports, and Awards

Return ONLY a valid JSON array (no markdown fences, no commentary) of objects matching this EXACT schema:
[
  {{
    "tag": "AP Economy",
    "en": "Concise English headline",
    "te": "స్పష్టమైన తెలుగు శీర్షిక మరియు ఒక్క వాక్యం సారాంశం",
    "points": ["Key fact 1", "Key fact 2", "Key fact 3"],
    "exam": "G1 Mains Paper IV / G2 Mains Paper II — 1-line exam angle"
  }}
]
"""

def extract_json_array(text: str):
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    match = re.search(r"\[.*\]", cleaned, re.DOTALL)
    if not match:
        raise ValueError(f"Could not find JSON array in model output:\n{text[:400]}")
    return json.loads(match.group(0))

def main():
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=PROMPT,
        config=types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())],
            temperature=0.2,
        ),
    )
    items = extract_json_array(response.text)

    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = {"ca": [], "tests": [], "pdfs": []}

    data.setdefault("ca", [])
    existing = next((e for e in data["ca"] if e.get("date") == TODAY), None)
    if existing:
        seen = {i.get("en") for i in existing.get("items", [])}
        for item in items:
            if item.get("en") not in seen:
                existing.setdefault("items", []).append(item)
    else:
        data["ca"].insert(0, {"date": TODAY, "items": items})

    data["ca"].sort(key=lambda e: e.get("date", ""), reverse=True)

    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"Updated {DATA_FILE} with {len(items)} items for {TODAY}.")

if __name__ == "__main__":
    main()
