# 오늘의 국내 뉴스 (korea-news)

국내 언론사의 최신 뉴스를 카테고리별로 모아 보는 정적 뉴스 사이트입니다.
GitHub Actions가 하루 세 번(한국시간 07·13·19시) RSS를 수집해 `data/news.json`을 갱신하고,
GitHub Pages가 그 파일을 그대로 보여 줍니다.

- 사이트: https://hyejoungbae-stack.github.io/korea-news/
- 데이터: https://hyejoungbae-stack.github.io/korea-news/data/news.json

## 구성

| 경로 | 역할 |
| --- | --- |
| `index.html` | 뉴스 화면 (카테고리 탭, 언론사 필터, 키워드 검색) |
| `scripts/fetch_news.py` | RSS 수집·정리 스크립트 (파이썬 표준 라이브러리만 사용) |
| `data/news.json` | 수집 결과 (사이트가 읽는 데이터) |
| `.github/workflows/update-news.yml` | 하루 3회 자동 실행 + 수동 실행 워크플로 |

## 수집 대상 (검증된 피드)

- 주요뉴스: 연합뉴스 종합, 매일경제 헤드라인, SBS 정치, 조선일보, 경향신문, Google 뉴스 주요뉴스
- 경제: 연합뉴스 경제, 매일경제 경제, 한국경제 경제, SBS 경제, Google 뉴스 비즈니스
- IT·AI: 전자신문 오늘의뉴스·속보, 한국경제 IT, ITWorld Korea, Google 뉴스 기술
- 사회·교육: 연합뉴스 사회, 한국경제 사회, SBS 사회, Google 뉴스 대한민국

## 직접 실행

```bash
python3 scripts/fetch_news.py
```

`data/news.json`이 갱신됩니다. (표준 라이브러리만 사용하므로 별도 설치가 필요 없습니다.)

## 수동으로 새로고침

GitHub 저장소 → **Actions** → **뉴스 자동 수집** → **Run workflow**.

## 데이터 형식

```json
{
  "updated_at_kst": "2026-11-30 14:10 KST",
  "updated_at_iso": "2026-11-30T14:10:03+09:00",
  "total_count": 260,
  "categories": [{"key": "전체", "count": 260}, ...],
  "sources": [{"name": "연합뉴스", "count": 42}, ...],
  "feeds": [{"feed": "연합뉴스", "status": 200, "items": 120, "collected": 120}, ...],
  "articles": [
    {
      "id": 1, "title": "...", "summary": "...", "link": "https://...",
      "publisher": "연합뉴스", "category": "주요뉴스",
      "published_at": "2026-11-30 14:06", "published_iso": "2026-11-30T14:06+09:00", "ts": 1764479164
    }
  ]
}
```

기사 저작권은 각 언론사에 있습니다. 이 사이트는 제목·요약·원문 링크만 모아 보여 줍니다.
