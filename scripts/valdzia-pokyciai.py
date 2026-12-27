#!/usr/bin/env python3
"""Valdžios pokyčių sekimas: dabartiniai Prezidentas, Ministras Pirmininkas, ministrai, Seimo Pirmininkas ir merai
pagal Wikidata (pareigos be pabaigos datos). Rezultatas lyginamas su scripts/valdzia-wikidata.txt:
jei skiriasi – išvedamas skirtumas (markdown) ir išeities kodas 2; failas atnaujinamas.
Wikidata paprastai atnaujinama per kelias dienas po pasikeitimo. Svetainės duomenys (src/government.js, data/valdzia.json)
taisomi rankomis – šis skriptas tik praneša, kad kažkas pasikeitė.
Naudojimas: python3 scripts/valdzia-pokyciai.py [--md ataskaita.md]
"""
import json, os, sys, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SNAP = os.path.join(HERE, 'valdzia-wikidata.txt')

# Q37 – Lietuva; Q83307 ministras, Q30185 meras, Q2285706 vyriausybės vadovas, Q30461 prezidentas, Q1553195 parlamento pirmininkas
Q = """
SELECT DISTINCT ?posLabel ?personLabel WHERE {
  ?person p:P39 ?st . ?st ps:P39 ?pos .
  FILTER NOT EXISTS { ?st pq:P582 ?end }
  FILTER NOT EXISTS { ?person wdt:P570 ?died }
  { ?pos wdt:P1001 ?j . ?j wdt:P17 wd:Q37 . } UNION { ?pos wdt:P17 wd:Q37 . }
  VALUES ?cls { wd:Q83307 wd:Q30185 wd:Q2285706 wd:Q30461 wd:Q1553195 }
  ?pos wdt:P279+ ?cls .
  SERVICE wikibase:label { bd:serviceParam wikibase:language "lt,en". }
}"""


def fetch():
    url = 'https://query.wikidata.org/sparql?format=json&query=' + urllib.parse.quote(Q)
    req = urllib.request.Request(url, headers={'User-Agent': 'lt-zemelapis.lt valdzios sekimas (lt.zemelapis@gmail.com)',
                                               'Accept': 'application/sparql-results+json'})
    rows = json.load(urllib.request.urlopen(req, timeout=120))['results']['bindings']
    return sorted({f"{r['posLabel']['value']}: {r['personLabel']['value']}" for r in rows})


def main():
    md = sys.argv[sys.argv.index('--md') + 1] if '--md' in sys.argv else None
    now = fetch()
    if len(now) < 30:
        sys.exit(f'Per mažai įrašų iš Wikidata ({len(now)}) – užklausa tikriausiai neveikia')
    old = open(SNAP, encoding='utf8').read().splitlines() if os.path.exists(SNAP) else None
    open(SNAP, 'w', encoding='utf8').write('\n'.join(now) + '\n')
    if old is None:
        print(f'Pirmas paleidimas: įrašyta {len(now)} pareigų.'); return
    gone, new = sorted(set(old) - set(now)), sorted(set(now) - set(old))
    if not gone and not new:
        print(f'Pokyčių nėra ({len(now)} pareigų).'); return
    out = ['# Valdžios pokyčiai (pagal Wikidata)', '',
           'Patikrink ir, jei pokytis tikras, atnaujink svetainę (src/government.js – Vyriausybė ir frakcijos, data/valdzia.json – merai).', '']
    if new: out += ['**Nauja:**'] + [f'- {x}' for x in new] + ['']
    if gone: out += ['**Nebėra:**'] + [f'- {x}' for x in gone] + ['']
    text = '\n'.join(out)
    print(text)
    if md: open(md, 'w', encoding='utf8').write(text)
    sys.exit(2)


main()
