"""Ambil data paras air Kelantan dari publicinfobanjir.water.gov.my dan simpan sebagai JSON."""
import datetime as dt, json, pathlib, re, sys, time
import requests
from bs4 import BeautifulSoup

HOST = "https://publicinfobanjir.water.gov.my"
AGENCY = HOST + "/wp-content/themes/shapely/agency/searchresultwaterlevel.php"
Q = "?state=KEL&district=ALL&station=ALL&lang=en"
# Halaman utama memuatkan jadual melalui AJAX; endpoint di bawah ditemui dalam kod halaman tersebut.
URLS = [AGENCY + Q,
        AGENCY + "?state=KEL",
        HOST + "/index.php/aras-air/data-paras-air/aras-air-data/" + Q,
        HOST + "/aras-air/data-paras-air/aras-air-data/" + Q,
        HOST + "/aras-air/data-paras-air/" + Q]
MYT = dt.timezone(dt.timedelta(hours=8))
DATA = pathlib.Path(__file__).resolve().parent.parent / "data"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0 Safari/537.36",
      "Accept": "text/html,application/xhtml+xml", "Accept-Language": "ms-MY,ms;q=0.9,en;q=0.8"}

HEADERS = [("station id", "id"), ("id stesen", "id"), ("station name", "name"), ("nama stesen", "name"),
           ("stesen", "name"), ("district", "district"), ("daerah", "district"), ("sub river", "river"),
           ("sub lembangan", "river"), ("main basin", "basin"), ("lembangan", "basin"),
           ("last updated", "time"), ("kemas kini", "time"), ("kemaskini", "time"),
           ("water level", "level"), ("paras air", "level"), ("aras air", "level"), ("normal", "normal"),
           ("alert", "berjaga"), ("waspada", "berjaga"), ("berjaga", "berjaga"),
           ("warning", "amaran"), ("amaran", "amaran"), ("danger", "bahaya"), ("bahaya", "bahaya")]
DEFAULT = ["no", "id", "name", "district", "basin", "river", "time", "level", "normal", "berjaga", "amaran", "bahaya"]
NEED = {"name", "level", "berjaga", "amaran", "bahaya"}


def num(s):
    m = re.search(r"-?\d+(?:\.\d+)?", s or "")
    return float(m.group()) if m else None


def status(r):
    lv = r["level"]
    if lv is None:
        return "tiada"
    for key in ("bahaya", "amaran", "berjaga"):
        if r[key] is not None and lv >= r[key]:
            return key
    return "normal"


def parse(html):
    soup = BeautifulSoup(html, "lxml")
    for table in soup.find_all("table"):
        rows = [[c.get_text(" ", strip=True) for c in tr.find_all("td")] for tr in table.find_all("tr")]
        body = [r for r in rows if len(r) >= 8]
        if not body:
            continue
        fields = []
        for th in table.find_all("th"):
            t = th.get_text(" ", strip=True).lower()
            f = next((f for k, f in HEADERS if k in t), None)
            if f and f not in fields:
                fields.append(f)
        width = max(set(len(r) for r in body), key=[len(r) for r in body].count)
        if len(fields) == width and NEED <= set(fields):
            cols = fields
        elif width == len(DEFAULT):
            cols = DEFAULT
        else:
            continue  # jangan meneka lajur - lebih baik gagal daripada data salah
        out = []
        for r in body:
            if len(r) != width:
                continue
            d = dict(zip(cols, r))
            rec = {"id": d.get("id") or d.get("name"), "name": d.get("name"), "district": d.get("district", ""),
                   "river": d.get("river", ""), "time": d.get("time", ""), "level": num(d.get("level")),
                   **{k: num(d.get(k)) for k in ("normal", "berjaga", "amaran", "bahaya")}}
            if rec["name"]:
                rec["status"] = status(rec)
                out.append(rec)
        if out:
            return out
    return []


def diagnose(url, resp):
    """Cetak maklumat untuk membantu membetulkan penghurai."""
    html = resp.text
    soup = BeautifulSoup(html, "lxml")
    print(f"\n=== DIAGNOSTIK {url}")
    print("status:", resp.status_code, "| panjang:", len(html), "| tajuk:", soup.title.get_text(strip=True) if soup.title else None)
    tables = soup.find_all("table")
    print("bilangan jadual:", len(tables))
    for i, t in enumerate(tables[:4]):
        print(f"-- jadual {i}: th =", [h.get_text(" ", strip=True)[:25] for h in t.find_all("th")][:20])
        for tr in t.find_all("tr")[:4]:
            print("   baris:", len(tr.find_all("td")), "sel ->", [c.get_text(" ", strip=True)[:20] for c in tr.find_all("td")][:14])
    hints = set(re.findall(r"""["']([^"']*(?:ajax|\.json|\.php|/api/|\.aspx)[^"']*)["']""", html, re.I))
    print("petunjuk endpoint dalam halaman:", sorted(hints)[:15])
    print("petikan mentah:", re.sub(r"\s+", " ", html)[:500])
    print("permulaan halaman:", re.sub(r"\s+", " ", soup.get_text(" ", strip=True))[:400])


def fetch():
    for url in URLS:
        try:
            r = requests.get(url, timeout=60, headers={**UA, "Referer": HOST + "/aras-air/data-paras-air/",
                                                       "X-Requested-With": "XMLHttpRequest"})
        except requests.RequestException as e:
            print("ralat sambungan:", url, e)
            continue
        stations = parse(r.text) if r.ok else []
        if stations:
            return url, stations
        diagnose(url, r)
    return None, []


def main():
    url, stations = fetch()
    if not stations:
        sys.exit("Tiada stesen dijumpai - lihat bahagian DIAGNOSTIK di atas.")
    now = dt.datetime.now(MYT)
    DATA.mkdir(exist_ok=True)
    (DATA / "latest.json").write_text(json.dumps({"updated": now.isoformat(timespec="minutes"), "source": url,
                                                  "stations": stations}, ensure_ascii=False), encoding="utf-8")
    hist_dir = DATA / "history"
    hist_dir.mkdir(exist_ok=True)
    f = hist_dir / f"{now:%Y-%m-%d}.json"
    hist = json.loads(f.read_text("utf-8")) if f.exists() else {}
    for s in stations:
        if s["level"] is not None:
            h = hist.setdefault(s["id"], {"name": s["name"], "r": {}})
            h["r"][f"{now:%H:%M}"] = s["level"]
    f.write_text(json.dumps(hist, ensure_ascii=False), encoding="utf-8")
    print(f"{len(stations)} stesen disimpan pada {now:%Y-%m-%d %H:%M}")


if __name__ == "__main__":
    main()
