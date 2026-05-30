#!/usr/bin/env python3
"""
Google Places API v1 で Homestay Kucha のレビューを取得し、
review_input.json に追記する。

実行環境:
  - GOOGLE_PLACES_API_KEY : Google Cloud の APIキー（Places API (New) を有効化）
  - GOOGLE_PLACE_ID       : Homestay Kucha の Place ID
"""

import os
import json
import requests
from datetime import datetime, timezone

PLACE_ID = os.environ.get("GOOGLE_PLACE_ID", "")
API_KEY  = os.environ.get("GOOGLE_PLACES_API_KEY", "")
REVIEW_FILE = "review_input.json"


def fetch_google_reviews() -> list[dict]:
    """Google Places API v1 で最新レビューを取得（最大5件）"""
    if not PLACE_ID or not API_KEY:
        print("⚠ GOOGLE_PLACE_ID または GOOGLE_PLACES_API_KEY が未設定")
        return []

    url = f"https://places.googleapis.com/v1/places/{PLACE_ID}"
    headers = {
        "X-Goog-Api-Key": API_KEY,
        "X-Goog-FieldMask": "reviews",
    }

    try:
        resp = requests.get(url, headers=headers, timeout=30)
    except requests.RequestException as e:
        print(f"❌ Places API 接続エラー: {e}")
        return []

    if resp.status_code != 200:
        print(f"❌ Places API エラー {resp.status_code}: {resp.text[:200]}")
        return []

    data = resp.json()
    raw_reviews = data.get("reviews", [])

    results = []
    for r in raw_reviews:
        text = r.get("text", {}).get("text", "").strip()
        if not text:
            continue
        results.append({
            "source":      "google",
            "author":      r.get("authorAttribution", {}).get("displayName", "Guest"),
            "rating":      r.get("rating", 5),
            "text":        text,
            "date":        r.get("publishTime", ""),
            "used":        False,
        })

    print(f"Google から {len(results)} 件取得")
    return results


def load_existing() -> dict:
    if os.path.exists(REVIEW_FILE):
        with open(REVIEW_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"reviews": []}


def save(data: dict) -> None:
    with open(REVIEW_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def main():
    existing = load_existing()
    existing_keys = {r["text"][:60] for r in existing["reviews"]}

    new_reviews = fetch_google_reviews()
    added = 0
    for r in new_reviews:
        if r["text"][:60] not in existing_keys:
            existing["reviews"].append(r)
            added += 1
            print(f"  ✅ 新規: {r['author']} ({r['rating']}★) — {r['text'][:40]}...")

    existing["last_fetched"] = datetime.now(timezone.utc).isoformat()
    save(existing)
    print(f"\n完了: {added} 件追加 / 合計 {len(existing['reviews'])} 件")


if __name__ == "__main__":
    main()
