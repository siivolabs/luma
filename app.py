import os, json, sqlite3, time
from pathlib import Path
from urllib.parse import quote
import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel

VERSION='0.1.4'
JELLYFIN=os.getenv('JELLYFIN_URL','http://192.168.1.139:8096').rstrip('/')
KEY=os.getenv('JELLYFIN_API_KEY','').strip()
USER=os.getenv('JELLYFIN_USER_ID','').strip()
FMDB=os.getenv('FMDB_API_TOKEN','').strip()
DB=os.getenv('DATABASE_PATH','/data/luma.db')
app=FastAPI(title='Luma',version=VERSION)

def connect():
    Path(DB).parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(DB)
    c.execute('CREATE TABLE IF NOT EXISTS music_cache (item_id TEXT PRIMARY KEY, payload TEXT NOT NULL, updated INTEGER NOT NULL)')
    return c

def auth():
    if not KEY: raise HTTPException(503,'Jellyfin API key missing')
    return {'Authorization':f'MediaBrowser Client="Luma", Device="Docker", DeviceId="luma-server", Version="{VERSION}", Token="{KEY}"'}

async def request(base,path,headers,params=None,method='GET'):
    try:
        async with httpx.AsyncClient(timeout=15,follow_redirects=False) as c:
            r=await c.request(method,base+path,headers=headers,params=params)
        if r.status_code>=400: raise HTTPException(502,f'Upstream HTTP {r.status_code} at {path}')
        return r.json() if r.content else {}
    except httpx.RequestError as e: raise HTTPException(502,f'Upstream unavailable: {type(e).__name__}')

async def jf(path,params=None,method='GET'):
    return await request(JELLYFIN,path,auth(),params,method)

async def fm(path,params=None):
    if not FMDB: raise HTTPException(503,'FMDB_API_TOKEN missing')
    return await request('https://www.fmdb.net',path,{'Authorization':f'Bearer {FMDB}','Accept':'application/vnd.api+json'},params)

@app.get('/',response_class=HTMLResponse)
def home():return Path('/app/index.html').read_text(encoding='utf-8')

@app.get('/api/status')
async def status():
    d=await jf('/System/Info/Public')
    return {'server':d.get('ServerName'),'version':d.get('Version'),'fmdb_configured':bool(FMDB)}

@app.get('/api/sessions')
async def sessions():
    ss=await jf('/Sessions')
    matches=[s for s in ss if USER and s.get('UserId')==USER]
    playing=[s for s in matches if s.get('NowPlayingItem') and s.get('SupportsRemoteControl')]
    edge=[s for s in playing if 'edge' in (s.get('DeviceName') or '').lower()]
    candidates=edge or playing
    chosen=sorted(candidates,key=lambda s:s.get('LastActivityDate',''),reverse=True)[0] if candidates else None
    return {'selected':chosen,'ambiguous':len(candidates)>1,'count':len(matches)}

@app.get('/api/item/{item_id}')
async def item(item_id:str):
    if not USER:raise HTTPException(503,'JELLYFIN_USER_ID missing')
    return await jf(f'/Users/{quote(USER)}/Items/{quote(item_id)}')

@app.get('/api/people/{person_id}')
async def person(person_id:str):return await jf(f'/Users/{quote(USER)}/Items/{quote(person_id)}')

@app.get('/api/filmography/{name}')
async def filmography(name:str):
    d=await jf(f'/Users/{quote(USER)}/Items',{'Recursive':'true','IncludeItemTypes':'Movie,Series','Person':name,'Limit':50})
    return d.get('Items',[])

@app.get('/api/image/{item_id}/{kind}')
async def image(item_id:str,kind:str):
    if kind not in ('Primary','Backdrop','Thumb'):raise HTTPException(400,'Invalid image type')
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r=await c.get(f'{JELLYFIN}/Items/{quote(item_id)}/Images/{kind}',headers=auth(),params={'maxWidth':1200})
        if r.status_code!=200:raise HTTPException(404,'Image not available')
        return Response(content=r.content,media_type=r.headers.get('content-type','image/jpeg'))
    except httpx.RequestError:raise HTTPException(502,'Image unavailable')

class Command(BaseModel):
    session_id:str
    action:str
    position_ticks:int|None=None
    value:int|None=None

@app.post('/api/command')
async def command(c:Command):
    ss=await jf('/Sessions')
    s=next((x for x in ss if x.get('Id')==c.session_id and x.get('UserId')==USER and x.get('SupportsRemoteControl')),None)
    if not s:raise HTTPException(403,'Session not controllable by configured user')
    sid=quote(c.session_id)
    actions={'Play':'Unpause','Pause':'Pause','Stop':'Stop','Toggle':'PlayPause'}
    if c.action in actions:
        await jf(f'/Sessions/{sid}/Playing/{actions[c.action]}',method='POST')
    elif c.action=='Seek' and c.position_ticks is not None and c.position_ticks>=0:
        await jf(f'/Sessions/{sid}/Playing/Seek',{'SeekPositionTicks':c.position_ticks},'POST')
    elif c.action in ('VolumeUp','VolumeDown','ToggleMute','Mute','Unmute'):
        await jf(f'/Sessions/{sid}/Command/{c.action}',method='POST')
    elif c.action in ('SetVolume','SetAudioStreamIndex','SetSubtitleStreamIndex') and c.value is not None:
        if c.action=='SetVolume' and not 0<=c.value<=100:raise HTTPException(400,'Volume outside 0-100')
        if c.action!='SetVolume' and c.value < -1:raise HTTPException(400,'Invalid stream index')
        await jf(f'/Sessions/{sid}/Command/{c.action}',{'Arguments':json.dumps({'Volume':c.value} if c.action=='SetVolume' else {'Index':c.value})},'POST')
    else:raise HTTPException(400,'Unsupported command')
    return {'ok':True,'note':'Command submitted; verify client behavior'}

@app.get('/api/music/{item_id}')
async def music(item_id:str,refresh:bool=False):
    if not USER:raise HTTPException(503,'Jellyfin user ID missing')
    it=await jf(f'/Users/{quote(USER)}/Items/{quote(item_id)}')
    if it.get('Type') not in ('Movie','Series','Episode'):raise HTTPException(400,'Unsupported media type')
    # Episode soundtracks cannot safely be inferred from a series title.
    if it.get('Type')=='Episode':return {'status':'unavailable','reason':'Episode-specific matching not yet supported','albums':[]}
    con=connect()
    row=con.execute('SELECT payload,updated FROM music_cache WHERE item_id=?',(item_id,)).fetchone()
    if row and not refresh and time.time()-row[1]<30*86400:
        con.close();return json.loads(row[0])
    con.close()
    if not FMDB:return {'status':'unconfigured','reason':'FMDB token not configured','albums':[]}
    title=it.get('Name','').strip();year=it.get('ProductionYear')
    if not title:return {'status':'unavailable','reason':'Missing title','albums':[]}
    found=await fm('/api/releases',{'filter[title]':title,'itemsPerPage':30})
    albums=[]
    for obj in found.get('data',[]):
        a=obj.get('attributes',{});prod=a.get('productions') or []
        if not any(x.get('title','').casefold()==title.casefold() and (not year or x.get('year')==year) for x in prod):continue
        if not a.get('total_tracks',0):continue
        albums.append({'id':a.get('_id'),'title':a.get('title'),'artist':a.get('artist_credit') or ', '.join(x.get('name','') for x in a.get('artists',[])),'date':a.get('releasedate'),'track_count':a.get('total_tracks')})
    albums.sort(key=lambda x:(('original motion picture soundtrack' not in (x['title'] or '').lower()),('deluxe' in (x['title'] or '').lower() or 'expanded' in (x['title'] or '').lower()),x.get('date') or '9999'))
    result={'status':'ok' if albums else 'not_found','source':'FMDB','title':title,'year':year,'albums':albums,'tracks':[]}
    if albums:
        result['selected_id']=albums[0]['id']
        result['tracks']=await fetch_tracks(albums[0]['id'])
    con=connect();con.execute('INSERT OR REPLACE INTO music_cache VALUES (?,?,?)',(item_id,json.dumps(result),int(time.time())));con.commit();con.close()
    return result

async def fetch_tracks(release_id):
    forms=await fm(f'/api/releases/{quote(release_id)}/formats')
    valid=[f['attributes'] for f in forms.get('data',[]) if f.get('attributes',{}).get('track_count',0)>0]
    if not valid:return []
    fmt=sorted(valid,key=lambda f:(-f.get('track_count',0),f.get('number',1)))[0]
    tracks=await fm(f'/api/releases/{quote(release_id)}/formats/{quote(fmt["_id"])}/tracks')
    return [{'number':a.get('position'),'title':a.get('title'),'duration':f'{a.get("minutes",0)}:{a.get("seconds",0):02d}','artist':a.get('artist_credit') or a.get('artist_text')} for t in tracks.get('data',[]) for a in [t.get('attributes',{})]]

@app.get('/api/music/{item_id}/album/{release_id}')
async def album(item_id:str,release_id:str):
    # Require that album was among verified candidates for this item.
    con=connect();row=con.execute('SELECT payload FROM music_cache WHERE item_id=?',(item_id,)).fetchone();con.close()
    if not row or release_id not in [a['id'] for a in json.loads(row[0]).get('albums',[])]:raise HTTPException(404,'Album not in verified results')
    return {'tracks':await fetch_tracks(release_id)}
