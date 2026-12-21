import os, time, sqlite3, json
from pathlib import Path
from urllib.parse import quote
import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE=os.getenv('JELLYFIN_URL','http://192.168.1.139:8096').rstrip('/')
KEY=os.getenv('JELLYFIN_API_KEY','')
USER=os.getenv('JELLYFIN_USER_ID','')
DB=os.getenv('DATABASE_PATH','/data/companion.db')
app=FastAPI(title='Luma',version='0.1.3')
app.mount('/static',StaticFiles(directory='/app/static'),name='static')

def db():
    Path(DB).parent.mkdir(parents=True,exist_ok=True)
    con=sqlite3.connect(DB)
    con.execute('CREATE TABLE IF NOT EXISTS extras (item_id TEXT PRIMARY KEY, soundtrack TEXT NOT NULL DEFAULT "[]", trivia TEXT NOT NULL DEFAULT "[]")')
    return con

def headers():
    if not KEY: raise HTTPException(503,'JELLYFIN_API_KEY is not configured')
    return {'Authorization': 'MediaBrowser Client="Luma", Device="Docker", DeviceId="luma-server", Version="0.1.3", Token="' + KEY.strip() + '"'}

async def jf(path,method='GET',params=None,data=None):
    try:
        async with httpx.AsyncClient(timeout=12) as client:
            r=await client.request(method,BASE+path,headers=headers(),params=params,json=data)
        if r.status_code>=400: raise HTTPException(502,f'Jellyfin returned HTTP {r.status_code} for {path}')
        return r.json() if r.content else {}
    except httpx.RequestError as e: raise HTTPException(502,f'Jellyfin unreachable: {type(e).__name__}')

@app.get('/',response_class=HTMLResponse)
def index(): return Path('/app/static/index.html').read_text()

@app.get('/api/status')
async def status():
    info=await jf('/System/Info/Public')
    return {'server':info.get('ServerName'),'version':info.get('Version'),'configured_user':bool(USER)}

@app.get('/api/sessions')
async def sessions():
    raw=await jf('/Sessions')
    matches=[s for s in raw if s.get('UserId')==USER] if USER else []
    active=[s for s in matches if s.get('NowPlayingItem')]
    web=[s for s in active if 'web' in (s.get('Client') or '').lower() or 'edge' in (s.get('DeviceName') or '').lower()]
    selected=(sorted(web or active,key=lambda s:s.get('LastActivityDate',''),reverse=True) or [None])[0]
    return {'selected':selected,'sessions':[{'Id':s.get('Id'),'Client':s.get('Client'),'DeviceName':s.get('DeviceName'),'NowPlaying':bool(s.get('NowPlayingItem'))} for s in matches], 'ambiguous':len(web or active)>1}

@app.get('/api/item/{item_id}')
async def item(item_id:str):
    if not USER: raise HTTPException(503,'JELLYFIN_USER_ID is not configured')
    item=await jf(f'/Users/{quote(USER)}/Items/{quote(item_id)}')
    return item

@app.get('/api/people/{person_id}')
async def person(person_id:str):
    if not USER: raise HTTPException(503,'JELLYFIN_USER_ID is not configured')
    return await jf(f'/Users/{quote(USER)}/Items/{quote(person_id)}')

@app.get('/api/filmography/{person_name}')
async def filmography(person_name:str):
    if not USER: raise HTTPException(503,'JELLYFIN_USER_ID is not configured')
    data=await jf('/Users/'+quote(USER)+'/Items',params={'Recursive':'true','IncludeItemTypes':'Movie,Series','Person':person_name,'Limit':50,'Fields':'Overview'})
    return data.get('Items',[])

class Command(BaseModel):
    session_id:str
    action:str
    position_ticks:int|None=None

@app.post('/api/command')
async def command(c:Command):
    sessions=await jf('/Sessions')
    session=next((s for s in sessions if s.get('Id')==c.session_id and s.get('UserId')==USER),None)
    if not session: raise HTTPException(403,'Session does not belong to configured user')
    if c.action in ('Play','Pause','Stop'):
        await jf('/Sessions/'+quote(c.session_id)+'/Playing/'+c.action,method='POST')
    elif c.action=='Seek' and c.position_ticks is not None and c.position_ticks>=0:
        await jf('/Sessions/'+quote(c.session_id)+'/Playing/Seek',method='POST',params={'SeekPositionTicks':c.position_ticks})
    else: raise HTTPException(400,'Unsupported command')
    return {'ok':True,'note':'Command submitted; client support varies'}

@app.get('/api/image/{item_id}/{kind}')
async def image(item_id:str,kind:str):
    if kind not in ('Primary','Backdrop','Thumb'): raise HTTPException(400,'Unsupported image type')
    try:
        async with httpx.AsyncClient(timeout=12) as client:
            r=await client.get(BASE+'/Items/'+quote(item_id)+'/Images/'+kind,headers=headers(),params={'maxWidth':1200})
        if r.status_code!=200: raise HTTPException(404,'Image unavailable')
        return Response(content=r.content,media_type=r.headers.get('content-type','image/jpeg'))
    except httpx.RequestError: raise HTTPException(502,'Image fetch failed')

@app.get('/api/extras/{item_id}')
def extras(item_id:str):
    con=db(); row=con.execute('SELECT soundtrack,trivia FROM extras WHERE item_id=?',(item_id,)).fetchone();con.close()
    return {'soundtrack':json.loads(row[0]) if row else [],'trivia':json.loads(row[1]) if row else []}

class Extras(BaseModel):
    soundtrack:list[dict]
    trivia:list[dict]

@app.put('/api/extras/{item_id}')
def save_extras(item_id:str,e:Extras):
    if not KEY: raise HTTPException(503,'API key not configured')
    con=db();con.execute('INSERT OR REPLACE INTO extras(item_id,soundtrack,trivia) VALUES (?,?,?)',(item_id,json.dumps(e.soundtrack),json.dumps(e.trivia)));con.commit();con.close()
    return {'ok':True}
