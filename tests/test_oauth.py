import unittest, os, tempfile, importlib
from types import SimpleNamespace
from urllib.parse import urlparse,parse_qs
class OAuthTest(unittest.TestCase):
 def test_pkce_redirect_and_storage(self):
  with tempfile.TemporaryDirectory() as d:
   os.environ['DATABASE_PATH']=d+'/test.db';os.environ['SPOTIFY_CLIENT_ID']='test-id';os.environ['JELLYFIN_USER_ID']='user'
   import app
   a=importlib.reload(app)
   with a.connect() as c:c.execute('INSERT INTO sessions VALUES (?,?)',('session',int(a.time.time()+3600)))
   request=SimpleNamespace(cookies={'luma_session':'session'})
   r=a.spotify_connect(request)
   qs=parse_qs(urlparse(r.headers['location']).query)
   self.assertEqual(qs['code_challenge_method'],['S256'])
   self.assertEqual(qs['redirect_uri'],['https://luma.yanisabounacer.com/callback'])
   with a.connect() as c:row=c.execute('SELECT verifier FROM spotify_oauth_pending WHERE state=?',(qs['state'][0],)).fetchone()
   self.assertTrue(row)
   self.assertNotEqual(row[0],qs['code_challenge'][0])
   self.assertEqual(a.spotify_status(request)['connected'],False)
if __name__=='__main__':unittest.main()
