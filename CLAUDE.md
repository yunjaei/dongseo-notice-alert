# dongseo-notice-alert

동서대학교 공지사항 새글 알림 Telegram 봇.

## 구조

- `checker.py` — 메인 스크립트. 공지사항 스크래핑 → 새 글 감지 → Telegram 전송
- `seen_posts.json` — 이미 확인한 게시글 ID 저장 (pcode별). GitHub Actions가 git commit으로 영구 보존
- `fail_count.json` — 카테고리별 스크래핑 연속 실패 횟수. 3회 연속 실패 시 Telegram 점검 알림
  - `send:{pcode}:{idx}` 키는 게시글별 전송 연속 실패 횟수. 3회 연속 실패 시 일반 글자로 점검 알림
- `.github/workflows/check-notices.yml` — 외부 cron-job.org에서 workflow_dispatch로 트리거 (평일 30분 간격)

## 모니터링 대상

동서대 공지사항 6개 카테고리(학사, 공지/행사, 장학, 취업, 모집, 입찰) + 컴퓨터공학과 학과공지 + 소프트웨어전공(구 소프트웨어공학과) 공지사항.
`CATEGORIES` 리스트에 `base_url`, `pcode`, `name`, `emoji`를 추가하면 카테고리 확장 가능.

## 핵심 로직

- 첫 실행 시 기존 게시글 등록만 하고 알림 생략 (is_first_run 분기)
- 새로 추가된 카테고리(seen_posts.json에 pcode 없음)도 같은 방식으로 등록만 함 (is_new_category 분기)
- 게시글 고유 식별: `idx` 파라미터 (게시글 번호)
- 게시판마다 `PAGES`(2)페이지까지 읽음(`fetch_all_posts`, 페이지 인자 `pg`). 고정 공지는 페이지마다 반복되므로 idx로 중복 제거
- 상태 저장: pcode를 key로 idx 목록 저장, 최근 200개만 유지하되 지금 게시판에 보이는 글은 남김(잘리면 다시 알림이 가므로)
- `PAGES`를 늘릴 때는 늘어난 페이지의 글을 seen에 먼저 등록해야 옛 글 알림이 몰리지 않음
- 메시지는 HTML 형식: 게시판 글자는 `esc()`(html.escape)로 바꾼 뒤 넣음. 80자 자르기는 바꾸기 전에 함. 링크 주소는 `&`를 그대로 둠(`link_url`)
- 전송: HTML이 거부되면 `to_plain_text()`로 일반 글자로 재전송. 둘 다 실패한 글은 seen에 기록하지 않아 다음 실행에서 다시 보냄
- 로컬 테스트(토큰 없음)에서는 화면 출력만 하고 보낸 것으로 침
- Windows 콘솔 인코딩: sys.stdout을 UTF-8로 래핑 (cp949 이모지 깨짐 방지)

## 환경변수

- `TELEGRAM_BOT_TOKEN` — Telegram 봇 토큰
- `TELEGRAM_CHAT_ID` — 알림 받을 채팅 ID

## 실제 텔레그램 테스트

`gh workflow run check-notices.yml -f test=true` → `checker.py --test`(`run_send_test`). seen은 건드리지 않고 커밋 단계도 건너뜀.

## 로컬 테스트

```
pip install -r requirements.txt
python checker.py
```

환경변수 없이 실행하면 알림 내용이 콘솔에만 출력됨.
