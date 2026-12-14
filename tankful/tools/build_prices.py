"""Pull Metro Manila (NCR) pump price ranges from the DOE weekly report.

DOE publishes "NCR Price Monitoring MMDDYYYY.pdf" for each week, named by the
Tuesday the prices took effect. This finds the newest report, reads the
OVERALL RANGE column for RON 91, RON 95, RON 97 and diesel across the NCR
cities, and writes prices.json for the app. It only writes when it finds a
newer week than the file already has, and it never writes partial data.
"""
import datetime as dt, json, os, re, subprocess, sys, tempfile, urllib.request

OUT = sys.argv[1] if len(sys.argv) > 1 else "tankful/prices.json"
URLS = [
    "https://d24qbtp4vooyzi.cloudfront.net/api/media/file/NCR%20Price%20Monitoring%20{d}.pdf?prefix=dev%2Fmedia",
    "https://prod-cms.doe.gov.ph/documents/d/guest/ncr-price-monitoring-{d}-pdf",
]
ROWS = {"g97": r"RON\s*97", "g95": r"RON\s*95", "g91": r"RON\s*91", "d": r"DIESEL(?!\s*PLUS)"}
RANGE = re.compile(r"(\d{2,3}\.\d{1,2})\s*-\s*(\d{2,3}\.\d{1,2})")
MANILA = dt.timezone(dt.timedelta(hours=8))


def tuesdays(n=6):
    today = dt.datetime.now(MANILA).date()
    t = today - dt.timedelta(days=(today.weekday() - 1) % 7)
    for i in range(n):
        yield t - dt.timedelta(weeks=i)


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "TankFul price job"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    return data if data[:4] == b"%PDF" else None


def parse(text):
    found = {k: [] for k in ROWS}
    for line in text.splitlines():
        s = line.strip().upper()
        for k, pat in ROWS.items():
            if re.match(pat + r"\b", s):
                m = RANGE.findall(s)
                if m:
                    lo, hi = float(m[-1][0]), float(m[-1][1])
                    if 30 < lo <= hi < 250:
                        found[k].append((lo, hi))
    if not all(found.values()):
        return None
    return {k: {"lo": min(a for a, _ in v), "hi": max(b for _, b in v), "rows": len(v)} for k, v in found.items()}


NEXT_URL = "https://www.fuelprice.ph/fuel-price-next-week"
FUEL_WORDS = {"g": r"gasoline", "d": r"diesel"}


def doe_update(data):
    """Newest DOE NCR ranges into data. Returns True when something changed."""
    for day in tuesdays():
        if data.get("week", "") >= day.isoformat():
            print("DOE: already have week", data.get("week"))
            if os.environ.get("CHECK_FALLBACK"):
                print("fallback check:", parse_fallback_url())
            return False
        for u in URLS:
            url = u.format(d=day.strftime("%m%d%Y"))
            try:
                pdf = fetch(url)
            except Exception as e:
                print("skip", url, e)
                continue
            if not pdf:
                continue
            with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
                f.write(pdf)
                f.flush()
                text = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True).stdout
            fuels = parse(text)
            if not fuels:
                print("could not read ranges from", url)
                continue
            start = dt.datetime.combine(day, dt.time(6), MANILA)
            data.update({"t": int(start.timestamp()), "week": day.isoformat(), "src": url.split("?")[0], "fuels": fuels})
            print("DOE: week", day, fuels)
            return True
    print("DOE: no newer report found")
    return fallback_update(data)


FALLBACK_URL = "https://www.fuelprice.ph/fuel-price/ncr"
MONTHS = "January February March April May June July August September October November December".split()


def page_text(html):
    html = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    html = re.sub(r"(?i)</(tr|p|div|li|h\d|a)>|<br\s*/?>", "\n", html)
    html = re.sub(r"(?i)</t[dh]>", " | ", html)
    t = re.sub(r"<[^>]+>", " ", html)
    for a, b in (("&#8369;", "₱"), ("&ndash;", "–"), ("&#8211;", "–"), ("&nbsp;", " "), ("&amp;", "&")):
        t = t.replace(a, b)
    return t


def parse_fallback(html):
    """NCR ranges from fuelprice.ph (built from DOE reports). Uses the brand table:
    columns RON 91, RON 95, RON 97, RON 100, Diesel, Diesel Plus, Kerosene."""
    t = page_text(html)
    m = re.search(r"as of (" + "|".join(MONTHS) + r") (\d{1,2}), (20\d\d)", t)
    if not m:
        return None, None
    day = dt.date(int(m.group(3)), MONTHS.index(m.group(1)) + 1, int(m.group(2)))
    cols = {"g91": 0, "g95": 1, "g97": 2, "d": 4}
    vals = {k: [] for k in cols}
    for tr in re.findall(r"(?is)<tr\b.*?</tr>", html):
        cells = [re.sub(r"<[^>]+>|\s+", " ", c).strip() for c in re.findall(r"(?is)<t[dh]\b[^>]*>(.*?)</t[dh]>", tr)]
        if len(cells) < 8:
            continue
        last = cells[-7:]
        if not all(re.fullmatch(r"\d{2,3}\.\d{2}|No data|-|", c) for c in last):
            continue
        for k, i in cols.items():
            if re.fullmatch(r"\d{2,3}\.\d{2}", last[i]) and 30 < float(last[i]) < 250:
                vals[k].append(float(last[i]))
    if not all(len(v) >= 3 for v in vals.values()):
        return day, None
    return day, {k: {"lo": min(v), "hi": max(v), "rows": len(v)} for k, v in vals.items()}


def parse_fallback_url():
    req = urllib.request.Request(FALLBACK_URL, headers={"User-Agent": "Mozilla/5.0 (TankFul price job)"})
    html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
    return parse_fallback(html)


def fallback_update(data):
    try:
        req = urllib.request.Request(FALLBACK_URL, headers={"User-Agent": "Mozilla/5.0 (TankFul price job)"})
        html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
    except Exception as e:
        print("fallback: fetch failed", e)
        return False
    day, fuels = parse_fallback(html)
    print("fallback:", day, fuels)
    if not day or not fuels:
        return False
    tue = day - dt.timedelta(days=(day.weekday() - 1) % 7)
    if data.get("week", "") >= tue.isoformat():
        print("fallback: nothing newer than", data.get("week"))
        return False
    start = dt.datetime.combine(tue, dt.time(6), MANILA)
    data.update({"t": int(start.timestamp()), "week": tue.isoformat(), "src": FALLBACK_URL + " (DOE NCR ranges)", "fuels": fuels})
    print("fallback: week", tue)
    return True


def next_tuesday(today):
    return today + dt.timedelta(days=(1 - today.weekday()) % 7 or 7)


def parse_forecast(html, target):
    """Read the next-week estimate from the page title, e.g.
    'Fuel Price Next Week (Dec 15): Diesel +P2.00, Gasoline +P1.10'. Only trusted
    when the date in the title is the target Tuesday."""
    m = re.search(r"<title>(.*?)</title>", html, re.S | re.I)
    if not m:
        return None
    title = m.group(1).replace("&#8369;", "").replace("₱", "").replace("−", "-").replace("&#x2B;", "+")
    dm = re.search(r"\(([A-Za-z]{3,9})\.? (\d{1,2})\)", title)
    if not dm:
        return None
    try:
        mon = dt.datetime.strptime(dm.group(1)[:3], "%b").month
    except ValueError:
        return None
    if (mon, int(dm.group(2))) != (target.month, target.day):
        return None
    out = {}
    for k, w in FUEL_WORDS.items():
        fm = re.search(w + r"\s*([+-])\s*(\d+(?:\.\d+)?)", title, re.I)
        if fm:
            v = float(fm.group(2)) * (1 if fm.group(1) == "+" else -1)
            if abs(v) < 30:
                out[k] = round(v, 2)
        elif re.search(w + r"\s*(no change|unchanged|0\.00)", title, re.I):
            out[k] = 0.0
    return out or None


def forecast_update(data):
    today = dt.datetime.now(MANILA).date()
    changed = False
    nxt = data.get("next") or {}
    # A Tuesday that has arrived moves its forecast into the history
    if nxt.get("w") and nxt["w"] <= today.isoformat():
        if nxt.get("g") is not None or nxt.get("d") is not None:
            hist = data.setdefault("hist", [])
            if not any(h["w"] == nxt["w"] for h in hist):
                hist.append({k: v for k, v in (("w", nxt["w"]), ("g", nxt.get("g")), ("d", nxt.get("d"))) if v is not None})
                data["hist"] = hist[-12:]
        nxt = {}
        changed = True
    target = next_tuesday(today)
    if nxt.get("w") != target.isoformat():
        nxt = {"w": target.isoformat(), "g": None, "d": None, "src": NEXT_URL}
        changed = True
    if nxt.get("official") or nxt.get("news"):
        # Set by the daily news check (DOE / oil company figures or news estimates); keep it
        print("forecast: official figures kept for", target)
        data["next"] = nxt
        return changed
    try:
        req = urllib.request.Request(NEXT_URL, headers={"User-Agent": "TankFul price job"})
        html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
        fc = parse_forecast(html, target)
    except Exception as e:
        print("forecast: fetch failed", e)
        fc = None
    if fc:
        for k, v in fc.items():
            if nxt.get(k) != v:
                nxt[k] = v
                changed = True
        print("forecast:", target, fc)
    else:
        print("forecast: none yet for", target)
    data["next"] = nxt
    return changed


def main():
    data = {}
    if os.path.exists(OUT):
        try:
            data = json.load(open(OUT))
        except Exception:
            data = {}
    a = doe_update(data)
    b = forecast_update(data)
    if "--check" in sys.argv:
        print("check only, nothing written")
    elif a or b:
        json.dump(data, open(OUT, "w"), indent=1)
        print("Wrote", OUT)


if __name__ == "__main__":
    main()
