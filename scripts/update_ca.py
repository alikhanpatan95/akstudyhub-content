import datetime
import json
import os
import re
from zoneinfo import ZoneInfo
import feedparser
from google import genai
from google.genai import types

DATA_FILE = "ak-data.json"
TODAY = datetime.datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d")

RSS_FEEDS = [
    ("Andhra Pradesh", "https://www.thehindu.com/news/national/andhra-pradesh/feeder/default.rss"),
    ("National", "https://www.thehindu.com/news/national/feeder/default.rss"),
    ("Economy", "https://www.thehindu.com/business/Economy/feeder/default.rss"),
    ("Sci-Tech", "https://www.thehindu.com/sci-tech/science/feeder/default.rss"),
]

def fetch_headlines():
    lines = []
    for label, url in RSS_FEEDS:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:6]:
                title = entry.get("title", "").strip()
                summary = re.sub(r"<[^>]+>", "", entry.get("summary", "")).strip()[:220]
                if title:
                    lines.append(f"[{label}] {title} — {summary}")
        except Exception as e:
            print(f"Skipped {label}: {e}")
    return "\n".join(lines[:20])

def extract_json_array(text: str):
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    match = re.search(r"\[.*\]", cleaned, re.DOTALL)
    if not match:
        raise ValueError(f"Could not find JSON array in model output:\n{text[:400]}")
    return json.loads(match.group(0))

def main():
    headlines = fetch_headlines()
    if not headlines:
        raise RuntimeError("No RSS headlines fetched.")

    prompt = f"""You are an APPSC Group 1 & Group 2 exam expert for Andhra Pradesh.
Using ONLY the verified news headlines below from {TODAY}, pick the 6 most important exam-relevant stories (prioritize Andhra Pradesh state news, economy, polity, science & tech, environment).

HEADLINES:
{headlines}

Return ONLY a valid JSON array (no markdown fences, no commentary) matching this EXACT schema:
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
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.2),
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

    data["rev"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))

    print(f"Updated {DATA_FILE} with {len(items)} items for {TODAY}.")

if __name__ == "__main__":
    main()
