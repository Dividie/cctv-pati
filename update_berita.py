import html
import json
import os
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
    "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
}

BING_QUERY = '("Kabupaten Pati" OR "Berita Pati" OR InfoPati OR PatiTerkini OR BeritaPati)'
BING_RSS_URL = f"https://www.bing.com/news/search?q={urllib.parse.quote(BING_QUERY)}&format=rss&mkt=id-ID"

GOOGLE_QUERY = '"Kabupaten Pati" OR "Berita Pati" OR InfoPati OR PatiTerkini OR BeritaPati'
GOOGLE_RSS_URL = f"https://news.google.com/rss/search?q={urllib.parse.quote(GOOGLE_QUERY)}&hl=id&gl=ID&ceid=ID:id"

REGIONAL_FEEDS = [
    "https://jateng.antaranews.com/rss/terkini.xml",
    "https://www.suaramerdeka.com/rss/muria",
]

PATI_KEYWORDS = ("pati", "juwana", "tayu", "margorejo", "trangkil", "kayen", "sukolilo", "infopati", "patiterkini", "beritapati")


def clean_html(raw_html):
    if not raw_html:
        return ""
    text = re.sub(r"<[^>]+>", " ", raw_html)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def extract_direct_url(link):
    if not link:
        return ""
    try:
        parsed = urllib.parse.urlparse(link)
        if "bing.com" in parsed.netloc and "apiclick.aspx" in parsed.path:
            qs = urllib.parse.parse_qs(parsed.query)
            if "url" in qs and qs["url"]:
                return qs["url"][0]
    except Exception:
        pass
    return link


def fetch_xml(url, timeout=20):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def parse_bing_rss():
    xml_data = fetch_xml(BING_RSS_URL)
    root = ET.fromstring(xml_data)
    articles = []

    for item in root.findall("./channel/item"):
        title = clean_html(item.findtext("title") or "")
        raw_link = (item.findtext("link") or "").strip()
        link = extract_direct_url(raw_link)
        pub_date = (item.findtext("pubDate") or "").strip()
        desc = clean_html(item.findtext("description") or "")

        source_name = ""
        for child in item:
            if child.tag.endswith("Source") and child.text:
                source_name = clean_html(child.text)
                break
        if not source_name:
            try:
                domain = urllib.parse.urlparse(link).netloc.replace("www.", "")
                source_name = domain.split(".")[0].capitalize() if domain else "Berita Pati"
            except Exception:
                source_name = "Berita Pati"

        if not title:
            continue
        if not desc:
            desc = "Klik untuk membaca berita lengkap seputar Kabupaten Pati."

        articles.append({
            "title": title,
            "source": source_name,
            "pubDate": pub_date,
            "link": link,
            "snippet": desc,
        })

    return articles


def parse_google_rss():
    xml_data = fetch_xml(GOOGLE_RSS_URL)
    root = ET.fromstring(xml_data)
    articles = []

    for item in root.findall("./channel/item"):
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
            snippet = "Klik untuk membaca berita lengkap seputar Kabupaten Pati."

        if title:
            articles.append({
                "title": title,
                "source": source_name,
                "pubDate": pub_date,
                "link": link,
                "snippet": snippet,
            })

    return articles


def parse_regional_feeds():
    articles = []
    for feed_url in REGIONAL_FEEDS:
        try:
            xml_data = fetch_xml(feed_url, timeout=15)
            root = ET.fromstring(xml_data)
            domain = urllib.parse.urlparse(feed_url).netloc.replace("www.", "")
            source_name = "ANTARA Jateng" if "antara" in domain else "Suara Merdeka Muria"

            for item in root.findall("./channel/item"):
                title = clean_html(item.findtext("title") or "")
                link = (item.findtext("link") or "").strip()
                pub_date = (item.findtext("pubDate") or "").strip()
                desc = clean_html(item.findtext("description") or "")
                haystack = f"{title} {desc}".lower()

                if any(kw in haystack for kw in PATI_KEYWORDS):
                    articles.append({
                        "title": title,
                        "source": source_name,
                        "pubDate": pub_date,
                        "link": link,
                        "snippet": desc or "Klik untuk membaca berita lengkap seputar Kabupaten Pati.",
                    })
        except Exception as err:
            print(f"[INFO] Lewati feed regional {feed_url}: {err}")
    return articles


def deduplicate(articles):
    seen = set()
    unique = []
    for art in articles:
        key = re.sub(r"\W+", "", art["title"].lower())[:60]
        if key and key not in seen:
            seen.add(key)
            unique.append(art)
    return unique[:30]


def main():
    collected = []

    # 1. Coba Bing News RSS (paling stabil di GitHub Actions)
    try:
        bing_items = parse_bing_rss()
        print(f"[OK] Bing News RSS: {len(bing_items)} artikel")
        collected.extend(bing_items)
    except Exception as e:
        print(f"[WARN] Bing News RSS gagal: {e}")

    # 2. Tambah dari Google News RSS jika tidak kena 429
    try:
        time.sleep(1.5)
        google_items = parse_google_rss()
        print(f"[OK] Google News RSS: {len(google_items)} artikel")
        collected.extend(google_items)
    except Exception as e:
        print(f"[WARN] Google News RSS dilewati ({e})")

    # 3. Tambah dari feed regional Jateng/Muria jika jumlah berita masih sedikit
    if len(collected) < 8:
        collected.extend(parse_regional_feeds())

    final_articles = deduplicate(collected)

    if not final_articles:
        if os.path.exists("berita-pati.json"):
            print("[INFO] Tidak ada data baru, mempertahankan berita-pati.json yang sudah ada.")
            return
        print("[WARN] Tidak ada artikel yang berhasil diambil saat ini.")
        return

    wib = timezone(timedelta(hours=7))
    output = {
        "updated_at": datetime.now(wib).strftime("%d %b %Y, %H:%M WIB"),
        "articles": final_articles,
    }

    with open("berita-pati.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"[SUKSES] Tersimpan {len(final_articles)} berita Kabupaten Pati ke berita-pati.json")


if __name__ == "__main__":
    main()
