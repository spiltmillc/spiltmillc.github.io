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


def main():
    old = {}
    if os.path.exists(OUT):
        try:
            old = json.load(open(OUT))
        except Exception:
            old = {}
    for day in tuesdays():
        if old.get("week", "") >= day.isoformat():
            print("Already have week", old.get("week"))
            return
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
            out = {"t": int(start.timestamp()), "week": day.isoformat(), "src": url.split("?")[0], "fuels": fuels}
            json.dump(out, open(OUT, "w"), indent=1)
            print("Wrote", OUT, out)
            return
    print("No newer DOE report found")


if __name__ == "__main__":
    main()
