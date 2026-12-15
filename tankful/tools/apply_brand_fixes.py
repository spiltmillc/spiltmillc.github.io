"""Apply tools/brand_fixes.json (corrections from official brand station locators) to a stations.json.
Run after build_stations.py (which also calls apply() itself). Safe to run more than once."""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))

def apply(rows, fixes=None):
    fx = fixes or json.load(open(os.path.join(HERE, "brand_fixes.json"), encoding="utf-8"))
    gone = set(fx.get("drop", [])) | {"bshell-13318433", "bshell-13318445"}
    rows[:] = [r for r in rows if r[0] not in gone]
    have = {r[0]: r for r in rows}
    for sid, ch in fx["set"].items():
        r = have.get(sid)
        if r:
            r[3] = ch["brand"]
            if ch.get("name"): r[4] = ch["name"]
    for a in fx["add"]:
        if a[0] not in have:
            rows.append(a[:9])
    return rows

if __name__ == "__main__":
    p = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "stations.json")
    d = json.load(open(p, encoding="utf-8"))
    n = len(d["s"]); apply(d["s"])
    json.dump(d, open(p, "w"), ensure_ascii=False, separators=(",", ":"))
    print("stations", n, "->", len(d["s"]))
