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

VERSION = '0.1.11'
JELLYFIN = os.getenv('JELLYFIN_URL', 'http://192.168.1.139:8096').rstrip('/')
KEY = os.getenv('JELLYFIN_API_KEY', '').strip()
USER = os.getenv('JELLYFIN_USER_ID', '').strip()

DB = os.getenv('DATABASE_PATH', '/data/luma.db')
app = FastAPI(title='Luma', version=VERSION)


def connect():
    Path(DB).parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB, timeout=10)
    c.execute('CREATE TABLE IF NOT EXISTS music_cache (item_id TEXT PRIMARY KEY, payload TEXT NOT NULL, updated INTEGER NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS track_cache (release_id TEXT PRIMARY KEY, payload TEXT NOT NULL, updated INTEGER NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, expires INTEGER NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS spotify_choices (item_id TEXT PRIMARY KEY, album_id TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS spotify_oauth_pending (state TEXT PRIMARY KEY, session_token TEXT NOT NULL, verifier TEXT NOT NULL, expires INTEGER NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS spotify_oauth_tokens (session_token TEXT PRIMARY KEY, access_token TEXT NOT NULL, refresh_token TEXT, expires INTEGER NOT NULL)')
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


# Spotify catalog access uses Client Credentials; Spotify Embed handles browser playback.
import base64
import secrets
from fastapi import Request
from fastapi.responses import RedirectResponse
from starlette.middleware.base import BaseHTTPMiddleware
from urllib.parse import urlencode
import hashlib
import base64
SPOTIFY_ID = os.getenv('SPOTIFY_CLIENT_ID', '').strip()
SPOTIFY_SECRET = os.getenv('SPOTIFY_CLIENT_SECRET', '').strip()
PUBLIC_URL = os.getenv('PUBLIC_URL', 'https://luma.yanisabounacer.com').rstrip('/')
TOKEN_CACHE = {'token': None, 'until': 0}

class AuthGuard(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        path = request.url.path
        if path in ('/login', '/api/login', '/api/logout', '/api/auth/status', '/health'):
            return await call_next(request)
        token = request.cookies.get('luma_session', '')
        with connect() as c:
            row = c.execute('SELECT expires FROM sessions WHERE token=?', (token,)).fetchone()
        if not row or row[0] < time.time():
            if path.startswith('/api/'):
                return Response(content=json.dumps({'detail':'Authentification requise'}),status_code=401,media_type='application/json')
            return RedirectResponse('/login', status_code=303)
        return await call_next(request)
app.add_middleware(AuthGuard)

@app.get('/health')
def health():
    return {'ok': True}

@app.get('/login', response_class=HTMLResponse)
def login_page():
    return """<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Luma - Connexion</title><style>body{background:#101015;color:#eee;font:16px system-ui;display:grid;place-items:center;min-height:90vh}form{background:#22232a;padding:28px;border-radius:14px;max-width:360px;width:90%;display:grid;gap:12px}input,button{padding:12px;border-radius:7px}button{background:#16b65b;border:0;font-weight:bold}</style><form id="f"><h1>Luma</h1><p>Connexion avec ton compte Jellyfin</p><input name="username" placeholder="Utilisateur Jellyfin" required autocomplete="username"><input name="password" type="password" placeholder="Mot de passe" required autocomplete="current-password"><button>Se connecter</button><p id="err" role="alert"></p></form><script>document.getElementById('f').addEventListener('submit',async e=>{e.preventDefault();const f=e.target;const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.fromEntries(new FormData(f)))});if(r.ok)location.href='/';else document.getElementById('err').textContent='Connexion refusée';});</script></html>"""

class Login(BaseModel):
    username: str
    password: str

LOGIN_ATTEMPTS = {}
@app.post('/api/login')
async def login(credentials: Login, request: Request):
    ip = request.client.host if request.client else 'unknown'
    now = time.time()
    attempts = [t for t in LOGIN_ATTEMPTS.get(ip, []) if now-t < 300]
    if len(attempts) >= 8:
        raise HTTPException(429, 'Trop de tentatives')
    LOGIN_ATTEMPTS[ip] = attempts + [now]
    if not USER:
        raise HTTPException(503, 'JELLYFIN_USER_ID manquant')
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.post(JELLYFIN + '/Users/AuthenticateByName', json={'Username':credentials.username,'Pw':credentials.password}, headers={'Authorization':'MediaBrowser Client="Luma", Device="Docker", DeviceId="luma-server", Version="0.1.9"'})
        data = r.json() if r.status_code == 200 else {}
    except (httpx.RequestError,ValueError):
        raise HTTPException(502,'Jellyfin indisponible')
    if r.status_code != 200 or str((data.get('User') or {}).get('Id','')).lower() != USER.lower():
        raise HTTPException(401,'Compte non autorisé')
    LOGIN_ATTEMPTS.pop(ip,None)
    token = secrets.token_urlsafe(40)
    with connect() as c:
        c.execute('INSERT INTO sessions(token,expires) VALUES (?,?)',(token,int(now+7*86400)))
    response = Response(content=json.dumps({'ok':True}),media_type='application/json')
    response.set_cookie('luma_session',token,max_age=7*86400,httponly=True,secure=True,samesite='lax',path='/')
    return response

@app.post('/api/logout')
def logout(request: Request):
    token = request.cookies.get('luma_session','')
    with connect() as c:
        c.execute('DELETE FROM sessions WHERE token=?',(token,))
        c.execute('DELETE FROM spotify_oauth_tokens WHERE session_token=?',(token,))
        c.execute('DELETE FROM spotify_oauth_pending WHERE session_token=?',(token,))
    response=Response(content='{}',media_type='application/json')
    response.delete_cookie('luma_session',path='/')
    return response

@app.get('/api/auth/status')
def auth_status(request: Request):
    token=request.cookies.get('luma_session','')
    with connect() as c:
        row=c.execute('SELECT expires FROM sessions WHERE token=?',(token,)).fetchone()
    return {'authenticated':bool(row and row[0]>time.time())}


SPOTIFY_REDIRECT = PUBLIC_URL + '/callback'

def session_token(request: Request):
    token=request.cookies.get('luma_session','')
    with connect() as c:
        row=c.execute('SELECT expires FROM sessions WHERE token=?',(token,)).fetchone()
    if not row or row[0] <= time.time():
        raise HTTPException(401,'Session Jellyfin expirée')
    return token

@app.get('/api/spotify/connect')
def spotify_connect(request: Request):
    token=session_token(request)
    if not SPOTIFY_ID:
        raise HTTPException(503,'SPOTIFY_CLIENT_ID manquant')
    state=secrets.token_urlsafe(32)
    verifier=secrets.token_urlsafe(64)
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode('ascii')).digest()).decode('ascii').rstrip('=')
    with connect() as c:
        c.execute('DELETE FROM spotify_oauth_pending WHERE expires < ?',(int(time.time()),))
        c.execute('INSERT INTO spotify_oauth_pending VALUES (?,?,?,?)',(state,token,verifier,int(time.time()+600)))
    params={'client_id':SPOTIFY_ID,'response_type':'code','redirect_uri':SPOTIFY_REDIRECT,'state':state,'code_challenge_method':'S256','code_challenge':challenge}
    return RedirectResponse('https://accounts.spotify.com/authorize?'+urlencode(params),status_code=303)

@app.get('/callback')
async def spotify_callback(request: Request, code: str | None=None, state: str | None=None, error: str | None=None):
    token=session_token(request)
    if error or not code or not state:
        return RedirectResponse('/?spotify=denied',status_code=303)
    with connect() as c:
        row=c.execute('SELECT session_token,verifier,expires FROM spotify_oauth_pending WHERE state=?',(state,)).fetchone()
        c.execute('DELETE FROM spotify_oauth_pending WHERE state=?',(state,))
    if not row or row[0]!=token or row[2]<time.time():
        raise HTTPException(400,'État OAuth invalide ou expiré')
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r=await client.post('https://accounts.spotify.com/api/token',data={'grant_type':'authorization_code','code':code,'redirect_uri':SPOTIFY_REDIRECT,'client_id':SPOTIFY_ID,'code_verifier':row[1]})
        r.raise_for_status()
        data=r.json()
        if not data.get('access_token'):
            raise ValueError('No access token')
    except (httpx.HTTPError,ValueError) as exc:
        raise HTTPException(502,'Échange OAuth Spotify impossible') from exc
    with connect() as c:
        c.execute('INSERT OR REPLACE INTO spotify_oauth_tokens VALUES (?,?,?,?)',(token,data['access_token'],data.get('refresh_token'),int(time.time()+data.get('expires_in',3600))))
    return RedirectResponse('/?spotify=connected',status_code=303)

@app.get('/api/spotify/status')
def spotify_status(request: Request):
    token=session_token(request)
    with connect() as c:
        row=c.execute('SELECT expires FROM spotify_oauth_tokens WHERE session_token=?',(token,)).fetchone()
    return {'connected':bool(row),'token_expired':bool(row and row[0]<time.time())}

@app.post('/api/spotify/disconnect')
def spotify_disconnect(request: Request):
    token=session_token(request)
    with connect() as c:
        c.execute('DELETE FROM spotify_oauth_tokens WHERE session_token=?',(token,))
    return {'ok':True}

async def spotify_token():
    if not SPOTIFY_ID or not SPOTIFY_SECRET:
        raise HTTPException(503,'Spotify non configuré')
    if TOKEN_CACHE['token'] and TOKEN_CACHE['until'] > time.time()+60:
        return TOKEN_CACHE['token']
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r=await client.post('https://accounts.spotify.com/api/token',data={'grant_type':'client_credentials'},auth=(SPOTIFY_ID,SPOTIFY_SECRET))
        r.raise_for_status()
        data=r.json()
    except (httpx.HTTPError,ValueError) as exc:
        raise HTTPException(502,'Authentification Spotify indisponible') from exc
    TOKEN_CACHE.update(token=data['access_token'],until=time.time()+int(data.get('expires_in',3600)))
    return TOKEN_CACHE['token']

async def spotify_get(path,params=None):
    token=await spotify_token()
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r=await client.get('https://api.spotify.com/v1/'+path,params=params,headers={'Authorization':'Bearer '+token})
        if r.status_code==429:
            raise HTTPException(503,'Quota Spotify atteint, réessayer plus tard')
        r.raise_for_status()
        return r.json()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(502,f'Spotify HTTP {exc.response.status_code}') from exc
    except (httpx.RequestError,ValueError) as exc:
        raise HTTPException(502,'Spotify indisponible') from exc

def normalize(value):
    s=unicodedata.normalize('NFKD',str(value or ''))
    s=''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+',' ',s.casefold()).strip()

def album_rank(album,title,year):
    name=normalize(album.get('name'))
    film=normalize(title)
    artist=normalize(' '.join(a.get('name','') for a in album.get('artists',[])))
    count=album.get('total_tracks',0)
    date=album.get('release_date','')
    score=0
    if film and film in name: score+=35
    if name.startswith(film): score+=12
    if any(x in name for x in ('soundtrack','motion picture','original score','film score')): score+=12
    if any(x in name for x in ('cover','tribute','piano version','epic version','karaoke')): score-=30
    if count>=8: score+=15
    elif count<=2: score-=18
    if year and date[:4].isdigit(): score+=max(-15,12-5*abs(int(date[:4])-int(year)))
    return score

async def find_albums(item):
    title=item.get('OriginalTitle') or item.get('Name') or ''
    year=item.get('ProductionYear')
    if not title:return {'status':'not_found','reason':'Titre absent','albums':[]}
    queries=[f'{title} soundtrack',f'{title} original motion picture soundtrack',title]
    results={}
    for q in queries:
        data=await spotify_get('search',{'q':q,'type':'album','limit':10,'market':'FR'})
        for a in (data.get('albums') or {}).get('items',[]):
            if a and a.get('id'):results[a['id']]=a
    ranked=sorted(results.values(),key=lambda a:(-album_rank(a,title,year),a.get('name','')))
    albums=[{'id':a['id'],'title':a.get('name'),'artist':', '.join(x.get('name','') for x in a.get('artists',[])),'date':a.get('release_date'),'track_count':a.get('total_tracks',0),'image':(a.get('images') or [{}])[0].get('url'),'url':(a.get('external_urls') or {}).get('spotify'),'score':album_rank(a,title,year)} for a in ranked[:25]]
    return {'status':'ok' if albums else 'not_found','source':'Spotify','albums':albums,'selected_id':None,'tracks':[],'title':title,'year':year}

async def fetch_tracks(album_id):
    result=[]; offset=0
    while offset<200:
        d=await spotify_get('albums/'+quote(album_id,safe='')+'/tracks',{'limit':50,'offset':offset,'market':'FR'})
        for a in d.get('items',[]):
            ms=a.get('duration_ms',0)//1000
            result.append({'number':a.get('track_number'),'title':a.get('name'),'duration':f'{ms//60}:{ms%60:02d}','artist':', '.join(x.get('name','') for x in a.get('artists',[]))})
        offset+=len(d.get('items',[]))
        if not d.get('next') or not d.get('items'):break
    return result
@app.get('/', response_class=HTMLResponse)
def home():
    return Path('/app/index.html').read_text(encoding='utf-8')

@app.get('/api/status')
async def status():
    d = await jf('/System/Info/Public')
    return {'server': d.get('ServerName'), 'version': d.get('Version'), 'spotify_configured': bool(SPOTIFY_ID and SPOTIFY_SECRET)}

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
async def music(item_id: str, refresh: bool=False):
    it=await item(item_id)
    if it.get('Type')!='Movie':
        return {'status':'unavailable','reason':'Musique réservée aux films','albums':[],'tracks':[]}
    cached=None if refresh else cache_read('music_cache','spotify:'+item_id,7*86400)
    if cached is None:
        cached=await find_albums(it)
        cache_write('music_cache','spotify:'+item_id,cached)
    with connect() as c:
        row=c.execute('SELECT album_id FROM spotify_choices WHERE item_id=?',(item_id,)).fetchone()
    selected=row[0] if row and any(a['id']==row[0] for a in cached.get('albums',[])) else None
    return {**cached,'selected_id':selected}

@app.get('/api/music/{item_id}/album/{album_id}')
async def album(item_id: str,album_id: str):
    cached=cache_read('music_cache','spotify:'+item_id,3650*86400)
    if not cached or album_id not in [a['id'] for a in cached.get('albums',[])]:
        raise HTTPException(404,'Album absent des résultats')
    tracks=await fetch_tracks(album_id)
    return {'tracks':tracks}

class Choice(BaseModel):
    album_id: str

@app.post('/api/music/{item_id}/choice')
async def save_choice(item_id: str,choice: Choice):
    cached=cache_read('music_cache','spotify:'+item_id,3650*86400)
    if not cached or choice.album_id not in [a['id'] for a in cached.get('albums',[])]:
        raise HTTPException(400,'Album non proposé')
    with connect() as c:
        c.execute('INSERT OR REPLACE INTO spotify_choices VALUES (?,?)',(item_id,choice.album_id))
    return {'ok':True}
