import io
import uuid
from urllib.parse import urlencode
from zipfile import ZipFile

import requests
from PIL import Image, ImageOps


def maps_url(row):
    query = {'api': 1, 'query': f"{row['name']} {row.get('address', '')}"}
    if row.get('place_id'):
        query['query_place_id'] = row['place_id']
    return 'https://www.google.com/maps/search/?' + urlencode(query)


def search_places(key, query, location=None, radius=3000):
    body = {'textQuery': query, 'languageCode': 'zh-TW'}
    if location:
        body['locationBias'] = {'circle': {'center': {
            'latitude': location[0], 'longitude': location[1]}, 'radius': float(radius)}}
    response = requests.post(
        'https://places.googleapis.com/v1/places:searchText',
        headers={'X-Goog-Api-Key': key, 'X-Goog-FieldMask':
                 'places.id,places.displayName,places.formattedAddress,places.location,places.rating'},
        json=body, timeout=20)
    response.raise_for_status()
    return [dict(place_id=p['id'], name=p['displayName']['text'],
                 address=p.get('formattedAddress', ''), lat=p.get('location', {}).get('latitude'),
                 lng=p.get('location', {}).get('longitude'), google_rating=p.get('rating'))
            for p in response.json().get('places', [])]


def place_details(key, place_id):
    headers = {'X-Goog-Api-Key': key, 'X-Goog-FieldMask': 'editorialSummary,photos'}
    response = requests.get(f'https://places.googleapis.com/v1/places/{place_id}', headers=headers, timeout=20)
    response.raise_for_status()
    data = response.json()
    result = {'summary': data.get('editorialSummary', {}).get('text', ''), 'photo_url': None, 'attributions': []}
    photos = data.get('photos', [])
    if photos:
        photo = photos[0]
        media = requests.get(f"https://places.googleapis.com/v1/{photo['name']}/media",
                             headers={'X-Goog-Api-Key': key},
                             params={'maxWidthPx': 800, 'skipHttpRedirect': 'true'}, timeout=20)
        media.raise_for_status()
        result['photo_url'] = media.json().get('photoUri')
        result['attributions'] = photo.get('authorAttributions', [])
    return result


class Store:
    def __init__(self, client, user_id=None):
        self.client = client
        self.user_id = user_id
        self.bucket = client.storage.from_('food-photos')

    def rows(self):
        result = []
        while True:
            query = self.client.table('restaurants').select('*')
            if self.user_id:
                query = query.eq('owner_id', self.user_id)
            batch = query.order('created_at').range(len(result), len(result) + 999).execute().data
            result.extend(batch)
            if len(batch) < 1000:
                return result

    def photo_url(self, path):
        return self.bucket.create_signed_url(path, 3600)['signedURL']

    def save(self, row, uploads, google_photo=None):
        if self.user_id:
            row['owner_id'] = self.user_id
        added = []
        try:
            if not uploads and not row.get('photos') and google_photo and google_photo.get('photo_url'):
                response = requests.get(google_photo['photo_url'], timeout=20)
                response.raise_for_status()
                if len(response.content) > 10 * 1024 * 1024:
                    raise ValueError('Google 照片超過 10 MB')
                upload = io.BytesIO(response.content)
                upload.size = len(response.content)
                uploads = [upload]

            for upload in uploads:
                if upload.size > 10 * 1024 * 1024:
                    raise ValueError('每張照片上限 10 MB')
                with Image.open(upload) as original:
                    picture = ImageOps.exif_transpose(original).convert('RGB')
                    picture.thumbnail((2000, 2000))
                    output = io.BytesIO()
                    picture.save(output, format='JPEG', quality=85)
                prefix = f'{self.user_id}/' if self.user_id else ''
                path = f"{prefix}{row['id']}/{uuid.uuid4()}.jpg"
                self.bucket.upload(path, output.getvalue(), {'content-type': 'image/jpeg'})
                added.append(path)
            row['photos'] = row.get('photos', []) + added
            payload = {k: v for k, v in row.items() if k != 'google_photo_attributions'}
            self.client.table('restaurants').upsert(payload).execute()
        except Exception:
            if added:
                self.bucket.remove(added)
            raise

    def delete(self, row):
        self.client.table('restaurants').delete().eq('id', row['id']).execute()
        if row.get('photos'):
            self.bucket.remove(row['photos'])

    def package(self, text, paths):
        output = io.BytesIO()
        with ZipFile(output, 'w') as archive:
            archive.writestr('recommendation.txt', text)
            for index, path in enumerate(paths, 1):
                archive.writestr(f'photo_{index}.jpg', self.bucket.download(path))
        return output.getvalue()
