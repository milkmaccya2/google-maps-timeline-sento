# google-maps-timeline-sento

Google Maps タイムラインのエクスポートデータから、銭湯・サウナ・温泉の訪問履歴を抽出するスクリプトです。

## 前提条件

- Python 3.8+（標準ライブラリのみ、追加インストール不要）
- Google Places API キー（[Google Cloud Console](https://console.cloud.google.com/) で取得）
- タイムラインのエクスポートデータ（JSON）

## タイムラインデータのエクスポート方法

**注意:** Google Takeout ではタイムラインデータを取得できません（2024年のデバイス移行以降）。

Android の設定アプリからエクスポートします：

1. **設定アプリ**（⚙）を開く
2. **「位置情報」** → **「位置情報サービス」** → **「タイムライン」**
3. **「タイムラインをエクスポート」** をタップ
4. Google Drive 等にエクスポート

参考: [Google コミュニティ - タイムラインをエクスポートする方法](https://support.google.com/maps/thread/365988599)

## 使い方

```bash
python3 sento_finder.py <タイムライン.json> <GOOGLE_PLACES_API_KEY>
```

### 実行例

```bash
python3 sento_finder.py ~/Downloads/タイムライン.json AIzaSyXXXXXXXXXXXXXXX
```

### 出力

- `sento-visits.csv` — 全訪問一覧（日付・施設名・住所・カテゴリ・座標）
- `sento-ranking.csv` — 施設ごとの訪問回数ランキング
- ターミナルに TOP 20 ランキングと最近の訪問 10件を表示

```
============================================================
  訪問履歴  （2013-07-14 〜 2026-03-21）
============================================================
  総訪問回数: 462
  ユニーク施設数: 92

--- 訪問回数ランキング TOP 5 ---
   1. ██████████████████████████████  77回
   2. ██████████████████████████████  43回
   3. ██████████████████████████████  32回
   4. █████████████████████████████   29回
   5. █████████████████               17回
```

## しくみ

1. タイムラインの JSON から `placeId` を持つ訪問を抽出
2. [Places API (New)](https://developers.google.com/maps/documentation/places/web-service) で各 `placeId` の施設名・住所・カテゴリを取得
3. キーワード（銭湯、サウナ、温泉、spa 等）およびカテゴリ（spa, hot_spring 等）でフィルタ
4. 訪問一覧とランキングを CSV に出力

API の結果は `place-cache.json` にキャッシュされます。途中で止まっても再実行すればキャッシュ済みの分はスキップされます。

## コスト

Places API (New) の Place Details（Basic SKU）は 1リクエストあたり約 $0.003 です。ユニークな場所が 3,000件の場合、約 $9 程度です。

## カスタマイズ

スクリプト冒頭の `KEYWORDS` と `RELEVANT_TYPES` を変更すれば、カフェやラーメン屋など別のジャンルにも使えます。

```python
KEYWORDS = ["カフェ", "珈琲", "coffee", "cafe"]
RELEVANT_TYPES = {"cafe", "coffee_shop"}
```

## ライセンス

MIT
