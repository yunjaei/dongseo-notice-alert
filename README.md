# dongseo-notice-alert

동서대학교 공지사항에 새 글이 올라오면 Telegram으로 알림을 보내주는 봇입니다.

## 모니터링 대상

| 카테고리 | 출처 |
|---------|------|
| 📚 학사 | 동서대 공지사항 |
| 📢 공지/행사 | 동서대 공지사항 |
| 💰 장학 | 동서대 공지사항 |
| 💼 취업 | 동서대 공지사항 |
| 📋 모집 | 동서대 공지사항 |
| 🏗️ 입찰 | 동서대 공지사항 |
| 💻 컴공 학과공지 | 컴퓨터공학과 |
| 🖥️ 소프트웨어전공 공지 | 소프트웨어전공(구 소프트웨어공학과) |

## 작동 방식

1. 외부 cron 서비스(cron-job.org)가 **평일 30분마다** GitHub Actions를 트리거
2. 게시판마다 1~2페이지를 읽어 `seen_posts.json`에 저장된 기존 게시글 ID와 비교
3. 새 글이 발견되면 Telegram Bot API로 푸시 알림 전송 (다수 시 자동 분할)
   - 제목의 `<`, `>`, `&`는 글자로 바꿔 보냄 (그대로 보내면 텔레그램이 메시지를 거부함)
   - HTML 형식이 거부되면 일반 글자로 한 번 더 보냄
4. 관심 키워드(장학금, 인턴, 공모전 등)에 해당하는 글은 ⭐ 표시로 강조
5. 전송에 성공한 게시글 ID만 git commit으로 영구 저장 (실패한 글은 다음 실행에서 다시 보냄)
6. 스크래핑이 3회 연속 실패하거나, 같은 글의 전송이 3회 연속 실패하면 Telegram으로 점검 알림 전송

## 설정

### 1. Telegram 봇 생성

1. [@BotFather](https://t.me/BotFather)에서 `/newbot`으로 봇 생성
2. Bot Token 복사
3. 생성된 봇에게 아무 메시지 전송
4. `https://api.telegram.org/bot<토큰>/getUpdates`에서 Chat ID 확인

### 2. GitHub Secrets 등록

```bash
gh secret set TELEGRAM_BOT_TOKEN --body "<봇 토큰>"
gh secret set TELEGRAM_CHAT_ID --body "<채팅 ID>"
```

### 3. 완료

설정 후 cron-job.org에서 평일 30분마다 자동 트리거됩니다. Actions 탭에서 수동 실행도 가능합니다.

## 카테고리 추가

`checker.py`의 `CATEGORIES` 리스트에 항목을 추가하면 됩니다. 새로 추가한 카테고리는 첫 실행 때 기존 글을 등록만 하고 알림을 보내지 않습니다:

```python
{"name": "표시 이름", "base_url": "게시판 기본 URL", "pcode": "페이지 코드", "emoji": "이모지"},
```

## 키워드 강조

`keywords.json`에서 관심 키워드를 수정할 수 있습니다.
키워드가 포함된 새 글은 ⭐ 표시가 붙어 눈에 띄게 알림이 옵니다. 모든 새 글은 빠짐없이 알림됩니다.

## 실제 텔레그램 전송 테스트

Actions 탭 → "동서대 공지사항 체크" → Run workflow에서 `test`를 체크하고 실행하면,
공지 확인 없이 테스트 메시지 3개만 실제 텔레그램으로 보냅니다.

```bash
gh workflow run check-notices.yml -f test=true
```

꺾쇠·앰퍼샌드·따옴표·태그처럼 생긴 글·마크다운 기호·괄호·특수 문자·이모지·80자 경계 등
11종의 기호가 든 제목으로 확인합니다(`checker.py`의 `TEST_TITLES`).

1. 새 글 1개·여러 개 알림이 HTML로 전송되고, 제목이 원래 글자 그대로 보이는지
2. 기호를 바꾸지 않은 HTML은 거부되는지 (예전 실패 원인 재현, 이 메시지는 오지 않음)
3. HTML이 거부될 때 보내는 일반 글자 메시지에서도 제목이 그대로 보이는지

실행 기록 끝에 `[테스트 결과] 모두 통과`가 나오면 정상입니다.

## 로컬 테스트

```bash
pip install -r requirements.txt
python checker.py
```

환경변수 없이 실행하면 알림 내용이 콘솔에 출력됩니다.

## 프로젝트 구조

```
dongseo-notice-alert/
├── .github/workflows/
│   └── check-notices.yml   ← GitHub Actions 자동 실행 설정
├── checker.py              ← 메인 스크립트 (스크래핑 + 알림)
├── keywords.json           ← 관심 키워드 목록
├── seen_posts.json         ← 이미 확인한 게시글 ID 저장
├── fail_count.json         ← 스크래핑·전송 실패 횟수 기록
├── requirements.txt        ← Python 라이브러리 목록
├── .gitignore              ← git에서 제외할 파일 목록
├── CLAUDE.md               ← Claude 작업용 프로젝트 설명
└── README.md               ← 이 파일
```
