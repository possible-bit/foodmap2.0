import html
import uuid
from datetime import date
from urllib.parse import quote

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

st.set_page_config(page_title='獨家米其林', page_icon='🍜', layout='wide')
st.markdown('''<style>
.block-container {max-width:1200px;padding-top:2.2rem;padding-bottom:3rem;}
h1,h2,h3 {letter-spacing:-.035em;}
h1 {font-size:2.35rem!important;font-weight:800!important;}
h3 {font-size:1.2rem!important;}
[data-testid="stSidebar"] {border-right:1px solid #e8e1d8;}
[data-testid="stSidebar"] .block-container {padding-top:2rem;}
[data-testid="stVerticalBlockBorderWrapper"] {border-radius:18px!important;background:#fff;box-shadow:0 5px 22px #41302006;}
[data-testid="stForm"] {background:#fff;border:1px solid #e9e2d9;border-radius:18px;padding:1.4rem;}
.stButton button,.stDownloadButton button,.stLinkButton a {border-radius:10px;min-height:2.7rem;font-weight:600;}
.stButton button:hover {border-color:#dd6244;color:#b64b33;}
[data-testid="stImage"] img {border-radius:12px;}
[data-testid="stExpander"] {border-radius:12px!important;background:#fff;}
[data-testid="stAlert"] {border-radius:12px;}
[data-testid="stTextInput"] input,[data-testid="stTextArea"] textarea {border-radius:10px;}
[data-testid="stMetric"] {padding:16px 20px;background:#fff;border:1px solid #e9e2d9;border-radius:14px;}
iframe {border-radius:16px;}
@media(max-width:640px){.block-container{padding:1.2rem 1rem;}h1{font-size:1.9rem!important;}}
[data-testid="stSidebar"] {background:#f1eee7;}
[data-testid="stSidebar"] [role="radiogroup"] {gap:8px;}
[data-testid="stSidebar"] [role="radiogroup"] label {padding:10px 12px;border-radius:12px;background:#ffffff80;}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {background:#eadbc9;}
.guide-header {padding:26px 30px;margin:0 0 26px;border:1px solid #e4dfd4;border-radius:20px;background:linear-gradient(110deg,#f5eddf,#fffdf8);}
.guide-eyebrow {color:#92734f;letter-spacing:3px;font-size:11px;font-weight:700;margin-bottom:8px;}
.guide-header h1 {color:#343a30;margin:0;padding:0 0 10px;font-family:Georgia,serif;}
.guide-header p {color:#77776b;font-size:13px;line-height:1.9;margin:0;max-width:800px;}
.rating-badge {display:inline-block;background:#f6e9db;color:#98643c;padding:5px 10px;border-radius:8px;font-size:14px;font-weight:700;}
.food-tag {display:inline-block;background:#f1f3ed;color:#65715e;padding:4px 9px;margin:4px 4px 0 0;border-radius:20px;font-size:12px;}
.cover-placeholder {height:210px;border-radius:12px;background:linear-gradient(140deg,#f1e7d8,#e8eddf);display:flex;align-items:center;justify-content:center;flex-direction:column;color:#9b9d88;font-size:38px;}
.cover-placeholder span {font-size:11px;letter-spacing:3px;margin-top:10px;}
[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stImage"] img {height:210px;object-fit:cover;width:100%;}
[data-testid="stForm"] [data-testid="stImage"] img {height:auto;}
.stButton button,.stLinkButton a {box-shadow:none!important;}
@media(max-width:640px){.guide-header{padding:20px;}.guide-header h1{font-size:1.8rem!important;}.cover-placeholder{height:180px;}}
</style>''', unsafe_allow_html=True)
st.markdown('''<header class="guide-header"><div class="guide-eyebrow">MY PERSONAL FOOD GUIDE</div>
<h1>獨家米其林</h1><p>嚐過美食，卻老是想不起之前覺得美味的餐廳？為自己打造一本專屬的米其林指南。</p>
<p>在這不必打卡給好評，用最真實的評價，記錄美食時光</p></header>''', unsafe_allow_html=True)
required = ['SUPABASE_URL', 'SUPABASE_KEY']
try:
    missing_secrets = [k for k in required if not st.secrets.get(k)]
except StreamlitSecretNotFoundError:
    missing_secrets = required
if missing_secrets:
    st.info('尚未完成設定。請建立 .streamlit/secrets.toml 並填入 Supabase 金鑰。')
    st.code('Copy-Item .streamlit/secrets.toml.example .streamlit/secrets.toml', language='powershell')
    st.write('請編輯設定檔中的範例值；Supabase 需先執行 schema.sql 初始化。Google 餐廳搜尋另需 GOOGLE_PLACES_API_KEY。')
    st.caption('缺少設定：' + '、'.join(missing_secrets))
    st.warning('請勿將真實金鑰貼到聊天或提交 GitHub。設定完成後重新啟動 Streamlit。')
    st.stop()

client = create_client(st.secrets['SUPABASE_URL'], st.secrets['SUPABASE_KEY'])
if not st.session_state.get('demo_logged_in'):
    st.html('''<style>
    .guide-header {display:none;}
    .block-container {max-width:1100px;padding-top:4rem;}
    [data-testid="stVerticalBlockBorderWrapper"] {box-shadow:none!important;}
    .premium-hero {border-radius:4px!important;min-height:300px;padding:64px 56px!important;margin-bottom:48px!important;}
    .premium-hero h2 {font-size:48px!important;letter-spacing:5px;}
    .premium-stars {font-size:18px!important;letter-spacing:18px!important;}
    .premium-hero {background:linear-gradient(135deg,#32151e,#651f30);border-radius:22px;padding:45px 40px;color:#fff8ee;margin-bottom:26px;position:relative;overflow:hidden;}
    .premium-hero:after {content:"✧";position:absolute;right:25px;top:-45px;font-size:260px;color:#d9bd8720;}
    .premium-kicker {font:600 11px Georgia;letter-spacing:4px;color:#dfc28f;}
    .premium-stars {color:#e5c58e;letter-spacing:15px;font-size:26px;margin:24px 0 15px;}
    .premium-hero h2 {font-family:Georgia,serif;font-size:38px;color:#fff8ee;margin:0;}
    .premium-hero p {color:#e1cbd0;line-height:1.9;max-width:550px;font-size:14px;margin-top:20px;}
    .premium-note {color:#a68161;font-size:12px;letter-spacing:2px;margin:16px 0 25px;}
    @media(max-width:640px){.premium-hero{padding:28px 24px;}.premium-hero h2{font-size:28px;}}
    </style><section class="premium-hero"><div class="premium-kicker">THE PRIVATE DINING JOURNAL</div>
    <div class="premium-stars">✦ ✦ ✦</div><h2>獨家米其林</h2>
    <p>值得摘星的，不一定是名店。<br>而是每一道，讓你想再回去的滋味。</p>
    <div class="premium-kicker" style="margin-top:28px">YOUR TASTE. YOUR STARS. YOUR GUIDE.</div></section>''')
    intro, account = st.columns([3, 2], gap='large')
    with intro:
        st.subheader('品味，值得被記住。')
        st.write('從街角小店到紀念日晚餐，收藏讓你想再回去的滋味。這裡不必打卡給好評，每一筆記錄、每一顆星，都只忠於你的感受。')
        st.caption('個人美食紀錄網站，非官方 MICHELIN Guide，亦非官方星級評鑑。')
    with account:
        st.subheader('開啟你的專屬指南')
        st.caption('展示體驗 · 直接登入，無需填寫帳密')
        with st.form('demo_login'):
            st.text_input('帳號（選填）')
            st.text_input('密碼（選填）', type='password')
            if st.form_submit_button('登入我的指南', type='primary', use_container_width=True):
                st.session_state.demo_logged_in = True
                st.rerun()
    st.stop()
store = Store(client)
logout_space, logout_action = st.columns([9, 1])
if logout_action.button('登出', key='logout_top', use_container_width=True):
    st.session_state.clear()
    st.rerun()
CATEGORIES = ['中餐', '西餐', '臺菜', '川菜', '日式', '韓式', '義式', '火鍋', '燒肉', '甜點', '咖啡廳']


def editor(row, reset_after_save=False, entry_status=None):
    dates_key = 'visit_dates_' + row['id']
    if dates_key not in st.session_state:
        st.session_state[dates_key] = list(row.get('visit_dates') or ([row['visit_date']] if row.get('visit_date') else []))
    if entry_status != 'WISHLIST':
        date_label, date_add, date_header_space = st.columns([2, 2, 6], vertical_alignment='center')
        date_label.markdown('**用餐日期**')
        with date_add.popover('＋ 新增日期', use_container_width=True):
            picked_date = st.date_input('選擇用餐日期', date.today(), key='pick_date_' + row['id'])
            if st.button('新增', key='add_date_' + row['id'], type='primary'):
                value = picked_date.isoformat()
                if value not in st.session_state[dates_key]:
                    st.session_state[dates_key] = sorted(st.session_state[dates_key] + [value])
                    st.rerun()
                else:
                    st.info('此日期已在紀錄中。')
        recorded_dates = st.session_state[dates_key]
        if not recorded_dates:
            st.caption('還沒有用餐日期，點右側「＋ 新增日期」記下第一次造訪。')
        for start in range(0, len(recorded_dates), 4):
            date_cards = st.columns(4)
            for card, recorded_date in zip(date_cards, recorded_dates[start:start + 4]):
                with card, st.container(border=True):
                    date_text, date_remove = st.columns([3, 1], vertical_alignment='center')
                    date_text.markdown('📅 **' + recorded_date.replace('-', ' / ') + '**')
                    if date_remove.button('−', key=f'remove_date_{row["id"]}_{recorded_date}', help='刪除此用餐日期'):
                        st.session_state[dates_key] = [d for d in recorded_dates if d != recorded_date]
                        st.rerun()
        st.caption('日期變更會在按下「儲存紀錄」後生效。')
    with st.form('edit_' + row['id']):
        st.markdown('#### 店家資訊')
        visited = entry_status == 'VISITED' if entry_status else st.checkbox('已造訪', value=row.get('status') == 'VISITED')
        name_column, category_column = st.columns([3, 2], gap='large')
        name = name_column.text_input('餐廳名稱', row.get('name', ''))
        categories = category_column.multiselect('料理分類', sorted(set(CATEGORIES + row.get('categories', []))), row.get('categories', []))
        address = st.text_input('地址', row.get('address', ''))
        st.divider()
        rating_column, review_column = st.columns([1, 2], gap='large')
        with rating_column:
            st.markdown('#### 想吃收藏' if entry_status == 'WISHLIST' else '#### 我的評分')
            rating = st.slider('個人評分', 1.0, 5.0, float(row.get('rating') or 3), 0.5) if entry_status != 'WISHLIST' else None
        with review_column:
            st.markdown('#### 留給下次的靈感' if entry_status == 'WISHLIST' else '#### 這次的味道')
            review = st.text_area('想吃原因（選填）' if entry_status == 'WISHLIST' else '心得與回憶', row.get('review', ''), height=140)
        lat = str(row['lat']) if row.get('lat') is not None else ''
        lng = str(row['lng']) if row.get('lng') is not None else ''
        st.divider()
        st.markdown('#### 照片收藏')
        upload_column, upload_space = st.columns([3, 2])
        uploads = upload_column.file_uploader('上傳照片', type=['jpg', 'jpeg', 'png', 'webp'], accept_multiple_files=True)
        for upload in uploads:
            st.image(upload, width=160)
        st.divider()
        save_column, delete_column, action_space = st.columns([2, 2, 6])
        save_clicked = save_column.form_submit_button('儲存紀錄', type='primary', use_container_width=True)
        delete_clicked = False
        if st.session_state.get('editing_id') == row['id']:
            delete_clicked = delete_column.form_submit_button('刪除店家', use_container_width=True)
        if delete_clicked:
            st.session_state['delete_requested_id'] = row['id']
        if save_clicked:
            try:
                if not name.strip():
                    raise ValueError('請填寫餐廳名稱')
                latitude, longitude = (float(lat), float(lng)) if lat and lng else (None, None)
                if bool(lat) != bool(lng) or (latitude is not None and not (-90 <= latitude <= 90 and -180 <= longitude <= 180)):
                    raise ValueError('請提供有效的成對經緯度')
                visit_dates = sorted(set(st.session_state[dates_key]))
                if visited and not visit_dates:
                    raise ValueError('請按用餐日期旁的＋，新增至少一筆日期。')
                updated = dict(row, name=name.strip(), address=address, status='VISITED' if visited else 'WISHLIST',
                               categories=categories,
                               visit_date=visit_dates[-1] if visit_dates else None, visit_dates=visit_dates, rating=rating if visited else None,
                               review=review, lat=latitude, lng=longitude)
                preview = st.session_state.get('place_preview') if reset_after_save else None
                store.save(updated, uploads, google_photo=preview)
                st.session_state.pop(dates_key, None)
                st.session_state['return_to_diary'] = True
                st.session_state.pop('editing_id', None)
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
    st.sidebar.markdown('### 獨家米其林')
    st.sidebar.caption('把值得記住的味道，留在這裡。')
    st.sidebar.caption('展示模式')
    if st.session_state.pop('return_to_diary', False):
        st.session_state['main_navigation'] = '我的餐廳'
        st.success('店家紀錄已儲存。')
    if st.session_state.get('main_navigation') not in ('我的餐廳', '新增店家'):
        st.session_state['main_navigation'] = '我的餐廳'
    page = st.sidebar.radio('探索你的食光', ['我的餐廳', '新增店家'], key='main_navigation',
                            format_func=lambda name: '＋ 新增店家' if name == '新增店家' else '▦ 我的餐廳')
    st.sidebar.divider()
    editing = next((r for r in rows if r['id'] == st.session_state.get('editing_id')), None)
    if editing and page == '我的餐廳':
        if st.button('← 返回列表'):
            st.session_state.pop('editing_id', None)
            st.rerun()
        st.subheader('編輯店家 · ' + editing['name'])
        for photo in editing.get('photos', []):
            st.image(store.photo_url(photo), width=320)
        st.link_button('Google Maps', maps_url(editing))
        editor(editing)
        if st.session_state.get('delete_requested_id') == editing['id']:
            st.warning('確定永久刪除這間店家與照片？此操作無法復原。')
            yes, no = st.columns(2)
            if yes.button('確認刪除', type='primary'):
                store.delete(editing)
                st.session_state.pop('editing_id', None)
                st.session_state.pop('delete_requested_id', None)
                st.rerun()
            if no.button('取消'):
                st.session_state.pop('delete_requested_id', None)
                st.rerun()
        st.stop()
    st.subheader('我的餐廳' if page == '我的餐廳' else '記下一間好店')
    if page == '新增店家':
        entry_mode = st.radio('新增方式', ['新增用餐紀錄', '加入願望清單'], horizontal=True, key='new_entry_mode')
        entry_status = 'VISITED' if entry_mode == '新增用餐紀錄' else 'WISHLIST'
        if st.session_state.pop('entry_saved', False):
            st.success('餐廳已儲存，可以開始新增下一間。')
        st.subheader('📍 從附近開始找餐廳')
        if streamlit_geolocation is not None:
            st.caption('按下定位按鈕並允許瀏覽器存取位置；定位僅用於本次附近搜尋，不會存入日記。')
        else:
            st.info('定位功能暫時無法使用；目前只能搜尋指定店名或地區，並非附近餐廳。')
        position = streamlit_geolocation() if streamlit_geolocation else None
        location = None
        if position and position.get('latitude') is not None and position.get('longitude') is not None:
            st.session_state['search_location'] = (position['latitude'], position['longitude'])
        location = st.session_state.get('search_location')
        if location:
            st.success('已取得目前位置，搜尋將優先顯示附近餐廳。')
        elif streamlit_geolocation is not None:
            st.info('尚未取得位置：可允許定位，或直接輸入餐廳名稱與地區。')
        radius = st.select_slider('附近搜尋優先範圍（公里）', options=[1, 3, 5, 10, 20], value=3)
        st.caption('此範圍為搜尋優先區域，Google 仍可能回傳範圍外的相關餐廳。')
        search_input, search_action, search_spacer = st.columns([4, 1, 5], vertical_alignment='bottom')
        query = search_input.text_input('搜尋 Google 餐廳', key=f"restaurant_query_{st.session_state.get('new_entry_version', 0)}")
        if search_action.button('搜尋', disabled=not query.strip() and not location, use_container_width=True):
            if not st.secrets.get('GOOGLE_PLACES_API_KEY'):
                st.warning('請先設定 GOOGLE_PLACES_API_KEY，或使用下方表單手動新增。')
            else:
                st.session_state.results = search_places(st.secrets['GOOGLE_PLACES_API_KEY'], query.strip() or '餐廳', location, radius * 1000)
        results = st.session_state.get('results', [])
        if 'results' in st.session_state:
            st.caption(f'已搜尋到 {len(results)} 間餐廳')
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
        editor(st.session_state.draft, reset_after_save=True, entry_status=entry_status)
    else:
        keyword = st.text_input('搜尋我的餐廳', placeholder='搜尋店名、地址或心得', key='collection_search')
        status_column, view_column = st.columns([3, 2])
        status_filter = status_column.radio('餐廳狀態', ['全部', '已造訪', '想吃清單'], horizontal=True)
        view = view_column.radio('檢視方式', ['卡片', '地圖'], horizontal=True)
        tag_column, rating_column, order_column = st.columns([2, 1, 1])
        tags = tag_column.multiselect('料理分類', sorted(set(t for r in rows for t in r['categories'])),
                                      format_func=lambda t: f"{t} ({sum(t in r['categories'] for r in rows)})")
        minimum = rating_column.selectbox('最低個人評分', [1.0, 2.0, 3.0, 4.0, 4.5, 5.0])
        order = order_column.selectbox('排序', ['日期新到舊', '日期舊到新', '評分高到低'])
        selected = [r for r in rows if keyword.casefold() in ' '.join(str(r.get(k) or '') for k in ['name', 'address', 'review']).casefold()
                    and (not tags or set(tags) & set(r['categories'])) and (r['status'] == 'WISHLIST' or float(r['rating']) >= minimum)]
        selected = [r for r in selected if status_filter == '全部' or r['status'] == ('VISITED' if status_filter == '已造訪' else 'WISHLIST')]
        if view == '地圖':
            points = [r for r in selected if r.get('lat') is not None and r.get('lng') is not None]
            m = folium.Map(location=[23.7, 120.7], zoom_start=7, tiles='OpenStreetMap',
                           control_scale=True, min_zoom=7, max_bounds=True,
                           min_lat=21.7, max_lat=25.5, min_lon=119.2, max_lon=122.3,
                           max_bounds_viscosity=1.0)
            for r in points:
                visited = r['status'] == 'VISITED'
                score = f"{float(r['rating']):.1f} / 5" if visited and r.get('rating') else '尚未評分'
                dates = '、'.join(r.get('visit_dates') or ([r['visit_date']] if r.get('visit_date') else [])) or '尚未造訪'
                cuisine = '、'.join(r.get('categories') or []) or '尚未分類'
                review = r.get('review') or r.get('wishlist_note') or '尚未填寫心得'
                popup = (
                    '<div style="font-family:Arial,sans-serif;padding:12px 10px;width:260px;color:#343a30;line-height:1.8;">'
                    f'<h3 style="font-size:20px;margin:0 0 16px;line-height:1.4;">🍽 {html.escape(r["name"])}</h3>'
                    f'<p>⭐ 評分：{score}</p>'
                    f'<p>狀態：{"已造訪" if visited else "想吃清單"}</p>'
                    f'<p>料理分類：{html.escape(cuisine)}</p>'
                    f'<p>用餐日期：{html.escape(dates)}</p>'
                    f'<p>地址：{html.escape(r.get("address") or "尚未填寫")}</p>'
                    '<hr style="border:0;border-top:1px solid #e5e2da;margin:16px 0;">'
                    f'<div style="max-height:180px;overflow:auto;white-space:pre-wrap;">心得：{html.escape(review)}</div>'
                    f'<a style="display:inline-block;margin-top:16px;color:#657953;" href="{html.escape(maps_url(r), quote=True)}" '
                    'target="_blank" rel="noopener noreferrer">在 Google Maps 開啟 ↗</a></div>')
                if r['status'] == 'WISHLIST':
                    color, foreground, label = '#aaa6bc', '#ffffff', '想吃'
                else:
                    rating = float(r['rating'])
                    color = '#ed6c79' if rating >= 4 else ('#f3a25b' if rating >= 3 else '#f7d775')
                    foreground = '#332900' if rating < 3 else '#ffffff'
                    label = f'{rating:.1f}'
                marker_html = (
                    f'<div style="position:relative;width:48px;height:60px;">'
                    f'<svg width="48" height="60" viewBox="0 0 48 60" xmlns="http://www.w3.org/2000/svg">'
                    f'<path d="M24 59C19 53 1 34 1 24a23 23 0 1 1 46 0c0 10-18 29-23 35Z" '
                    f'fill="{color}" stroke="white" stroke-width="2"/>'
                    f'<text x="24" y="29" text-anchor="middle" fill="{foreground}" '
                    f'font-family="Arial,sans-serif" font-size="16" font-weight="bold">{label}</text></svg></div>')
                folium.Marker([r['lat'], r['lng']], popup=folium.Popup(popup, max_width=320),
                              tooltip=f"{r['name']} · {label}",
                              icon=folium.DivIcon(html=marker_html, icon_size=(48, 60),
                                                  icon_anchor=(24, 59), popup_anchor=(0, -55))).add_to(m)
            taiwan_points = [r for r in points if 21.5 <= r['lat'] <= 26.5 and 117.8 <= r['lng'] <= 123.5]
            m.fit_bounds([[24.4, 120.5], [25.35, 122.05]])
            st_folium(m, use_container_width=True, height=680, key='footprint_north_map', returned_objects=[])
        else:
            if selected:
                selected = pd.DataFrame(selected).sort_values('rating' if order == '評分高到低' else 'visit_date', ascending=order == '日期舊到新', na_position='last').to_dict('records')
            st.caption(f'已搜尋到 {len(selected)} 間餐廳' if keyword.strip() else f'共 {len(selected)} 間餐廳')
            columns = st.columns(3)
            for index, r in enumerate(selected):
                with columns[index % 3], st.container(border=True):
                    if r['photos']:
                        st.image(store.photo_url(r['photos'][0]), use_container_width=True)
                        for author in r.get('google_photo_attributions') or []:
                            st.caption('Google Maps 照片 · ' + author.get('displayName', ''))
                            if author.get('uri'):
                                st.link_button('照片來源', author['uri'])
                    else:
                        st.markdown('<div class="cover-placeholder">♧<span>A TASTE TO REMEMBER</span></div>', unsafe_allow_html=True)
                    st.subheader(r['name'])
                    badge = f"★ {float(r['rating']):.1f}" if r.get('rating') else '♡ 想吃清單'
                    st.markdown(f'<span class="rating-badge">{badge}</span> ' + ''.join(
                        f'<span class="food-tag">{html.escape(tag)}</span>' for tag in r['categories']), unsafe_allow_html=True)
                    st.caption(r['address'])
                    if r.get('visit_dates') or r.get('visit_date'):
                        st.caption('用餐日期：' + '、'.join(r.get('visit_dates') or [r['visit_date']]))
                    if st.button('詳情 / 編輯 / 轉為已造訪', key='edit_card_' + r['id'], use_container_width=True):
                        st.session_state.editing_id = r['id']
                        st.rerun()
                    recommendation = '\n'.join(filter(None, [
                        f"推薦你這間：{r['name']}",
                        f"⭐ {r.get('rating') or '想吃'} · {'、'.join(r['categories'])}",
                        (r.get('review') or '')[:200], maps_url(r)]))
                    line_share_url = ('https://social-plugins.line.me/lineit/share?url='
                                      + quote(maps_url(r), safe='') + '&text='
                                      + quote(recommendation.rsplit('\n', 1)[0], safe=''))
                    st.link_button('💬 LINE 分享', line_share_url,
                                   use_container_width=True)
                    with st.expander('複製推薦文字'):
                        st.code(recommendation, language=None)
                        st.caption('點文字框右上角的複製圖示，即可貼到 Messenger 或其他聊天。')

except Exception as exc:
    st.error(f'操作失敗，請檢查連線與設定：{exc}')
