#!/usr/bin/env python3
"""Give every program in programs.json a `locations` list and a `website`.

A location is {town, venue, roles, lat, lng, geo, home}. The first, home=true, is the
program's home base, worked out from its `area` text the first time. Locations that are
already set (for example from an approved update) are kept as they are.

`website` is the program's own site: the source link unless that link is a news story,
a directory or a tournament page. Outbound website links get Let Her Hoop tracking tags.

Run from the site folder:  python3 tools/locations.py
"""
import json, sys, urllib.parse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from geocode import geo, city

ROOT = Path(__file__).resolve().parent.parent
NOT_PROGRAM_SITES = ['prepgirlshoops', 'exposureevents', 'yelp.', 'mapquest', 'aausports', 'sportsrecruits',
    'timeshudsonvalley', 'hudsonvalleypress', 'wikipedia', 'empirestatetakeover', 'pickinsplinters', 'syracuse.com',
    'longisland.com', 'dailyvoice', 'gymratchallenge', 'sports.yahoo', 'draftexpress', 'hoopsearch', 'espn.com',
    'mommypoppins', 'newyorkfamily', 'edgemont-hoops', 'fieldlevel', 'localgymsandfitness', 'pressreader',
    'westsidenewsny', 'post-journal', 'thedailyreview', 'watertowndailytimes', 'mynbc5', 'orleanshub',
    'wnyathletics', 'healthybuffalo', 'blog.timesunion', 'sites.google', 'x.com', 'jotform', 'sullivanny.gov',
    'myhometownbronxville', 'sienasaints', 'macaronikid', '.pdf']
NAMES = {'New York': 'New York City', 'Jamaica': 'Queens'}

# Locations confirmed directly by a program's owner (Ken, Dec 20, 2026)
CONFIRMED = {
    'hoopers-academy': {
        'area': 'New Windsor (Orange)',
        'locations': [
            {'town': 'New Windsor', 'venue': '', 'roles': ['Training'], 'home': True},
            {'town': 'Cornwall', 'venue': '', 'roles': ['Camps']},
            {'town': 'Washingtonville', 'venue': '', 'roles': ['Camps']},
        ],
    },
}


def place(town):
    c = city.get(town.lower())
    return {'lat': c[0], 'lng': c[1], 'geo': 'town'} if c else {}


def main():
    P = json.loads((ROOT / 'programs.json').read_text())
    for p in P:
        if p['slug'] in CONFIRMED:
            fix = CONFIRMED[p['slug']]
            p['area'] = fix['area']
            p['locations'] = [dict(l, **place(l['town'])) for l in fix['locations']]
        elif not p.get('locations'):
            g, level, name = geo(p)
            p['locations'] = [{'town': NAMES.get(name, name), 'venue': '', 'roles': [], 'home': True,
                               'lat': g[0], 'lng': g[1], 'geo': level}] if g else []
        home = next((l for l in p['locations'] if l.get('home')), None)
        if home and home.get('lat') is not None:
            p['lat'], p['lng'], p['geo'] = home['lat'], home['lng'], home['geo']
        src = p.get('source') or ''
        host = urllib.parse.urlparse(src).netloc.lower()
        if 'website' not in p:
            p['website'] = src if src and not any(k in host or k in src for k in NOT_PROGRAM_SITES) else ''
    (ROOT / 'programs.json').write_text(json.dumps(P, ensure_ascii=False, indent=0))
    print(sum(1 for p in P if p['locations']), 'with a location;',
          sum(len(p['locations']) for p in P), 'locations;', sum(1 for p in P if p['website']), 'with a website')


if __name__ == '__main__':
    main()
