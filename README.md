# 🍜 食光日記

個人 Streamlit 美食日記，支援 Places 搜尋、手動輸入、願望清單轉正、編輯刪除、分類搜尋、足跡地圖及照片分享包。

## 設定與執行

1. 使用 Python 3.11 或更新版本，建立虛擬環境並執行 `pip install -r requirements.txt`。
2. 建立 Supabase 專案，在 SQL Editor 執行 [schema.sql](schema.sql)。資料表啟用 RLS，不提供匿名政策；照片 bucket 為私有。
3. 複製 [.streamlit/secrets.toml.example](.streamlit/secrets.toml.example) 為 `.streamlit/secrets.toml` 並填入設定。service-role 金鑰僅供伺服器使用，切勿提交 GitHub。APP_PASSWORD 應使用長且唯一的密碼。
4. 在 Google Cloud 啟用 Places API (New) 與帳單，建立金鑰並限制只允許 Places API。搜尋僅要求名稱、地址、座標、Place ID、評分；不持久保存 Google 評論、照片或摘要。Google 商家資料的快取及顯示須依 Google 最新條款管理。
5. 執行 `streamlit run app.py`。

## Community Cloud

將程式推送至自己的 GitHub 儲存庫，在 Streamlit Community Cloud 建立 app，入口選 `app.py`，於 Advanced settings → Secrets 填入上述四項設定。先完成 SQL 初始化再啟動。此版本是單一擁有者密碼保護模式，非多使用者帳號系統。

## 驗收

- 新增已造訪紀錄與照片，重新整理後確認仍存在。
- 搜尋並收藏願望清單，在編輯表單勾選已造訪，補日期評分儲存，確認備註保留。
- 驗證關鍵字、分類、最低評分、三種排序，以及無座標資料不出現在地圖。
- 精選照片產生 ZIP，檢查推薦文案與照片。
- 重啟或重新部署 app，確認 Supabase 資料及照片仍可讀取。

尚需實際金鑰與雲端帳號才能完成 Google / Supabase 整合及部署驗收。刪除紀錄後若 Storage 刪除失敗，可能留下孤立圖片，需於 Supabase 清理；新增儲存失敗會嘗試回收本次上傳照片。現有照片保留，尚未提供單張移除功能。
