# Dsu Notice Alert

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

## 작동 방식

1. GitHub Actions가 **10분마다** 각 카테고리 페이지를 확인
2. `seen_posts.json`에 저장된 기존 게시글 ID와 비교
3. 새 글이 발견되면 Telegram Bot API로 푸시 알림 전송
4. 확인한 게시글 ID를 git commit으로 영구 저장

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

설정 후 자동으로 10분마다 실행됩니다. Actions 탭에서 수동 실행도 가능합니다.

## 카테고리 추가

`checker.py`의 `CATEGORIES` 리스트에 항목을 추가하면 됩니다:

```python
{"name": "표시 이름", "base_url": "게시판 기본 URL", "pcode": "페이지 코드", "emoji": "이모지"},
```

## 로컬 테스트

```bash
pip install -r requirements.txt
python checker.py
```

환경변수 없이 실행하면 알림 내용이 콘솔에 출력됩니다.
