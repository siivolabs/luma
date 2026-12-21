import asyncio
import json
import os
import re
import sqlite3
import time
import unicodedata
from collections import deque
from pathlib import Path
from urllib.parse import quote

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel

VERSION = '0.1.7'
JELLYFIN = os.getenv('JELLYFIN_URL', 'http://192.168.1.139:8096').rstrip('/')
KEY = os.getenv('JELLYFIN_API_KEY', '').strip()
USER = os.getenv('JELLYFIN_USER_ID', '').strip()
FMDB = os.getenv('FMDB_API_TOKEN', '').strip()
DB = os.getenv('DATABASE_PATH', '/data/luma.db')
app = FastAPI(title='Luma', version=VERSION)


def connect():
    Path(DB).parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB, timeout=10)
    c.execute('CREATE TABLE IF NOT EXISTS music_cache (item_id TEXT PRIMARY KEY, payload TEXT NOT NULL, updated INTEGER NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS track_cache (release_id TEXT PRIMARY KEY, payload TEXT NOT NULL, updated INTEGER NOT NULL)')
    return c


def cache_read(table, key, ttl):
    field = 'item_id' if table == 'music_cache' else 'release_id'
    with connect() as c:
        row = c.execute(f'SELECT payload,updated FROM {table} WHERE {field}=?', (key,)).fetchone()
    if row and time.time() - row[1] < ttl:
        return json.loads(row[0])
    return None


def cache_write(table, key, data):
    with connect() as c:
        c.execute(f'INSERT OR REPLACE INTO {table} VALUES (?,?,?)', (key, json.dumps(data, ensure_ascii=False), int(time.time())))


def auth():
    if not KEY:
        raise HTTPException(503, 'Jellyfin API key missing')
    return {'Authorization': f'MediaBrowser Client="Luma", Device="Docker", DeviceId="luma-server", Version="{VERSION}", Token="{KEY}"'}


async def jf(path, params=None, method='GET'):
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.request(method, JELLYFIN + path, headers=auth(), params=params)
        if r.status_code >= 400:
            raise HTTPException(502, f'Jellyfin HTTP {r.status_code} at {path}')
        return r.json() if r.content else {}
    except httpx.RequestError as exc:
        raise HTTPException(502, f'Jellyfin unavailable: {type(exc).__name__}') from exc


class FMDBLimiter:
    """Single-process pacing. 0.22 s spacing and 429 Retry-After; multiple replicas share account limits."""
    def __init__(self):
        self.lock = asyncio.Lock()
        self.last = 0.0
        self.blocked_until = 0.0
        self.calls = deque()
        self.hour_calls = deque()

    async def request(self, path, params=None):
        if not FMDB:
            raise HTTPException(503, 'FMDB_API_TOKEN missing')
        headers = {'Authorization': f'Bearer {FMDB}', 'Accept': 'application/vnd.api+json'}
        async with self.lock:
            for attempt in range(3):
                now = time.monotonic()
                while self.calls and now - self.calls[0] >= 60:
                    self.calls.popleft()
                while self.hour_calls and now - self.hour_calls[0] >= 3600:
                    self.hour_calls.popleft()
                wait = max(0.0, self.last + 0.22 - now, self.blocked_until - now)
                if len(self.calls) >= 240:
                    wait = max(wait, 60 - (now - self.calls[0]))
                if len(self.hour_calls) >= 4000:
                    wait = max(wait, 3600 - (now - self.hour_calls[0]))
                if wait:
                    await asyncio.sleep(wait)
                self.last = time.monotonic()
                self.calls.append(self.last)
                self.hour_calls.append(self.last)
                try:
                    async with httpx.AsyncClient(timeout=20) as client:
                        r = await client.get('https://www.fmdb.net' + path, params=params, headers=headers)
                except httpx.RequestError as exc:
                    raise HTTPException(502, f'FMDB unavailable: {type(exc).__name__}') from exc
                if r.status_code == 429:
                    retry = r.headers.get('Retry-After', '2')
                    try:
                        seconds = min(60, max(1, float(retry)))
                    except ValueError:
                        seconds = 2
                    self.blocked_until = time.monotonic() + seconds
                    if attempt < 2:
                        continue
                    raise HTTPException(503, f'FMDB quota reached; retry in {seconds:g}s')
                if r.status_code >= 400:
                    raise HTTPException(502, f'FMDB HTTP {r.status_code} at {path}')
                return r.json()
        raise HTTPException(503, 'FMDB temporarily unavailable')


limiter = FMDBLimiter()
async def fm(path, params=None):
    return await limiter.request(path, params)


def normalize(value):
    s = unicodedata.normalize('NFKD', str(value or ''))
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+', ' ', s.casefold()).strip()


def title_variants(item):
    values = []
    for title in (item.get('OriginalTitle'), item.get('Name')):
        if not title:
            continue
        for candidate in (title, re.sub(r'\s+([:;!?])', r'\1', title), re.sub(r'\s*:\s*', ' ', title)):
            if candidate and candidate not in values:
                values.append(candidate)
    return values


def identify(candidates, item):
    ids = item.get('ProviderIds') or {}
    imdb = str(ids.get('Imdb') or '').strip()
    tmdb = str(ids.get('Tmdb') or '').strip()
    year = item.get('ProductionYear')
    unique = {a.get('_id'): a for a in candidates if a.get('_id')}
    if imdb:
        matched = [a for a in unique.values() if a.get('imdb') == imdb]
        if len(matched) == 1:
            return matched[0], 'imdb'
        if len(matched) > 1:
            return None, 'ambiguous_imdb'
    if tmdb:
        matched = [a for a in unique.values() if a.get('tmdb') is not None and str(a['tmdb']) == tmdb]
        if len(matched) == 1:
            return matched[0], 'tmdb'
        if len(matched) > 1:
            return None, 'ambiguous_tmdb'
    # If IDs exist but disagree, do not override them with a textual guess.
    if imdb or tmdb:
        return None, 'identifier_mismatch'
    titles = {normalize(x) for x in (item.get('Name'), item.get('OriginalTitle')) if x}
    matched = [a for a in unique.values() if normalize(a.get('title')) in titles and (not year or str(a.get('year')) == str(year))]
    return (matched[0], 'title_year') if len(matched) == 1 else (None, 'ambiguous_or_not_found')


async def paged(path, params, max_pages=5):
    output = []
    for page in range(1, max_pages + 1):
        d = await fm(path, {**params, 'page': page, 'itemsPerPage': 100})
        data = d.get('data') or []
        output.extend(data)
        total = (d.get('meta') or {}).get('totalItems')
        if not data or (total is not None and len(output) >= int(total)) or len(data) < 100:
            return output
    raise HTTPException(503, 'FMDB result exceeds pagination safety limit')


def album_priority(a):
    title = normalize(a.get('title'))
    # Official score/soundtrack first; concerts and compilations after.
    secondary = any(word in title for word in ('live', 'concert', 'compilation', 'covers', 'inspired by', 'film music'))
    extended = any(word in title for word in ('deluxe', 'expanded', 'extended', 'complete'))
    official = any(word in title for word in ('original score', 'original motion picture soundtrack', 'original soundtrack', 'original film score'))
    return (secondary, not official, extended, a.get('date') or '9999', title)


async def find_albums(item):
    variants = title_variants(item)
    if not variants:
        return {'status': 'unavailable', 'reason': 'Titre manquant', 'albums': [], 'tracks': []}
    candidates = {}
    for title in variants:
        for obj in await paged('/api/productions', {'filter[title]': title, 'filter[type]': 'movie'}):
            a = obj.get('attributes') or {}
            if a.get('_id'):
                candidates[a['_id']] = a
    production, method = identify(candidates.values(), item)
    if not production:
        return {'status': 'not_found', 'reason': f'Production non confirmée ({method})', 'albums': [], 'tracks': [], 'match_method': method}
    releases = await paged('/api/releases', {'filter[production]': production['_id']})
    albums = []
    seen = set()
    for obj in releases:
        a = obj.get('attributes') or {}
        rid = a.get('_id')
        if not rid or rid in seen:
            continue
        seen.add(rid)
        artists = a.get('artists') or []
        albums.append({'id': rid, 'title': a.get('title') or 'Sans titre', 'artist': a.get('artist_credit') or ', '.join(x.get('name', '') for x in artists if isinstance(x, dict)), 'date': a.get('releasedate'), 'track_count': a.get('total_tracks') or 0})
    albums.sort(key=album_priority)
    return {'status': 'ok' if albums else 'not_found', 'source': 'FMDB', 'title': item.get('Name'), 'year': item.get('ProductionYear'), 'production_id': production['_id'], 'match_method': method, 'albums': albums, 'selected_id': albums[0]['id'] if albums else None, 'tracks': []}


async def fetch_tracks(release_id):
    cached = cache_read('track_cache', release_id, 30 * 86400)
    if cached is not None:
        return cached
    forms = await paged(f'/api/releases/{quote(release_id)}/formats', {})
    valid = [f.get('attributes') or {} for f in forms if (f.get('attributes') or {}).get('track_count', 0) > 0]
    if not valid:
        cache_write('track_cache', release_id, [])
        return []
    fmt = sorted(valid, key=lambda f: (-f.get('track_count', 0), f.get('number') or 1))[0]
    data = await paged(f'/api/releases/{quote(release_id)}/formats/{quote(fmt["_id"])}/tracks', {})
    tracks = []
    for obj in data:
        a = obj.get('attributes') or {}
        tracks.append({'number': a.get('position'), 'title': a.get('title'), 'duration': f'{a.get("minutes") or 0}:{a.get("seconds") or 0:02d}', 'artist': a.get('artist_credit') or a.get('artist_text')})
    cache_write('track_cache', release_id, tracks)
    return tracks


@app.get('/', response_class=HTMLResponse)
def home():
    return Path('/app/index.html').read_text(encoding='utf-8')

@app.get('/api/status')
async def status():
    d = await jf('/System/Info/Public')
    return {'server': d.get('ServerName'), 'version': d.get('Version'), 'fmdb_configured': bool(FMDB)}

@app.get('/api/sessions')
async def sessions():
    ss = await jf('/Sessions')
    matches = [s for s in ss if USER and s.get('UserId') == USER]
    playing = [s for s in matches if s.get('NowPlayingItem') and s.get('SupportsRemoteControl')]
    edge = [s for s in playing if 'edge' in (s.get('DeviceName') or '').lower()]
    candidates = edge or playing
    chosen = sorted(candidates, key=lambda s: s.get('LastActivityDate', ''), reverse=True)[0] if candidates else None
    return {'selected': chosen, 'ambiguous': len(candidates) > 1, 'count': len(matches)}

@app.get('/api/item/{item_id}')
async def item(item_id: str):
    if not USER:
        raise HTTPException(503, 'JELLYFIN_USER_ID missing')
    return await jf(f'/Users/{quote(USER)}/Items/{quote(item_id)}')

@app.get('/api/people/{person_id}')
async def person(person_id: str):
    return await jf(f'/Users/{quote(USER)}/Items/{quote(person_id)}')

@app.get('/api/filmography/{name}')
async def filmography(name: str):
    d = await jf(f'/Users/{quote(USER)}/Items', {'Recursive': 'true', 'IncludeItemTypes': 'Movie,Series', 'Person': name, 'Limit': 50})
    return d.get('Items', [])

@app.get('/api/image/{item_id}/{kind}')
async def image(item_id: str, kind: str):
    if kind not in ('Primary', 'Backdrop', 'Thumb', 'Logo'):
        raise HTTPException(400, 'Invalid image type')
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get(f'{JELLYFIN}/Items/{quote(item_id)}/Images/{kind}', headers=auth(), params={'maxWidth': 1200})
        if r.status_code != 200:
            raise HTTPException(404, 'Image not available')
        return Response(content=r.content, media_type=r.headers.get('content-type', 'image/jpeg'))
    except httpx.RequestError as exc:
        raise HTTPException(502, 'Image unavailable') from exc

class Command(BaseModel):
    session_id: str
    action: str
    position_ticks: int | None = None
    value: int | None = None

@app.post('/api/command')
async def command(c: Command):
    ss = await jf('/Sessions')
    s = next((x for x in ss if x.get('Id') == c.session_id and x.get('UserId') == USER and x.get('SupportsRemoteControl')), None)
    if not s:
        raise HTTPException(403, 'Session not controllable by configured user')
    sid = quote(c.session_id)
    actions = {'Play': 'Unpause', 'Pause': 'Pause', 'Stop': 'Stop', 'Toggle': 'PlayPause'}
    if c.action in actions:
        await jf(f'/Sessions/{sid}/Playing/{actions[c.action]}', method='POST')
    elif c.action == 'Seek' and c.position_ticks is not None and c.position_ticks >= 0:
        await jf(f'/Sessions/{sid}/Playing/Seek', {'SeekPositionTicks': c.position_ticks}, 'POST')
    elif c.action in ('VolumeUp', 'VolumeDown', 'ToggleMute', 'Mute', 'Unmute'):
        await jf(f'/Sessions/{sid}/Command/{c.action}', method='POST')
    else:
        raise HTTPException(400, 'Unsupported command')
    return {'ok': True, 'note': 'Command submitted; verify client behavior'}

@app.get('/api/music/{item_id}')
async def music(item_id: str, refresh: bool = False):
    it = await item(item_id)
    if it.get('Type') == 'Episode':
        return {'status': 'unavailable', 'reason': 'Musiques propres aux épisodes non prises en charge', 'albums': [], 'tracks': []}
    if it.get('Type') != 'Movie':
        return {'status': 'unavailable', 'reason': 'Recherche musicale réservée aux films pour cette version', 'albums': [], 'tracks': []}
    cached = None if refresh else cache_read('music_cache', item_id, 30 * 86400)
    if cached is not None and cached.get('match_method'):
        return cached
    if not FMDB:
        return {'status': 'unconfigured', 'reason': 'FMDB non configuré', 'albums': [], 'tracks': []}
    try:
        result = await find_albums(it)
        if result.get('selected_id'):
            result['tracks'] = await fetch_tracks(result['selected_id'])
        cache_write('music_cache', item_id, result)
        return result
    except HTTPException:
        # Do not replace previously cached successful data with an error.
        stale = cache_read('music_cache', item_id, 3650 * 86400)
        if stale and stale.get('status') == 'ok':
            return {**stale, 'stale': True}
        raise

@app.get('/api/music/{item_id}/album/{release_id}')
async def album(item_id: str, release_id: str):
    cached = cache_read('music_cache', item_id, 3650 * 86400)
    if not cached or release_id not in [a['id'] for a in cached.get('albums', [])]:
        raise HTTPException(404, 'Album not in verified results')
    return {'tracks': await fetch_tracks(release_id)}
