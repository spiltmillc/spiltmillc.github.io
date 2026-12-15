"""Build one SEO page per busy Metro Manila city: tankful/gas-prices/<slug>.html.

Reads stations.json (stations by city), prices.json (DOE ranges, next-week
estimate) and the public price reports in Firestore, then writes the pages and
sitemap.xml. Runs in the daily price job, so the pages never need hand edits.
"""
import collections, datetime as dt, html, json, os, sys, urllib.request

ROOT = sys.argv[1] if len(sys.argv) > 1 else "tankful"
BASE = "https://tankfulph.com/tankful/"
API_KEY = "AIzaSyD04T24DKcowUBaOWrvyzsqWGIxKLfEfqg"  # public web key, also in index.html
REPORTS = "https://firestore.googleapis.com/v1/projects/tankful-a705d/databases/(default)/documents/reports?pageSize=300&key=" + API_KEY
MANILA = dt.timezone(dt.timedelta(hours=8))
# All 17 Metro Manila cities and Pateros, busiest first
CITIES = [("Quezon City", "quezon-city"), ("Manila", "manila"), ("Makati", "makati"), ("Taguig", "taguig"),
          ("Pasig", "pasig"), ("Mandaluyong", "mandaluyong"), ("Parañaque", "paranaque"), ("Caloocan", "caloocan"),
          ("Pasay", "pasay"), ("Marikina", "marikina"), ("Valenzuela", "valenzuela"), ("San Juan", "san-juan"),
          ("Muntinlupa", "muntinlupa"), ("Las Piñas", "las-pinas"), ("Malabon", "malabon"), ("Navotas", "navotas"),
          ("Pateros", "pateros")]
FUELS = [("g91", "Unleaded (RON 91)"), ("g95", "Premium (RON 95)"), ("g97", "Super premium (RON 97+)"), ("d", "Diesel")]
BRAND_NAMES = {"seaoil": "Seaoil", "clean fuel": "Cleanfuel", "cleanfuel": "Cleanfuel", "total": "TotalEnergies", "totalenergies": "TotalEnergies", "petron": "Petron", "shell": "Shell", "caltex": "Caltex", "unioil": "Unioil", "phoenix": "Phoenix", "flying v": "Flying V", "jetti": "Jetti", "ptt": "PTT"}
bn = lambda b: BRAND_NAMES.get((b or "").strip().lower(), b or "Independent")
in_ncr = lambda la, ln: 14.34 < la < 14.79 and 120.89 < ln < 121.14
e = lambda s: html.escape(str(s), quote=True)


def val(f):
    for k in ("doubleValue", "integerValue", "stringValue", "booleanValue"):
        if k in f:
            v = f[k]
            return float(v) if k == "integerValue" else v
    if "mapValue" in f:
        return {k: val(v) for k, v in f["mapValue"].get("fields", {}).items()}
    return None


def reports():
    out, url = {}, REPORTS
    for _ in range(20):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "TankFul pages"}), timeout=60) as r:
                j = json.load(r)
        except Exception as ex:
            print("reports: fetch failed", ex)
            break
        for d in j.get("documents", []):
            sid = d["name"].rsplit("/", 1)[-1]
            out[sid] = val({"mapValue": {"fields": d.get("fields", {})}})
        tok = j.get("nextPageToken")
        if not tok:
            break
        url = REPORTS + "&pageToken=" + tok
    return out


def ago(ms, now):
    h = (now - ms / 1000) / 3600
    return "just now" if h < 1 else f"{int(h)} h ago" if h < 24 else f"{int(h // 24)} d ago"


GA = """<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}window.tk=function(n,p){try{gtag('event',n,p||{})}catch(e){}};if(/(^|\\.)tankfulph\\.com$|\\.github\\.io$/.test(location.hostname)){gtag('js',new Date());gtag('config','G-RJR3NGC7LR');var g=document.createElement('script');g.async=true;g.src='https://www.googletagmanager.com/gtag/js?id=G-RJR3NGC7LR';document.head.appendChild(g)}</script>"""


def page(city, slug, sts, P, R, now):
    week = P.get("week", "")
    wk = dt.date.fromisoformat(week).strftime("%b %-d") if week else ""
    nx = P.get("next") or {}
    nxw = dt.date.fromisoformat(nx["w"]).strftime("%a, %b %-d") if nx.get("w") else "next Tuesday"
    def move(k, name):
        v = nx.get(k)
        if v is None:
            return f"{name}: no estimate yet"
        return f"{name}: {'up' if v > 0 else 'down'} about ₱{abs(v):.2f} per liter" if abs(v) >= 0.05 else f"{name}: little or no change"
    brands = collections.Counter(bn(s[3]) for s in sts).most_common(10)
    ids = {s[0]: s for s in sts}
    rows = []
    for sid, d in R.items():
        if sid not in ids:
            continue
        for prod, x in (d.get("p") or {}).items():
            if isinstance(x, dict) and x.get("v") and x.get("t") and now * 1000 - x["t"] < 7 * 864e5:
                s = ids[sid]
                rows.append({"st": f"{bn(s[3])} {s[4]}".strip() if s[4] and s[3] and s[3].lower() not in s[4].lower() else (s[4] or bn(s[3]) or "Gas station"),
                             "where": ", ".join(x for x in (s[6], s[7]) if x), "prod": prod, "v": float(x["v"]), "t": x["t"], "diesel": "diesel" in prod.lower()})
    cheap = lambda dsl: sorted([r for r in rows if r["diesel"] == dsl], key=lambda r: r["v"])[:5]
    def rtable(rs, label):
        if not rs:
            return ""
        body = "".join(f"<tr><td>{e(r['st'])}<small>{e(r['where'])}</small></td><td>{e(r['prod'])}</td><td class=n>₱{r['v']:.2f}</td><td class=n>{ago(r['t'], now)}</td></tr>" for r in rs)
        return f"<h3>{label}</h3><div class=scroll><table><thead><tr><th>Station</th><th>Product</th><th class=n>Price</th><th class=n>Reported</th></tr></thead><tbody>{body}</tbody></table></div>"
    rep_html = rtable(cheap(False), "Cheapest Gasoline Reported") + rtable(cheap(True), "Cheapest Diesel Reported")
    if not rep_html:
        rep_html = f"<p>No driver reports from {e(city)} in the last 7 days yet. <a href=\"../?city={e(city)}\">Report a price board</a> and you'll be the first.</p>"
    fu = P.get("fuels", {})
    ftab = "".join(f"<tr><td>{n}</td><td class=n>₱{fu[k]['lo']:.2f}</td><td class=n>₱{fu[k]['hi']:.2f}</td></tr>" for k, n in FUELS if k in fu)
    others = " · ".join(f'<a href="{s2}.html">{e(c2)}</a>' for c2, s2 in CITIES if s2 != slug)
    title = f"Gas Prices in {city} Today: Diesel and Unleaded | TankFul"
    desc = f"Gas and diesel prices in {city} today: {len(sts)} stations, the latest driver reports and DOE Metro Manila ranges for the week of {wk}. Find the cheapest gas near you."
    url = f"{BASE}gas-prices/{slug}.html"
    faq = [(f"How much is gas in {city} today?", f"For the week of {wk}, DOE's Metro Manila range for unleaded (RON 91) is ₱{fu.get('g91',{}).get('lo',0):.2f} to ₱{fu.get('g91',{}).get('hi',0):.2f} per liter, and diesel is ₱{fu.get('d',{}).get('lo',0):.2f} to ₱{fu.get('d',{}).get('hi',0):.2f}. Driver reports on TankFul show the exact price at each station."),
           ("When do gas prices change?", "Oil companies change pump prices every Tuesday at 6 AM. The amount is usually announced on Monday, with early estimates from Thursday.")]
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "TankFul", "item": BASE}, {"@type": "ListItem", "position": 2, "name": "Gas Prices in Metro Manila", "item": BASE + "gas-prices/"}, {"@type": "ListItem", "position": 3, "name": f"Gas Prices in {city}", "item": url}]},
        {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]}
    upd = dt.datetime.fromtimestamp(now, MANILA).strftime("%b %-d, %Y, %-I:%M %p")
    return f"""<!DOCTYPE html><html lang="en"><head>{GA}<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta name="robots" content="index,follow,max-image-preview:large">
<link rel="canonical" href="{url}"><meta name="theme-color" content="#1B355A">
<link rel="icon" type="image/png" sizes="32x32" href="../icons/icon-32.png"><link rel="apple-touch-icon" href="../icons/icon-180.png">
<meta property="og:type" content="website"><meta property="og:site_name" content="TankFul"><meta property="og:title" content="Gas Prices in {e(city)} Today">
<meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{BASE}og2.jpg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:locale" content="en_PH"><meta name="twitter:card" content="summary_large_image">
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Nunito:wght@400;500;700;800&display=swap" rel="stylesheet">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")}</script>
<style>body{{margin:0;font:16px/1.6 Nunito,system-ui,sans-serif;color:#0F1B2D;background:#f6f8fb}}*{{box-sizing:border-box;min-width:0}}
header{{display:flex;align-items:center;gap:12px;padding:12px 16px;background:#fff;border-bottom:1px solid #e3e7ee}}header a{{display:grid;place-items:center;width:44px;height:44px;border-radius:50%;background:#eef2f7;color:#1B355A}}header span{{font-weight:800;color:#1B355A;font-size:20px}}
main{{max-width:720px;margin:0 auto;padding:16px 16px 48px}}h1{{font-size:clamp(26px,6vw,34px);line-height:1.15;margin:0 0 6px;color:#fff;font-weight:700}}
h2{{font-size:19px;margin:0 0 8px;color:#1B355A;font-weight:700}}h3{{font-size:16px;margin:16px 0 6px;color:#1B355A;font-weight:700}}
.hero{{background:#1B355A;color:#fff;border-radius:20px;padding:20px;margin-bottom:14px}}.hero p{{margin:0;color:#d5deeb}}.hero .sub{{color:#FFB547;margin-top:6px}}
.card{{background:#fff;border:1px solid #e3e7ee;border-radius:16px;padding:16px;margin-bottom:14px}}.meta{{color:#4A5563;font-size:14px}}
table{{width:100%;border-collapse:collapse;font-size:15px}}th,td{{text-align:left;padding:8px 6px;border-bottom:1px solid #e3e7ee;vertical-align:top}}th{{color:#4A5563;font-weight:500;font-size:13px}}.n{{text-align:right;white-space:nowrap}}td small{{display:block;color:#4A5563;font-size:13px}}
.scroll{{overflow-x:auto}}a{{color:#1B355A;font-weight:700}}.cta{{display:inline-flex;align-items:center;justify-content:center;min-height:48px;padding:0 26px;border-radius:999px;background:#fff;color:#1B355A;text-decoration:none;font-weight:500;margin-top:14px}}
ul{{padding-left:20px;margin:0}}</style></head>
<body><header><a href="../" aria-label="Back to the TankFul map"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 12H5M12 19l-7-7 7-7"/></svg></a><span>TankFul</span></header>
<main>
<section class="hero"><h1>Gas Prices in {e(city)} Today</h1><p>{len(sts)} gas stations in {e(city)}. Updated {e(upd)}.</p><p class="sub">Cheapest gas near you, and the best day to fill up.</p><a class="cta" href="../?city={e(city)}">See {e(city)} on the map</a></section>
<section class="card"><h2>Latest Prices From Drivers</h2>{rep_html}</section>
<section class="card"><h2>Next Price Change: {e(nxw)}</h2><ul><li>{e(move('g','Gasoline'))}</li><li>{e(move('d','Diesel'))}</li></ul><p class="meta" style="margin:8px 0 0">Prices change every Tuesday at 6 AM. Estimates come out Thursday or Friday.</p></section>
<section class="card"><h2>Metro Manila Price Range, Week of {e(wk)}</h2><div class=scroll><table><thead><tr><th>Fuel</th><th class=n>Lowest</th><th class=n>Highest</th></tr></thead><tbody>{ftab}</tbody></table></div><p class="meta" style="margin:8px 0 0">From the Department of Energy's weekly Metro Manila price report, adjusted for the latest Tuesday price change, per liter.</p></section>
<section class="card"><h2>Gas Stations in {e(city)} by Brand</h2><div class=scroll><table><tbody>{''.join(f'<tr><td>{e(b)}</td><td class=n>{n} stations</td></tr>' for b, n in brands)}</tbody></table></div></section>
<section class="card"><h2>Questions</h2>{''.join(f'<h3>{e(q)}</h3><p style="margin:0">{e(a)}</p>' for q, a in faq)}</section>
<section class="card"><h2>Gas Prices in Other Metro Manila Cities</h2><p class="meta" style="margin:0">{others}</p><p style="margin:10px 0 0"><a href="./">All Metro Manila gas prices</a></p></section>
<p class="meta">Prices come from the Department of Energy's weekly reports, oil company announcements and drivers' own reports. Until a driver reports a station, its price is an estimate. TankFul is independent and not affiliated with any government agency or oil company. Brand names and logos belong to their owners. Always check the price at the pump.</p>
<p class="meta">Station locations © OpenStreetMap contributors. <a href="../about.html">About TankFul</a> · <a href="../contact.html">Contact Us</a></p>
</main></body></html>"""


def hub(counts, P, now):
    week = P.get("week", "")
    wk = dt.date.fromisoformat(week).strftime("%b %-d") if week else ""
    fu = P.get("fuels", {})
    ftab = "".join(f"<tr><td>{n}</td><td class=n>₱{fu[k]['lo']:.2f}</td><td class=n>₱{fu[k]['hi']:.2f}</td></tr>" for k, n in FUELS if k in fu)
    total = sum(counts.values())
    url = BASE + "gas-prices/"
    title = "Gas Prices in Metro Manila Today: By City | TankFul"
    desc = f"Gas and diesel prices today in all {len(CITIES)} Metro Manila cities: {total} gas stations, DOE price ranges for the week of {wk}, and the next Tuesday price change."
    nx = P.get("next") or {}
    def move(k, name):
        v = nx.get(k)
        if v is None:
            return f"{name}: no estimate yet"
        return f"{name}: {'up' if v > 0 else 'down'} about ₱{abs(v):.2f} per liter" if abs(v) >= 0.05 else f"{name}: little or no change"
    nxw = dt.date.fromisoformat(nx["w"]).strftime("%a, %b %-d") if nx.get("w") else "next Tuesday"
    rows = "".join(f'<tr><td><a href="{s}.html">Gas prices in {e(c)}</a></td><td class=n>{counts.get(c, 0)} stations</td></tr>' for c, s in CITIES)
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "TankFul", "item": BASE}, {"@type": "ListItem", "position": 2, "name": "Gas Prices in Metro Manila", "item": url}]},
        {"@type": "ItemList", "name": "Gas prices by Metro Manila city", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": f"Gas prices in {c}", "url": f"{url}{s}.html"} for i, (c, s) in enumerate(CITIES)]}]}
    upd = dt.datetime.fromtimestamp(now, MANILA).strftime("%b %-d, %Y, %-I:%M %p")
    head = page("Metro Manila", "", [], P, {}, now)
    head = head[head.index("<style>"):head.index("</head>")]
    return f"""<!DOCTYPE html><html lang="en"><head>{GA}<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta name="robots" content="index,follow,max-image-preview:large">
<link rel="canonical" href="{url}"><meta name="theme-color" content="#1B355A">
<link rel="icon" type="image/png" sizes="32x32" href="../icons/icon-32.png"><link rel="apple-touch-icon" href="../icons/icon-180.png">
<meta property="og:type" content="website"><meta property="og:site_name" content="TankFul"><meta property="og:title" content="Gas Prices in Metro Manila Today">
<meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{BASE}og2.jpg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:locale" content="en_PH"><meta name="twitter:card" content="summary_large_image">
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Nunito:wght@400;500;700;800&display=swap" rel="stylesheet">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")}</script>
{head}</head>
<body><header><a href="../" aria-label="Back to the TankFul map"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 12H5M12 19l-7-7 7-7"/></svg></a><span>TankFul</span></header>
<main>
<section class="hero"><h1>Gas Prices in Metro Manila Today</h1><p>{total} gas stations across {len(CITIES)} cities. Updated {e(upd)}.</p><p class="sub">Cheapest gas near you, and the best day to fill up.</p><a class="cta" href="../">Find cheap gas near me</a></section>
<section class="card"><h2>Metro Manila Price Range, Week of {e(wk)}</h2><div class=scroll><table><thead><tr><th>Fuel</th><th class=n>Lowest</th><th class=n>Highest</th></tr></thead><tbody>{ftab}</tbody></table></div><p class="meta" style="margin:8px 0 0">From the Department of Energy's weekly Metro Manila price report, adjusted for the latest Tuesday price change, per liter.</p></section>
<section class="card"><h2>Next Price Change: {e(nxw)}</h2><ul><li>{e(move('g','Gasoline'))}</li><li>{e(move('d','Diesel'))}</li></ul><p class="meta" style="margin:8px 0 0">Prices change every Tuesday at 6 AM. Estimates come out Thursday or Friday.</p></section>
<section class="card"><h2>Gas Prices by City</h2><div class=scroll><table><tbody>{rows}</tbody></table></div></section>
<section class="card"><h2>How TankFul Works</h2><p style="margin:0">TankFul shows every gas station in Metro Manila on one map. Drivers snap or type the price board at the pump, so you can see the exact price at each station, compare Petron, Shell, Caltex, Seaoil, Cleanfuel, Phoenix, Unioil and more, and know whether to fill up now or wait for Tuesday. It is free.</p></section>
<p class="meta">Prices come from the Department of Energy's weekly reports, oil company announcements and drivers' own reports. Until a driver reports a station, its price is an estimate. TankFul is independent and not affiliated with any government agency or oil company. Brand names and logos belong to their owners. Always check the price at the pump.</p>
<p class="meta">Station locations © OpenStreetMap contributors. <a href="../about.html">About TankFul</a> · <a href="../privacy.html">Privacy</a> · <a href="../terms.html">Terms</a> · <a href="../contact.html">Contact Us</a></p>
</main></body></html>"""


def main():
    S = json.load(open(os.path.join(ROOT, "stations.json")))["s"]
    P = json.load(open(os.path.join(ROOT, "prices.json")))
    # Roll DOE ranges forward by Tuesday changes announced after the DOE report week
    today = (dt.datetime.utcnow() + dt.timedelta(hours=8)).date().isoformat()
    for h in P.get("hist", []):
        if P.get("week") and P["week"] < h["w"] <= today:
            for fid, f in P.get("fuels", {}).items():
                c = h.get("d" if fid == "d" else "g")
                if isinstance(c, (int, float)):
                    f["lo"] = round(f["lo"] + c, 2); f["hi"] = round(f["hi"] + c, 2)
            P["week"] = h["w"]
    R = reports()
    now = int(dt.datetime.now(MANILA).timestamp())
    os.makedirs(os.path.join(ROOT, "gas-prices"), exist_ok=True)
    counts = {}
    for city, slug in CITIES:
        sts = [s for s in S if s[8] == city and in_ncr(s[1], s[2])]
        with open(os.path.join(ROOT, "gas-prices", slug + ".html"), "w") as f:
            f.write(page(city, slug, sts, P, R, now))
        counts[city] = len(sts)
        print(city, len(sts), "stations")
    with open(os.path.join(ROOT, "gas-prices", "index.html"), "w") as f:
        f.write(hub(counts, P, now))
    today = dt.datetime.now(MANILA).date().isoformat()
    urls = [BASE, BASE + "about.html", BASE + "gas-prices/"] + [f"{BASE}gas-prices/{s}.html" for _, s in CITIES] + [BASE + "contact.html", BASE + "privacy.html", BASE + "terms.html"]
    with open(os.path.join(ROOT, "sitemap.xml"), "w") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        f.write("".join(f"  <url><loc>{e(u)}</loc><lastmod>{today}</lastmod></url>\n" for u in urls))
        f.write("</urlset>\n")


if __name__ == "__main__":
    main()
