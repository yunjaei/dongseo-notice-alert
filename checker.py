import json
import os
import sys
import io
import time
import requests
from bs4 import BeautifulSoup
from datetime import datetime

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

CATEGORIES = [
    {"name": "학사",     "base_url": "https://www.dongseo.ac.kr/kr/",                      "pcode": "MN2000194", "emoji": "\U0001f4da"},
    {"name": "공지/행사", "base_url": "https://www.dongseo.ac.kr/kr/",                      "pcode": "MN2000191", "emoji": "\U0001f4e2"},
    {"name": "장학",     "base_url": "https://www.dongseo.ac.kr/kr/",                      "pcode": "MN2000195", "emoji": "\U0001f4b0"},
    {"name": "취업",     "base_url": "https://www.dongseo.ac.kr/kr/",                      "pcode": "job_plus",  "emoji": "\U0001f4bc"},
    {"name": "모집",     "base_url": "https://www.dongseo.ac.kr/kr/",                      "pcode": "MN2000197", "emoji": "\U0001f4cb"},
    {"name": "입찰",     "base_url": "https://www.dongseo.ac.kr/kr/",                      "pcode": "MN2000196", "emoji": "\U0001f3d7️"},
    {"name": "컴공 학과공지", "base_url": "https://uni.dongseo.ac.kr/computereng/index.php", "pcode": "MN4000017", "emoji": "\U0001f4bb"},
]

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")

SEEN_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "seen_posts.json")


def load_seen():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_seen(seen):
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(seen, f, ensure_ascii=False, indent=2)


def fetch_posts(base_url, pcode):
    url = f"{base_url}?pCode={pcode}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Accept-Language": "ko-KR,ko;q=0.9",
    }

    session = requests.Session()
    session.get(base_url, headers=headers, timeout=10)
    resp = session.get(url, headers=headers, timeout=15)
    resp.raise_for_status()
    resp.encoding = resp.apparent_encoding

    soup = BeautifulSoup(resp.text, "html.parser")
    posts = []
    seen_idx = set()

    for link in soup.find_all("a", href=True):
        href = link["href"]
        if "mode=view" not in href or "idx=" not in href:
            continue

        idx = href.split("idx=")[-1].split("&")[0].split("#")[0]
        if not idx.isdigit() or idx in seen_idx:
            continue
        seen_idx.add(idx)

        for img in link.find_all("img"):
            img.decompose()
        title = link.get_text(strip=True)
        if not title:
            continue

        date_text = ""
        author = ""
        row = link.find_parent("tr")
        if row:
            cells = row.find_all("td")
            if len(cells) >= 4:
                author = cells[-3].get_text(strip=True)
                date_text = cells[-2].get_text(strip=True)

        detail_url = f"{base_url}?pCode={pcode}&mode=view&idx={idx}"
        posts.append({
            "idx": idx,
            "title": title,
            "date": date_text,
            "author": author,
            "url": detail_url,
        })

    return posts


def send_telegram(message):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print(f"[알림 미전송 - 토큰/채팅ID 없음]\n{message}\n")
        return False

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    data = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    resp = requests.post(url, json=data, timeout=10)
    if resp.status_code == 200:
        print("[텔레그램 전송 완료]")
        return True
    print(f"[텔레그램 전송 실패] {resp.status_code}: {resp.text}")
    return False


def format_message(cat, new_posts):
    emoji = cat["emoji"]
    label = cat["name"]

    if len(new_posts) == 1:
        p = new_posts[0]
        return (
            f"{emoji} <b>[동서대 {label}] 새 글</b>\n\n"
            f"\U0001f4cc <b>{p['title'][:80]}</b>\n"
            f"\U0001f4c5 {p['date']}\n"
            f"✍️ {p['author']}\n\n"
            f"\U0001f517 <a href=\"{p['url']}\">바로가기</a>"
        )

    lines = [f"{emoji} <b>[동서대 {label}]</b> 새 글 {len(new_posts)}개\n"]
    for i, p in enumerate(new_posts[:5], 1):
        title = p["title"][:80]
        date_info = f" ({p['date']})" if p["date"] else ""
        lines.append(f"{i}. <a href=\"{p['url']}\">{title}</a>{date_info}")
    if len(new_posts) > 5:
        lines.append(f"\n... 외 {len(new_posts) - 5}개")
    return "\n".join(lines)


def main():
    seen = load_seen()
    new_count = 0
    is_first_run = len(seen) == 0

    for cat in CATEGORIES:
        key = cat["pcode"]
        if key not in seen:
            seen[key] = []

        try:
            posts = fetch_posts(cat["base_url"], cat["pcode"])
        except Exception as e:
            print(f"[오류] {cat['name']} ({key}) 스크래핑 실패: {e}")
            continue

        print(f"[{cat['name']}] {len(posts)}개 게시글 확인")

        new_posts = [p for p in posts if p["idx"] not in seen[key]]

        if is_first_run:
            seen[key] = [p["idx"] for p in posts]
            print(f"  -> 첫 실행: {len(posts)}개 기존 글 등록 (알림 생략)")
        elif new_posts:
            for p in new_posts:
                print(f"  -> 새 글 발견: {p['title']}")
            msg = format_message(cat, new_posts)
            send_telegram(msg)
            for p in new_posts:
                seen[key].append(p["idx"])
            seen[key] = seen[key][-200:]
            new_count += len(new_posts)
        else:
            print(f"  -> 새 글 없음")

        time.sleep(1)

    save_seen(seen)

    if is_first_run:
        print(f"\n첫 실행 완료! 기존 게시글을 등록했습니다. 다음 실행부터 새 글 알림이 전송됩니다.")
    elif new_count == 0:
        print(f"\n새 글 없음 ({datetime.now().strftime('%Y-%m-%d %H:%M')})")
    else:
        print(f"\n새 글 {new_count}개 알림 전송 완료!")


if __name__ == "__main__":
    main()
