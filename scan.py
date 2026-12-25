import json, re, time, requests
from pathlib import Path

config = json.loads(Path('config.json').read_text())
SORTIE = Path('docs/data/listings.json')
SORTIE.parent.mkdir(parents=True, exist_ok=True)

HEADERS = {'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)'}

def charger_anciennes():
    if SORTIE.exists():
        return json.loads(SORTIE.read_text())
    return []

def est_casse(texte):
    t = texte.lower()
    return any(m in t for m in config['mots_casse'])

def chercher_leboncoin(modele, prix_max):
    url = 'https://www.leboncoin.fr/recherche'
    params = {'text': modele + ' cassé', 'price': f'min-{prix_max}', 'sort': 'time'}
    r = requests.get(url, params=params, headers=HEADERS, timeout=20)
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', r.text, re.S)
    if not m:
        return []
    data = json.loads(m.group(1))
    ads = data['props']['pageProps']['initialProps']['searchData']['ads']
    res = []
    for a in ads:
        prix = (a.get('price') or [0])[0]
        texte = a.get('subject', '') + ' ' + a.get('body', '')
        if prix <= prix_max and est_casse(texte):
            res.append({'id': 'lbc' + str(a['list_id']), 'site': 'Leboncoin', 'modele': modele,
                        'titre': a['subject'], 'prix': prix, 'url': a['url'], 'vu': int(time.time())})
    return res

def chercher_vinted(modele, prix_max):
    s = requests.Session()
    s.get('https://www.vinted.fr', headers=HEADERS, timeout=20)
    api = 'https://www.vinted.fr/api/v2/catalog/items'
    params = {'search_text': modele + ' cassé', 'price_to': prix_max, 'order': 'newest_first'}
    r = s.get(api, params=params, headers=HEADERS, timeout=20)
    res = []
    for a in r.json().get('items', []):
        prix = float(a['price']['amount'])
        texte = a.get('title', '') + ' ' + a.get('description', '')
        if prix <= prix_max and est_casse(texte):
            res.append({'id': 'vin' + str(a['id']), 'site': 'Vinted', 'modele': modele,
                        'titre': a['title'], 'prix': prix, 'url': a['url'], 'vu': int(time.time())})
    return res

anciennes = charger_anciennes()
ids_connus = {a['id'] for a in anciennes}
nouvelles = []

for modele, prix_max in config['modeles'].items():
    for fonction in (chercher_leboncoin, chercher_vinted):
        try:
            for a in fonction(modele, prix_max):
                if a['id'] not in ids_connus:
                    nouvelles.append(a)
                    ids_connus.add(a['id'])
        except Exception as e:
            print('Erreur', fonction.__name__, modele, e)
        time.sleep(2)

tout = (nouvelles + anciennes)[:400]
SORTIE.write_text(json.dumps(tout, ensure_ascii=False, indent=1))
print(len(nouvelles), 'nouvelles annonces')
