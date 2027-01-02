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
STATE_NAMES = {'NY': 'New York', 'NJ': 'New Jersey', 'CT': 'Connecticut', 'PA': 'Pennsylvania', 'MA': 'Massachusetts', 'RI': 'Rhode Island', 'VT': 'Vermont', 'NH': 'New Hampshire', 'ME': 'Maine'}
_by_state = {}
# Towns with no ZIP code city of their own.
EXTRA_TOWNS = {'ME': {
    'arrowsic': (43.866, -69.783), 'arundel': (43.383, -70.478), 'chelsea': (44.25, -69.717), 'china': (44.479, -69.517), 'clifton': (44.817, -68.517),
    'cumberland': (43.796, -70.259), 'dayton': (43.549, -70.576), 'dedham': (44.692, -68.662), 'dover-foxcroft': (45.183, -69.227), 'embden': (44.911, -69.95),
    'fayette': (44.409, -70.033), 'glenburn': (44.917, -68.853), 'hermon': (44.81, -68.913), 'hodgdon': (46.054, -67.867), 'hollis': (43.608, -70.593),
    'lamoine': (44.494, -68.317), 'lyman': (43.505, -70.638), 'mercer': (44.678, -69.933), 'moscow': (45.083, -69.883), 'newburgh': (44.725, -69.016),
    'newfield': (43.648, -70.847), 'pittston': (44.222, -69.756), 'sidney': (44.413, -69.729), 'south gardiner': (44.178, -69.762), 'st. agatha': (47.243, -68.31),
    'st. albans': (44.91, -69.41), 'st. george': (44.018, -69.198), 'tremont': (44.254, -68.41), 'trenton': (44.439, -68.37), 'veazie': (44.839, -68.705),
    'wales': (44.167, -70.065), 'west bath': (43.879, -69.855), 'west gardiner': (44.229, -69.842)}}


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
            if cand in EXTRA_TOWNS.get(state, {}):
                return EXTRA_TOWNS[state][cand], 'town'
            if cand in cities and (not ctys or state == 'ME'):  # leagues and clubs often serve towns in the next county
                return cities[cand], 'town'
    for c in ctys:
        if c in counties_:
            return counties_[c], 'county'
    return None, None
