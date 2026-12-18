# Kampala Park Shade Explorer 交接清單

## 範圍更新（首版上線後）

首版（4 公園示範、全合成資料）完成並發布後，與使用者討論發現 Kampala Central Division 正式公園數量遠少於 Tainan，單純比較 4 個公園的參考價值有限。改為以「住宅區遮蔭涵蓋率」為主要分析對象，並取得兩組真實公開資料：

- Meta/WRI 全球樹冠高度（1m，v1，`dataforgood-fb-data` S3 公開桶）
- Microsoft Global ML Building Footprints（Kampala 四分位 quadkey 122323332）

以此建立 Kampala Central Division（bbox 概估，非正式行政邊界）的 50m 真實資料網格（遮蔭率 = 樹冠 + 建物覆蓋，非逐小時陰影模擬，因 Uganda 建物紀錄無高度值）。4 公園示範圖層保留，但明確標示為 illustrative，與真實資料網格並列、視覺與文字上都區分開來。細節與資料來源見 `README.md`。已發布：https://cocowu1020.github.io/kampala-park-shade/ （repo：cocowu1020/kampala-park-shade）。

### 進行中（使用者於真實資料網格上線後提出）

使用者指出兩點：(1) 真實遮蔭應該隨早／午時段變化，目前網格是靜態「正午 overhead cover」；(2) 樹冠遮蔭與建物遮蔭應分開顯示，不要合併成單一 `overhead_cover_pct`。

回應方向：
- 樹冠高度（Meta/WRI）是逐像素真實高度值，可用太陽方位角／仰角做真實逐小時「樹冠陰影」投射（依高度分桶後整塊位移遮罩），不是合成資料。✅ 已完成，見 `scripts/compute_canopy_shadow.py` 與 `data/kampala_canopy_shadow_by_hour.json`，已上線。
- 建物因 Uganda 無高度值，仍無法做真實陰影，只能維持「建物覆蓋（footprint）」這個與時段無關的靜態量——這點要在 UI 上清楚區分於樹冠陰影之外，不可暗示建物也有逐小時變化。✅ 已完成（UI 文字與圖例皆已區分）。
- UI 要讓使用者能分別看「樹冠」「建物」「合併」三種檢視，而不是只有合併後的單一圖層。✅ 已完成，`index.html` 新增「Grid shows」下拉選單（canopy / tree-shadow-by-hour / buildings / combined）+ 專屬 hour 選單。

### 建物真實高度：改用 GlobalBuildingAtlas ✅ 已完成

使用者提議改用 https://github.com/zhu-xlab/GlobalBuildingAtlas（ESSD 2025 論文，`zhu-xlab/GBA.LoD1` on HuggingFace）取代 Microsoft Building Footprints 做建物高度。結果：
- 確認涵蓋 Uganda，且該區塊有非 null 的真實建物高度值，來源標記為 Google Open Buildings 衍生。
- 涵蓋 Kampala 的那塊非洲 mega-tile 沒有更細的空間切片（`Polygon/africa/e030_n05_e035_n00.geojson` 約 9.1GB + 對應高度表約 2.2GB），region 欄位也不是依地理位置排序，所以用 `scripts/fetch_gba_buildings.py` 整檔 streaming 掃過（背景執行，約 10–15 分鐘實際完成，比原估 45–50 分鐘快，可能是這個區域的資料剛好落在檔案前段）。
- 掃描結果：Central Division bbox 內 122,917 筆真實建物（比 Microsoft 的 34,467 筆多約 3.5 倍，GBA/Google Open Buildings 偵測更密集），100% 都有對應真實高度值（最高約 49m）。
- `scripts/build_gba_building_layer.py` 用與 `compute_canopy_shadow.py` 相同手法（依高度分桶、依太陽方位角位移遮罩）做出建物版真實逐小時陰影，取代原本的靜態 `building_pct`-only 做法。
- UI「Grid shows」新增「Building shadow only (by hour, real)」選項，「combined」現在是真正的「樹冠陰影＋建物陰影」（兩者皆為逐小時真實模擬，不再是「樹冠陰影＋靜態建物覆蓋」）。建物彈窗顯示該棟建物的真實高度。
- 已上線並實測：桌面＋手機寬度、點擊彈窗、切換 hour/metric 皆正常，commit 615ef96。

Microsoft 建物資料已完全不再使用；`scripts/process_kampala_shade.py` 保留但只負責樹冠半部（`canopy_pct` + 基礎網格)。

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

## 資料與檔案現況（即時更新，若對話中斷以此為準）

狀態（2026-12-18 更新，commit 615ef96，已推送且 Pages 已生效）：**本次使用者提出的所有項目（遮蔭隨時段變化、樹冠／建物分開顯示、改用 GlobalBuildingAtlas 做真實建物陰影）皆已完成並上線。**

目前線上版本（https://cocowu1020.github.io/kampala-park-shade/）：
- 「Grid shows」選單：canopy（靜態）／tree-shadow-by-hour（真實逐小時樹冠陰影）／buildingshadow-by-hour（真實逐小時建物陰影）／buildings（靜態 footprint）／combined（樹冠陰影＋建物陰影，兩者皆為逐小時真實模擬）。
- 建物來源已從 Microsoft（Uganda 無高度值）換成 GlobalBuildingAtlas（122,917 筆真實建物，皆有真實高度，最高約 49m）。
- 已實測：桌面＋手機寬度、grid cell 點擊彈窗（顯示 tree/building 在目前所選時段的陰影值）、建物 outline 點擊彈窗（顯示真實高度）、切換 metric/hour 皆正確反應，無 console error。

下一步若要再深化（非本次要求，見 README「What's still missing」）：官方行政區邊界（目前仍是手估 bbox）、GlobalBuildingAtlas 高度是 ML 估計非測量值，正式分析前應抽查驗證、人口/所得/降溫圖層。

若接下來的工作尚未完成，請以 git log（`cocowu1020/kampala-park-shade`）最新 commit 訊息與本檔案此段文字為準。

## 交付驗收

- [x] 以桌面和手機寬度（375×812）實測。四個點位可從選單與排序清單選取，彈窗資訊正確，兩個相鄰 City Square／Constitution Square 圖徵可各自點選並各自彈窗。
- [x] 逐一切換時段（早／下午）和逐小時圖層（09:00–18:00），檢查地圖、圖例、排序及 CSV 匯出皆同步更新；`setStatus` 會在圖層載入失敗時顯示可讀提示。
- [x] 以 `python3 -m http.server` 本機測試，相對路徑正常、無瀏覽器主控台錯誤；頁面僅引用 Leaflet（unpkg.com）、Esri 底圖圖磚與自身 `data/`／`downloads/` 檔案。
- [x] 檔案位置、啟動命令、已實測項目與正式分析仍缺資料，已整理於 `Uganda demo/README.md`。尚未發布到 GitHub Pages——發布前需先與專案擁有者確認目標 repo。
