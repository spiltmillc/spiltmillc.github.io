"""Pick ~200 busy Metro Manila stations for the weekly Price Scout survey.

Busy = on a major road, from a known brand, spread across all 17 NCR cities,
at least 400 m from another picked station. Writes scout/stations.json with
5 routes (A-E) of about 40 stations, each route one compact area of the city.
"""
import json, math, re, sys

SRC = sys.argv[1] if len(sys.argv) > 1 else "tankful/stations.json"
OUT = sys.argv[2] if len(sys.argv) > 2 else "tankful/scout/stations.json"
TOTAL = 200
CITY = {  # NCR city: stations to pick (roughly by size and traffic, at least 4)
 "Quezon City": 43, "Manila": 20, "Caloocan": 14, "Pasig": 14, "Makati": 12, "Taguig": 12,
 "Parañaque": 12, "Valenzuela": 10, "Marikina": 10, "Las Piñas": 9, "Muntinlupa": 9,
 "Pasay": 9, "Mandaluyong": 8, "San Juan": 6, "Malabon": 5, "Navotas": 5, "Pateros": 5}
ALIAS = {"Las Pinas": "Las Piñas", "Kalookan": "Caloocan", "Project 3": "Quezon City"}
ROADS = r"EDSA|Epifanio|C-?5|Carlos P|Commonwealth|Quezon Av|Aurora|Marcos H|Ortigas|Shaw|Espa[ñn]a|Taft|Roxas|McArthur|MacArthur|Alabang|Zapote|Sucat|Santos|Katipunan|Quirino|Mindanao|Congressional|Visayas|Rizal Av|Recto|Kalayaan|Gil Puyat|Buendia|Osme[ñn]a|SLEX|NLEX|Skyway|Sumulong|J\.? ?P\.? Rizal|Lacson|Andrews|Airport|Ninoy|Bonifacio|Mabini|Tandang Sora|Fairview|Regalado|Quirino|West Av|Timog|E\. Rodriguez|Boni|Pioneer|Meralco|Amang|Ayala|Chino Roces|Pasong Tamo|Magsaysay|Nagtahan|Lawton|Del Pan|Bustillos|Dela Paz|Banawe|Araneta|G\. Araneta|Gen\.? T\.? de Leon|Karuhatan|Samson|Letre|Governor Pascual|Gov\.? Pascual|M\.? H\.? del Pilar|Dr\.? A\.? Santos|Coastal|Macapagal|Diosdado|Sampaloc|Lerma|Arnaiz|Pasay Road|Highway"
# candidate tuple: (score, id, lat, lon, brand, name, street, barangay, city)
BRANDS = {"Petron": "Petron", "Shell": "Shell", "Caltex": "Caltex", "Phoenix": "Phoenix", "SEAOIL": "SEAOIL",
 "Unioil": "Unioil", "UniOil": "Unioil", "Flying V": "Flying V", "Total": "Total", "TotalEnergies": "Total",
 "Clean Fuel": "Cleanfuel", "Cleanfuel": "Cleanfuel", "Jetti": "Jetti", "PTT": "PTT"}
BIG = {"Petron", "Shell", "Caltex"}


def km(a, b):
    x = math.radians(b[3] - a[3]) * math.cos(math.radians((a[2] + b[2]) / 2))
    y = math.radians(b[2] - a[2])
    return 6371 * math.hypot(x, y)


def main():
    rows = json.load(open(SRC))["s"]
    cand = {}
    for r in rows:
        c = ALIAS.get(r[8], r[8])
        b = BRANDS.get(r[3])
        if c not in CITY or not b or not (14.3 < r[1] < 14.8 and 120.9 < r[2] < 121.2):
            continue
        road = bool(re.search(ROADS, (r[6] or "") + " " + (r[4] or ""), re.I))
        score = (3 if road else 0) + (1 if r[6] else 0) + 1
        cand.setdefault(c, []).append((score, r[0], r[1], r[2], b, r[4], r[6], r[7], c))
    picked = []
    for c, want in CITY.items():
        lst = sorted(cand.get(c, []), key=lambda x: -x[0])
        got, brands = [], {}
        for pass_ in (0, 1):  # first pass keeps the brand mix, second fills up
            for x in lst:
                if len(got) >= want:
                    break
                if x in got or any(km(x, y) < 0.4 for y in got):
                    continue
                big = sum(v for k, v in brands.items() if k in BIG)
                cap = round(want * 0.55)  # about 55% big brands, 45% independents (often the cheapest)
                if pass_ == 0 and ((x[4] in BIG and big >= cap) or (x[4] not in BIG and len(got) - big >= want - cap)):
                    continue
                got.append(x)
                brands[x[4]] = brands.get(x[4], 0) + 1
        picked += got
    picked = picked[:TOTAL]
    # 5 routes by latitude bands (north to south), then sorted west to east inside each band
    picked.sort(key=lambda x: -x[2])
    n = len(picked)
    out = []
    for i, name in enumerate("ABCDE"):
        band = picked[i * n // 5:(i + 1) * n // 5]
        band.sort(key=lambda x: x[3])
        for x in band:
            nm = x[5] if x[5] and x[5].lower() != x[4].lower() else x[4] + (" " + x[6] if x[6] else " " + (x[7] or x[8]))
            out.append({"id": x[1], "la": x[2], "ln": x[3], "b": x[4], "n": nm.strip(), "st": x[6], "c": x[8], "r": name})
    json.dump({"routes": {r: sorted({o["c"] for o in out if o["r"] == r}) for r in "ABCDE"}, "s": out},
              open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
    from collections import Counter
    print(len(out), Counter(o["r"] for o in out), Counter(o["b"] for o in out).most_common(), Counter(o["c"] for o in out))


if __name__ == "__main__":
    main()
