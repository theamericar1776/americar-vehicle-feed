import json,re,csv,html,datetime,urllib.request
from xml.sax.saxutils import escape
STORE="RAL-NE-1776"; DEALER="AMERICAR LLC"; PHONE="(402) 279-1999"
BANNED=re.compile(r'in-house|in house|bhph|buy here|pay here|bad credit|good credit / bad credit',re.I)
def vin_ok(v):
    if not re.fullmatch(r'[A-HJ-NPR-Z0-9]{17}',v or ""): return False
    tr={**{str(i):i for i in range(10)},**dict(zip("ABCDEFGH",range(1,9))),**dict(zip("JKLMN",range(1,6))),"P":7,"R":9,**dict(zip("STUVWXYZ",range(2,10)))}
    w=[8,7,6,5,4,3,2,10,0,9,8,7,6,5,4,3,2]; s=sum(tr[c]*w[i] for i,c in enumerate(v))%11
    return v[8]==("X" if s==10 else str(s))
# --- drivetrain ---------------------------------------------------------------
DRIVE_LABEL={"AllWheelDrive":"AWD","FourWheelDrive":"4WD"}
def drive_label(c):
    return DRIVE_LABEL.get((c.get("drivetrain") or "").strip(),"")
def mentions_drive(text,label):
    if label=="AWD": return bool(re.search(r'\bAWD\b',text))
    if label=="4WD": return bool(re.search(r'\b4WD\b',text))
    return True
# --- body style ---------------------------------------------------------------
# Google vehicle ads body_style enum (Merchant Center "How to create a data source" spec).
GOOGLE_BODY_STYLES={"atv_sport","atv_touring","atv_utility","atv_youth","city_car","compact_suv","convertible","coupe",
 "crossover","full_size_van","hatchback","limousine","minivan","notchback","sedan","side_by_side","station_wagon","suv",
 "truck","ute","utv_recreational_utility","utv_sport","utv_utility","utv_youth","class_a_motorhome","class_b_motorhome",
 "class_c_motorhome","travel_trailer","fifth_wheel","pop_up_camper","truck_camper"}
BODY_MAP={"suv":"suv","sedan":"sedan","pickup":"truck","truck":"truck","minivan":"minivan","hatchback":"hatchback",
 "convertible":"convertible","coupe":"coupe","crossover":"crossover","wagon":"station_wagon","station wagon":"station_wagon",
 "full-size":"full_size_van","full size":"full_size_van","full-size van":"full_size_van","van":"full_size_van"}
# Site labels some crossovers/hatchbacks as "Wagon"; map those to the closest Google value.
WAGON_OVERRIDES=[(r'rogue|escape|equinox|sportage|cr-v|tucson|rav4|cx-5|forester|outlander','crossover'),
                 (r'\bsoul\b|kona|trax|venue|seltos','crossover')]
def body_style(c):
    b=(c.get("body") or "").strip(); key=b.lower()
    name=f"{c.get('make','')} {c.get('model','')}"
    if key in ("wagon","station wagon"):
        for pat,val in WAGON_OVERRIDES:
            if re.search(pat,name,re.I): return val
        return "station_wagon"
    if key in ("full-size","full size"):
        return "full_size_van" if re.search(r'transit|express|savana|promaster|sprinter|nv\b|e-series',name,re.I) else b
    return BODY_MAP.get(key,b)
# --- vehicle options ----------------------------------------------------------
# (clean shopper label, regex on a site feature line, regex on the dealer description or None)
OPTION_RULES=[
 ("Apple CarPlay", r'smartphone integration - apple carplay', r'apple car ?play|\bcarplay\b'),
 ("Android Auto", r'smartphone integration - android auto', r'android auto'),
 ("Backup Camera", r'camera system - rear|rearview monitor', r'back[- ]?up camera|rear[- ]?view camera|reverse camera|backup cam'),
 ("360-Degree Camera", r'camera system - .*360|surround view', r'360.{0,3}(degree|\u00b0)? ?(around view )?camera|around view|surround view'),
 ("Heated Seats", r'(driver|passenger|rear) seat - heated', r'heated (front |rear )?seats?'),
 ("Leather Seats", r'upholstery - (premium )?leather(-trimmed)?$', r'leather (seats|seating|interior|trimmed)|leather-trimmed'),
 ("Sunroof/Moonroof", r'moonroof / sunroof', r'sunroof|moonroof'),
 ("Remote Start", r'remote engine start', r'remote start'),
 ("Navigation", r'navigation system', r'\bnavigation\b|\bnav system\b|\bgps\b'),
 ("Bluetooth", r'bluetooth', r'bluetooth'),
 ("Blind Spot Monitor", r'blind spot', r'blind[- ]spot'),
 ("Rear Cross Traffic Alert", r'cross traffic alert', r'cross[- ]traffic'),
 ("Third Row Seating", r'third row seat', r'third[- ]row|3rd[- ]row'),
 ("Tow Package", r'trailer hitch|trailer wiring|trailer brake controller', r'tow package|trailer hitch|tow hitch'),
 ("Keyless Entry", r'keyless entry|proximity entry|keypad entry', r'keyless entry|smart key'),
 ("Push-Button Start", r'push-button start', r'push[- ]button start|push[- ]start'),
 ("Adaptive Cruise Control", r'adaptive cruise', r'adaptive cruise'),
 ("Lane Keep Assist", r'lane keeping|lane keep|lane departure', r'lane keep|lane departure'),
 ("Automatic Emergency Braking", r'automatic emergency braking', r'automatic emergency braking|automatic emergency brak'),
 ("Parking Sensors", r'parking sensors', r'parking sensors?|park assist'),
 ("Alloy Wheels", r'wheels - .*aluminum alloy', r'alloy wheels|aluminum wheels'),
 ("Heated Steering Wheel", r'heated steering wheel', r'heated steering wheel'),
 ("Power Liftgate", r'liftgate - power operated', r'power liftgate|power tailgate'),
 ("Premium Audio", r'premium brand', r'bose|premium (audio|sound)|harman|bang|fender audio'),
 ("Satellite Radio", r'satellite radio', r'satellite radio|sirius'),
 ("Wi-Fi Hotspot", r'wi-fi - hotspot', r'wi-?fi hotspot'),
 ("Dual-Zone Climate Control", r'front air conditioning zones - dual', None),
 ("Rear DVD Entertainment", r'video system - dvd|video monitor location - rear', r'rear dvd|dvd entertainment'),
 ("Convertible Hardtop", r'convertible roof - hard top', None),
 ("Removable Soft Top", r'removable roof - soft top', r'soft top'),
 ("Roof Rack", r'roof rack|roof rails', r'roof rack|roof rails'),
 ("Running Boards", r'running boards|side steps', r'running boards|side steps'),
 ("Cruise Control", r'^cruise control', None),
]
def vehicle_options(c):
    feats=[f.strip() for f in c.get("features") or []]
    sd=c.get("site_description","") or ""
    out=[]
    dl=drive_label(c)
    if dl: out.append("All-Wheel Drive (AWD)" if dl=="AWD" else "Four-Wheel Drive (4WD)")
    for label,fpat,dpat in OPTION_RULES:
        hit=any(re.search(fpat,f,re.I) for f in feats) or (dpat is not None and bool(re.search(dpat,sd,re.I)))
        if hit and label not in out: out.append(label)
    # option values must not contain commas (TSV uses comma-separated values) or tabs
    return [re.sub(r'[,\t\r\n]+',' ',o).strip()[:256] for o in out][:200]
def desc(c):
    t=f"{c['year']} {c['make']} {c['model']} {c['trim']}".strip()
    p=[f"{t} for sale at {DEALER}, 7216 Main St, Ralston NE."]
    p.append(f"{c['mileage']:,} miles. {c['color']} exterior, {c['interior']} interior. {c['transmission']}, {c['fuel']}.")
    dl=drive_label(c)
    keep=[l.strip("-–•✅ \t") for l in c["site_description"].split("\n") if re.match(r'\s*(-|✅)',l) and not re.search(r'financ|warrant|price',l,re.I) and not BANNED.search(l)]
    if keep: p.append("Highlights: "+"; ".join(keep[:8])+".")
    d=" ".join(p)
    if dl and not mentions_drive(d,dl):
        p.append(f"{dl} (" + ("all-wheel drive" if dl=="AWD" else "four-wheel drive") + ").")
    p.append(f"Trade-ins welcome. Call {PHONE} to schedule a test drive.")
    return " ".join(p)[:5000]
def validate(c,live_check=False):
    e,w=list(c["errors"]),[]
    for f in ("vin","year","make","model","price","mileage","link"):
        if not c.get(f): e.append(f"missing {f}")
    if c.get("vin") and not vin_ok(c["vin"]): e.append("VIN fails check digit")
    if not c.get("stock"): w.append("no stock # on site")
    if c.get("displayed_price") and c.get("price")!=c["displayed_price"]: e.append(f"price mismatch: structured ${c['price']} vs shown ${c['displayed_price']}")
    if c.get("price") and int(c["price"])<500: e.append("price looks placeholder")
    if not c.get("images"): e.append("no photos (skipped)")
    elif len(c["images"])<3: w.append("fewer than 3 photos")
    if c.get("availability") and c["availability"]!="InStock": e.append(f"availability {c['availability']}")
    sd=c.get("site_description","")
    if BANNED.search(sd): w.append("website description mentions in-house/BHPH financing (excluded from feed; fix on site)")
    m=re.findall(r'\$\s?([\d,]{4,})',sd)
    other=[x.replace(",","") for x in m if x.replace(",","")!=c.get("price")]
    if other: w.append("website description shows a different price ($"+", $".join(other)+"): Google price-consistency risk")
    if c.get("mileage",0)==0: w.append("mileage 0")
    if live_check and c.get("images"):
        try: urllib.request.urlopen(urllib.request.Request(c["images"][0],method="HEAD"),timeout=15)
        except Exception as x: e.append(f"main image unreachable: {x}")
    return e,w
COLS=["id","store_code","title","description","link","link_template","image_link","additional_image_link","price","condition","vin","brand","model","year","trim","mileage","color","body_style","vehicle_fulfillment(option:store_code)","google_product_category","availability","vehicle_option"]
def row(c):
    return {"id":c["vin"],"store_code":STORE,"title":f"{c['year']} {c['make']} {c['model']} {c['trim']}".strip()[:150],"description":desc(c),"link":c["link"],"link_template":c["link"]+("&" if "?" in c["link"] else "?")+"store={store_code}",
     "image_link":c["images"][0],"additional_image_link":",".join(c["images"][1:11]),"price":f"{c['price']}.00 USD","condition":c["condition"],"vin":c["vin"],
     "brand":c["make"],"model":c["model"],"year":c["year"],"trim":c["trim"],"mileage":f"{c['mileage']} miles","color":c["color"],"body_style":body_style(c),
     "vehicle_fulfillment(option:store_code)":f"in_store:{STORE}","google_product_category":"916","availability":"in_stock","vehicle_option":", ".join(vehicle_options(c))}
def build(inv,run_at):
    rows,report=[],[]
    for c in inv:
        e,w=validate(c,True); ok=not e
        if ok: rows.append(row(c))
        report.append({"stock":c.get("stock",""),"vin":c.get("vin",""),"title":f"{c.get('year','')} {c.get('make','')} {c.get('model','')} {c.get('trim','')}".strip(),
          "price":c.get("price",""),"mileage":c.get("mileage",""),"photos":len(c.get("images",[])),"link":c["link"],"thumb":(c.get("images") or [""])[0],
          "status":"IN FEED" if ok else "EXCLUDED","errors":e,"warnings":w})
    with open("out/vehicle_feed.tsv","w",newline="") as f:
        x=csv.DictWriter(f,COLS,delimiter="\t"); x.writeheader(); x.writerows(rows)
    with open("out/vehicle_feed.xml","w") as f:
        f.write('<?xml version="1.0"?>\n<rss version="2.0" xmlns:g="http://base.google.com/ns/1.0"><channel><title>Americar LLC vehicles</title><link>https://www.americar-llc.com</link>\n')
        for r in rows:
            f.write("<item>"+"".join(
              "".join(f"<g:additional_image_link>{escape(u)}</g:additional_image_link>" for u in v.split(",") if u) if k=="additional_image_link" else
              f"<g:vehicle_fulfillment><g:option>in_store</g:option><g:store_code>{STORE}</g:store_code></g:vehicle_fulfillment>" if k.startswith("vehicle_fulfillment") else
              "".join(f"<g:vehicle_option>{escape(o.strip())}</g:vehicle_option>" for o in v.split(",") if o.strip()) if k=="vehicle_option" else
              f"<g:{k}>{escape(str(v))}</g:{k}>" for k,v in r.items())+"</item>\n")
        f.write("</channel></rss>\n")
    json.dump({"run_at":run_at,"cars":report},open("out/report.json","w"),indent=1)
    return rows,report
def dashboard(report,run_at,n_rows):
    trs="".join(f"<tr class='{'bad' if r['errors'] else 'warn' if r['warnings'] else 'ok'}'><td><img src='{html.escape(r['thumb'])}'></td><td><a href='{html.escape(r['link'])}'>{html.escape(r['title'])}</a><br><small>Stock {html.escape(r['stock'])} · VIN {html.escape(r['vin'])}</small></td><td>${int(r['price'] or 0):,}</td><td>{r['mileage']:,}</td><td>{r['photos']}</td><td><b>{r['status']}</b></td><td>{'<br>'.join('❌ '+html.escape(x) for x in r['errors'])}{'<br>'.join('⚠️ '+html.escape(x) for x in r['warnings'])}</td></tr>" for r in report)
    open("out/dashboard.html","w").write(f"""<!doctype html><meta charset=utf-8><title>Americar Feed</title><style>body{{font-family:sans-serif;margin:20px}}td,th{{border-bottom:1px solid #ddd;padding:6px;vertical-align:top}}img{{width:110px}}tr.bad{{background:#fde8e8}}tr.warn{{background:#fff8e1}}</style>
<h1>Americar LLC: Google vehicle-ads feed (shadow mode)</h1><p>Last run: <b>{run_at}</b> · On website: {len(report)} · In feed: {n_rows} · Excluded: {len(report)-n_rows} · With warnings: {sum(1 for r in report if r['warnings'])} · DMC baseline: 35 inventory / 38 live on Google</p>
<p><a href=vehicle_feed.tsv>vehicle_feed.tsv</a> · <a href=vehicle_feed.xml>vehicle_feed.xml</a> · NOT pushed to Google.</p><table><tr><th></th><th>Vehicle</th><th>Price</th><th>Miles</th><th>Photos</th><th>Status</th><th>Issues</th></tr>{trs}</table>""")
