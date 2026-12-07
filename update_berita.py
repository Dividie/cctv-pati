import json
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

RSS_URL = "https://news.google.com/rss/search?q=Kabupaten+Pati&hl=id&gl=ID&ceid=ID:id"

def fetch_google_news():
    req = urllib.request.Request(
        RSS_URL,
        headers={"User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(req, timeout=20) as response:
        xml_data = response.read()

    root = ET.fromstring(xml_data)
    articles = []

    for item in root.findall("./channel/item")[:25]:
        raw_title = item.findtext("title", default="")
        link = item.findtext("link", default="")
        pub_date = item.findtext("pubDate", default="")
        source_el = item.find("source")
        source_name = source_el.text if source_el is not None else "Google News"

        # Pisahkan judul berita dari nama media di belakang tanda " - "
        if " - " in raw_title:
            title = raw_title.rsplit(" - ", 1)[0].strip()
        else:
            title = raw_title.strip()

        articles.append({
            "title": title,
            "link": link,
            "pubDate": pub_date,
            "source": source_name
        })

    wib = timezone(timedelta(hours=7))
    output = {
        "updated_at": datetime.now(wib).strftime("%Y-%m-%d %H:%M WIB"),
        "articles": articles
    }

    with open("berita-pati.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    fetch_google_news()
