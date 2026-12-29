import hmac
import html
import uuid
from datetime import date

import folium
import pandas as pd
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError
from streamlit_folium import st_folium
from supabase import create_client
try:
    from streamlit_geolocation import streamlit_geolocation
except ModuleNotFoundError:
    streamlit_geolocation = None

from services import Store, maps_url, search_places, place_details

st.set_page_config(page_title='食光日記', page_icon='🍜', layout='wide')
st.title('🍜 食光日記')
st.caption('收藏每一次好好吃飯的時光')
required = ['APP_PASSWORD', 'SUPABASE_URL', 'SUPABASE_KEY']
try:
    missing_secrets = [k for k in required if not st.secrets.get(k)]
except StreamlitSecretNotFoundError:
    missing_secrets = required
if missing_secrets:
    st.info('尚未完成設定。請建立 .streamlit/secrets.toml 並填入個人密碼與 Supabase 金鑰。')
    st.code('Copy-Item .streamlit/secrets.toml.example .streamlit/secrets.toml', language='powershell')
    st.write('請編輯設定檔中的範例值；Supabase 需先執行 schema.sql 初始化。Google 餐廳搜尋另需 GOOGLE_PLACES_API_KEY。')
    st.caption('缺少設定：' + '、'.join(missing_secrets))
    st.warning('請勿將真實金鑰貼到聊天或提交 GitHub。設定完成後重新啟動 Streamlit。')
    st.stop()
if not st.session_state.get('authenticated'):
    with st.form('login'):
        password = st.text_input('個人日記密碼', type='password')
        if st.form_submit_button('登入'):
            if hmac.compare_digest(password, st.secrets['APP_PASSWORD']):
                st.session_state.authenticated = True
                st.rerun()
            st.error('密碼不正確')
    st.stop()

store = Store(create_client(st.secrets['SUPABASE_URL'], st.secrets['SUPABASE_KEY']))
CATEGORIES = ['中餐', '西餐', '臺菜', '川菜', '日式', '韓式', '義式', '甜點', '咖啡廳']


def editor(row, reset_after_save=False):
    with st.form('edit_' + row['id']):
        visited = st.checkbox('已造訪', value=row.get('status') == 'VISITED')
        name = st.text_input('餐廳名稱', row.get('name', ''))
        address = st.text_input('地址', row.get('address', ''))
        categories = st.multiselect('料理分類', sorted(set(CATEGORIES + row.get('categories', []))), row.get('categories', []))
        visit_date = st.date_input('用餐日期（已造訪必填）', date.fromisoformat(row['visit_date']) if row.get('visit_date') else date.today())
        rating = st.slider('個人評分（已造訪適用）', 1.0, 5.0, float(row.get('rating') or 3), 0.5)
        note = st.text_area('口袋清單備註', row.get('wishlist_note', ''))
        review = st.text_area('心得與回憶', row.get('review', ''))
        lat = str(row['lat']) if row.get('lat') is not None else ''
        lng = str(row['lng']) if row.get('lng') is not None else ''
        uploads = st.file_uploader('上傳照片', type=['jpg', 'jpeg', 'png', 'webp'], accept_multiple_files=True)
        for upload in uploads:
            st.image(upload, width=160)
        if st.form_submit_button('儲存紀錄', type='primary'):
            try:
                if not name.strip():
                    raise ValueError('請填寫餐廳名稱')
                latitude, longitude = (float(lat), float(lng)) if lat and lng else (None, None)
                if bool(lat) != bool(lng) or (latitude is not None and not (-90 <= latitude <= 90 and -180 <= longitude <= 180)):
                    raise ValueError('請提供有效的成對經緯度')
                updated = dict(row, name=name.strip(), address=address, status='VISITED' if visited else 'WISHLIST',
                               categories=categories,
                               visit_date=visit_date.isoformat() if visited else None, rating=rating if visited else None,
                               wishlist_note=note, review=review, lat=latitude, lng=longitude)
                store.save(updated, uploads)
                st.session_state.pop('draft', None)
                if reset_after_save:
                    for field in ('results', 'selected_place_id', 'place_preview'):
                        st.session_state.pop(field, None)
                    st.session_state['new_entry_version'] = st.session_state.get('new_entry_version', 0) + 1
                    st.session_state['entry_saved'] = True
                st.rerun()
            except Exception as exc:
                st.error(f'儲存失敗：{exc}')


try:
    rows = store.rows()
    page = st.sidebar.radio('導覽', ['新增紀錄', '美食日記', '願望清單', '足跡地圖'], index=1)
    if st.sidebar.button('登出'):
        st.session_state.clear()
        st.rerun()
    if page == '新增紀錄':
        if st.session_state.pop('entry_saved', False):
            st.success('餐廳已儲存，可以開始新增下一間。')
        st.subheader('📍 從附近開始找餐廳')
        if streamlit_geolocation is not None:
            st.caption('按下定位按鈕並允許瀏覽器存取位置；定位僅用於本次附近搜尋，不會存入日記。')
        position = streamlit_geolocation() if streamlit_geolocation else None
        location = None
        if position and position.get('latitude') is not None and position.get('longitude') is not None:
            location = (position['latitude'], position['longitude'])
        if location:
            st.success('已取得目前位置，搜尋將優先顯示附近餐廳。')
        elif streamlit_geolocation is not None:
            st.info('尚未取得位置：可允許定位，或直接輸入餐廳名稱與地區。')
        radius = st.select_slider('附近搜尋優先範圍（公里）', options=[1, 3, 5, 10, 20], value=3)
        st.caption('此範圍為搜尋優先區域，Google 仍可能回傳範圍外的相關餐廳。')
        query = st.text_input('搜尋 Google 餐廳', key=f"restaurant_query_{st.session_state.get('new_entry_version', 0)}")
        if st.button('搜尋', disabled=not query.strip() and not location):
            if not st.secrets.get('GOOGLE_PLACES_API_KEY'):
                st.warning('請先設定 GOOGLE_PLACES_API_KEY，或使用下方表單手動新增。')
            else:
                st.session_state.results = search_places(st.secrets['GOOGLE_PLACES_API_KEY'], query.strip() or '餐廳', location, radius * 1000)
        results = st.session_state.get('results', [])
        points = [p for p in results if p.get('lat') is not None and p.get('lng') is not None]
        if points:
            st.subheader('搜尋結果地圖')
            result_map = folium.Map(location=location or [points[0]['lat'], points[0]['lng']], zoom_start=14)
            if location:
                folium.CircleMarker(location, radius=8, color='blue', fill=True, tooltip='目前位置').add_to(result_map)
            for number, place in enumerate(results, 1):
                if place.get('lat') is None or place.get('lng') is None:
                    continue
                popup = (f"<b>{number}. {html.escape(place['name'])}</b>"
                         f"<p>{html.escape(place.get('address', ''))}</p>"
                         f"<a href='{html.escape(maps_url(place), quote=True)}' target='_blank' rel='noopener'>Google Maps</a>")
                folium.Marker([place['lat'], place['lng']], tooltip=f"{number}. {place['name']}", popup=popup,
                              icon=folium.Icon(color='red', icon='cutlery', prefix='fa')).add_to(result_map)
            result_map.fit_bounds([[p['lat'], p['lng']] for p in points], max_zoom=16)
            interaction = st_folium(result_map, height=420, use_container_width=True,
                                    key='search_results_map',
                                    returned_objects=['last_object_clicked_tooltip'])
            chosen = interaction.get('last_object_clicked_tooltip') if interaction else None
            for number, place in enumerate(results, 1):
                if chosen == f"{number}. {place['name']}" and st.session_state.get('selected_place_id') != place['place_id']:
                    existing = next((r for r in rows if r.get('place_id') == place['place_id']), None)
                    st.session_state.draft = existing or dict(place, id=str(uuid.uuid4()), status='WISHLIST')
                    st.session_state.selected_place_id = place['place_id']
                    st.session_state.pop('place_preview', None)
                    try:
                        st.session_state.place_preview = place_details(st.secrets['GOOGLE_PLACES_API_KEY'], place['place_id'])
                    except Exception:
                        st.warning('商家介紹或照片暫時無法載入，仍可填寫紀錄。')
            st.caption('點選餐廳圖釘，即可將商家資訊帶入下方表單。')
        if 'draft' not in st.session_state:
            st.session_state.draft = {'id': str(uuid.uuid4()), 'status': 'VISITED'}
        st.caption('可搜尋帶入，或直接手動新增；同一 Place ID 會開啟既有紀錄。')
        if st.session_state.draft.get('place_id'):
            st.success('已帶入商家：' + st.session_state.draft['name'])
            st.caption(f"Google 評分：{st.session_state.draft.get('google_rating') or '無資料'} · Place ID：{st.session_state.draft['place_id']}")
            preview = st.session_state.get('place_preview', {})
            st.markdown('**商家介紹 · Google Maps**')
            st.write(preview.get('summary') or 'Google 未提供此商家的介紹。')
            if preview.get('photo_url'):
                st.image(preview['photo_url'], width=480)
                for author in preview.get('attributions', []):
                    st.markdown(f"照片來源：[{author.get('displayName', 'Google Maps')}]({author.get('uri') or maps_url(st.session_state.draft)})")
            else:
                st.caption('Google 未提供照片或照片暫時無法載入。')
        editor(st.session_state.draft, reset_after_save=True)
    else:
        keyword = st.sidebar.text_input('搜尋店名、地址、心得')
        tags = st.sidebar.multiselect('料理分類', sorted(set(t for r in rows for t in r['categories'])))
        minimum = st.sidebar.slider('最低個人評分', 1.0, 5.0, 1.0, 0.5)
        order = st.sidebar.selectbox('排序', ['日期新到舊', '日期舊到新', '評分高到低'])
        selected = [r for r in rows if keyword.casefold() in ' '.join(str(r.get(k) or '') for k in ['name', 'address', 'review']).casefold()
                    and (not tags or set(tags) & set(r['categories'])) and (r['status'] == 'WISHLIST' or float(r['rating']) >= minimum)]
        if page == '足跡地圖':
            layer = st.radio('顯示狀態', ['全部', '已造訪', '願望清單'], horizontal=True)
            points = [r for r in selected if r.get('lat') is not None and r.get('lng') is not None
                      and (layer == '全部' or r['status'] == ('VISITED' if layer == '已造訪' else 'WISHLIST'))]
            m = folium.Map(location=[23.7, 121], zoom_start=7)
            for r in points:
                popup = f"<b>{html.escape(r['name'])}</b><p>{html.escape((r.get('review') or r.get('wishlist_note') or '')[:120])}</p><a href='{html.escape(maps_url(r), quote=True)}' target='_blank' rel='noopener'>Google Maps</a>"
                if r['status'] == 'WISHLIST':
                    color, foreground, label = '#64748b', '#ffffff', '想吃'
                else:
                    rating = float(r['rating'])
                    color = '#dc3c30' if rating >= 4 else ('#ed8524' if rating >= 3 else '#f4ce46')
                    foreground = '#332900' if rating < 3 else '#ffffff'
                    label = f'{rating:.1f}'
                marker_html = (
                    f'<div style="position:relative;width:48px;height:60px;">'
                    f'<svg width="48" height="60" viewBox="0 0 48 60" xmlns="http://www.w3.org/2000/svg">'
                    f'<path d="M24 59C19 53 1 34 1 24a23 23 0 1 1 46 0c0 10-18 29-23 35Z" '
                    f'fill="{color}" stroke="white" stroke-width="2"/>'
                    f'<text x="24" y="29" text-anchor="middle" fill="{foreground}" '
                    f'font-family="Arial,sans-serif" font-size="16" font-weight="bold">{label}</text></svg></div>')
                folium.Marker([r['lat'], r['lng']], popup=popup,
                              tooltip=f"{r['name']} · {label}",
                              icon=folium.DivIcon(html=marker_html, icon_size=(48, 60),
                                                  icon_anchor=(24, 59), popup_anchor=(0, -55))).add_to(m)
            if points:
                m.fit_bounds([[r['lat'], r['lng']] for r in points], max_zoom=15)
            st.caption(f'{len(points)} 個地點；未填座標的紀錄不顯示。')
            st.caption('🔴 4.0～5.0 非常推薦　🟠 3.0～3.9 值得考慮　🟡 低於 3.0 普通或不推薦　⚪ 灰色：想吃')
            st_folium(m, width=1100, height=580)
        else:
            selected = [r for r in selected if r['status'] == ('VISITED' if page == '美食日記' else 'WISHLIST')]
            if selected:
                selected = pd.DataFrame(selected).sort_values('rating' if order == '評分高到低' else 'visit_date', ascending=order == '日期舊到新', na_position='last').to_dict('records')
            st.caption(f'共 {len(selected)} 筆紀錄')
            columns = st.columns(3)
            for index, r in enumerate(selected):
                with columns[index % 3], st.container(border=True):
                    if r['photos']:
                        st.image(store.photo_url(r['photos'][0]), use_container_width=True)
                    st.subheader(r['name'])
                    st.write(f"⭐ {r.get('rating') or '尚未造訪'} · {' / '.join(r['categories'])}")
                    st.caption(r['address'])
                    with st.expander('詳情 / 編輯 / 轉為已造訪'):
                        st.write(r.get('review') or r.get('wishlist_note'))
                        for photo in r['photos'][1:]:
                            st.image(store.photo_url(photo))
                        st.link_button('Google Maps', maps_url(r))
                        editor(r)
                        confirm = st.checkbox('確認永久刪除', key='confirm_' + r['id'])
                        if st.button('刪除', key='delete_' + r['id'], disabled=not confirm):
                            store.delete(r)
                            st.rerun()
                    with st.expander('推薦給好友'):
                        include = st.checkbox('附上評分與分類', True, key='include_' + r['id'])
                        full = st.checkbox('使用完整心得', True, key='full_' + r['id'])
                        short = st.text_input('精選短評', key='short_' + r['id'])
                        navigation = st.checkbox('附上導航連結', True, key='nav_' + r['id'])
                        text = '\n'.join(filter(None, [r['name'], f"⭐ {r.get('rating') or '想吃'} · {'、'.join(r['categories'])}" if include else '', r['review'] if full else short, maps_url(r) if navigation else '']))
                        st.code(text, language=None)
                        photos = st.multiselect('精選照片', r['photos'], format_func=lambda p: f"照片 {r['photos'].index(p) + 1}", key='photos_' + r['id'])
                        if st.button('產生分享包', key='pack_' + r['id']):
                            st.download_button('下載推薦文案與照片 ZIP', store.package(text, photos), 'food-recommendation.zip', 'application/zip', key='download_' + r['id'])
except Exception as exc:
    st.error(f'操作失敗，請檢查連線與設定：{exc}')
