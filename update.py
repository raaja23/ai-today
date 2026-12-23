import json, os, time, urllib.request, datetime
import xml.etree.ElementTree as ET

FEEDS = [
    "https://openai.com/news/rss.xml",
    "https://blog.google/technology/ai/rss/",
    "https://huggingface.co/blog/feed.xml",
]

def get(url, data=None, headers={}):
    req = urllib.request.Request(url, data, {"User-Agent": "Mozilla/5.0", **headers})
    for attempt in range(3):
        try:
            return urllib.request.urlopen(req, timeout=300).read()
        except Exception as err:
            if attempt == 2:
                raise
            print("retrying", url, err)
            time.sleep(30)

def local(el):
    return el.tag.split("}")[-1]

VIDEO = "https://news.google.com/rss/search?q=AI+video+generator+when:7d&hl=en-IN&gl=IN&ceid=IN:en"
FEEDS.append(VIDEO)

news = []
for feed in FEEDS:
    try:
        entries = [e for e in ET.fromstring(get(feed)).iter() if local(e) in ("item", "entry")]
        for e in entries[:4 if feed == VIDEO else 2]:
            f = {local(c): c for c in e}
            def text(name):
                return (f[name].text or "").strip() if name in f else ""
            link = text("link") or (f["link"].get("href", "") if "link" in f else "")
            news.append({"id": len(news), "video": feed == VIDEO, "title": text("title"), "link": link,
                         "about": (text("description") or text("summary"))[:300]})
    except Exception as err:
        print("skipped", feed, err)

if not news:
    raise SystemExit("No news found")

prompt = """கீழே உள்ள AI செய்திகளை எளிய தமிழில் எழுதுங்கள். கொடுத்த தகவலை மட்டும் பயன்படுத்துங்கள்; எதையும் ஊகிக்க வேண்டாம்.
JSON மட்டும்: {"news":[{"title":"","id":0,"feature":"","use":""}],"tip":""}
ஒவ்வொரு செய்தியின் id-ஐயும் மாற்றாமல் தாருங்கள். tip: AI வீடியோ அல்லது படம் உருவாக்குவதற்கு ஒரு பயனுள்ள குறிப்பு.
""" + json.dumps(news, ensure_ascii=False)

body = {"contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"}}
reply = json.loads(get(
    "https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-lite-latest:generateContent",
    json.dumps(body).encode(),
    {"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]}))
out = json.loads(reply["candidates"][0]["content"]["parts"][0]["text"])
for n in out["news"]:
    src = news[int(n["id"])]
    n["link"], n["video"] = src["link"], src["video"]
ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
out["date"] = datetime.datetime.now(ist).strftime("%d.%m.%Y")
# keep older news for search
if os.path.exists("news.json"):
    with open("news.json", encoding="utf-8") as fh:
        old = json.load(fh).get("news", [])
    seen = {n["link"] for n in out["news"]}
    out["news"] += [n for n in old if n.get("link") not in seen]
out["news"] = out["news"][:60]
with open("news.json", "w", encoding="utf-8") as fh:
    json.dump(out, fh, ensure_ascii=False, indent=1)
