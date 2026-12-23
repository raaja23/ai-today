import json, os, time, datetime, urllib.request

PROMPT = """Use Google Search. Today is %s. Write in simple Tamil (keep product names in English).
Compare current AI tools in five categories: video, image, voice, computer agents, automation (3 tools each).
Also list up to 6 AI offers that are free right now for ordinary users.
Only state facts you found in search results. If unsure write "சரிபார்க்கவும்".
Reply with JSON only:
{"tables":[{"title":"","cols":["அம்சம்","tool1","tool2","tool3"],"rows":[["","","",""]]}],
 "free":[{"name":"","text":"","until":"YYYY-MM-DD or empty"}]}""" % datetime.date.today()

body = json.dumps({"contents": [{"parts": [{"text": PROMPT}]}], "tools": [{"google_search": {}}]}).encode()
req = urllib.request.Request(
    "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-lite:generateContent", body,
    {"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})

for attempt in range(3):
    try:
        c = json.loads(urllib.request.urlopen(req, timeout=300).read())["candidates"][0]
        text = "".join(p.get("text", "") for p in c["content"]["parts"])
        out = json.loads(text[text.index("{"):text.rindex("}") + 1])
        chunks = c.get("groundingMetadata", {}).get("groundingChunks", [])
        out["sources"] = [{"title": x["web"].get("title", ""), "link": x["web"]["uri"]} for x in chunks if "web" in x][:10]
        # keep the old file if the reply is incomplete or was not searched
        assert out["sources"] and len(out["tables"]) == 5 and out["free"]
        assert all(len(r) == len(t["cols"]) for t in out["tables"] for r in t["rows"])
        break
    except Exception as err:
        if attempt == 2:
            raise
        print("retrying", err)
        time.sleep(60)

out["date"] = datetime.date.today().strftime("%d.%m.%Y")
with open("compare.json", "w", encoding="utf-8") as fh:
    json.dump(out, fh, ensure_ascii=False, indent=1)
