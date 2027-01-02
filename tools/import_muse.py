"""Import a Muse research run (programs CSV + dates CSV) into programs.json and data/events.json.

Usage: python3 tools/import_muse.py PROGRAMS.csv DATES.csv OUT.sql
Writes the site data files in place and a SQL file that mirrors the same changes into Supabase.
"""
import csv, json, re, sys, os, datetime
sys.path.insert(0, os.path.dirname(__file__))
from geocode import geo, city, county as county_pts, geo_state
from labels import tidy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = datetime.date.today().isoformat()
SOURCE = "agent:muse (Dec 2026 research)"

REGION = {}
for r, cs in {
    "NYC": "new york,kings,queens,bronx,richmond",
    "Long Island": "nassau,suffolk",
    "Westchester": "westchester",
    "Rockland": "rockland",
    "Mid-Hudson": "orange,ulster,dutchess,putnam,sullivan",
    "Capital Region": "albany,rensselaer,schenectady,saratoga,warren,washington,columbia,greene,montgomery,fulton,schoharie",
    "North Country": "clinton,essex,franklin,st. lawrence,jefferson,lewis,hamilton",
    "Central NY": "onondaga,oneida,herkimer,madison,oswego,cayuga,cortland,otsego,chenango",
    "Rochester / Finger Lakes": "monroe,ontario,wayne,livingston,seneca,yates,genesee",
    "Western NY": "erie,niagara,chautauqua,cattaraugus,allegany,wyoming,orleans",
    "Southern Tier": "broome,tioga,chemung,steuben,schuyler,tompkins,delaware",
}.items():
    for c in cs.split(","):
        REGION[("NY", c)] = r
for r, cs in {
    "North Jersey": "bergen,passaic,sussex,warren",
    "Essex & Hudson": "essex,hudson",
    "Morris & Union": "morris,union",
    "Central Jersey": "middlesex,somerset,hunterdon,mercer",
    "Jersey Shore": "monmouth,ocean",
    "South Jersey": "burlington,camden,gloucester,salem,cumberland,atlantic,cape may",
}.items():
    for c in cs.split(","):
        REGION[("NJ", c)] = r
for r, cs in {
    "Fairfield County": "fairfield", "New Haven County": "new haven", "Hartford County": "hartford",
    "Litchfield County": "litchfield", "Eastern CT": "new london,windham,tolland,middlesex",
}.items():
    for c in cs.split(","):
        REGION[("CT", c)] = r
for r, cs in {
    "Philadelphia": "philadelphia",
    "Philly Suburbs": "bucks,montgomery,delaware,chester",
    "Lehigh Valley": "lehigh,northampton",
    "Northeast PA & Poconos": "monroe,pike,wayne,lackawanna,luzerne,carbon,schuylkill,susquehanna,wyoming",
    "Central PA": "dauphin,cumberland,perry,lebanon,lancaster,york,adams,franklin,fulton,juniata,mifflin,berks",
    "North Central PA": "centre,clearfield,clinton,lycoming,tioga,potter,cameron,elk,mckean,union,snyder,northumberland,montour,columbia,sullivan,bradford,blair,huntingdon,jefferson",
    "Pittsburgh & Western PA": "allegheny,beaver,butler,washington,westmoreland,fayette,greene,armstrong,indiana,lawrence,cambria,somerset,bedford",
    "Erie & Northwest PA": "erie,crawford,mercer,venango,warren,clarion,forest",
}.items():
    for c in cs.split(","):
        REGION[("PA", c)] = r
for r, cs in {
    "Boston": "suffolk",
    "North Shore & Merrimack Valley": "essex",
    "Middlesex County": "middlesex",
    "Metro South & South Shore": "norfolk,plymouth",
    "Worcester County": "worcester",
    "Southeast MA & Cape Cod": "bristol,barnstable,dukes,nantucket",
    "Western MA": "hampden,hampshire,franklin,berkshire",
}.items():
    for c in cs.split(","):
        REGION[("MA", c)] = r
for c in "providence,kent,washington,bristol,newport".split(","):
    REGION[("RI", c)] = "Rhode Island"
for c in "addison,bennington,caledonia,chittenden,essex,franklin,grand isle,lamoille,orange,orleans,rutland,washington,windham,windsor".split(","):
    REGION[("VT", c)] = "Vermont"
for c in "hillsborough,rockingham,merrimack,strafford,cheshire".split(","):
    REGION[("NH", c)] = "Southern NH"
for c in "belknap,carroll,grafton,sullivan,coos".split(","):
    REGION[("NH", c)] = "Northern NH & the Lakes"
for r, cs in {
    "Southern Maine": "york,cumberland",
    "Central & Midcoast Maine": "androscoggin,kennebec,oxford,franklin,somerset,sagadahoc,lincoln,knox,waldo",
    "Northern & Downeast Maine": "penobscot,piscataquis,aroostook,hancock,washington",
}.items():
    for c in cs.split(","):
        REGION[("ME", c)] = r

CATS = ["AAU / travel club", "Town travel", "Rec league", "CYO", "Training", "Camp or clinic", "Other"]
LEVELS = ["Elementary", "Middle school", "High school"]
KINDS = {"tryout", "camp", "clinic", "season", "registration", "deadline"}
ALIAS = {  # Muse names for programs already listed under another name
    "Faith and Grind (Faith & Grind Basketball School)": "Faith and Grind",
    "Frenji Sports (Team Frenji Lady Stars)": "Frenji Sports",
    "East Fishkill Basketball Camp": "Town of East Fishkill Recreation - Youth Basketball",
    "Cap City Scrappers / Lady Scrappers": "Lady Scrappers / Cap City Scrappers",
}
COUNTY_FIX = {"st lawrence": "st. lawrence", "new york city": "new york", "manhattan": "new york", "brooklyn": "kings", "staten island": "richmond"}


def split(s):
    return [x.strip() for x in re.split(r"[;\n]", s or "") if x.strip()]


def counties(s):
    out = []
    for c in re.split(r"[;&,/]| and ", (s or "").lower()):
        c = re.sub(r"\bcounty\b", "", c).strip()
        c = COUNTY_FIX.get(c, c)
        if c:
            out.append(c)
    return out


def slugify(name, taken):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60].strip("-")
    base, i = s, 2
    while s in taken:
        s, i = f"{base}-{i}", i + 1
    taken.add(s)
    return s


def levels_from(text, given):
    lv = [l for l in LEVELS if l.lower() in (given or "").lower()]
    if lv:
        return lv
    t = (text or "").lower()
    nums = [int(n) for n in re.findall(r"(\d{1,2})", t)]
    if not nums:
        return []
    if "u" in t and re.search(r"\d{1,2}u\b", t):
        nums = [n - 1 for n in nums]  # 12U is roughly age 11, so treat as an age
        kind = "age"
    elif "grade" in t or re.search(r"\b(k|pre-?k)\b", t):
        kind = "grade"
    else:
        kind = "age"
    lo, hi = min(nums), max(nums)
    if re.search(r"\b(k|pre-?k|kindergarten)\b", t):
        lo = 0
    out = []
    if kind == "grade":
        if lo <= 5: out.append("Elementary")
        if lo <= 8 and hi >= 6: out.append("Middle school")
        if hi >= 9: out.append("High school")
    else:
        if lo <= 10: out.append("Elementary")
        if lo <= 13 and hi >= 11: out.append("Middle school")
        if hi >= 14: out.append("High school")
    return out


def url(u):
    u = (u or "").strip()
    if not u or " " in u:
        return ""
    return u if u.startswith("http") else "https://" + u


def facebook_page(u):
    """The page or group behind a Facebook link. Many programs exist only on Facebook, so a link is never thrown away."""
    u = (u or "").strip()
    if u.startswith("@"):
        return "https://www.facebook.com/" + u.strip("@")
    if "facebook.com/" not in u or " " in u:
        return ""
    u = u if u.startswith("http") else "https://" + u
    m = re.search(r"/permalink\.php\?.*?\bid=(\d+)", u)
    if m:
        return "https://www.facebook.com/profile.php?id=" + m[1]
    m = re.search(r"facebook\.com/groups/([^/?]+)", u)
    if m:
        return "https://www.facebook.com/groups/" + m[1]
    m = re.search(r"facebook\.com/([A-Za-z0-9.\-]+)/posts/", u)
    if m and not re.fullmatch(r"[a-z]+\.[a-z]+(?:\.\d+)?", m[1]):
        return "https://www.facebook.com/" + m[1]
    return u  # a person's post about the program: link the post itself


def socials(r):
    out = []
    ig = (r.get("instagram") or "").strip()
    if ig:
        h = re.sub(r"^https?://(www\.)?instagram\.com/", "", ig).strip("@/ ").split("/")[0].split("?")[0]
        if h and h not in ("p", "reel") and re.fullmatch(r"[A-Za-z0-9._]+", h):
            out.append({"name": "Instagram", "url": f"https://www.instagram.com/{h}"})
    fb = facebook_page(r.get("facebook"))
    if fb:
        out.append({"name": "Facebook", "url": fb})
    return out


def state_of(r):
    s = (r.get("state") or "NY").strip().upper()
    return s if s in ("NY", "NJ", "CT", "PA", "MA", "RI", "VT", "NH", "ME") else "NY"


def locate(town, cty, state="NY"):
    if state != "NY":
        return geo_state(town, cty, state)
    g, lvl, name = geo({"area": town})
    if g:
        return g, lvl
    for c in counties(cty):
        if c in county_pts:
            return county_pts[c], "county"
    return None, None


def locations(r):
    towns, venues = split(r["towns"]), split(r["venues"])
    locs = [{"town": re.sub(r"\s*\(.*?\)\s*$", "", t).strip() or t, "venue": "", "roles": []} for t in towns]
    left = []
    for v in venues:
        hit = next((l for l in locs if l["town"] and l["town"].lower() in v.lower() and not l["venue"]), None) \
            or next((l for l in locs if l["town"] and l["town"].lower() in v.lower()), None)
        if hit:
            v = re.sub(r",\s*" + re.escape(hit["town"]) + r"\s*$", "", v, flags=re.I)
            hit["venue"] = f'{hit["venue"]}; {v}' if hit["venue"] else v
        else:
            left.append(v)
    if left:
        if len(left) == len([l for l in locs if not l["venue"]]):
            for l, v in zip([l for l in locs if not l["venue"]], left):
                l["venue"] = v
        elif locs:
            l0 = locs[0]
            l0["venue"] = "; ".join(([l0["venue"]] if l0["venue"] else []) + left)
    seen, out = set(), []
    for l in locs:
        g, lvl = locate(l["town"], r["county"], state_of(r))
        if g:
            if (g, l["venue"]) in seen:
                continue
            seen.add((g, l["venue"]))
            l.update(lat=g[0], lng=g[1], geo=lvl)
        out.append(l)
    if out:
        out[0]["home"] = True
    return out


def region_of(r):
    for c in counties(r["county"]):
        if (state_of(r), c) in REGION:
            return REGION[(state_of(r), c)]
    return "Location not confirmed"


MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def to_program(r, slug):
    cat = r["category"] if r["category"] in CATS else "Other"
    also = [c for c in split(r["also_offers"]) if c in CATS and c != cat]
    locs = locations(r)
    home = next((l for l in locs if l.get("home")), {})
    cty = counties(r["county"])
    area = (home.get("town") or r["towns"]) + (f" ({cty[0].title()})" if len(cty) == 1 else "")
    p = {
        "name": r["program_name"].strip(), "state": state_of(r), "region": region_of(r), "area": area,
        "type": cat, "cat": cat, "girls": r["girls_offering"] or "Not confirmed",
        "girlsOnly": r["girls_offering"] == "Girls-only",
        "ages": r["ages_or_grades"] or "Not listed",
        "levels": levels_from(r["ages_or_grades"], r["levels"]),
        "status": r["status"] if r["status"] in ("Active", "Likely active", "Inactive") else "Unverified",
        "last": tidy(r["last_seen_running"]), "evidence": r["what_they_do"],
        "source": url(r["proof_link"]), "slug": slug, "locations": locs,
        "notes": r["notes"], "addedBy": SOURCE, "added": TODAY,
    }
    p["statusText"] = p["status"]
    if also: p["alsoCats"] = also
    if url(r["website"]): p["website"] = url(r["website"])
    if r["public_email"].strip(): p["email"] = r["public_email"].strip()
    if r["public_phone"].strip(): p["phone"] = r["public_phone"].strip()
    so = socials(r)
    if so: p["social"] = so
    if home.get("lat") is not None:
        p.update(lat=home["lat"], lng=home["lng"], geo=home["geo"])
    return p


def main(pcsv, dcsv, out_sql):
    P = json.load(open(f"{ROOT}/programs.json"))
    by_name = {p["name"]: p for p in P}
    taken = {p["slug"] for p in P}
    rows = list(csv.DictReader(open(pcsv)))
    added, updated = [], []
    for r in rows:
        name = ALIAS.get(r["program_name"].strip(), r["program_name"].strip())
        if r["new_or_update"].strip() == "update" and name in by_name:
            old = by_name[name]
            new = to_program(dict(r, program_name=name), old["slug"])
            if name == "Town of East Fishkill Recreation - Youth Basketball":
                # Muse found the town's summer camp: add it, keep the league listing as it is
                old["alsoCats"] = sorted(set(old.get("alsoCats", [])) | {"Camp or clinic"})
                old["evidence"] = old.get("evidence", "") + " Also runs a week-long summer camp for grades 4-9."
                old["notes"] = r["notes"]
            else:
                keep = {k: old[k] for k in ("slug", "name", "offerings", "trust", "learnMore") if k in old}
                for k in ("website", "email", "phone", "social", "alsoCats"):
                    if k in old and k not in new:
                        keep[k] = old[k]
                old.clear(); old.update(new); old.update(keep)
                old.pop("addedBy", None); old.pop("added", None); old["updatedBy"] = SOURCE
            updated.append(old)
        elif name in by_name:
            continue
        else:
            p = to_program(r, slugify(name, taken))
            P.append(p); by_name[p["name"]] = p; added.append(p)

    # Pro Skills Long Island: Muse found only boys club teams for 2027
    ps = by_name.get("Pro Skills Basketball - Long Island")
    if ps:
        ps["girls"] = "Co-ed (2027 club teams listed are boys only)"

    E = json.load(open(f"{ROOT}/data/events.json"))
    ids = {e["id"] for e in E}
    newev = []
    for d in csv.DictReader(open(dcsv)):
        if d["date_type"] not in KINDS or not d["start_date"]:
            continue
        end = d["end_date"] or d["start_date"]
        if end < TODAY:
            continue
        same = (d["program_name"], d["date_type"], d["start_date"], d["title"].strip().lower())
        if any((e["program"], e["kind"], e["start"], e["title"].lower()) == same for e in E):
            continue  # Muse sometimes lists the same date twice
        title, _, extra = d["title"].partition(" — ")
        base = re.sub(r"[^a-z0-9]+", "-", f'{by_name.get(d["program_name"], {}).get("slug", d["program_name"])}-{d["date_type"]}-{d["start_date"]}'.lower())[:80]
        i, eid = 2, base
        while eid in ids:
            eid, i = f"{base}-{i}", i + 1
        ids.add(eid)
        ev = {"id": eid, "program": d["program_name"], "kind": d["date_type"], "title": title.strip(),
              "start": d["start_date"], "end": end, "time": d["time"], "ages": d["ages"],
              "girlsOnly": d["girls_only"].strip().lower() == "yes", "where": d["town_or_venue"],
              "source": url(d["proof_link"]), "checked": TODAY}
        if extra: ev["note"] = extra.strip()
        if not d["end_date"]: ev["openEnded"] = True
        E.append(ev); newev.append(ev)

    # Research notes are internal: save them beside the SQL file (outside this repo), not in the public listings
    with open(os.path.splitext(out_sql)[0] + "-notes.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["program_name", "state", "slug", "notes"])
        w.writerows([p["name"], p.get("state") or "NY", p["slug"], p["notes"]] for p in added + updated if p.get("notes"))
    public = [{k: v for k, v in p.items() if k != "notes"} for p in P]
    json.dump(public, open(f"{ROOT}/programs.json", "w"), indent=1, ensure_ascii=False)
    json.dump(E, open(f"{ROOT}/data/events.json", "w"), indent=1, ensure_ascii=False)
    write_sql(added, updated, newev, out_sql)
    print(f"{len(added)} added, {len(updated)} updated, {len(newev)} dates; total {len(P)} programs")
    print("no location:", sum(1 for p in added + updated if p.get("lat") is None))


def q(v):
    if v is None or v == "":
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, list):
        return "array[" + ",".join(q(x) for x in v) + "]::text[]" if v else "'{}'::text[]"
    return "'" + str(v).replace("'", "''") + "'"


def write_sql(added, updated, events, path):
    out = []
    for p in added + updated:
        cols = dict(slug=p["slug"], name=p["name"], state=p.get("state", "NY"), region=p["region"], area=p["area"], type_text=p["type"],
                    category=p["cat"], girls_offering=p["girls"], girls_only=p["girlsOnly"], ages_text=p["ages"],
                    levels=p["levels"], website=p.get("website"), public_email=p.get("email"), phone=p.get("phone"),
                    status=p["status"], status_text=p["statusText"], last_confirmed_label=p.get("last"),
                    evidence=p.get("evidence"), source_url=p.get("source"), lat=p.get("lat"), lng=p.get("lng"),
                    geo_level=p.get("geo"), published=True)
        names = ",".join(cols)
        vals = ",".join(q(v) for v in cols.values())
        sets = ",".join(f"{k}=excluded.{k}" for k in cols if k != "slug") + ",updated_at=now()"
        out.append(f"insert into programs ({names}) values ({vals}) on conflict (slug) do update set {sets};")
        pid = f"(select id from programs where slug={q(p['slug'])})"
        out.append(f"update program_locations set active=false, updated_at=now() where program_id={pid};")
        for l in p.get("locations", []):
            out.append("insert into program_locations (program_id,town,venue,roles,is_home,lat,lng,geo_level,active) values "
                       f"({pid},{q(l['town'])},{q(l.get('venue'))},{q(l.get('roles', []))},{q(bool(l.get('home')))},{q(l.get('lat'))},{q(l.get('lng'))},{q(l.get('geo'))},true);")
        if p.get("source"):
            out.append(f"insert into sources (program_id,url,kind,note,seen_at) values ({pid},{q(p['source'])},'muse',{q(p.get('notes'))},{q(TODAY)});")
        out.append(f"insert into verifications (program_id,checked_by,result,evidence,source_url) values ({pid},{q(SOURCE)},{q('updated' if p in updated else 'imported')},{q(p.get('evidence'))},{q(p.get('source'))});")
    for e in events:
        out.append("insert into events (key,program_id,kind,title,starts_on,ends_on,time_text,ages_text,girls_only,location,source_url,checked_on,verified) "
                   f"select {q(e['id'])},id,{q(e['kind'])},{q(e['title'])},{q(e['start'])},{q(e['end'])},{q(e['time'])},{q(e['ages'])},{q(e['girlsOnly'])},{q(e['where'])},{q(e['source'])},{q(e['checked'])},false "
                   f"from programs where name={q(e['program'])} and not exists (select 1 from events where key={q(e['id'])}) limit 1;")
    open(path, "w").write("\n".join(out) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:4])
