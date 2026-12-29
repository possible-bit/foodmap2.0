import io
import unittest
from unittest.mock import MagicMock, patch
from zipfile import ZipFile
from urllib.parse import parse_qs, urlparse

from PIL import Image
from services import Store, maps_url, search_places


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.client = MagicMock()
        self.store = Store(self.client)

    def upload(self):
        data = io.BytesIO()
        Image.new('RGB', (2400, 100)).save(data, 'PNG')
        data.size = len(data.getvalue())
        data.seek(0)
        return data

    def test_maps(self):
        query = parse_qs(urlparse(maps_url({'name': '食堂 & 茶', 'place_id': 'abc'})).query)
        self.assertEqual(query['query_place_id'], ['abc'])
        self.assertIn('食堂 & 茶', query['query'][0])

    @patch('services.requests.post')
    def test_search(self, post):
        post.return_value.json.return_value = {'places': [{'id': 'abc', 'displayName': {'text': '食堂'}}]}
        result = search_places('fake', '食堂')
        self.assertEqual(result[0]['name'], '食堂')
        self.assertIsNone(result[0]['lat'])
        post.return_value.raise_for_status.assert_called_once()

    def test_save_image(self):
        row = {'id': 'one', 'photos': ['old.jpg']}
        self.store.save(row, [self.upload()])
        self.assertEqual(len(row['photos']), 2)
        payload = self.store.bucket.upload.call_args.args[1]
        with Image.open(io.BytesIO(payload)) as photo:
            self.assertEqual(photo.format, 'JPEG')
            self.assertLessEqual(max(photo.size), 2000)

    def test_failed_save_cleanup(self):
        self.client.table.return_value.upsert.return_value.execute.side_effect = RuntimeError('database failed')
        with self.assertRaises(RuntimeError):
            self.store.save({'id': 'one'}, [self.upload()])
        self.store.bucket.remove.assert_called_once()

    def test_oversize(self):
        upload = self.upload()
        upload.size = 11 * 1024 * 1024
        with self.assertRaises(ValueError):
            self.store.save({'id': 'one'}, [upload])
        self.store.bucket.upload.assert_not_called()

    def test_pagination(self):
        self.client.table.return_value.select.return_value.order.return_value.range.return_value.execute.side_effect = [
            MagicMock(data=[{'id': n} for n in range(1000)]), MagicMock(data=[{'id': 1000}])]
        self.assertEqual(len(self.store.rows()), 1001)

    def test_package(self):
        self.store.bucket.download.return_value = b'photo'
        with ZipFile(io.BytesIO(self.store.package('推薦食堂', ['one.jpg']))) as archive:
            self.assertEqual(archive.read('recommendation.txt').decode(), '推薦食堂')
            self.assertEqual(archive.read('photo_1.jpg'), b'photo')

    def test_delete(self):
        self.store.delete({'id': 'one', 'photos': ['one.jpg']})
        self.store.bucket.remove.assert_called_once_with(['one.jpg'])

    def test_setup_screen(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file('app.py').run(timeout=30)
        self.assertEqual(len(app.exception), 0)


if __name__ == '__main__':
    unittest.main()
