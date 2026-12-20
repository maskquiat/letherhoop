#!/usr/bin/env python3
"""Build Let Her Hoop's static pages from programs.json and data/events.json.

Writes:
  programs/<slug>.html   one page per program
  calendar.html          tryouts, camps and deadlines
  events.json            upcoming events, read by the home page
  sitemap.xml, robots.txt
It also adds a "slug" to every program in programs.json.

Run from the site folder:  python3 tools/build_site.py
"""
import datetime as dt
import html
import json
import re
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://letherhoop.com"
TODAY = dt.date.today()
e = lambda s: html.escape(str(s or ""), quote=True)

KIND = {
    "tryout": ("Tryout", "k-try"),
    "registration": ("Registration", "k-reg"),
    "deadline": ("Deadline", "k-dl"),
    "camp": ("Camp", "k-camp"),
    "clinic": ("Clinic", "k-camp"),
    "season": ("Season", "k-season"),
}
STATUS_NOTE = {
    "Active": "We found proof it is running this season or last.",
    "Likely active": "Our proof is older or undated, so check with the program before you plan around it.",
    "Unverified": "It is listed somewhere, but we have not confirmed it is running yet.",
    "Inactive": "We found no recent activity. It may have stopped, merged or renamed.",
}
REGION_ORDER = ['Mid-Hudson', 'Westchester', 'Rockland', 'NYC', 'Long Island', 'Capital Region', 'Central NY',
                'Southern Tier', 'Rochester / Finger Lakes', 'Western NY', 'North Country', 'Statewide',
                'Location not confirmed']


def slugify(name, used):
    s = re.sub(r"['’]", "", name.lower())
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:70].strip("-") or "program"
    base, n = s, 2
    while s in used:
        s, n = f"{base}-{n}", n + 1
    used.add(s)
    return s


def host(url):
    try:
        return urllib.parse.urlparse(url).hostname.removeprefix("www.")
    except Exception:
        return "source"


def utm(url, slug):
    try:
        u = urllib.parse.urlparse(url)
        if u.scheme not in ("http", "https"):
            return url
        q = [(k, v) for k, v in urllib.parse.parse_qsl(u.query, keep_blank_values=True) if not k.startswith("utm_")]
        q += [("utm_source", "letherhoop"), ("utm_medium", "referral"), ("utm_campaign", "directory"), ("utm_content", slug)]
        return urllib.parse.urlunparse(u._replace(path=u.path or "/", query=urllib.parse.urlencode(q)))
    except Exception:
        return url


def mailto(email, name):
    subj = urllib.parse.quote(f"Found you on Let Her Hoop: question about {name}")
    body = urllib.parse.quote("Hi,\n\nI found your program on Let Her Hoop (letherhoop.com) and have a question:\n\n")
    return f"mailto:{email}?subject={subj}&body={body}"


def place(l):
    return ", ".join(x for x in (l.get("venue"), l.get("town")) if x)


def where_section(p, pre):
    locs = p.get("locations") or []
    if not locs:
        return '<h2>Where</h2><p class="soft">No location on file yet. If you know where this program meets, please update the listing.</p>'
    items = "".join(
        f'<li><b>{e(place(l))}</b>{" · home base" if l.get("home") else ""}'
        f'{(" · " + e(", ".join(l["roles"]))) if l.get("roles") else ""}'
        f'{" <span class=soft>(county center)</span>" if l.get("geo") == "county" else ""}</li>' for l in locs)
    pts = [[l["lat"], l["lng"], place(l)] for l in locs if l.get("lat") is not None]
    mp = ""
    if pts:
        mp = (f'<div id="pmap" class="pmap"></div><link rel="stylesheet" href="{pre}assets/leaflet/leaflet.css">'
              f'<script src="{pre}assets/leaflet/leaflet.js"></script><script>{{const P={json.dumps(pts)};'
              "const m=L.map('pmap',{scrollWheelZoom:false,dragging:!L.Browser.mobile});"
              "L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:16,attribution:'&copy; OpenStreetMap contributors'}).addTo(m);"
              "P.forEach(p=>L.circleMarker([p[0],p[1]],{radius:8,color:'#fff',weight:2,fillColor:'#d94e16',fillOpacity:.95}).bindTooltip(p[2]).addTo(m));"
              "P.length>1?m.fitBounds(P.map(p=>[p[0],p[1]]),{padding:[30,30]}):m.setView([P[0][0],P[0][1]],11);}</script>")
    return f'<h2>Where</h2><ul class="locs">{items}</ul>{mp}'


def contact_buttons(p):
    b = []
    if p.get("website"):
        b.append(f'<a class="btn" href="{e(utm(p["website"], p["slug"]))}" target="_blank" rel="noopener" data-track="site_click">Visit {e(host(p["website"]))}</a>')
    if p.get("email"):
        b.append(f'<a class="btn ghost" href="{e(mailto(p["email"], p["name"]))}" data-track="email_click">Email the program</a>')
    if p.get("phone"):
        b.append(f'<a class="btn ghost" href="tel:{e(re.sub(r"[^0-9+]", "", p["phone"]))}" data-track="phone_click">Call {e(p["phone"])}</a>')
    return f'<p class="cta-row">{"".join(b)}</p>' if b else ""


def d(s):
    return dt.date.fromisoformat(s)


def nice(day, year=True):
    return day.strftime("%b %-d, %Y" if year else "%b %-d")


def date_range(ev):
    a, b = d(ev["start"]), d(ev["end"])
    if a == b:
        return nice(a)
    if a.year == b.year:
        return f"{nice(a, False)} – {nice(b)}"
    return f"{nice(a)} – {nice(b)}"


def gcal(ev, url):
    a, b = d(ev["start"]), d(ev["end"]) + dt.timedelta(days=1)
    q = {"action": "TEMPLATE", "text": f"{ev['title']} ({ev['program']})",
         "dates": f"{a:%Y%m%d}/{b:%Y%m%d}",
         "details": f"{ev.get('time') or ''}\nDetails: {ev['source']}\nFound on Let Her Hoop: {url}".strip(),
         "location": ev.get("where", "")}
    return "https://calendar.google.com/calendar/render?" + urllib.parse.urlencode(q)


def ics(ev, url):
    a, b = d(ev["start"]), d(ev["end"]) + dt.timedelta(days=1)
    esc = lambda s: str(s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    return "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Let Her Hoop//Calendar//EN", "BEGIN:VEVENT",
        f"UID:{ev['id']}@letherhoop.com", f"DTSTAMP:{TODAY:%Y%m%d}T000000Z",
        f"DTSTART;VALUE=DATE:{a:%Y%m%d}", f"DTEND;VALUE=DATE:{b:%Y%m%d}",
        f"SUMMARY:{esc(ev['title'] + ' (' + ev['program'] + ')')}",
        f"LOCATION:{esc(ev.get('where', ''))}",
        f"DESCRIPTION:{esc((ev.get('time') or '') + chr(10) + 'Details: ' + ev['source'] + chr(10) + url)}",
        f"URL:{ev['source']}", "END:VEVENT", "END:VCALENDAR", ""])


def head(title, desc, canonical, pre, extra=""):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<!-- Google Tag Manager -->
<script>(function(w,d,s,l,i){{w[l]=w[l]||[];w[l].push({{'gtm.start':
new Date().getTime(),event:'gtm.js'}});var f=d.getElementsByTagName(s)[0],
j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;j.src=
'https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);
}})(window,document,'script','dataLayer','GTM-MMTLGXQV');</script>
<!-- End Google Tag Manager -->
<!-- Google Analytics (GA4) -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-1RDV6KB4LX"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','G-1RDV6KB4LX');</script>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(canonical)}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(canonical)}">
<meta property="og:image" content="{SITE}/hero-court.jpg">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Archivo:wght@400;600;800;900&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{pre}assets/site.css">
<script src="{pre}assets/lhh.js" defer></script>
{extra}</head>
<body>
<!-- Google Tag Manager (noscript) -->
<noscript><iframe src="https://www.googletagmanager.com/ns.html?id=GTM-MMTLGXQV"
height="0" width="0" style="display:none;visibility:hidden"></iframe></noscript>
<!-- End Google Tag Manager (noscript) -->
<header class="top"><div class="wrap">
  <a class="logo" href="{pre}index.html"><i></i>Let Her Hoop</a>
  <button class="menu" type="button" aria-expanded="false" aria-controls="nav">Menu</button>
  <nav id="nav"><a href="{pre}index.html#find">Find programs</a><a href="{pre}calendar.html">Tryouts &amp; camps</a><a href="{pre}index.html#alerts">Tryout alerts</a><a href="{pre}index.html#suggest">Suggest a program</a><a href="{pre}index.html#programs">For programs</a></nav>
</div></header>
"""


FOOT = """<footer class="foot band"><div class="wrap">
  <p><b>Let Her Hoop</b> · Girls' basketball programs across New York, with the date we last confirmed each one.</p>
  <p>Powered by Hoopers Academy. Hoopers Academy gets no special placement. Paid listings are always labeled, and verification is never sold.</p>
</div></footer>
<script>{const b=document.querySelector('.menu'),n=document.getElementById('nav');b&&b.addEventListener('click',()=>{const o=n.classList.toggle('open');b.setAttribute('aria-expanded',o)})}</script>
</body>
</html>
"""


def ev_card(ev, pre, programs_by_name, show_program=True):
    label, cls = KIND.get(ev["kind"], ("Date", "k-season"))
    a = d(ev["start"])
    p = programs_by_name.get(ev["program"])
    plink = f'<a href="{pre}programs/{p["slug"]}.html">{e(ev["program"])}</a>' if p else e(ev["program"])
    url = f"{SITE}/calendar"
    region = p["region"] if p else ""
    return f"""<article class="ev" data-start="{ev['start']}" data-end="{ev['end']}" data-kind="{e(ev['kind'])}" data-region="{e(region)}" data-girls="{1 if ev.get('girlsOnly') else 0}">
  <div class="date"><span>{a:%b}</span><b>{a.day}</b></div>
  <div class="body">
    <div class="tags"><span class="tag {cls}">{label}</span>{'<span class="tag g">Girls-only</span>' if ev.get('girlsOnly') else ''}<span class="when" data-when></span></div>
    <h3>{e(ev['title'])}</h3>
    {f'<div class="prog">{plink}</div>' if show_program else ''}
    <div class="meta">{e(date_range(ev))}{(' · ' + e(ev['time'])) if ev.get('time') else ''} · {e(ev.get('ages'))} · {e(ev.get('where'))}</div>
    <div class="links"><a href="{e(ev['source'])}" target="_blank" rel="noopener">Details on {e(host(ev['source']))}</a><a href="{e(gcal(ev, url))}" target="_blank" rel="noopener">Add to Google Calendar</a><a href="{pre}calendar/{e(ev['id'])}.ics" download>Download .ics</a></div>
    <div class="checked">Checked {e(nice(d(ev['checked'])))}. Always confirm with the program.</div>
  </div>
</article>"""


WHEN_JS = """<script>{
const pad=n=>String(n).padStart(2,'0'),t=new Date(),today=`${t.getFullYear()}-${pad(t.getMonth()+1)}-${pad(t.getDate())}`;
const days=(a,b)=>Math.round((Date.parse(b)-Date.parse(a))/864e5);
const fmt=s=>new Date(s+'T12:00').toLocaleDateString('en-US',{month:'short',day:'numeric'});
window.lhhWhen=el=>{const s=el.dataset.start,e=el.dataset.end,w=el.querySelector('[data-when]');let txt='',state;
 if(e<today){state='past'}else if(s<=today){state='now';txt=s===e?'Today':`Happening now · ends ${fmt(e)}`}
 else{state='soon';const n=days(today,s);txt=n===1?'Tomorrow':`In ${n} days`;if(n>30)state='later'}
 if(w)w.textContent=txt;el.dataset.state=state;return state};
document.querySelectorAll('.ev').forEach(lhhWhen);
document.querySelectorAll('.ev[data-state=past]').forEach(x=>x.hidden=true);
}</script>"""


def program_page(p, programs, events, programs_by_name):
    pre = "../"
    url = f"{SITE}/programs/{p['slug']}"
    st = p["status"]
    dot = "Likely" if st == "Likely active" else st
    girls = "Girls-only program" if p.get("girlsOnly") else p.get("girls", "")
    desc = (f"{p['name']}: {p.get('type','')} in {p.get('area','')} ({p['region']}). {girls}. "
            f"Status: {p.get('statusText', st)}" + (f", last confirmed {p['last']}." if p.get('last') else "."))
    ld = {"@context": "https://schema.org", "@type": "SportsOrganization", "name": p["name"], "sport": "Basketball",
          "url": url, "areaServed": f"{p.get('area','')}, New York", "description": desc}
    if p.get("source"):
        ld["sameAs"] = [p["source"]]
    extra = f'<script type="application/ld+json">{json.dumps(ld)}</script>\n'
    mine = sorted([x for x in events if x["program"] == p["name"] and d(x["end"]) >= TODAY], key=lambda x: x["start"])
    rank = {"Active": 0, "Likely active": 1, "Unverified": 2, "Inactive": 3}
    near = sorted([x for x in programs if x["region"] == p["region"] and x is not p and x["status"] != "Inactive"],
                  key=lambda x: (rank[x["status"]], not x.get("girlsOnly"), x["name"]))[:6]
    facts = [("Type", p.get("type")), ("Girls", p.get("girls")), ("Grades / ages", p.get("ages")),
             ("Region", p.get("region"))]
    rows = "".join(f"<tr><th>{e(k)}</th><td>{e(v)}</td></tr>" for k, v in facts if v and v != "Not listed")
    upd = f"{pre}index.html?update={urllib.parse.quote(p['name'])}#suggest"
    claim = f"{pre}index.html?claim={urllib.parse.quote(p['name'])}#suggest"
    out = [head(f"{p['name']} · girls' basketball · {p['region']} | Let Her Hoop", desc, url, pre, extra)]
    out.append(f"""<main>
<section class="band phead"><div class="wrap">
  <p class="crumb"><a href="{pre}index.html#find">Programs</a> › {e(p['region'])}</p>
  <h1>{e(p['name'])}</h1>
  <p class="where">{e(place(next((l for l in p.get('locations') or [] if l.get('home')), {})) or p.get('area'))}{f" · +{len(p['locations'])-1} more location{'s' if len(p['locations'])>2 else ''}" if len(p.get('locations') or [])>1 else ''} · {e(p['region'])}</p>
  <div class="tags">{'<span class="tag g">Girls-only</span>' if p.get('girlsOnly') else ''}<span class="tag">{e(p.get('cat'))}</span>{f'<span class="tag">{e(p["ages"])}</span>' if p.get('ages') and p['ages'] != 'Not listed' else ''}</div>
</div></section>
<section class="band"><div class="wrap pgrid">
  <div>
    <div class="status st {dot}"><i></i><div><b>{e(p.get('statusText', st))}</b>{f" · last confirmed {e(p['last'])}" if p.get('last') else ''}<p>{e(STATUS_NOTE.get(st, ''))}</p></div></div>
    <h2>What we found</h2>
    <p>{e(p.get('evidence'))}</p>
    {contact_buttons(p)}
    {f'<p class="soft">Where we found this: <a href="{e(p["source"])}" target="_blank" rel="noopener" data-track="source">{e(host(p["source"]))}</a></p>' if p.get('source') and p.get('source') != p.get('website') else ''}
    {where_section(p, pre)}
    <h2>Details</h2>
    <table class="facts">{rows}</table>
    <h2>Upcoming dates</h2>
    {''.join(ev_card(x, pre, programs_by_name, show_program=False) for x in mine) if mine else '<p class="soft">No tryouts, camps or deadlines on file yet. If you run this program, send us your dates and we will add them to the calendar.</p>'}
  </div>
  <aside>
    <div class="panel">
      <h3>Something out of date?</h3>
      <p>Tell us what changed and where you saw it. A person checks every update.</p>
      <a class="btn" href="{upd}">Update this listing</a>
    </div>
    <div class="panel">
      <h3>Run this program?</h3>
      <p>Claim the listing for free to keep tryout dates, contacts and details current.</p>
      <a class="btn ghost" href="{claim}">Claim this listing</a>
    </div>
  </aside>
</div></section>
""")
    if near:
        cards = "".join(
            f'<a class="mini" href="{x["slug"]}.html"><b>{e(x["name"])}</b><span>{e(x.get("area"))}</span>'
            f'<span class="st {"Likely" if x["status"] == "Likely active" else x["status"]}"><i></i>{e(x["status"])}'
            f'{" · Girls-only" if x.get("girlsOnly") else ""}</span></a>' for x in near)
        out.append(f'<section class="band alt"><div class="wrap"><h2>More programs in {e(p["region"])}</h2><div class="minis">{cards}</div></div></section>\n')
    track = ("<script>addEventListener('DOMContentLoaded',()=>{LHH.track('listing_view'," + json.dumps(p['slug']) +
             ");document.querySelectorAll('a[data-track]').forEach(a=>a.addEventListener('click',()=>{if(a.dataset.track!=='source')LHH.track(a.dataset.track,"
             + json.dumps(p['slug']) + ",a.hostname||'email')}))})</script>\n")
    out.append("</main>\n" + (WHEN_JS if mine else "") + track + FOOT)
    return "".join(out)


def calendar_page(events, programs_by_name):
    pre = ""
    up = sorted([x for x in events if d(x["end"]) >= TODAY], key=lambda x: (x["start"], x["end"]))
    regions = [r for r in REGION_ORDER if any(programs_by_name.get(x["program"], {}).get("region") == r for x in up)]
    desc = "Girls' basketball tryouts, registration deadlines, camps and clinics across New York, with the date each one was checked."
    cards = "\n".join(ev_card(x, pre, programs_by_name) for x in up)
    opts = "".join(f"<option>{e(r)}</option>" for r in regions)
    return head("Girls' basketball tryouts, camps & deadlines in New York | Let Her Hoop", desc, f"{SITE}/calendar", pre) + f"""<main>
<section class="band phead"><div class="wrap">
  <h1>Tryouts, camps and deadlines</h1>
  <p class="lead">Every date links to the program's own page, and shows when we last checked it. Dates change, so confirm before you go.</p>
  <div class="filters">
    <label>Region<select id="fRegion"><option value="">All of New York</option>{opts}</select></label>
    <label>What<select id="fKind"><option value="">Everything</option><option value="tryout">Tryouts</option><option value="registration deadline">Registration and deadlines</option><option value="camp clinic">Camps and clinics</option><option value="season">Seasons in progress</option></select></label>
    <label class="check"><input type="checkbox" id="fGirls"> Girls-only</label>
  </div>
</div></section>
<section class="band"><div class="wrap">
  <div id="groups"></div>
  <div id="pool" hidden>
{cards}
  </div>
  <div class="panel cta">
    <h3>Run a program? Put your tryout dates here, free.</h3>
    <p>Send us the date, the age groups and a link. We check it and add it within a few days.</p>
    <a class="btn" href="index.html#suggest">Send your dates</a>
  </div>
</div></section>
</main>
{WHEN_JS}
<script>{{
const $=i=>document.getElementById(i),pool=[...document.querySelectorAll('#pool .ev')];
const G=[['now','Happening now'],['soon','In the next 30 days'],['later','Later']];
function draw(){{const r=$('fRegion').value,k=$('fKind').value,g=$('fGirls').checked;
 const show=pool.filter(x=>x.dataset.state!=='past'&&(!r||x.dataset.region===r)&&(!k||k.split(' ').includes(x.dataset.kind))&&(!g||x.dataset.girls==='1'));
 $('groups').replaceChildren(...G.map(([s,h])=>{{const items=show.filter(x=>x.dataset.state===s);if(!items.length)return '';
  const sec=document.createElement('section');sec.className='group';sec.innerHTML=`<h2>${{h}} <span>${{items.length}}</span></h2>`;items.forEach(x=>{{x.hidden=false;sec.append(x)}});return sec}}).filter(Boolean));
 if(!show.length)$('groups').innerHTML='<div class="empty">Nothing matches yet. Try another filter, or check back: spring AAU tryouts usually post in January and February.</div>';
 try{{localStorage.setItem('lhh-cal',JSON.stringify({{r,k,g}}))}}catch{{}}}}
try{{const s=JSON.parse(localStorage.getItem('lhh-cal')||'{{}}');if(s.r!==undefined){{$('fRegion').value=s.r;$('fKind').value=s.k;$('fGirls').checked=s.g}}}}catch{{}}
['fRegion','fKind','fGirls'].forEach(i=>$(i).addEventListener('input',draw));draw();
}}</script>
""" + FOOT


def main():
    programs = json.loads((ROOT / "programs.json").read_text())
    events = json.loads((ROOT / "data/events.json").read_text())
    used = set()
    for p in programs:
        p["slug"] = slugify(p["name"], used)
    (ROOT / "programs.json").write_text(json.dumps(programs, ensure_ascii=False, indent=0))
    by_name = {p["name"]: p for p in programs}
    missing = [x["program"] for x in events if x["program"] not in by_name]
    if missing:
        raise SystemExit(f"Events name programs not in the directory: {missing}")

    (ROOT / "programs").mkdir(exist_ok=True)
    for f in (ROOT / "programs").glob("*.html"):
        f.unlink()
    for p in programs:
        (ROOT / "programs" / f"{p['slug']}.html").write_text(program_page(p, programs, events, by_name))

    (ROOT / "calendar").mkdir(exist_ok=True)
    for f in (ROOT / "calendar").glob("*.ics"):
        f.unlink()
    for x in events:
        (ROOT / "calendar" / f"{x['id']}.ics").write_text(ics(x, f"{SITE}/calendar"))
    (ROOT / "calendar.html").write_text(calendar_page(events, by_name))

    up = sorted([dict(x, slug=by_name[x["program"]]["slug"], region=by_name[x["program"]]["region"],
                      range=date_range(x), label=KIND.get(x["kind"], ("Date", ""))[0])
                 for x in events if d(x["end"]) >= TODAY], key=lambda x: (x["start"], x["end"]))
    (ROOT / "events.json").write_text(json.dumps(up, ensure_ascii=False, indent=0))

    urls = [f"{SITE}/", f"{SITE}/calendar"] + [f"{SITE}/programs/{p['slug']}" for p in programs]
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{u}</loc><lastmod>{TODAY}</lastmod></url>\n" for u in urls) + "</urlset>\n")
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    print(f"{len(programs)} program pages, {len(up)} upcoming events, {len(urls)} sitemap URLs")


if __name__ == "__main__":
    main()
