import os
import json
import re
import base64
import urllib.request
import xml.etree.ElementTree as ET

RSS_URL = os.environ.get("RSS_URL", "").strip()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
JSON_FILE = "jadwal-pln.json"

def fetch_url(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as res:
        return res.read()

def extract_with_gemini(image_bytes, caption_text, post_link):
    b64_img = base64.b64encode(image_bytes).decode("utf-8")
    prompt = f"""
    Periksa gambar dan teks postingan media sosial ini:
    Teks caption: "{caption_text}"

    Tugas:
    1. Tentukan apakah ini adalah pengumuman JADWAL PEMADAMAN / PEMELIHARAAN LISTRIK PLN yang mencakup wilayah Kabupaten PATI (seperti ULP Pati Kota, Juwana, Tayu, Kayen, Sukolilo, Margoyoso, dll).
    2. Jika BUKAN jadwal pemadaman PLN wilayah Pati, balas persis dengan kata: SKIP
    3. Jika YA, ekstrak datanya menjadi JSON valid tanpa markdown (```json) dengan format persis seperti ini:
    {{
      "ulp": "Nama ULP (contoh: ULP Pati Kota / ULP Juwana / ULP Tayu)",
      "tanggal": "YYYY-MM-DD",
      "waktu": "Jam pemadaman (contoh: 09.00 - 14.00 WIB)",
      "wilayah": ["Desa/Kelurahan 1", "Desa/Kelurahan 2"],
      "keperluan": "Alasan pemeliharaan",
      "flyer_url": "{post_link}"
    }}
    """

    api_url = f"[https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=](https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=){GEMINI_API_KEY}"
    payload = {
        "contents": [{
            "parts": [
                {"text": prompt},
                {"inline_data": {"mime_type": "image/jpeg", "data": b64_img}}
            ]
        }]
    }

    req = urllib.request.Request(
        api_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        result = json.loads(res.read().decode("utf-8"))
        text = result["candidates"][0]["content"]["parts"][0]["text"].strip()
        text = re.sub(r"^```json|```$", "", text, flags=re.MULTILINE).strip()
        if text == "SKIP":
            return None
        return json.loads(text)

def main():
    if not RSS_URL or not GEMINI_API_KEY:
        print("RSS_URL atau GEMINI_API_KEY belum diisi.")
        return

    existing_data = []
    if os.path.exists(JSON_FILE):
        with open(JSON_FILE, "r", encoding="utf-8") as f:
            try:
                existing_data = json.load(f)
            except Exception:
                existing_data = []

    known_urls = {item.get("flyer_url") for item in existing_data}
    xml_data = fetch_url(RSS_URL)
    root = ET.fromstring(xml_data)

    updated = False
    for item in root.findall(".//item")[:5]:
        link = (item.findtext("link") or "").strip()
        if not link or link in known_urls:
            continue

        title = item.findtext("title") or ""
        desc = item.findtext("description") or ""
        img_match = re.search(r'<img[^>]+src="([^">]+)"', desc)
        enclosure = item.find("enclosure")
        img_url = img_match.group(1) if img_match else (enclosure.attrib.get("url") if enclosure is not None else "")

        if not img_url:
            continue

        print(f"Memeriksa postingan baru: {link}")
        try:
            img_bytes = fetch_url(img_url)
            parsed = extract_with_gemini(img_bytes, f"{title} - {desc}", link)
            if parsed and isinstance(parsed, dict) and parsed.get("wilayah"):
                existing_data.insert(0, parsed)
                known_urls.add(link)
                updated = True
                print("Berhasil menambah jadwal baru:", parsed.get("ulp"))
        except Exception as e:
            print("Gagal memproses item:", e)

    if updated:
        with open(JSON_FILE, "w", encoding="utf-8") as f:
            json.dump(existing_data[:20], f, ensure_ascii=False, indent=2)
        print("File jadwal-pln.json berhasil diperbarui!")
    else:
        print("Belum ada jadwal pemadaman Pati yang baru.")

if __name__ == "__main__":
    main()
