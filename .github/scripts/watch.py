"""Veille automatique des sources (tournée par GitHub Actions, chaque lundi).

Pour chaque source surveillée : une requête polie (UA identifiée, pause 2 s), empreinte
comparée à .watch/state.json. Écrit sourceWatch.json (servi à la racine du site et lu
par l'app) : {checkedAt, changed:[ids]}. Premier passage = état de base.
Version publique du script local data/scripts/watch_sources.py du dépôt privé.
"""
import hashlib
import json
import os
import re
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / '.watch' / 'state.json'
OUT = ROOT / 'sourceWatch.json'
UA = {'User-Agent': 'CasherCheck-veille/1.0 (POC prive - verification de sources; contact via GitHub m4554y46/CasherCheck-site)'}

ENTRIES = [
    ('manchester-api', 'json:meta.latestUpdate|meta.count', 'https://mbd-kosher.sites.tab.bot/api/products'),
    ('rabbanut-ckan', 'json:result.metadata_modified', 'https://data.gov.il/api/3/action/package_show?id=1a49cbba-3722-4a67-9c20-9895697d0373'),
    ('klbd-search', 'text', 'https://www.klbdkosher.org/search-certified-products/'),
    ('jfst-pdf', 'bytes', 'https://kosher.jfst.se/wp-content/uploads/2024/09/kosherlista_sv.pdf'),
    ('panama-produits', 'count:result-item', 'https://kosher.com.pa/producto-certificados/'),
    ('kmd-listas', 'text', 'https://kosher.com.mx/pages/listas'),
    ('denet-price', 'bytes', 'https://denetgida.com.tr/wp-content/uploads/2026/12/09122026-FIYAT-LISTESI-yeni.pdf'),
    ('stark-listings', 'count:fancybox', 'https://www.star-k.org/listings/star-k'),
    ('ord-liste', 'count:Hersteller', 'https://www.ordonline.de/koscherliste/'),
    ('nik', 'text', 'https://kasjroet.nik.nl/nl'),
    ('kosherwien', 'text', 'https://kosherwien.com/'),
    ('shomre', 'text', 'https://www.shomre-hadas.be/'),
    ('consistoire-produits', 'bytes', 'https://www.consistoire.org/pdf/Produits2026-2027.pdf'),
    ('consistoire-poissons', 'bytes', 'https://www.consistoire.org/pdf/Poissons_Autorises_avec_photos5785.pdf'),
    ('consistoire-telechargements', 'text', 'https://www.consistoire.org/telechargements/'),
]


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=40).read()


def fetch_retry(url):
    """Un essai + un réessai après 3 s (transitoires réseau) — sinon l'exception remonte
    et l'ancienne empreinte est conservée (aucun faux « changé »)."""
    try:
        return fetch(url)
    except Exception:
        time.sleep(3)
        return fetch(url)


def fingerprint(kind, raw):
    if kind == 'bytes':
        return hashlib.sha256(raw).hexdigest()[:16]
    text = raw.decode('utf-8', 'replace')
    if kind.startswith('count:'):
        return f"count:{len(re.findall(kind.split(':', 1)[1], text))}"
    if kind.startswith('json:'):
        j = json.loads(text)
        vals = []
        for path in kind[5:].split('|'):
            cur = j
            for part in path.split('.'):
                cur = (cur or {}).get(part)
            vals.append(str(cur))
        return hashlib.sha256('|'.join(vals).encode()).hexdigest()[:16]
    cleaned = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', text, flags=re.S | re.I)
    cleaned = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', cleaned)).strip()
    return hashlib.sha256(cleaned.encode()).hexdigest()[:16]


def main():
    now = datetime.now(timezone.utc)
    now_iso = now.strftime('%Y-%m-%dT%H:%M:%SZ')
    state = {'checkedAt': now_iso, 'entries': {}}
    if STATE.exists():
        try:
            state = json.loads(STATE.read_text(encoding='utf-8'))
        except Exception:
            state = {'checkedAt': None, 'entries': {}}
    prev = state.get('entries') or {}
    first_run = not prev
    changed = []
    new_entries = {}
    for sid, kind, url in ENTRIES:
        try:
            fp = fingerprint(kind, fetch_retry(url))
            status = 'nouveau'
            if sid in prev:
                if prev[sid].get('hash') == fp:
                    status = 'inchangé'
                else:
                    status = 'CHANGÉ'
                    changed.append(sid)
            new_entries[sid] = {'hash': fp, 'checkedAt': now_iso,
                                'changedAt': now_iso if status == 'CHANGÉ' else prev.get(sid, {}).get('changedAt')}
            print(sid, status)
        except Exception as e:
            print(sid, 'ERREUR', type(e).__name__, str(e)[:80])
            if sid in prev:
                new_entries[sid] = prev[sid]
        time.sleep(2)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({'checkedAt': now_iso, 'entries': new_entries}, ensure_ascii=False, indent=1), encoding='utf-8')
    OUT.write_text(json.dumps({'checkedAt': now_iso, 'changed': [] if first_run else changed}, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('terminé — changements:', changed if not first_run else '(base)')


if __name__ == '__main__':
    main()
