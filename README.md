# unse-bot

unsin.co.kr 운세를 카드뉴스로 만들어 인스타그램 @unse_official 에 매일 자동 게시합니다.
GitHub Actions에서 돌아가므로 PC가 꺼져 있어도 동작하며, 모든 구성요소가 무료입니다.

| 시각 (KST) | 내용 | 카드 |
|---|---|---|
| 07:00 | 오늘의 운세 날씨 | 표지 + 날씨별 띠 3개씩 4장 = 5장 |
| 07:00 직후 | 오늘의 운세 릴스 (2026-12-21 에 뺐다가 12-31 에 되살림) | 훅(운 좋은 띠 TOP 3) → 3·2·1위 → 조심할 띠 → 나머지 띠 → 피드 유도, 약 30초 |
| 17:30 | 내일은 이렇게 해보세요 – 띠별 대인운·처세 (2026-12-21 에 끝냈다가 12-23 에 되살림) | 표지 + 띠 2개씩 6장 = 7장 |
| (12:00) | 연애 카드뉴스는 2026-12-23 을 끝으로 자동 게시에서 뺌 (Actions 에서 slot=love 를 고르면 수동 게시) | 표지 + 속장 4~6장 |
| 일요일 21:00 | 다음 주 운세 날씨 + 달력 | 2장 |

07:00 운세 릴스는 아침 카드와 같은 실행에서 함께 게시됩니다 (릴스가 비팔로워 유입 통로라서 되살림. 릴스만 다시 올리려면 Actions 에서 slot=reel).
08:30 꿈해몽 릴스는 2026-12-18 에 뺐습니다 (dream_reel.py 는 남겨 둠, 예약만 삭제).

## 구조
- `fortune.py` 운세 페이지 수집·파싱
- `render.py` 카드 이미지 생성 (1080×1350)
- `hook.py` 띠 순위 매기기 (운세 날씨·주간 달력·릴스 훅 공통). 띠 총평 문장의 어조(data/summary_tone.json, 문장 1,203개에 2~-2)를 먼저 보고, 같으면 좋은 말·나쁜 말 점수로 가림. 2027-01-01 운세부터 적용
- `reel.py` 릴스 영상 생성 (1080×1920, ffmpeg)
- `dream.py` 꿈해몽 데이터 수집(`python dream.py fetch` → data/dreams.json)·길몽/흉몽/태몽 분류·꿈 선택 (게시한 꿈은 posted/ 기록으로 제외)
- `dream_reel.py` 꿈해몽 릴스 생성 (지금은 게시하지 않음)
- `share_card.py` 연애 카드뉴스 생성 (표지·속장). 편성과 내용은 `share_reel.py`, 문장은 data/ 의 tests·love_tarot·love_pair·love_sign·zodiac JSON
- `bgm.py` 릴스 배경음 합성 (코드로 생성, 저작권 없음)
- `config.py` 게시 슬롯·캡션
- `main.py` 카드 생성 실행
- `publish.py` Instagram Graph API 캐러셀 게시
- `.github/workflows/post.yml` 하루 2회 예약 실행

## 필요한 Secrets (Settings → Secrets and variables → Actions)
| 이름 | 내용 |
|---|---|
| `IG_ACCESS_TOKEN` | 비즈니스 설정 → 시스템 사용자에서 발급한 토큰 (만료 없음) |
| `IG_USER_ID` | (선택) 비워 두면 토큰으로 @unse_official 계정 ID를 자동으로 찾습니다 |

## 테스트
Actions → "운세 카드 게시" → Run workflow
- `publish` 끄고 실행하면 카드만 만들어 Artifacts로 받아볼 수 있습니다.
- `publish` 켜면 즉시 인스타그램에 게시합니다.

## 로컬 실행
```bash
pip install -r requirements.txt
python main.py morning --date 2026-11-19
python reel.py --date 2026-11-19      # 릴스 (ffmpeg 필요)
```

릴스만 따로 시험하려면 Actions → Run workflow 에서 slot을 `reel`로 고르세요.
릴스가 실패해도 카드뉴스는 게시되고, 08:10 백업 실행이 릴스만 다시 시도합니다.
폰트(Noto Sans/Serif KR, OFL)는 `fonts/`에 두거나 워크플로처럼 Google Fonts에서 받습니다.
