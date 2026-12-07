import json
import html
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

QUERY = '"Kabupaten Pati" OR "Berita Pati" OR InfoPati OR PatiTerkini OR BeritaPati'
ENCODED_QUERY = urllib.parse.quote(QUERY)
RSS_URL = f"https://news.google.com/rss/search?q={ENCODED_QUERY}&hl=id&gl=ID&ceid=ID:id"

def clean_html(raw_html):
    if not raw_html:
        return ""
    text = re.sub(r"<[^>]+>", " ", raw_html)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()

def fetch_google_news():
    req = urllib.request.Request(
        RSS_URL,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        }
    )
    with urllib.request.urlopen(req, timeout=25) as response:
        xml_data = response.read()

    root = ET.fromstring(xml_data)
    articles = []

    for item in root.findall("./channel/item")[:30]:
        raw_title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub_date = (item.findtext("pubDate") or "").strip()
        desc_raw = item.findtext("description") or ""
        source_el = item.find("source")
        source_name = (source_el.text or "").strip() if source_el is not None else "Google News"

        if " - " in raw_title:
            title = raw_title.rsplit(" - ", 1)[0].strip()
            if not source_name:
                source_name = raw_title.rsplit(" - ", 1)[1].strip()
        else:
            title = raw_title

        snippet = clean_html(desc_raw)
        if snippet.startswith(title):
            snippet = snippet[len(title):].lstrip(" -–—").strip()
        if not snippet:
            snippet = "Klik untuk membaca berita lengkap seputar Kabupaten Pati di Google News."

        articles.append({
            "title": title,
            "source": source_name,
            "pubDate": pub_date,
            "link": link,
            "snippet": snippet
        })

    wib = timezone(timedelta(hours=7))
    output = {
        "updated_at": datetime.now(wib).strftime("%d %b %Y, %H:%M WIB"),
        "articles": articles
    }

    with open("berita-pati.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    fetch_google_news()
