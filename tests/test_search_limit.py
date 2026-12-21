import unittest,asyncio,importlib
from unittest.mock import patch
class SearchTest(unittest.TestCase):
 def test_search_limit(self):
  import app
  app=importlib.reload(app)
  queries=[]
  async def fake(path,params):
   self.assertEqual(path,'search');self.assertEqual(params['limit'],10)
   queries.append(params['q'])
   return {'albums':{'items':[{'id':'a1','name':'La La Land (Original Motion Picture Soundtrack)','artists':[{'name':'Various Artists'}],'total_tracks':15,'release_date':'2016-12-09','images':[],'external_urls':{}}]}}
  with patch.object(app,'spotify_get',fake):
   result=asyncio.run(app.find_albums({'Name':'La La Land','ProductionYear':2016}))
  self.assertEqual(len(queries),3)
  self.assertEqual(len(result['albums']),1)
if __name__=='__main__':unittest.main()
