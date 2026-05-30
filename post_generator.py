#!/usr/bin/env python3
"""
review_input.json の未使用レビューから Instagram 投稿文を生成し、
Google Sheets に書き込む。

実行環境:
  - ANTHROPIC_API_KEY           : Anthropic API キー
  - GOOGLE_SERVICE_ACCOUNT_JSON : Google サービスアカウント JSON（文字列）
  - GOOGLE_SPREADSHEET_ID       : 書き込み先スプレッドシートの ID
"""

import os
import json
import gspread
from google.oauth2.service_account import Credentials
from anthropic import Anthropic
from datetime import datetime, timezone

REVIEW_FILE     = "review_input.json"
SHEET_NAME      = "Instagram投稿案"
SCOPES          = ["https://www.googleapis.com/auth/spreadsheets"]
SPREADSHEET_ID  = os.environ.get("GOOGLE_SPREADSHEET_ID", "")

# ── 写真ファイル一覧（カテゴリ別・おすすめ順） ────────────────────────────

PHOTO_FILES: dict[str, list[str]] = {
    "料理・食事": [
        "夕食_グループダイニング6名.jpg",
        "朝食_焼き魚玉子焼きあさり汁.jpg",
        "夕食_誕生日ケーキとゲスト笑顔.jpg",
        "夕食_素麺野菜炒め人参ジュース.jpg",
        "夕食_餃子沖縄そばセット.jpg",
        "夕食_刺身焼き魚汁物セット.jpg",
        "夕食_カツご飯味噌汁セット.jpg",
        "夕食_共用室での食事シーン.jpg",
        "朝食_和定食_魚ご飯味噌汁.png",
        "食事_うどんコロッケセット.png",
    ],
    "ビーチ・海・自然": [
        "水中_ウミガメ.jpg",
        "夕日_防波堤シルエット.jpg",
        "島景色_絶壁岬と青い海俯瞰.jpg",
        "ビーチ_白砂青空人物シルエット.png",
        "水中_クマノミとサンゴ.jpg",
        "ビーチ_砂浜ハートアート.jpg",
    ],
    "Takakoさん": [
        "Kiki_ゲストと大あくび1.jpg",
        "Takako_キッチンで微笑みKikiも.jpg",
        "Takako_イタリアカップルとサムズアップ.jpg",
        "Takako_キャベツを切る調理中.jpg",
        "Takako_欧米カップルとキッチンで.jpg",
        "Kiki_ゲストの肩の上で.jpg",
        "Kiki_玄関で外を眺める夜.jpg",
        "Kiki_ゲストと大あくび2.jpg",
        "Kiki_ゲストの横に座る.jpg",
    ],
    "室内・宿の雰囲気": [
        "室内_床の間掛け軸ランプ.jpg",
        "外観_夏のテラスと藁パラソル.jpg",
        "室内_ゲスト手描きKuchaイラスト.jpg",
        "室内_和室縁側デスク付き.jpg",
        "外観_全体正面.jpg",
        "アメニティ_コーヒーマシンと紅茶セット.jpg",
        "外観_SelfCafeKucha看板と花飾り.jpg",
        "室内_畳の共用ダイニング.jpg",
    ],
    "島の風景・道": [
        "島_阿佐港ボートとケラマブルー.jpg",
        "島_阿佐集落看板と壁画.jpg",
        "島_阿佐集落看板クローズアップ.jpg",
        "島_フェリー到着.jpg",
        "島_庭のバナナの木1.jpg",
    ],
    "装備・アメニティ": [
        "装備_ウェットスーツと自由にどうぞサイン.jpg",
        "装備_ウェットスーツ干し全体.jpg",
        "装備_電動スクーターと電動自転車.jpg",
    ],
}


def recommend_photos(text: str) -> tuple[str, str]:
    """レビューのキーワードから写真カテゴリ＋ファイルを推薦"""
    t = text.lower()

    if any(w in t for w in ["food", "meal", "cook", "breakfast", "dinner", "eat",
                             "dish", "vegetar", "vegan", "delicious", "cuisine"]):
        cat = "料理・食事"
    elif any(w in t for w in ["beach", "sea", "ocean", "snorkel", "coral", "swim",
                               "water", "blue", "marine", "turtle", "fish"]):
        cat = "ビーチ・海・自然"
    elif any(w in t for w in ["takako", "host", "owner", "kind", "friendly",
                               "welcom", "kiki", "cat", "sweet", "warm"]):
        cat = "Takakoさん"
    elif any(w in t for w in ["room", "clean", "tatami", "traditional", "japanese",
                               "house", "home", "bathroom", "quiet", "cozy"]):
        cat = "室内・宿の雰囲気"
    elif any(w in t for w in ["island", "walk", "hamlet", "village", "ferry",
                               "nature", "pristine", "view", "scenery"]):
        cat = "島の風景・道"
    elif any(w in t for w in ["equipment", "gear", "rent", "coffee", "nespresso",
                               "amenit", "towel", "snorkel gear"]):
        cat = "装備・アメニティ"
    else:
        cat = "Takakoさん"   # デフォルト

    files = PHOTO_FILES.get(cat, [])
    p1 = f"{cat}/{files[0]}" if len(files) > 0 else ""
    p2 = f"{cat}/{files[1]}" if len(files) > 1 else ""
    return p1, p2


def generate_post(client: Anthropic, review: dict) -> dict:
    """Claude Sonnet で Instagram 投稿文を生成"""
    text   = review["text"]
    source = review.get("source", "guest").capitalize()
    rating = int(review.get("rating", 5))
    author = review.get("author", "Guest")
    stars  = "⭐" * rating

    p1, p2 = recommend_photos(text)

    prompt = f"""You are creating an Instagram post for Homestay Kucha, a small family guesthouse on Zamami Island, Okinawa, Japan.

Target audience: Western travelers (English speakers).
Tone: honest / authentic / "not for everyone" / "not luxury, just real". Never use hype words like "amazing", "stunning", "incredible".

Guest review to base the post on:
---
"{text}"
— {author}, {source} {stars}
---

Write an Instagram post in this exact format:

1. A short pulled quote from the review (most impactful 1–2 sentences), followed by:
   — {author}, {source} {stars}

2. 2–4 short lines of body copy. Understated. Add atmosphere or context. No hype.

3. 📍 Zamami Island, Okinawa
   🔗 Book direct → link in bio

4. Hashtags on a new line (exactly 10 tags). Always include #HomestayKucha and #ZamamiIsland.

Rules:
- Total post body (excluding hashtags) must be under 450 characters.
- Use line breaks naturally for mobile readability.
- If the review is not in English, translate the quote naturally.
- Output ONLY the post text. No explanations, no labels."""

    resp = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=800,
        messages=[{"role": "user", "content": prompt}],
    )

    return {
        "generated_at":   datetime.now(timezone.utc).isoformat(),
        "source":         review.get("source", ""),
        "author":         author,
        "rating":         rating,
        "review_excerpt": text[:120],
        "post_text":      resp.content[0].text.strip(),
        "photo1":         p1,
        "photo2":         p2,
        "status":         "pending",
    }


def get_sheets_client():
    creds_json = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    if not creds_json:
        raise ValueError("GOOGLE_SERVICE_ACCOUNT_JSON が未設定")
    creds = Credentials.from_service_account_info(
        json.loads(creds_json), scopes=SCOPES
    )
    return gspread.authorize(creds)


def write_to_sheets(gc, posts: list[dict]) -> None:
    sh = gc.open_by_key(SPREADSHEET_ID)
    try:
        ws = sh.worksheet(SHEET_NAME)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title=SHEET_NAME, rows=500, cols=10)
        ws.append_row([
            "生成日時", "ソース", "投稿者", "★",
            "元レビュー（抜粋）", "投稿文",
            "写真候補①", "写真候補②", "ステータス"
        ])

    for p in posts:
        ws.append_row([
            p["generated_at"],
            p["source"],
            p["author"],
            p["rating"],
            p["review_excerpt"],
            p["post_text"],
            p["photo1"],
            p["photo2"],
            p["status"],
        ])

    print(f"✅ {len(posts)} 件を Google Sheets に書き込みました")


def main():
    # review_input.json 読み込み
    if not os.path.exists(REVIEW_FILE):
        print(f"⚠ {REVIEW_FILE} が見つかりません")
        return

    with open(REVIEW_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    unused = [r for r in data.get("reviews", []) if not r.get("used", False)]
    if not unused:
        print("⚠ 未使用レビューがありません。review_input.json を確認してください")
        return

    print(f"未使用レビュー {len(unused)} 件 → 投稿文を生成します")

    client = Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))
    generated = []

    for review in unused:
        print(f"  生成中: {review.get('author', 'Guest')} ({review.get('source', '')}) ...")
        post = generate_post(client, review)
        generated.append(post)
        review["used"] = True   # 使用済みフラグ

    # Google Sheets に書き込み
    if SPREADSHEET_ID:
        gc = get_sheets_client()
        write_to_sheets(gc, generated)
    else:
        print("⚠ GOOGLE_SPREADSHEET_ID 未設定 → 標準出力に表示します")
        for p in generated:
            print("\n" + "="*60)
            print(p["post_text"])
            print(f"\n📸 写真①: {p['photo1']}")
            print(f"📸 写真②: {p['photo2']}")

    # review_input.json を used フラグ更新して保存
    with open(REVIEW_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"\n✅ 完了: {len(generated)} 件生成")


if __name__ == "__main__":
    main()
