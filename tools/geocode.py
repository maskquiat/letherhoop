import json, re, zipcodes, statistics as st
Z=[z for z in zipcodes.filter_by(state='NY') if z['zip_code_type']=='STANDARD' and z['lat']]
city={}; county={}
for z in Z:
    p=(float(z['lat']),float(z['long']))
    city.setdefault(z['city'].lower(),[]).append(p)
    county.setdefault(z['county'].lower().replace(' county',''),[]).append(p)
mean=lambda L:(round(st.mean(a for a,b in L),4),round(st.mean(b for a,b in L),4))
city={k:mean(v) for k,v in city.items()}; county={k:mean(v) for k,v in county.items()}
OVR={'manhattan':'new york','harlem':'new york','greenwich village':'new york','upper west side':'new york','new york city':'new york','nyc':'new york',
     'greenburgh':'hartsdale','clarkstown':'new city','town of newburgh':'newburgh','queens':'jamaica','loudonville':'albany','lake katrine':'lake katrine',
     'canton':'canton','west hempstead':'west hempstead','yorktown':'yorktown heights','dix hills':'huntington station','west seneca':'buffalo','hudson valley (orange':'@orange','kendall':'kendall','twin tiers':'elmira','greenvale park':'poughkeepsie','irvington':'irvington'}
COUNTY_WORDS={'orange':'orange','westchester':'westchester','rockland':'rockland','dutchess':'dutchess','ulster':'ulster','sullivan':'sullivan','putnam':'putnam','chautauqua':'chautauqua','orleans':'orleans','nassau':'nassau','suffolk':'suffolk','albany':'albany'}
def geo(p):
    if p.get('region')=='Statewide': return None,None,None
    a=(p.get('area') or '')
    low=a.lower()
    for k,v in OVR.items():
        if k in low:
            if v.startswith('@'): return county[v[1:]],'county',v[1:].title()+' County'
            if v in city: return city[v],'town',v.title()
    low=low.replace('hudson valley','')
    parts=[x.strip() for x in re.split(r'[/,()&+;]| and | - ',low) if x.strip()]
    names=sorted(city,key=len,reverse=True)
    for part in parts:
        part=re.sub(r'^(town of|city of|village of|greater|near|area)\s+','',part).replace(' area','').strip()
        if part in city: return city[part],'town',part.title()
    for n in names:
        if len(n)>=5 and re.search(r'\b'+re.escape(n)+r'\b',low): return city[n],'town',n.title()
    for w,c in COUNTY_WORDS.items():
        if re.search(r'\b'+w+r'\b',low) and c in county: return county[c],'county',c.title()+' County'
    return None,None,None
if __name__=='__main__':
    P=json.load(open('/home/claude/letherhoop/programs.json'))
    miss=[]
    for p in P:
        g,k=geo(p)
        if g: p['lat'],p['lng']=g; p['geo']=k
        else:
            p.pop('lat',None);p.pop('lng',None);p.pop('geo',None); miss.append((p['region'],p['area']))
    print(sum(1 for p in P if p.get('geo')=='town'),'town',sum(1 for p in P if p.get('geo')=='county'),'county',len(miss),'none')
    for m in miss: print('  ',m)
    for p in P:
        if p.get('geo'): print(p['geo'][0], p['area'][:45].ljust(45), p['lat'],p['lng'])
    json.dump(P,open('/home/claude/geo/programs.geo.json','w'),ensure_ascii=False,indent=0)
    zl={z['zip_code']:[round(float(z['lat']),3),round(float(z['long']),3)] for z in zipcodes.filter_by(state='NY') if z['lat']}
    json.dump(zl,open('/home/claude/geo/ny-zips.json','w'),separators=(',',':'))


# ---- Any supported state (added for New Jersey, Dec 2026) ----
STATE_NAMES = {'NY': 'New York', 'NJ': 'New Jersey', 'CT': 'Connecticut', 'PA': 'Pennsylvania', 'MA': 'Massachusetts', 'RI': 'Rhode Island', 'VT': 'Vermont', 'NH': 'New Hampshire'}
_by_state = {}


def tables(state):
    """Town and county centers for one state, built from ZIP code centers."""
    if state not in _by_state:
        c, k, ck = {}, {}, {}
        for z in zipcodes.filter_by(state=state):
            if z['zip_code_type'] != 'STANDARD' or not z['lat']:
                continue
            p = (float(z['lat']), float(z['long']))
            cty = z['county'].lower().replace(' county', '')
            c.setdefault(z['city'].lower(), []).append(p)
            k.setdefault(cty, []).append(p)
            ck.setdefault((z['city'].lower(), cty), []).append(p)
        _by_state[state] = ({n: mean(v) for n, v in c.items()}, {n: mean(v) for n, v in k.items()},
                            {n: mean(v) for n, v in ck.items()})
    return _by_state[state]


def clean_town(t):
    t = re.sub(r"\(.*?\)", "", t.lower())
    t = re.sub(r"\b(township|twp\.?|borough|boro|city of|town of|village of)\b", "", t)
    return re.sub(r"\s+", " ", t).strip(" ,.-")


def geo_state(town, county_text, state):
    """(lat, lng), level for a town in a given state, falling back to its county center."""
    if state == 'NY':
        g, lvl, _ = geo({'area': town})
        if g:
            return g, lvl
    cities, counties_, in_county = tables(state)
    ctys = [re.sub(r"\bcounty\b", "", c).strip() for c in re.split(r"[;&,/]| and ", (county_text or '').lower())]
    ctys = [c for c in ctys if c]
    if 'count' not in town.lower():
        cands = [town.lower().strip(), clean_town(town)] + [p.strip() for p in re.split(r"[/;,]| and ", clean_town(town))]
        for cand in cands:  # a town of that name inside the program's county first
            for c in ctys:
                if (cand, c) in in_county:
                    return in_county[(cand, c)], 'town'
        for cand in cands:
            if cand in cities and not ctys:
                return cities[cand], 'town'
    for c in ctys:
        if c in counties_:
            return counties_[c], 'county'
    return None, None
