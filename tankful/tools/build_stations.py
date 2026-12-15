"""Build tankful/stations.json: every vehicle fuel station in the Philippines from OpenStreetMap,
with a street (addr tags or nearest named road), barangay and city. LPG/Gasul shops are skipped."""
import json, math, re, sys, time, urllib.request, urllib.parse

MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
           "https://overpass.kumi.systems/api/interpreter"]
AREA = 'area["ISO3166-1"="PH"][admin_level=2]->.ph;'

def q(body, timeout=600):
    data = urllib.parse.urlencode({"data": f"[out:json][timeout:{timeout}];{AREA}{body}"}).encode()
    for attempt in range(3):
        for u in MIRRORS:
            try:
                req = urllib.request.Request(u, data=data, headers={"User-Agent": "tankful-station-builder"})
                with urllib.request.urlopen(req, timeout=timeout + 60) as r:
                    return json.load(r)["elements"]
            except Exception as e:
                print("mirror failed", u, e, file=sys.stderr)
        time.sleep(30)
    raise SystemExit("all Overpass mirrors failed")

def pt(e):
    if "lat" in e: return e["lat"], e["lon"]
    c = e.get("center") or {}
    return c.get("lat"), c.get("lon")

def km(a, b):
    dx = (a[1] - b[1]) * 111.32 * math.cos(math.radians(a[0])); dy = (a[0] - b[0]) * 110.57
    return math.hypot(dx, dy)

class Grid:
    def __init__(self, items, cell=0.05):
        self.c, self.g = cell, {}
        for it in items:
            self.g.setdefault((int(it["la"] / cell), int(it["ln"] / cell)), []).append(it)
    def near(self, p, maxkm, f=None):
        best, bd = None, maxkm
        r = max(1, math.ceil(maxkm / (self.c * 111)))
        ci, cj = int(p[0] / self.c), int(p[1] / self.c)
        for i in range(ci - r, ci + r + 1):
            for j in range(cj - r, cj + r + 1):
                for it in self.g.get((i, j), ()):
                    if f and not f(it): continue
                    d = km(p, (it["la"], it["ln"]))
                    if d < bd: best, bd = it, d
        return best

LPG = re.compile(r"lpg|gasul|solane|prycegas|pryce gas|regasco|totalgaz|autogas|cooking gas|refilling|gas corporation", re.I)
fuel = [e for e in q('nwr["amenity"="fuel"](area.ph);out center tags;') if pt(e)[0] is not None]
print("fuel", len(fuel))
time.sleep(10)
roads = q('nwr["amenity"="fuel"](area.ph)->.s;way(around.s:60)["highway"]["name"];out tags center qt;')
print("roads", len(roads))
time.sleep(10)
places = q('node["place"~"^(city|town|suburb|quarter|neighbourhood|village)$"]["name"](area.ph);out body qt;')
print("places", len(places))

rg = Grid([{"la": pt(e)[0], "ln": pt(e)[1], "n": e["tags"]["name"]} for e in roads if pt(e)[0] is not None], 0.01)
pg = Grid([{"la": e["lat"], "ln": e["lon"], "n": e["tags"]["name"], "k": e["tags"]["place"]} for e in places if "lat" in e], 0.1)

out = []
for e in fuel:
    t = e.get("tags", {})
    txt = " ".join(filter(None, [t.get("brand"), t.get("name"), t.get("operator")]))
    if LPG.search(txt) or t.get("shop") == "gas" or t.get("fuel") == "lpg": continue
    la, ln = pt(e)
    street = ((t.get("addr:housenumber", "") + " ") if t.get("addr:street") and t.get("addr:housenumber") else "") + t.get("addr:street", "")
    if not street:
        r = rg.near((la, ln), 0.15); street = r["n"] if r else ""
    b = pg.near((la, ln), 2.5, lambda x: x["k"] in ("suburb", "quarter", "neighbourhood", "village"))
    c = pg.near((la, ln), 30, lambda x: x["k"] in ("city", "town"))
    city = t.get("addr:city") or (c["n"] if c else "")
    out.append([e["type"][0] + str(e["id"]), round(la, 6), round(ln, 6), t.get("brand") or "", t.get("name") or "",
                t.get("operator") or "", street.strip(), t.get("addr:suburb") or (b["n"] if b else ""), city])

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from apply_brand_fixes import apply
apply(out)
json.dump({"t": int(time.time()), "f": ["id", "la", "ln", "brand", "name", "operator", "street", "brgy", "city"], "s": out},
          open(sys.argv[1] if len(sys.argv) > 1 else "tankful/stations.json", "w"), ensure_ascii=False, separators=(",", ":"))
print("stations", len(out))
