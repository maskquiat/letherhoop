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
