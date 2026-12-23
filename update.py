import html, re, json, os, time, urllib.request, datetime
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
FEEDS.append("https://techcrunch.com/category/artificial-intelligence/feed/")

news = []
for feed in FEEDS:
    try:
        entries = [e for e in ET.fromstring(get(feed)).iter() if local(e) in ("item", "entry")]
        for e in entries[:5 if "techcrunch" in feed else 2]:
            f = {local(c): c for c in e}
            def text(name):
                return (f[name].text or "").strip() if name in f else ""
            link = text("link") or (f["link"].get("href", "") if "link" in f else "")
            news.append({"id": len(news), "video": feed == VIDEO, "title": text("title"), "link": link,
                         "about": (text("description") or text("summary"))[:300]})
    except Exception as err:
        print("skipped", feed, err)

# read the article itself so the summary has enough detail
for n in news:
    n["text"] = ""
    if "news.google.com" in n["link"]:
        continue
    try:
        req = urllib.request.Request(n["link"], headers={"User-Agent": "Mozilla/5.0"})
        page = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
        paras = re.findall(r"<p[\s>].*?</p>", page, re.S)
        n["text"] = html.unescape(re.sub(r"<[^>]+>", "", " ".join(paras)))[:3000]
    except Exception as err:
        print("no article text", n["link"], err)

if not news:
    raise SystemExit("No news found")

old = {}
if os.path.exists("news.json"):
    with open("news.json", encoding="utf-8") as fh:
        old = json.load(fh)
past = old.get("tips", [])
topics = ["படிப்பு", "வீட்டு வேலை, சமையல்", "அலுவலகக் கடிதம், விண்ணப்பம்", "விவசாயம், சிறு தொழில்", "பணப் பாதுகாப்பு, மோசடி தவிர்ப்பு", "பயணம்", "மொழிபெயர்ப்பு"]
topic = topics[datetime.date.today().toordinal() % len(topics)]

prompt = """கீழே உள்ள AI செய்திகளை எளிய தமிழில் எழுதுங்கள். கொடுத்த தகவலை மட்டும் பயன்படுத்துங்கள்; எதையும் ஊகிக்க வேண்டாம்.
JSON மட்டும்: {"news":[{"title":"","id":0,"summary":"","feature":"","use":""}],"tips":[""],"picks":[{"job":"","tool":"","why":"","id":0}]}
ஒவ்வொரு செய்தியின் id-ஐயும் மாற்றாமல் தாருங்கள். use: சாதாரண மனிதர் அன்றாட வாழ்க்கையில் இதை எப்படிப் பயன்படுத்தலாம் என்று ஓர் எளிய உதாரணம். பொருந்தாவிட்டால் அப்படியே சொல்லுங்கள்.
summary: என்ன நடந்தது, என்ன புதியது, யாருக்குக் கிடைக்கும், விலை, ஏன் முக்கியம் என்று எளிய தமிழில் 6 முதல் 8 வாக்கியங்கள். மூலத்தில் இல்லாததை எழுத வேண்டாம். text வெற்றாக இருந்தால் கிடைத்த அளவு மட்டும் சுருக்கமாக எழுதி "முழு விவரம் அசல் செய்தியில்" என்று சேருங்கள்.
picks: இன்றைய செய்திகளில் உள்ள AI எந்த வேலைக்கு உதவும் (அதிகபட்சம் 3). செய்தியில் உள்ளதை மட்டும் எழுதுங்கள்; "சிறந்தது" என்று நீங்களாகச் சொல்ல வேண்டாம். id: அந்தச் செய்தியின் id.
tips: கொடுக்கப்பட்ட தலைப்பில் 3 புதிய, நடைமுறை AI குறிப்புகள், ஒவ்வொன்றிலும் ஒரு மாதிரி கேள்வி. பழைய குறிப்புகளைத் திரும்பச் சொல்ல வேண்டாம்.
""" + json.dumps(news, ensure_ascii=False) + "\nதலைப்பு: " + topic + "\nபழைய குறிப்புகள்: " + json.dumps(past[:21], ensure_ascii=False)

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
for p in out.get("picks", []):
    p["link"] = news[int(p["id"])]["link"]
seen_tools = {p["tool"] for p in out.get("picks", [])}
out["picks"] = (out.get("picks", []) + [p for p in old.get("picks", []) if p["tool"] not in seen_tools])[:12]
ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
out["date"] = datetime.datetime.now(ist).strftime("%d.%m.%Y")
out["tips"] = out.get("tips", [])[:3] + past[:27]
# keep older news for search
if os.path.exists("news.json"):
    seen = {n["link"] for n in out["news"]}
    out["news"] += [n for n in old.get("news", []) if n.get("link") not in seen]
out["news"] = out["news"][:60]
with open("news.json", "w", encoding="utf-8") as fh:
    json.dump(out, fh, ensure_ascii=False, indent=1)
