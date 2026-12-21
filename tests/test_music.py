import asyncio
import importlib.util
import os
import tempfile
import unittest
from unittest.mock import patch

os.environ['DATABASE_PATH'] = tempfile.mktemp(suffix='.db')
spec = importlib.util.spec_from_file_location('luma_app', os.path.join(os.path.dirname(__file__), '..', 'app.py'))
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)


class MusicTests(unittest.TestCase):
    def test_spiderman_imdb_over_punctuation(self):
        jelly = {'Name': 'Spider-Man : Across the Spider-Verse', 'OriginalTitle': 'Spider-Man: Across the Spider-Verse', 'ProductionYear': 2023, 'ProviderIds': {'Imdb': 'tt9362722', 'Tmdb': '569094'}}
        candidate = {'_id': 'prod', 'title': 'Spider-Man: Across the Spider-Verse', 'year': 2023, 'imdb': 'tt9362722', 'tmdb': '569094'}
        self.assertEqual(a.identify([candidate], jelly)[1], 'imdb')
        self.assertEqual(a.identify([candidate], jelly)[0]['_id'], 'prod')

    def test_tmdb_fallback(self):
        candidate = {'_id': 'p', 'title': 'Movie', 'tmdb': '569094'}
        self.assertEqual(a.identify([candidate], {'ProviderIds': {'Tmdb': '569094'}})[1], 'tmdb')

    def test_missing_ids_and_ambiguity(self):
        film = {'Name': 'Interstellar', 'ProductionYear': 2014, 'ProviderIds': {}}
        candidate = {'_id': 'a', 'title': 'Interstellar', 'year': 2014}
        self.assertEqual(a.identify([candidate], film)[1], 'title_year')
        self.assertIsNone(a.identify([candidate, {**candidate, '_id': 'b'}], film)[0])
        self.assertIsNone(a.identify([candidate], {**film, 'ProviderIds': {'Imdb': 'ttBAD'}})[0])

    def test_official_album_priority(self):
        albums = [{'title': 'Hans Zimmer: Live in Prague'}, {'title': 'Interstellar (Original Motion Picture Soundtrack)'}, {'title': 'Interstellar: Deluxe Version (Original Motion Picture Soundtrack)'}]
        self.assertIn('Original Motion Picture Soundtrack', sorted(albums, key=a.album_priority)[0]['title'])
        self.assertNotIn('Deluxe', sorted(albums, key=a.album_priority)[0]['title'])

    def test_pagination(self):
        async def mock_fm(path, params):
            if params['page'] == 1:
                return {'meta': {'totalItems': 101}, 'data': [{'id': i} for i in range(100)]}
            return {'meta': {'totalItems': 101}, 'data': [{'id': 100}]}
        with patch.object(a, 'fm', mock_fm):
            self.assertEqual(len(asyncio.run(a.paged('/test', {}))), 101)

    def test_album_tracks_cached(self):
        calls = []
        async def mock_paged(path, params):
            calls.append(path)
            if path.endswith('/formats'):
                return [{'attributes': {'_id': 'f', 'track_count': 1, 'number': 1}}]
            return [{'attributes': {'position': 1, 'title': 'Dreaming', 'minutes': 3, 'seconds': 55}}]
        with patch.object(a, 'paged', mock_paged):
            self.assertEqual(asyncio.run(a.fetch_tracks('release-test'))[0]['duration'], '3:55')
            self.assertEqual(asyncio.run(a.fetch_tracks('release-test'))[0]['title'], 'Dreaming')
            self.assertEqual(len(calls), 2)

    def test_429_wait_and_retry(self):
        class FakeResponse:
            def __init__(self, status):
                self.status_code = status
                self.headers = {'Retry-After': '1'}
            def json(self):
                return {'data': []}
        class FakeClient:
            def __init__(self, *args, **kwargs):
                pass
            async def __aenter__(self):
                return self
            async def __aexit__(self, *args):
                pass
            async def get(self, *args, **kwargs):
                return FakeResponse(calls.pop(0))
        calls = [429, 200]
        with patch.object(a, 'FMDB', 'dummy'), patch.object(a.httpx, 'AsyncClient', FakeClient):
            limiter = a.FMDBLimiter()
            self.assertEqual(asyncio.run(limiter.request('/api/test')), {'data': []})
            self.assertEqual(calls, [])

if __name__ == '__main__':
    unittest.main()
