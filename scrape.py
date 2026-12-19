import re,json,html,time,urllib.request,urllib.error,concurrent.futures as cf
B="https://www.americar-llc.com"
def get(u,tries=3):
    last=None
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0 AmericarFeedBot"}),timeout=30).read().decode("utf-8","ignore")
        except (urllib.error.URLError,TimeoutError,ConnectionError) as e:
            last=e
            if i<tries-1: time.sleep(5*(i+1))
    raise last
def urls():
    # Use the sitemap and the inventory page; if one of them fails (e.g. /Inventory returned
    # 404 on Dec 17, 2026), keep going with the other instead of failing the whole build.
    s=set(); errs=[]
    for path in ("/sitemap.xml","/Inventory"):
        try: s|=set(re.findall(r'Inventory/Details/[a-f0-9-]{36}',get(B+path)))
        except Exception as e: errs.append(f"{path}: {e}"); print("WARN could not read",path,"-",e)
    if not s: raise RuntimeError("no vehicle pages found on americar-llc.com ("+"; ".join(errs)+")")
    return sorted(B+"/"+x for x in s)
def page_features(h):
    """Feature lines from the vehicle page's Features module (e.g. 'Smartphone integration - Apple CarPlay')."""
    i=h.find('vdp__features__mod')
    if i<0: return []
    out=[]
    for ul in re.findall(r'<ul class="veh__features"[^>]*>(.*?)</ul>',h[i:],re.S):
        for li in re.findall(r'<li[^>]*>(.*?)</li>',ul,re.S):
            t=html.unescape(re.sub(r'<[^>]+>','',li)).strip()
            if t: out.append(t)
    return out
def info(h,label):
    m=re.search(r'info__label[^>]*>\s*'+re.escape(label)+r'\s*</div>\s*<div[^>]*>([^<]*)<',h)
    return html.unescape(m.group(1).strip()) if m else ""
def parse(u):
    h=get(u); r={"link":u,"errors":[]}
    lds=[]
    for m in re.findall(r'<script type="application/ld\+json">(.*?)</script>',h,re.S):
        try: lds.append(json.loads(m))
        except: pass
    car=next((d for d in lds if "vehicleIdentificationNumber" in d),None)
    imgs=next((d["Image"] for d in lds if "Image" in d),[])
    if not car: r["errors"].append("no vehicle data (page sold/removed?)"); return r
    o=car.get("offers",{})
    r.update(vin=car.get("vehicleIdentificationNumber",""),year=str(car.get("modelDate","")),
      make=car.get("brand",{}).get("name",""),model=car.get("model",""),trim=car.get("vehicleConfiguration","") or "",
      price=o.get("price",""),availability=o.get("availability",""),
      mileage=int(car.get("mileageFromOdometer",{}).get("value") or 0),
      condition="used" if "Used" in o.get("itemCondition",car.get("itemCondition","")) else "new",
      body=car.get("bodyType",""),color=car.get("color","") or info(h,"Exterior Color"),
      interior=car.get("vehicleInteriorColor",""),transmission=car.get("vehicleTransmission",""),
      fuel=car.get("fuelType",""),drivetrain=car.get("driveWheelConfiguration","").split("/")[-1].replace("Configuration",""),
      stock=info(h,"Stock#"),site_description=html.unescape(re.sub(r'<br\s*/?>',"\n",car.get("description",""))),
      images=[i.get("url") for i in imgs if i.get("url")],features=page_features(h))
    m=re.search(r'price-allin-value[^>]*>(.*?)</div>',h,re.S)
    r["displayed_price"]=re.sub(r'\D','',re.sub(r'<[^>]+>','',m.group(1))) if m else ""
    return r
def scrape():
    with cf.ThreadPoolExecutor(6) as ex: return list(ex.map(parse,urls()))
if __name__=="__main__":
    d=scrape(); json.dump(d,open("data/inventory.json","w"),indent=1); print(len(d))
