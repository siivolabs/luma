import asyncio
import importlib
import os
import tempfile
import unittest
from unittest.mock import patch
import httpx
from fastapi import HTTPException
from types import SimpleNamespace

class LoginTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        os.environ['DATABASE_PATH']=self.tmp.name+'/luma.db'
        os.environ['JELLYFIN_USER_ID']='b12f6065043e4d15afa2108d485bcd12'
        import app
        self.app=importlib.reload(app)

    def test_media_browser_login_and_rejection(self):
        seen=[]
        def handler(request):
            seen.append(request)
            self.assertEqual(request.headers.get('authorization'), 'MediaBrowser Client="Luma", Device="Docker", DeviceId="luma-server", Version="0.1.9"')
            self.assertIsNone(request.headers.get('x-emby-authorization'))
            return httpx.Response(200,json={'User':{'Id':os.environ['JELLYFIN_USER_ID'],'Name':'Yanis'}})
        original=httpx.AsyncClient
        def fake_client(*args,**kwargs):
            return original(transport=httpx.MockTransport(handler),*args,**kwargs)
        request=SimpleNamespace(client=SimpleNamespace(host='127.0.0.1'))
        with patch.object(self.app.httpx,'AsyncClient',side_effect=fake_client):
            response=asyncio.run(self.app.login(self.app.Login(username='Yanis',password='example'),request))
        self.assertEqual(response.status_code,200)
        self.assertIn('httponly',response.headers['set-cookie'].lower())
        self.assertIn('secure',response.headers['set-cookie'].lower())
        self.assertEqual(len(seen),1)
        self.tmp.cleanup()

if __name__=='__main__':unittest.main()
