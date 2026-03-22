#!/usr/bin/env python3
"""
Google Maps タイムラインから銭湯・サウナの訪問履歴を抽出するスクリプト

使い方:
    python3 sento_finder.py <タイムライン.json> <GOOGLE_PLACES_API_KEY>

タイムラインデータのエクスポート方法:
    Android: 設定 → 位置情報 → 位置情報サービス → タイムライン → エクスポート
    ※ Google Takeout では 2024年以降のデバイス移行済みアカウントでは取得不可
"""

import json
import csv
import sys
import time
import urllib.request
import urllib.error
from collections import Counter
from pathlib import Path

# --- 設定 ---

# 施設名に含まれていたらマッチするキーワード
KEYWORDS = [
    "銭湯", "サウナ", "温泉", "スパ", "湯", "風呂", "岩盤浴",
    "bath", "sauna", "spa", "onsen", "hot spring",
]

# Google Places API のカテゴリでマッチする type
RELEVANT_TYPES = {
    "spa", "hot_spring", "public_bath", "thermal_bath",
}

# Places API の結果をローカルにキャッシュするファイル
CACHE_FILE = Path("place-cache.json")


# --- キャッシュ ---

def load_cache():
    if CACHE_FILE.exists():
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    return {}


def save_cache(cache):
    CACHE_FILE.write_text(
        json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8"
    )


# --- Places API ---

def resolve_place(place_id, api_key, cache, retries=3):
    """placeId から施設名・住所・カテゴリを取得する"""
    if place_id in cache:
        return cache[place_id]

    url = "https://places.googleapis.com/v1/places/{}".format(place_id)
    req = urllib.request.Request(url, headers={
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": "displayName,types,formattedAddress",
    })

    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read())
                result = {
                    "name": data.get("displayName", {}).get("text", ""),
                    "address": data.get("formattedAddress", ""),
                    "types": data.get("types", []),
                }
                cache[place_id] = result
                return result
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait = 2 ** (attempt + 1)
                print("  Rate limited, waiting {}s...".format(wait), flush=True)
                time.sleep(wait)
                continue
            elif e.code == 404:
                cache[place_id] = {
                    "name": "", "address": "", "types": [], "error": "not_found",
                }
                return None
            else:
                body = e.read().decode()[:200] if e.fp else ""
                print("  Error {}: {} for {}".format(e.code, body, place_id), flush=True)
                cache[place_id] = {
                    "name": "", "address": "", "types": [], "error": str(e.code),
                }
                return None
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(1)
                continue
            cache[place_id] = {
                "name": "", "address": "", "types": [], "error": str(e),
            }
            return None
    return None


# --- フィルタ ---

def matches(place):
    """施設がキーワードまたはカテゴリに該当するか判定する"""
    name = place.get("name", "").lower()
    types = set(place.get("types", []))
    if types & RELEVANT_TYPES:
        return True
    return any(kw.lower() in name for kw in KEYWORDS)


# --- メイン処理 ---

def main():
    if len(sys.argv) < 3:
        print("使い方: python3 sento_finder.py <タイムライン.json> <API_KEY>")
        sys.exit(1)

    api_key = sys.argv[2]
    timeline_path = Path(sys.argv[1])
    if not timeline_path.exists():
        print("エラー: ファイルが見つかりません: {}".format(timeline_path))
        sys.exit(1)

    # 1. タイムライン読み込み
    print("タイムライン読み込み中...", flush=True)
    with open(timeline_path, encoding="utf-8") as f:
        data = json.load(f)
    segments = data.get("semanticSegments", [])

    # 2. visit を持つセグメントから placeId を抽出
    visits = []
    for seg in segments:
        v = seg.get("visit")
        if not v:
            continue
        tc = v.get("topCandidate", {})
        pid = tc.get("placeId")
        if not pid:
            continue
        visits.append({
            "placeId": pid,
            "startTime": seg.get("startTime", ""),
            "latLng": tc.get("placeLocation", {}).get("latLng", ""),
        })

    unique_ids = list(set(v["placeId"] for v in visits))
    print("訪問数: {}, ユニーク場所数: {}".format(len(visits), len(unique_ids)), flush=True)

    # 3. Places API で名前解決
    cache = load_cache()
    to_fetch = [pid for pid in unique_ids if pid not in cache]
    print("キャッシュ済み: {}, 新規取得: {}".format(
        len(unique_ids) - len(to_fetch), len(to_fetch),
    ), flush=True)

    for i, pid in enumerate(to_fetch):
        if i % 50 == 0:
            print("  API取得中... {}/{}".format(i, len(to_fetch)), flush=True)
        resolve_place(pid, api_key, cache)
        if (i + 1) % 50 == 0:
            save_cache(cache)

    save_cache(cache)
    print("名前解決完了", flush=True)

    # 4. フィルタ
    matching_ids = {
        pid for pid in unique_ids
        if cache.get(pid) and matches(cache[pid])
    }
    print("該当施設: {}".format(len(matching_ids)), flush=True)

    if not matching_ids:
        print("\n該当する訪問記録が見つかりませんでした。")
        print("キーワード: {}".format(", ".join(KEYWORDS)))
        dump = Path("all-places.csv")
        with open(dump, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["placeId", "name", "address", "types"])
            w.writeheader()
            for pid in unique_ids:
                p = cache.get(pid, {})
                w.writerow({
                    "placeId": pid,
                    "name": p.get("name", ""),
                    "address": p.get("address", ""),
                    "types": ",".join(p.get("types", [])),
                })
        print("全施設リストを出力しました: {}".format(dump.absolute()))
        sys.exit(0)

    # 5. マッチした訪問を抽出
    matched_visits = []
    for v in visits:
        if v["placeId"] not in matching_ids:
            continue
        place = cache[v["placeId"]]
        matched_visits.append({
            "date": v["startTime"][:10],
            "name": place["name"],
            "address": place["address"],
            "types": ",".join(place.get("types", [])),
            "latLng": v["latLng"],
        })

    matched_visits.sort(key=lambda x: x["date"])

    # 6. CSV出力
    out_list = Path("sento-visits.csv")
    with open(out_list, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "name", "address", "types", "latLng"])
        w.writeheader()
        w.writerows(matched_visits)

    counter = Counter(v["name"] for v in matched_visits)
    ranking = counter.most_common()
    out_rank = Path("sento-ranking.csv")
    with open(out_rank, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["rank", "name", "visits"])
        w.writeheader()
        for i, (name, count) in enumerate(ranking, 1):
            w.writerow({"rank": i, "name": name, "visits": count})

    # 7. ターミナル出力
    print("\n{}".format("=" * 60), flush=True)
    first = matched_visits[0]["date"]
    last = matched_visits[-1]["date"]
    print("  訪問履歴  （{} 〜 {}）".format(first, last), flush=True)
    print("{}".format("=" * 60), flush=True)
    print("  総訪問回数: {}".format(len(matched_visits)), flush=True)
    print("  ユニーク施設数: {}".format(len(ranking)), flush=True)

    print("\n--- 訪問回数ランキング TOP 20 ---", flush=True)
    for i, (name, count) in enumerate(ranking[:20], 1):
        bar = "█" * min(count, 30)
        print("  {:>2}. {:<30s} {:>3}回  {}".format(i, name, count, bar), flush=True)

    print("\n--- 最近の訪問 10件 ---", flush=True)
    for v in matched_visits[-10:]:
        print("  {}  {}".format(v["date"], v["name"]), flush=True)

    print("\n出力ファイル:", flush=True)
    print("  訪問一覧: {}".format(out_list.absolute()), flush=True)
    print("  ランキング: {}".format(out_rank.absolute()), flush=True)


if __name__ == "__main__":
    main()
