# Kampala Park Shade Explorer 交接清單

## 範圍更新（首版上線後）

首版（4 公園示範、全合成資料）完成並發布後，與使用者討論發現 Kampala Central Division 正式公園數量遠少於 Tainan，單純比較 4 個公園的參考價值有限。改為以「住宅區遮蔭涵蓋率」為主要分析對象，並取得兩組真實公開資料：

- Meta/WRI 全球樹冠高度（1m，v1，`dataforgood-fb-data` S3 公開桶）
- Microsoft Global ML Building Footprints（Kampala 四分位 quadkey 122323332）

以此建立 Kampala Central Division（bbox 概估，非正式行政邊界）的 50m 真實資料網格（遮蔭率 = 樹冠 + 建物覆蓋，非逐小時陰影模擬，因 Uganda 建物紀錄無高度值）。4 公園示範圖層保留，但明確標示為 illustrative，與真實資料網格並列、視覺與文字上都區分開來。細節與資料來源見 `README.md`。

## 可直接貼給 Claude 的任務（原始，首版用）

請在 `Heat Risk Map/Uganda demo/` 建立 Kampala Park Shade Explorer。以 [Tainan Park Shade Explorer](https://cocowu1020.github.io/tainan-park-shade/) 的互動流程為參考。先閱讀本機 `Tainan_Demo/tainan_park_shade_website/` 的 `index.html`、`app.js`、`styles.css` 和 `data/`，再完成可在本機預覽、可部署到 GitHub Pages 的獨立靜態網站。所有新增檔案放在 `Uganda demo/`。介面使用英文，時間顯示為 Kampala 當地時間 EAT（UTC+3）。

## 已確認

- Tainan 原型使用 Leaflet，包含公園選單、地圖點選與彈窗、早／下午切換、排序與圖例、樹冠和建物圖層、09:00–18:00 逐小時陰影，以及資料下載。另有行政區人口、所得和降溫可及性圖層。
- 交接時 `Uganda demo/` 沒有 Kampala GIS 或氣象資料。下列是初始點位，範圍只涵蓋 Kampala Central Division 的四個示範地點。

| 地點 | 緯度 | 經度 | 點位來源 |
| --- | ---: | ---: | --- |
| Centenary Park | 0.31821 | 32.59397 | [Mapcarta / OSM](https://mapcarta.com/W116488353) |
| City Square | 0.31480 | 32.57879 | [Mapcarta / OSM](https://mapcarta.com/W198712090) |
| Constitution Square | 0.31538 | 32.57920 | [Pacer / OSM](https://www.mypacer.com/parks/207266/constitution-square-kampala) · [OSM 圖徵](https://www.openstreetmap.org/way/198712119) |
| Kololo Gardens | 0.34029 | 32.59269 | [Mapcarta / OSM](https://mapcarta.com/W335664053) |

City Square 和 Constitution Square 在部分資料中有名稱重疊。首版可保留兩筆 OSM 圖徵，正式分析前需核對兩筆邊界、官方命名和是否重複計入。GeoJSON 座標順序為經度、緯度，Leaflet 的 `LatLng` 則為緯度、經度。

## 首版開發

- [x] 建立 Leaflet 地圖，初始視野框住四個示範點位。保留底圖署名、縮放控制及手機版可開關的側欄。
- [x] 串接公園選單、地圖點選與彈窗。選取公園時聚焦該點，提供返回所有點位的操作。點位加上來源連結。
- [x] 沿用 Tainan 的早／下午切換、排序、動態圖例和逐小時圖層操作。合成數值與陰影形狀已在頁首、圖例、彈窗與下載檔標示 `Illustrative demo data`，合成資料獨立存於 `data/`（由 `scripts/generate_kampala_data.py` 產生）。行政區／人口／所得／降溫圖層因無資料，首版 UI 直接省略並在側欄與 README 註明待辦，而非顯示 `Data unavailable` 的空圖層。
- [x] 將公園選單、時段切換、逐小時圖層控制和 CSV 匯出串起來，圖例、排序、彈窗和下載使用一致欄位（`morn_/aft_` 遮蔭率、熱風險分數 0–100、四點內排名）與單位。
- [x] 真實行政區、人口、所得和降溫缺口圖層等 Kampala 資料及計算定義確認後再接入——已在 README「What's still missing」列為待辦。
- [x] 建立 README，記錄本機啟動方式（`python3 -m http.server 8000`）、資料來源、合成資料標示方式、網路依賴，以及 GitHub Pages 部署步驟。

## 轉成研究版前需要確認

- [ ] 確認研究邊界是 Kampala Capital City、Greater Kampala，或先以 Central Division 試作。確認公園納入標準及對外開放狀態。
- [ ] 取得可重現的公園邊界、樹冠與樹高、建物輪廓與高度，或取得可用的 DSM／DTM。記錄來源、授權、年份、解析度與缺漏。原始檔保留，清理後輸出至獨立目錄。
- [ ] 確認分析日期、逐小時時間、太陽位置算法和遮蔭率分母。若分析公園內的樹與建物總陰影，先合併重疊陰影再算面積。空間運算前核對 CRS，面積和距離採經核實適用的公尺投影，發布網頁時轉回 WGS84。
- [ ] 確認熱暴露或熱風險指標所需資料與方法。若資料只支持遮蔭率，正式成果使用遮蔭率作圖和排序。服務缺口另確認資料年份、步行網路、設施開放條件與人口分母。
- [ ] 以 R（如 `sf`、`terra`）分開整理資料清理、分析與地圖匯出，並用人工抽查或獨立資料驗證幾個公園及時段。

## 交付驗收

- [x] 以桌面和手機寬度（375×812）實測。四個點位可從選單與排序清單選取，彈窗資訊正確，兩個相鄰 City Square／Constitution Square 圖徵可各自點選並各自彈窗。
- [x] 逐一切換時段（早／下午）和逐小時圖層（09:00–18:00），檢查地圖、圖例、排序及 CSV 匯出皆同步更新；`setStatus` 會在圖層載入失敗時顯示可讀提示。
- [x] 以 `python3 -m http.server` 本機測試，相對路徑正常、無瀏覽器主控台錯誤；頁面僅引用 Leaflet（unpkg.com）、Esri 底圖圖磚與自身 `data/`／`downloads/` 檔案。
- [x] 檔案位置、啟動命令、已實測項目與正式分析仍缺資料，已整理於 `Uganda demo/README.md`。尚未發布到 GitHub Pages——發布前需先與專案擁有者確認目標 repo。
