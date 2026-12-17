"""Ambil data paras air Kelantan dari publicinfobanjir.water.gov.my dan simpan sebagai JSON."""
import datetime as dt, json, pathlib, re, sys
import requests
from bs4 import BeautifulSoup

URL = "https://publicinfobanjir.water.gov.my/aras-air/data-paras-air/?state=KEL&district=ALL&station=ALL&lang=en"
MYT = dt.timezone(dt.timedelta(hours=8))
DATA = pathlib.Path(__file__).resolve().parent.parent / "data"

# Kata kunci pada tajuk lajur -> nama medan (padanan pertama menang)
HEADERS = [("station id", "id"), ("station name", "name"), ("stesen", "name"), ("district", "district"),
           ("daerah", "district"), ("sub river", "river"), ("main basin", "basin"), ("last updated", "time"),
           ("kemaskini", "time"), ("water level", "level"), ("paras air", "level"), ("normal", "normal"),
           ("alert", "berjaga"), ("warning", "amaran"), ("danger", "bahaya")]
# Susunan lajur lalai jika tajuk tidak dapat dipadankan
DEFAULT = ["no", "id", "name", "district", "basin", "river", "time", "level", "normal", "berjaga", "amaran", "bahaya"]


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
        body = [r for r in rows if len(r) >= 10]
        if not body:
            continue
        heads = [h.get_text(" ", strip=True).lower() for h in table.find_all("th")]
        fields = []
        for h in heads:
            f = next((f for k, f in HEADERS if k in h), None)
            if f and f not in fields:
                fields.append(f)
        width = len(body[0])
        cols = fields if len(fields) == width else DEFAULT[:width]
        out = []
        for r in body:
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


def main():
    r = requests.get(URL, timeout=60, headers={"User-Agent": "Mozilla/5.0 (banjir-kelantan-mirror)"})
    r.raise_for_status()
    stations = parse(r.text)
    if not stations:
        sys.exit("Tiada stesen dijumpai - struktur halaman JPS mungkin berubah.")
    now = dt.datetime.now(MYT)
    DATA.mkdir(exist_ok=True)
    (DATA / "latest.json").write_text(json.dumps({"updated": now.isoformat(timespec="minutes"), "source": URL,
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
