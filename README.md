# 오늘 뉴스 (korea-news)

국내 언론사의 최신 뉴스를 **AI 뉴스**와 **일반뉴스**로 나눠 보는 정적 뉴스 사이트입니다.
상단의 알약형 토글로 두 화면을 오가며 보고, 처음 열면 **AI 뉴스**가 기본으로 열립니다.
일반뉴스에서는 카테고리 탭·언론사 필터·키워드 검색을 쓰고, 화면 제목은 **오늘 뉴스**입니다.
`scripts/fetch_news.py`가 RSS를 모아 `data/news.json`을 만들고, GitHub Pages가
그 파일을 그대로 보여 줍니다.

- 사이트: https://hyejoungbae-stack.github.io/korea-news/
- 데이터: https://hyejoungbae-stack.github.io/korea-news/data/news.json

## 브랜치

| 브랜치 | 역할 |
| --- | --- |
| `main` | 원본(사이트 코드·수집 스크립트·데이터) |
| `gh-pages` | GitHub Pages가 실제로 내보내는 사본. 갱신할 때 `main` 내용을 그대로 밀어 넣습니다. |

## 구성

| 경로 | 역할 |
| --- | --- |
| `index.html` | 뉴스 화면 (AI 뉴스/일반뉴스 토글, 카테고리 탭, 언론사 필터, 키워드 검색) |
| `scripts/fetch_news.py` | RSS 수집·정리 스크립트 (파이썬 표준 라이브러리만 사용) |
| `data/news.json` | 수집 결과 (사이트가 읽는 데이터) |
| `.github/workflows/update-news.yml` | 하루 3회 자동 실행 + 수동 실행 워크플로 |

## 수집 대상 (검증된 피드)

- 주요뉴스: 연합뉴스 종합, 매일경제 헤드라인, SBS 정치, 조선일보, 경향신문, Google 뉴스 주요뉴스
- 경제: 연합뉴스 경제, 매일경제 경제, 한국경제 경제, SBS 경제, Google 뉴스 비즈니스
- IT·AI: 전자신문 오늘의뉴스·속보, 한국경제 IT, ITWorld Korea, Google 뉴스 기술
- 사회·교육: 연합뉴스 사회, 한국경제 사회, SBS 사회, Google 뉴스 대한민국
- AI 뉴스: Google 뉴스 검색 피드 3종(인공지능 / 생성형 AI·챗GPT·LLM·에이전트 / 오픈AI·엔비디아·AI반도체·NPU, 최근 3일), AI타임스

## AI 뉴스 / 일반뉴스 구분

- `fetch_news.py`가 각 기사에 `is_ai`를 붙입니다. 제목에 AI 관련 표현(AI·인공지능·생성형·LLM·챗GPT·
  오픈AI·클로드·제미나이·에이전트·머신러닝·딥러닝·NPU·AI반도체·피지컬AI 등)이 있거나 AI 전문 매체
  기사이면 `category`가 `AI`가 되고, 그 외(통신·게임·가전 등 일반 IT 포함)는 원래 카테고리에 남습니다.
- AI 카테고리는 최대 60건, 언론사당 10건까지 최신순으로 담습니다. 일반 카테고리는 각 65건입니다.
- 화면은 `category == "AI"`(또는 `is_ai`)인 기사만 'AI 뉴스'에, 나머지를 '일반뉴스'에 보여 줍니다.
  선택한 화면은 주소(`#ai`·`#general`)와 브라우저 저장소(`korea-news-mode-v2`)에 남아 다음 방문에도 유지됩니다.
  주소 해시도 저장된 선택도 없으면 **AI 뉴스**가 기본으로 열립니다.
- 화면은 `data/news.json`을 **캐시를 건너뛰고**(`?t=…` + `cache: "no-store"`) 받아 옵니다. 휴대폰이 옛 JSON을
  물려주어 AI 기사가 0건으로 보이던 문제를 막기 위해서입니다. `is_ai`가 없는 예전 JSON이 와도 제목의 AI 표현으로
  판별해 'AI 뉴스'를 채우는 예비 판별(`AI_TITLE_RE`)이 들어 있습니다.
- `index.html`을 바꿀 때는 같은 커밋에서 `gh-pages`까지 함께 밀어, 새 화면과 데이터가 서로 어긋나지 않게 합니다.

## 직접 갱신

```bash
python3 scripts/fetch_news.py
git add data/news.json && git commit -m "뉴스 갱신" && git push origin main
git push origin main:gh-pages --force
```

표준 라이브러리만 사용하므로 별도 설치가 필요 없습니다.

## 자동 갱신

`.github/workflows/update-news.yml`이 저장소에 있으면 매일 한국시간 07·13·19시에
자동으로 수집해 커밋합니다. 지금 바로 실행하려면 **Actions** → **뉴스 자동 수집** →
**Run workflow**.

## 데이터 형식

```json
{
  "updated_at_kst": "2026-11-30 14:15 KST",
  "updated_at_iso": "2026-11-30T14:15:03+09:00",
  "total_count": 260,
  "categories": [{"key": "전체", "count": 260}],
  "sources": [{"name": "연합뉴스", "count": 42}],
  "feeds": [{"feed": "연합뉴스", "status": 200, "items": 120, "collected": 120}],
  "articles": [
    {
      "id": 1, "title": "...", "summary": "...", "link": "https://...",
      "publisher": "연합뉴스", "category": "주요뉴스", "topic": "주요뉴스", "is_ai": false, "rank": 0,
      "published_at": "2026-11-30 14:06", "published_iso": "2026-11-30T14:06+09:00", "ts": 1764479164
    }
  ]
}
```

기사 저작권은 각 언론사에 있습니다. 이 사이트는 제목·요약·원문 링크만 모아 보여 줍니다.
