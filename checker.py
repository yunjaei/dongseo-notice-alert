import html
import json
import os
import re
import sys
import io
import time
import requests
from bs4 import BeautifulSoup
from datetime import datetime

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

CATEGORIES = [
    {"name": "학사",       "base_url": "https://www.dongseo.ac.kr/kr/",                      "pcode": "MN2000194", "emoji": "\U0001f4da"},
    {"name": "공지/행사",   "base_url": "https://www.dongseo.ac.kr/kr/",                      "pcode": "MN2000191", "emoji": "\U0001f4e2"},
    {"name": "장학",       "base_url": "https://www.dongseo.ac.kr/kr/",                      "pcode": "MN2000195", "emoji": "\U0001f4b0"},
    {"name": "취업",       "base_url": "https://www.dongseo.ac.kr/kr/",                      "pcode": "job_plus",  "emoji": "\U0001f4bc"},
    {"name": "모집",       "base_url": "https://www.dongseo.ac.kr/kr/",                      "pcode": "MN2000197", "emoji": "\U0001f4cb"},
    {"name": "입찰",       "base_url": "https://www.dongseo.ac.kr/kr/",                      "pcode": "MN2000196", "emoji": "\U0001f3d7️"},
    {"name": "컴공 학과공지", "base_url": "https://uni.dongseo.ac.kr/computereng/index.php",    "pcode": "MN4000017", "emoji": "\U0001f4bb"},
    {"name": "소프트웨어전공 공지", "base_url": "https://uni.dongseo.ac.kr/sw/index.php",       "pcode": "MN1000013", "emoji": "\U0001f5a5️"},
]

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SEEN_FILE = os.path.join(BASE_DIR, "seen_posts.json")
FAIL_COUNT_FILE = os.path.join(BASE_DIR, "fail_count.json")
KEYWORDS_FILE = os.path.join(BASE_DIR, "keywords.json")


def load_keywords():
    if os.path.exists(KEYWORDS_FILE):
        with open(KEYWORDS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def load_seen():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_seen(seen):
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(seen, f, ensure_ascii=False, indent=2)


def load_fail_count():
    if os.path.exists(FAIL_COUNT_FILE):
        with open(FAIL_COUNT_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_fail_count(counts):
    with open(FAIL_COUNT_FILE, "w", encoding="utf-8") as f:
        json.dump(counts, f, ensure_ascii=False, indent=2)


PAGES = 2  # 게시판마다 읽을 페이지 수


def fetch_all_posts(base_url, pcode):
    """1~PAGES 페이지를 읽어 합침. 고정 공지는 페이지마다 반복되므로 번호로 중복을 뺌"""
    posts, seen_idx = [], set()
    for page in range(1, PAGES + 1):
        for p in fetch_posts(base_url, pcode, page):
            if p["idx"] not in seen_idx:
                seen_idx.add(p["idx"])
                posts.append(p)
    return posts


def fetch_posts(base_url, pcode, page=1):
    url = f"{base_url}?pCode={pcode}" + (f"&pg={page}" if page > 1 else "")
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

    rows = soup.select("table tr")
    for row in rows:
        link = row.select_one("a[href*='mode=view'][href*='idx=']")
        if not link:
            continue

        href = link["href"]
        idx = href.split("idx=")[-1].split("&")[0].split("#")[0]
        if not idx.isdigit() or idx in seen_idx:
            continue

        cells = row.select("td")
        if len(cells) < 3:
            continue

        seen_idx.add(idx)

        for img in link.find_all("img"):
            img.decompose()
        title = link.get_text(strip=True)
        if not title:
            continue

        date_text = ""
        author = ""
        if len(cells) >= 4:
            author = cells[-3].get_text(strip=True)
            date_text = cells[-2].get_text(strip=True)
        # 학과 게시판은 작성자 칸이 없어 cells[-3]이 제목 칸이므로 작성자를 비움
        if author == title:
            author = ""

        detail_url = f"{base_url}?pCode={pcode}&mode=view&idx={idx}"
        posts.append({
            "idx": idx,
            "title": title,
            "date": date_text,
            "author": author,
            "url": detail_url,
        })

    return posts


def matches_keywords(title, keywords):
    title_lower = title.lower()
    return [kw for kw in keywords if kw in title_lower]


def to_plain_text(message):
    """HTML 메시지를 일반 글자로 바꿈. 링크는 '글자 (주소)' 모양으로 남김"""
    text = re.sub(r'<a href="([^"]*)">(.*?)</a>', r"\2 (\1)", message, flags=re.S)
    text = re.sub(r"</?b>", "", text)
    return html.unescape(text)


def post_telegram(text, parse_mode):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    data = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "disable_web_page_preview": True,
    }
    if parse_mode:
        data["parse_mode"] = parse_mode
    try:
        resp = requests.post(url, json=data, timeout=10)
    except requests.RequestException as e:
        print(f"[텔레그램 전송 실패] 네트워크 오류: {e}")
        return False
    if resp.status_code == 200:
        return True
    print(f"[텔레그램 전송 실패] {resp.status_code}: {resp.text}")
    return False


def send_telegram(message):
    """HTML로 보내고, 거부되면 일반 글자로 한 번 더 보냄. 둘 다 실패하면 False"""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        # 로컬 테스트: 보내지 않고 화면에만 출력하며, 보낸 것으로 침
        print(f"[알림 미전송 - 토큰/채팅ID 없음]\n{message}\n")
        return True

    if post_telegram(message, "HTML"):
        print("[텔레그램 전송 완료]")
        return True
    if post_telegram(to_plain_text(message), None):
        print("[텔레그램 전송 완료 - 일반 글자로 다시 보냄]")
        return True
    return False


def esc(text):
    """게시판 글자를 텔레그램 HTML 메시지에 넣을 수 있게 바꿈 (<, >, & → &lt; &gt; &amp;)"""
    return html.escape(text, quote=False)


def link_url(url):
    """링크 주소는 &를 그대로 둠 (그대로 둔 주소로 정상 전송된 기록이 있음). 따옴표·꺾쇠만 막음"""
    return url.replace('"', "%22").replace("<", "%3C").replace(">", "%3E")


def format_messages(cat, new_posts, keywords):
    """(메시지, 그 메시지에 담긴 글 목록) 쌍의 목록을 돌려줌"""
    emoji = cat["emoji"]
    label = esc(cat["name"])

    if len(new_posts) == 1:
        p = new_posts[0]
        matched = matches_keywords(p["title"], keywords)
        star = "⭐ " if matched else ""
        kw_tag = f"\n\U0001f3af 키워드: {esc(', '.join(matched))}" if matched else ""
        author_line = f"\n✍️ {esc(p['author'])}" if p["author"] else ""
        # 80자로 먼저 자른 뒤 바꿔야 &lt; 같은 표시가 중간에 잘리지 않음
        return [(
            f"{emoji} <b>[동서대 {label}] 새 글</b>\n\n"
            f"{star}\U0001f4cc <b>{esc(p['title'][:80])}</b>\n"
            f"\U0001f4c5 {esc(p['date'])}{author_line}{kw_tag}\n\n"
            f"\U0001f517 <a href=\"{link_url(p['url'])}\">바로가기</a>",
            [p],
        )]

    messages = []
    header = f"{emoji} <b>[동서대 {label}]</b> 새 글 {len(new_posts)}개\n"
    lines = [header]
    batch = []
    for i, p in enumerate(new_posts, 1):
        title = esc(p["title"][:80])
        matched = matches_keywords(p["title"], keywords)
        star = "⭐ " if matched else ""
        date_info = f" ({esc(p['date'])})" if p["date"] else ""
        line = f"{i}. {star}<a href=\"{link_url(p['url'])}\">{title}</a>{date_info}"
        candidate = "\n".join(lines + [line])
        if len(candidate) > 4000:
            messages.append(("\n".join(lines), batch))
            lines = [f"{emoji} <b>[동서대 {label}]</b> 계속...\n", line]
            batch = [p]
        else:
            lines.append(line)
            batch.append(p)
    if batch:
        messages.append(("\n".join(lines), batch))
    return messages


def warn_send_failure(cat, p):
    """같은 글이 3회 연속 전송 실패하면 점검 알림. 같은 문제를 피하려고 일반 글자로 보냄"""
    text = (
        f"⚠️ [봇 점검 필요]\n\n"
        f"{cat['emoji']} {cat['name']} 새 글 알림이 3회 연속 전송에 실패했습니다.\n"
        f"Actions 실행 기록의 '[텔레그램 전송 실패]' 줄을 확인해 주세요.\n\n"
        f"제목: {p['title']}\n"
        f"링크: {p['url']}"
    )
    if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
        post_telegram(text, None)
    else:
        print(f"[알림 미전송 - 토큰/채팅ID 없음]\n{text}\n")


def main():
    seen = load_seen()
    fail_counts = load_fail_count()
    keywords = load_keywords()
    new_count = 0
    is_first_run = len(seen) == 0

    print(f"관심 키워드: {', '.join(keywords)}" if keywords else "관심 키워드: 없음")

    for cat in CATEGORIES:
        key = cat["pcode"]
        # 새로 추가된 카테고리는 기존 글을 등록만 하고 알림을 보내지 않음
        is_new_category = key not in seen
        if is_new_category:
            seen[key] = []

        try:
            posts = fetch_all_posts(cat["base_url"], cat["pcode"])
            if key in fail_counts:
                del fail_counts[key]
        except Exception as e:
            print(f"[오류] {cat['name']} ({key}) 스크래핑 실패: {e}")
            fail_counts[key] = fail_counts.get(key, 0) + 1
            if fail_counts[key] == 3:
                send_telegram(
                    f"⚠️ <b>[봇 점검 필요]</b>\n\n"
                    f"{cat['emoji']} {cat['name']} 카테고리 스크래핑이 3회 연속 실패했습니다.\n"
                    f"사이트 구조 변경 또는 서버 문제일 수 있습니다.\n\n"
                    f"오류: {esc(str(e))}"
                )
            continue

        print(f"[{cat['name']}] {len(posts)}개 게시글 확인")

        new_posts = [p for p in posts if p["idx"] not in seen[key]]

        if is_first_run or is_new_category:
            seen[key] = [p["idx"] for p in posts]
            print(f"  -> 첫 실행: {len(posts)}개 기존 글 등록 (알림 생략)")
        elif new_posts:
            for p in new_posts:
                matched = matches_keywords(p["title"], keywords)
                tag = f" [키워드: {', '.join(matched)}]" if matched else ""
                print(f"  -> 새 글 발견: {p['title']}{tag}")
            failed_idx = set()
            for msg, batch in format_messages(cat, new_posts, keywords):
                if send_telegram(msg):
                    # 보낸 글만 확인함으로 기록. 실패한 글은 다음 실행에서 다시 보냄
                    for p in batch:
                        seen[key].append(p["idx"])
                    new_count += len(batch)
                else:
                    for p in batch:
                        failed_idx.add(p["idx"])
                        fkey = f"send:{key}:{p['idx']}"
                        fail_counts[fkey] = fail_counts.get(fkey, 0) + 1
                        if fail_counts[fkey] == 3:
                            warn_send_failure(cat, p)
                time.sleep(0.5)
            # 최근 200개만 남기되, 지금 게시판에 보이는 글(고정 공지 등)은 지우지 않음.
            # 지우면 다음 실행에서 새 글로 보고 다시 알림을 보냄
            visible = {p["idx"] for p in posts}
            seen[key] = [i for i in seen[key][:-200] if i in visible] + seen[key][-200:]
            # 이번에 실패하지 않은 글의 전송 실패 횟수는 지움
            for fkey in [k for k in fail_counts if k.startswith(f"send:{key}:")]:
                if fkey.split(":", 2)[2] not in failed_idx:
                    del fail_counts[fkey]
        else:
            print(f"  -> 새 글 없음")

        time.sleep(1)

    save_seen(seen)
    save_fail_count(fail_counts)

    if is_first_run:
        print(f"\n첫 실행 완료! 기존 게시글을 등록했습니다. 다음 실행부터 새 글 알림이 전송됩니다.")
    elif new_count == 0:
        print(f"\n새 글 없음 ({datetime.now().strftime('%Y-%m-%d %H:%M')})")
    else:
        print(f"\n새 글 {new_count}개 알림 전송 완료!")


def run_send_test():
    """실제 텔레그램으로 테스트 메시지 2개를 보내 전송 방식을 확인. seen 기록은 건드리지 않음.
    Actions에서 test 입력을 켜고 실행하면 이 함수가 돎"""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("[테스트] 토큰/채팅ID가 없어 테스트할 수 없음")
        return False
    sample = {
        "idx": "0",
        "title": "[테스트] <2026 특수 기호 확인> Life & Career 세미나 (실제 공지 아님)",
        "date": datetime.now().strftime("%Y-%m-%d"),
        "author": "알림 봇",
        "url": "https://www.dongseo.ac.kr/kr/?pCode=MN2000194&mode=view&idx=0",
    }
    cat = {"name": "전송 테스트", "emoji": "\U0001f9ea"}
    results = []

    # 1) 특수 기호를 바꾼 HTML 메시지가 첫 시도에 전송되는가 (개선 ①)
    msg, _ = format_messages(cat, [sample], [])[0]
    ok1 = post_telegram(msg, "HTML")
    print(f"[테스트 1] 특수 기호를 바꾼 HTML 전송: {'성공' if ok1 else '실패'}")
    results.append(ok1)
    time.sleep(1)

    # 2) 바꾸지 않은 '<'가 든 HTML은 거부되고 (실패 원인 재현), 일반 글자 재전송은 성공하는가 (개선 ③)
    raw = (
        f"\U0001f9ea <b>[동서대 전송 테스트] 일반 글자 재전송 확인</b>\n\n"
        f"\U0001f4cc <b>{sample['title']}</b>\n"
        f"\U0001f517 <a href=\"{sample['url']}\">바로가기</a>"
    )
    rejected = not post_telegram(raw, "HTML")
    print(f"[테스트 2-가] 바꾸지 않은 '<' HTML 거부됨: {'예' if rejected else '아니오'}")
    results.append(rejected)
    time.sleep(1)
    ok2 = post_telegram(to_plain_text(raw), None)
    print(f"[테스트 2-나] 일반 글자 재전송: {'성공' if ok2 else '실패'}")
    results.append(ok2)

    passed = all(results)
    print(f"\n[테스트 결과] {'모두 통과' if passed else '실패 있음'}")
    return passed


if __name__ == "__main__":
    if "--test" in sys.argv:
        sys.exit(0 if run_send_test() else 1)
    main()
