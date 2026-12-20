# 鋒兄宇宙 · PV

Effects 線上首頁預設開啟**鋒兄宇宙音樂影像圖鑑**的歌詞 PV 曲庫，選中 `s102`。曲庫可依歌曲篩選中文、英文、日文、粵語版本並播放二次元 PV。直接開啟 `index.html` 也可離線使用。
曲庫的「播放精選」會隨語言篩選切換頭獎篇的版本。兩套播放器共用九張歌曲封面。
角色圖鑑收錄十位角色的全身立繪與三視圖，可拖曳、滑動或按方向鍵切換正面、側面和背面。首頁也可切換到 90 年代 PC-98 像素 MV 或手足舞蹈素材庫。
每一首先有自己的故事觀（見 [STORY.md](STORY.md)）。

曲庫共 **9 首歌曲 × 中文、英文、日文、粵文 = 36 個版本**，依
[NewEffects](https://github.com/goldshoot0720/NewEffects) 的音源與各版獨立校時字幕匯入。
同曲依中、英、日、粵排列，保留 PV01–PV09 歌曲編號，並標示語言；原有歌曲 ID 與網址仍有效。
各版本使用實際音源長度，並非將中文版時長或字幕時間套在其他語言。
人物標籤隨歌曲語言切換：
英文版使用 Feng、Tu、Bu Bu 等英文名，日文版使用フェン、トゥ、ブブ等日文名，
中文與粵語版使用中文名。兩個播放器皆提供上一首、下一首、可記憶的音量控制，以及 0.5×、1×、1.5×、2× 倍速（預設 1×）。
匯入後依各版錄音重新校時。現行字幕位於 `data/lyrics/<id>.srt`，匯入時與校時後的 SHA-256 記錄在 `data/import-neweffects.json`。
完整匯入清單與重建方式見 [字幕資料說明](data/lyrics/README.md)。
英文歌詞保留彩色逐字彈跳、漸層、描邊與陰影，依實際特效字寬增加字距並按單字換行，避免互相擠壓。
播放與輸出畫面的曲名、人物名、字幕及畫面文字移除 Unicode 標點；英文連字號改為單字間隔，
日文長音符與功能圖示保留。標點過濾只影響顯示。英、日版的繁體中文接在原文下方，直式螢幕有足夠空間時，二次元 PV 會在影片下方顯示放大的同步字幕。
頭獎歌曲四個語言版本由鋒兄、塗哥站雙 C 位，往外安排貓咪與娘角色；
牙妹替換成 Claude 娘、魚妹替換成 GPT 娘，GPT 娘不帶 Sora2 雲朵符號。
人物視窗僅顯示角色名字，不加 `.pet`。其他歌曲仍使用原本的牙妹與魚妹。
新角色素材與產圖規格見 [art/cast/README.md](art/cast/README.md)。

* 線上版：<https://effects-nine.vercel.app/?song=s102#library>（歌詞 PV）· <https://effects-nine.vercel.app/pixel.html>（第二版本 · 像素 MV）
* 下載版：[Releases](https://github.com/goldshoot0720/Effects/releases)（既有 `.zip` 桌面版 / `.apk` 手機版 / `.mp4`；此次曲庫更新不會改寫既有附件）

---

## 第一版本 · 二次元風 PV（index.html）

圖鑑內建二次元 PV 播放器（`js/pv.js`），每首歌一支 **二次元風格的 PV**：原生 1920×1080、
平滑漸層、柔邊立繪（同一套 T-pose 人偶，白色貼紙描邊＋陰影），可以輸出成 MP4 直接上傳 B 站／YouTube。

| 段落 | 畫面 |
|---|---|
| 片頭 | 糖果色粗描邊大標題（每字一色、白色外框、硬陰影、逐字彈出），膠囊標語，主角們在下面跳舞 |
| 主歌 | 兩種輪流：「殘光」式底片條（一格一字、左右兩條）或漫畫對話泡泡（尾巴指著唱的人） |
| 副歌 | 彩色彈跳大字，放射光或舞台聚光燈、紙花，全員齊跳（獨唱的歌會加兩位伴舞） |
| Hook／前奏／尾奏 | 「花束」式星空：主角身邊站著一個裝滿銀河的剪影分身，歌詞直排散落夜空 |
| 間奏 | 桌面上彈出「鋒兄」這樣的角色視窗 |
| 片尾 | 主角們的角色視窗謝幕，再切到 THE END，八位班底一起跳、鞠躬 |

全程有「殘光」式四角 HUD（曲名、`SEC.03  CHORUS`、時間碼、`BAR 020 / 057`、`♩=BPM`），
段落之間有足夠空白時使用三色斜切轉場，連唱時則在上一句結束後直接換景。

**操作**：選一張歌卡開始播放；`空白` 播放／暫停、`←` `→` 倒退／快進 5 秒、`N` `P` 換歌、
`S` 選歌、`0`–`9` 跳段、`F` 全螢幕，拖曳進度條可以跳到任何地方。整首播完自動接下一首。

**輸出成 MP4**（需要 Node 18+、playwright、ffmpeg、Noto Sans CJK 字型）：

```bash
npm i -g playwright
node tools/render_pv.js                 # 全部 36 版 → artifacts/pv/PV01_曲名.mp4 + 封面 .jpg
node tools/render_pv.js s023 s101       # 只做這幾首
node tools/render_pv.js s023-en s023-ja s023-yue  # 只做指定語言
node tools/render_pv.js --list          # 只列計畫，不開始渲染
node tools/render_pv.js --preview s023  # 每個段落各輸出一張 JPG 檢查構圖
```

畫面完全由時間決定，渲染器逐格要畫面再灌進 ffmpeg，所以影片跟音樂逐格對齊。
語言版輸出檔名加上 `_EN`、`_JA`、`_YUE`，避免同曲覆蓋；中文版沒有語言後綴。
推上 `v*` 標籤時，Release 會輸出完整曲庫；手動工作可用 `song_ids` 指定版本。

## 第二版本 · 像素 MV（pixel.html）

* **像素角色**：預設用細緻像素立繪呈現五官、髮型與服裝細節。按 `C` 可切換限色像素。十位角色的舞步圖格直接取自各自的立繪，保留髮型、五官、毛色與服裝。無 WebGL 時也能用這些圖格播放。
* **歌詞分鏡**：`js/pixel-scenes.js` 依各語言版的歌詞起點切換場景與道具。比如頭獎篇在「二十萬元」畫發票，在「四千八」畫六人餐桌。
* **字幕**：兩個播放器都依各版音訊時間顯示歌詞。沒有歌詞的段落留白，不顯示前奏、間奏或演奏尾聲。
* **像素呈現**：立繪和字幕的畫面解析度至少是背景的兩倍，再以整數倍率放大。窄螢幕會把多角色分行，為人物和字幕保留空間。
* **離線播放**：字幕、音量與節拍已隨歌曲資料打包，直接開啟 `pixel.html` 也可使用。

### 像素 MV 操作

| 按鍵 | 功能 | | 按鍵 | 功能 |
|---|---|---|---|---|
| `空白` | 播放 / 暫停 | | `S` | 選歌 |
| `←` `→` | 倒退 / 快進 10 秒 | | `N` `P` | 下一首 / 上一首 |
| `0`–`9` | 跳到 0%–90% | | `Q` | 像素粗細 |
| `F` | 全螢幕 | | `C` | 細緻立繪／限色像素 |
| `L` | 角色表（八人齊跳） | | | |

## 手足舞蹈素材庫（dance.html）

八支角色姿勢影片抽出來的關鍵格，當作編舞的參考材料。每位班底一支影片：開頭 **T-pose**、
接著 **A-pose**、幾個 **手足手勢**，最後收在 **特寫**。從 `0.2s` 起每 `1.2s` 取一格，共 **12 格**，
八位合計 **96 格**。

* `dance.html`：淺色素材庫，可依姿勢分類（骨架校準／基本站姿／手足舞步／表情特寫）篩選，
  點開看大圖、對應的 `MOVES` 舞步名與影片時間點。
* `art/dance/<id>/`：抽格檔（`pose_01.jpg` … `pose_12.jpg`）＋ `sheet.jpg` 接觸表。
* `data/dance_ref.js`：素材索引，由 `tools/build_dance_ref.py` 從抽格檔掃出來。
* `DANCE.md`：影片→角色對照、姿勢→舞步對照表，以及怎麼把新姿勢寫進 `js/puppet.js`。

```bash
python tools/build_dance_ref.py     # 重建 data/dance_ref.json / .js
```

## 本機執行

雙擊 **`本地測試.bat`** 用預設瀏覽器打開二次元 PV（`file://`，不需要伺服器）；
`本地測試.bat pixel` 打開像素 MV。

想用 HTTP 測試（`serve.py` 有支援 Range，拖曳進度條才正常）：

```bash
本地測試.bat server
```

### 播放器測試

安裝 Playwright 和 Chromium 後可直接測試離線頁面。若要使用本機 Chrome，可將環境變數 `PLAYWRIGHT_CHANNEL` 設為 `chrome`。

```bash
node tools/test_pv.cjs       # 逐句檢查二次元 PV、分鏡、語言篩選與手機控制列
node tools/test_pixel.cjs    # 像素 MV 選歌、播放、跳轉與螢幕旋轉
```

## 專案結構

```
index.html            首頁：歌詞 PV 曲庫、角色圖鑑與二次元 PV 播放器
pixel.html            首頁第二版本：像素 MV（UI / 樣式）
dance.html            手足舞蹈素材庫：八位班底的姿勢關鍵格瀏覽頁
DANCE.md              素材說明：影片→角色、姿勢→舞步對照與編舞方式
art/dance/<id>/       八支角色姿勢影片抽出的關鍵格（每位 12 格 + 接觸表）
data/dance_ref.js     素材索引（由 tools/build_dance_ref.py 產生）
tools/build_dance_ref.py  掃描 art/dance/ 產生素材索引
js/px.js              像素引擎：人物、字幕與播放器
js/pixel-scenes.js    各語言的歌詞切點、像素背景與道具
js/puppet.js          T-pose 人偶：WebGL2 蒙皮、骨架、舞步（MOVES / ROUTINE）
js/story.js           歌曲色盤、角色表與共用字幕選取
art/cast/            班底與客串角色的 T-pose 設定圖
data/cast.js          由設定圖切好的身體／手臂圖層與關節位置（data: URI）
STORY.md              故事設定與分鏡構想
data/songs.js         歌曲目錄
data/song_sources.json 9 首歌的 36 版來源、語言與固定 PV 編號
data/song/<id>.js     每首歌的歌詞 + 烘焙好的頻譜/節拍資料
audio/<id>.mp3        音檔
tools/build_songs.py  從 mp3 + lrc 產生上面那些資料
tools/build_cast.py   從 art/cast/ 的設定圖產生 data/cast.js（需要 numpy、scipy、pillow）
js/pv.js              二次元風 PV：畫面、播放器、給渲染器的 window.__pv
tools/render_pv.js    把每首歌輸出成 PV 影片（需要 playwright、ffmpeg）
serve.py              支援 Range 的小型靜態伺服器
apps/EffectsApp/      Avalonia 桌面版 + Android APP
scripts/build-release.ps1   打包 .zip 與 .apk
```

## 新增一首歌

1. 把 `曲名.mp3` 與 `曲名.lrc` 放到 `%USERPROFILE%\Music`。
2. 在 `data/song_sources.json` 加一筆（語言版的 `baseId` 指向原曲）。
3. 執行 `python tools/build_songs.py`（需要 `ffmpeg` 與 `numpy`）。
4. 在 `js/story.js` 加入角色配置與色盤，在 `js/pixel-scenes.js` 為各語言填入像素 MV 的歌詞切點。

## 桌面版 / 手機版

* **桌面版**：Avalonia + WebView，整個網站打包在執行檔旁邊的 `Web/` 資料夾，離線可用。
* **Android**：單一全螢幕 WebView Activity，網站放在 APK 的 `assets/Web/`，離線可用。

打包（Windows，需要 .NET 8 SDK、JDK 17、Android SDK API 34）：

```bash
pwsh scripts/build-release.ps1 -Version 2.0.0
```

推上 `v*` 標籤時，`.github/workflows/release-apps.yml` 會自動打包並發佈 Release。

> APK 以 debug key 簽章，安裝時 Android 會提示「來源不明」，需要手動允許安裝。

---

音樂與歌詞版權屬原作者（鋒兄 · 塗哥）。

## 終端機同步歌詞

### npm 安裝

需要 Node.js 18 以上、npm 和 Python 3.9 以上。安裝後可在任意目錄執行 `effects`，例如 `effects --list`、`effects s102`。安裝包內含曲庫和歌詞，各版本音檔首次播放時從 GitHub 下載並驗證 SHA-256，快取於使用者家目錄的 `.effects/audio`。

從本機專案根目錄安裝（macOS）：

```sh
npm install -g --prefix "$HOME/.local" --allow-remote=root --ignore-scripts ./cli/effects-cli-1.4.0.tgz
export PATH="$HOME/.local/bin:$PATH"
effects
```

Windows CMD 和 PowerShell 使用 npm 預設全域目錄，請確認該目錄已加入 PATH。PowerShell 可用 `effects.cmd` 啟動。

```bat
npm.cmd install -g --allow-remote=root --ignore-scripts ./cli/effects-cli-1.4.0.tgz
effects.cmd
```

安裝包推送至 GitHub main 分支後，macOS 可直接使用以下指令。Windows 可將上述本機檔案路徑換成同一個網址。

```sh
npm install -g --prefix "$HOME/.local" --allow-remote=root --ignore-scripts https://raw.githubusercontent.com/goldshoot0720/Effects/main/cli/effects-cli-1.4.0.tgz
export PATH="$HOME/.local/bin:$PATH"
effects
```

維護者可用 `python3 cli/build.py` 重建安裝包。音檔需先提交，並確保該提交在 GitHub 可讀取。

### 離線下載與音樂快取

在選歌畫面輸入下列快捷指令，或直接在終端機執行。Windows 可將 `effects` 替換為 `effects.cmd`。

| 選歌畫面 | 終端機 | 操作 |
| --- | --- | --- |
| D | `effects --download all` | 下載全部 36 個版本，約 147 MiB |
| DF | `effects --download favorites` | 只下載已收藏的語言版本 |
| K | `effects --cache list` | 列出快取、大小、路徑與完整性 |
| K s102 | `effects --cache s102` | 移除指定版本的快取 |
| K clear | `effects --cache clear` | 清空當前曲庫的音樂快取 |

下載顯示曲目進度、已傳輸容量和伺服器提供大小時的百分比。按 Ctrl+C 可中止，重新執行時跳過已驗證的完整檔案，未完成或損壞的音檔會重新下載。只下載收藏後，離線播放時請用 F 切換到收藏清單。移除前須輸入 y 確認，不影響播放記錄、收藏或專案原始音檔。直接從原始碼執行時會用本機音檔建立相同快取。

### 直接執行 Python


在專案根目錄執行，需要 Python 3.9 以上，無須安裝第三方套件。macOS 使用 AVAudioPlayer，Windows 使用系統 MCI 的 MP3 播放功能。按 Ctrl+C 停止。

| 操作 | macOS 終端機 | Windows CMD 與 PowerShell |
| --- | --- | --- |
| 查詢曲目 ID | `python3 effects.py --list` | `py -3 effects.py --list` |
| 互動選歌（兩次 Enter 預設 s102） | `python3 effects.py` | `py -3 effects.py` |
| 英文版從第 12 秒開始 | `python3 effects.py s103 --start 12` | `py -3 effects.py s103 --start 12` |
| 日文版歌詞延後 200 毫秒 | `python3 effects.py s104 --offset -200` | `py -3 effects.py s104 --offset -200` |

Windows 若沒有 `py` 啟動器，可改用 `python`。歌詞依音訊播放進度逐行輸出，過場顯示 ♫，英、日、粵語版都附繁中翻譯。若歌詞太慢，可用 `--offset 150` 提前 150 毫秒。

選歌時輸入編號或歌曲 ID，再按 Enter。直接指定 ID 可跳過選單。播放中按鍵立即生效，無須按 Enter。

| 按鍵 | 功能 |
| --- | --- |
| 空白鍵 | 暫停或繼續 |
| ↑ 或 P / ↓ 或 N | 上一首 / 下一首，依清單順序首尾循環 |
| ← 或 A / → 或 D | 倒轉 / 快轉 5 秒 |
| L | 切換歌詞顯示，適用於英、日、粵語版本 |
| M | 停止並返回選歌 |
| Q | 離開 |

暫停時可前後跳轉並查看同步歌詞，按空白鍵從新位置繼續。切歌會從新曲開頭播放，單曲自然播完後結束程式。

播放畫面在原位更新進度條、目前時間與總時間（分:秒）。中央以亮青色粗體和 ▶ 標出當前歌詞，上下分別顯示上一句和下一句。前奏、間奏與尾奏用 ♫ 表示。輸出重新導向或終端機不支援 ANSI 控制時，改為逐行輸出時間與歌詞。

### 切換歌詞顯示（1.4.0）

播放英文、日文或粵語版本時，按 `L` 依序切換**雙語 → 原文 → 繁體中文 → 雙語**。播放中或暫停時都能切換。上一句、目前這句、下一句會一起更新，音訊語言與播放位置維持不變。畫面上方會顯示目前模式。

| 模式 | 畫面顯示 | 啟動範例 |
| --- | --- | --- |
| 雙語（預設） | 原文在上，繁中在下，相同文字只顯示一次 | `effects s105 --lyrics both` |
| 原文 | 只顯示該錄音版本的歌詞 | `effects s103 --lyrics original` |
| 繁體中文 | 只顯示繁中譯文，粵語版使用書面繁中 | `effects s104 --lyrics zh` |

英、日、粵語共用一個顯示偏好，切歌、切換語言與重新啟動後都會沿用。中文錄音只顯示中文原文，並保留其他語言的設定。用 `--lyrics` 指定模式時，播放器也會記住該選擇。數字鍵 `1` 至 `4` 才會切換錄音版本。

長句會依終端機寬度換行。視窗較小時，播放器會縮短快捷鍵提示，優先顯示當前歌詞與譯文。把視窗放大到 80 欄、24 行即可看到完整操作說明與前後句。

譯文隨安裝包提供，可離線使用。英、日版沿用曲庫翻譯。粵語版依原句查找 [CLI 粵語對照表](data/cli_yue_zh.json)，沿用粵語錄音的字幕時間碼。

### 音量與播放模式

畫面頂端顯示音量和播放模式。設定在切歌和返回選單時保留，首次使用預設為 100% 音量和單次播放。

| 按鍵 | 功能 |
| --- | --- |
| + 或 = / - | 增加或降低 5 個百分點，調整時解除靜音 |
| V | 靜音或恢復原音量 |
| R | 依序切換單次播放、單曲循環、全部循環、隨機播放 |

單次播放在歌曲結束後退出。單曲循環會從頭重播，仍可手動切歌。全部循環按曲庫順序播放，最後一首接回第一首。隨機播放將目前清單中的同語言歌曲打亂，每輪各播一次，換輪時避免連續播放同一版本。

### 繼續上次播放

直接執行 `python3 effects.py`（Windows 用 `py -3 effects.py`）。若有播放記錄，會顯示上次的歌曲、進度、音量和模式。按 Enter 從上次位置繼續，或輸入 B 從頭播放、M 重新選歌、Q 離開，再按 Enter。單曲自然播完後，記錄位置歸零。

指定歌曲 ID 或 `--start` 會略過續播提示，仍會還原音量、靜音、播放模式和歌詞顯示偏好。隨機模式會重新洗牌。

播放時每 5 秒自動儲存，暫停、跳轉、調整音量、切換模式、返回選單及正常退出時也會儲存。記錄位於 macOS 的 `~/.effects/playback.json` 或 Windows 的 `%USERPROFILE%\.effects\playback.json`。關閉程式後刪除該檔即可重設。

### 搜尋、語言與我的最愛

選歌畫面先列出 9 個歌名。輸入編號或完整歌名後，再選中文、英文、日文或粵語，輸入 B 可返回。若只有一個符合的版本，或直接輸入版本 ID，會跳過語言選單。首次使用按兩次 Enter 預設播放 s102。

上一首、下一首、全部循環和隨機播放都只使用所選語言，並保留搜尋與收藏限制。播放畫面顯示語言和可播首數。重新啟動後，語言選單按 Enter 沿用上次播放的語言。若該語言不在清單中，預設選第一個可用版本。

### 播放中切換語言（1.3.0）

播放或暫停時直接按 `1` 中文、`2` 英文、`3` 日文、`4` 粵語，不需按 Enter。播放器會切換同一首歌的音源和歌詞，保留暫停狀態、音量與播放模式，並記住新語言。後續切歌與循環會使用新語言。

播放器依歌詞行序比例和句內進度估算切換位置，再依新版音源時間碼同步字幕。不同版本編排可能有落差。首次切換可能需要下載，下載失敗會回到原版本。切換到未收藏的版本會離開收藏清單；搜尋條件若排除新版本也會清除。

在選歌畫面輸入指令後按 Enter。可疊加搜尋、語言與收藏條件，編號依當前結果重新排列。播放中按 M 回到選歌。

| 輸入 | 功能 |
| --- | --- |
| `/頭獎` 或 `/s023` | 搜尋曲名或 ID，單獨輸入 `/` 清除關鍵字 |
| `L zh`、`L en`、`L ja`、`L yue` | 篩選中文、英文、日文、粵語，`L all` 取消語言限制 |
| `F 1` 或 `F s023-en` | 收藏或取消收藏目前清單中的版本，★ 表示已收藏 |
| `F` | 切換只看我的最愛，保留其他條件 |
| `C` | 清除所有篩選，保留收藏 |

只播放收藏時，輸入 `C`、`F`，再輸入編號播放。按 R 選「全部循環」或「隨機播放」即可連播。切歌、循環與隨機播放都限於目前清單。播放中直接按 F 收藏或取消收藏；在我的最愛中取消收藏會停止該曲並返回清單。

收藏依歌曲版本立即存入播放記錄。下次啟動可按 M 進入選歌，再輸入 F 查看。從我的最愛續播仍限收藏歌曲，重新啟動時清除搜尋和篩選條件，並保留語言偏好。刪除播放記錄也會清除收藏。
