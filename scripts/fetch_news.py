#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""국내 한국어 뉴스 RSS 수집기.

- 국내 언론사 공식 RSS + Google 뉴스 한국어판 RSS에서 기사를 모읍니다.
- 카테고리(주요뉴스 / 경제 / IT·AI / 사회·교육 / AI)별로 분류하고 중복을 제거한 뒤
  최신순으로 정렬해 data/news.json 으로 저장합니다.
- AI 전용 피드와 AI 키워드 판별을 함께 써서 AI 관련 기사는 'AI' 카테고리로 모읍니다.
  화면의 '일반뉴스 ↔ 최신 AI뉴스' 토글이 이 구분을 그대로 사용합니다.
- 외부 패키지 없이 파이썬 표준 라이브러리만 사용합니다 (GitHub Actions에서 바로 실행).
"""

from __future__ import annotations

import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

try:  # 표준 tzdata가 없는 환경을 위한 대비
    from zoneinfo import ZoneInfo

    KST = ZoneInfo("Asia/Seoul")
except Exception:  # pragma: no cover
    KST = timezone(timedelta(hours=9))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PATH = os.path.join(ROOT, "data", "news.json")

MAX_PER_CATEGORY = 65      # 일반 카테고리당 최대 기사 수 (주요뉴스/경제/IT·AI/사회·교육)
MAX_AI = 60                # AI 카테고리 최대 기사 수
MAX_PER_PUBLISHER = 14     # 카테고리 안에서 한 언론사가 차지할 수 있는 최대 기사 수
MAX_PER_PUBLISHER_AI = 10  # AI 카테고리에서 한 언론사 최대 기사 수
MAX_TOTAL = 325            # 전체 최대 기사 수
MIN_ARTICLES = 20          # 이보다 적으면 수집 실패로 간주하고 기존 파일을 유지

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
# 한국경제 등 일부 사이트는 브라우저 UA를 막고 단순 클라이언트 UA는 허용한다.
FALLBACK_USER_AGENTS = ["curl/8.5.0"]

CATEGORIES = ["주요뉴스", "경제", "IT·AI", "사회·교육"]
AI_CATEGORY = "AI"
CATEGORIES_ALL = CATEGORIES + [AI_CATEGORY]

# (표시 이름, RSS 주소, 카테고리, Google 뉴스 여부)
FEEDS = [
    # 주요뉴스 -------------------------------------------------------------
    ("연합뉴스", "https://www.yna.co.kr/rss/news.xml", "주요뉴스", False),
    ("매일경제", "https://www.mk.co.kr/rss/30000001/", "주요뉴스", False),
    ("SBS 뉴스", "https://news.sbs.co.kr/news/SectionRssFeed.do?sectionId=01&plink=RSSREADER", "주요뉴스", False),
    ("조선일보", "https://www.chosun.com/arc/outboundfeeds/rss/?outputType=xml", "주요뉴스", False),
    ("경향신문", "https://www.khan.co.kr/rss/rssdata/total_news.xml", "주요뉴스", False),
    ("Google 뉴스", "https://news.google.com/rss?hl=ko&gl=KR&ceid=KR:ko", "주요뉴스", True),
    # 경제 ---------------------------------------------------------------
    ("연합뉴스", "https://www.yna.co.kr/rss/economy.xml", "경제", False),
    ("매일경제", "https://www.mk.co.kr/rss/30100041/", "경제", False),
    ("한국경제", "https://www.hankyung.com/feed/economy", "경제", False),
    ("SBS 뉴스", "https://news.sbs.co.kr/news/SectionRssFeed.do?sectionId=02&plink=RSSREADER", "경제", False),
    ("Google 뉴스", "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=ko&gl=KR&ceid=KR:ko", "경제", True),
    # IT·AI --------------------------------------------------------------
    ("전자신문", "https://rss.etnews.com/Section901.xml", "IT·AI", False),
    ("전자신문", "https://rss.etnews.com/Section902.xml", "IT·AI", False),
    ("한국경제", "https://www.hankyung.com/feed/it", "IT·AI", False),
    ("ITWorld Korea", "https://www.itworld.co.kr/rss", "IT·AI", False),
    ("Google 뉴스", "https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=ko&gl=KR&ceid=KR:ko", "IT·AI", True),
    # 사회·교육 -----------------------------------------------------------
    ("연합뉴스", "https://www.yna.co.kr/rss/society.xml", "사회·교육", False),
    ("한국경제", "https://www.hankyung.com/feed/society", "사회·교육", False),
    ("SBS 뉴스", "https://news.sbs.co.kr/news/SectionRssFeed.do?sectionId=03&plink=RSSREADER", "사회·교육", False),
    ("Google 뉴스", "https://news.google.com/rss/headlines/section/topic/NATION?hl=ko&gl=KR&ceid=KR:ko", "사회·교육", True),
    # AI 전용 -------------------------------------------------------------
    # 화면의 '최신 AI뉴스' 토글용. 키워드 검색 피드는 최근 3일 기사만 받는다.
    (
        "Google 뉴스",
        "https://news.google.com/rss/search?q=%EC%9D%B8%EA%B3%B5%EC%A7%80%EB%8A%A5+when%3A3d&hl=ko&gl=KR&ceid=KR:ko",
        "AI",
        True,
    ),
    (
        "Google 뉴스",
        "https://news.google.com/rss/search?q=%22%EC%83%9D%EC%84%B1%ED%98%95+AI%22+OR+%EC%B1%97GPT+OR+LLM+OR+%EC%97%90%EC%9D%B4%EC%A0%84%ED%8A%B8+when%3A3d&hl=ko&gl=KR&ceid=KR:ko",
        "AI",
        True,
    ),
    (
        "Google 뉴스",
        "https://news.google.com/rss/search?q=%EC%98%A4%ED%94%88AI+OR+%EC%97%94%EB%B9%84%EB%94%94%EC%95%84+OR+AI%EB%B0%98%EB%8F%84%EC%B2%B4+OR+NPU+when%3A3d&hl=ko&gl=KR&ceid=KR:ko",
        "AI",
        True,
    ),
    ("AI타임스", "https://www.aitimes.com/rss/allArticle.xml", "AI", False),
]

TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")
HANGUL_RE = re.compile(r"[가-힣]")
TITLE_NOISE_RE = re.compile(r"^\[[^\]]{1,12}\]\s*")  # 맨 앞 [속보], [단독] 등

# 뉴스 목록에 어울리지 않는 알림성·연예성 항목
SKIP_TITLE_RE = re.compile(
    r"^\[(포토|화보|부고|인사|동정|게시판|일지|만화|영상|포토뉴스|전국 주요 신문 톱뉴스|오늘의 운세|날씨)\]"
)
SKIP_TITLE_PARTS = ("[OSEN=", "[O! STAR", "[Oh!쎈", "[스타in", "[MK포토]", "[포토뉴스]")
# 해외·연예·스포츠 섹션 링크는 제외한다 (국내 뉴스만)
SKIP_LINK_PARTS = (
    "chosun.com/sports/",
    "chosun.com/entertainments/",
    "mk.co.kr/news/world/",
    "/news/world/",
    "/sports/",
)


# ── AI 기사 판별 ────────────────────────────────────────────────────────
# 화면의 '최신 AI뉴스' 토글은 이 판별 결과(category == "AI")를 그대로 쓴다.
# 통신·게임·가전 같은 일반 IT 기사는 여기에 걸리지 않아 일반뉴스로 남는다.
AI_KEYWORDS_KO = (
    "인공지능", "생성형", "생성AI", "생성 AI", "초거대", "거대언어모델", "언어모델",
    "머신러닝", "딥러닝", "에이전트", "피지컬AI", "피지컬 AI", "AI반도체", "AI 반도체",
    "온디바이스", "멀티모달", "파운데이션 모델", "AI모델", "AI 모델",
    "AI전환", "AI 전환", "AI팩토리", "AI 팩토리", "AI데이터센터", "AI 데이터센터",
    "AI인재", "AI 인재", "AI윤리", "AI 윤리", "AI규제", "AI 규제", "AI기본법", "AI 기본법",
    "오픈AI", "챗GPT", "코파일럿", "제미나이", "퍼플렉시티", "미드저니",
    "딥시크", "앤트로픽", "허깅페이스", "스테이블디퓨전", "추론모델",
)
AI_KEYWORDS_EN = (
    r"AI", r"AGI", r"LLMs?", r"sLLM", r"ChatGPT", r"GPT-?[0-9]", r"OpenAI", r"Claude",
    r"Gemini", r"Copilot", r"Perplexity", r"Anthropic", r"Midjourney", r"Hugging\s?Face",
    r"Machine\s?Learning", r"Deep\s?Learning", r"NPU", r"TPU", r"Multimodal", r"GenAI",
    r"Agentic", r"RAG", r"Llama",
)
AI_RE = re.compile(
    "|".join(
        [re.escape(k) for k in AI_KEYWORDS_KO]
        + [r"(?<![A-Za-z0-9])" + k + r"(?![A-Za-z0-9])" for k in AI_KEYWORDS_EN]
    )
)


# AI 전문 매체는 기사 전체를 AI 뉴스로 본다.
AI_DEDICATED_SOURCES = ("AI타임스",)


def is_ai_article(art: dict) -> bool:
    """제목에 AI 관련 표현이 있으면 AI 기사로 본다.

    요약까지 보면 사진 설명 등에 스쳐 나온 'AI' 때문에 일반 기사가 AI 뉴스로
    끌려오므로 제목만 판단한다.
    """
    return bool(AI_RE.search(art["title"]))


def log(msg: str) -> None:
    print(msg, flush=True)


def fetch(url: str, retries: int = 2) -> bytes:
    last = None
    for attempt in range(retries + 1):
        for ua in [USER_AGENT] + FALLBACK_USER_AGENTS:
            try:
                req = urllib.request.Request(
                    url,
                    headers={
                        "User-Agent": ua,
                        "Accept": "application/rss+xml, application/xml, text/xml, */*",
                        "Accept-Language": "ko-KR,ko;q=0.9",
                    },
                )
                with urllib.request.urlopen(req, timeout=20) as resp:
                    if resp.status != 200:
                        raise urllib.error.HTTPError(url, resp.status, "unexpected status", resp.headers, None)
                    return resp.read()
            except urllib.error.HTTPError as exc:
                last = exc
                if exc.code in (403, 406, 429):
                    continue  # 다른 UA로 한 번 더 시도
                break
            except Exception as exc:  # noqa: BLE001
                last = exc
                break
        if attempt < retries:
            time.sleep(1.5 * (attempt + 1))
    raise last  # type: ignore[misc]


def strip_html(text: str) -> str:
    if not text:
        return ""
    text = html.unescape(html.unescape(text))
    text = TAG_RE.sub(" ", text)
    text = html.unescape(text)
    text = text.replace("\u00a0", " ")
    return WS_RE.sub(" ", text).strip()


def parse_date(value: str) -> datetime | None:
    """RFC822(pubDate) 또는 ISO8601(dc:date) 문자열을 KST datetime으로."""
    if not value:
        return None
    value = value.strip()
    dt = None
    try:
        dt = parsedate_to_datetime(value)
    except Exception:  # noqa: BLE001
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except Exception:  # noqa: BLE001
            return None
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=KST)
    return dt.astimezone(KST)


def text_of(node, *tags: str) -> str:
    for tag in tags:
        found = node.find(tag)
        if found is not None and found.text and found.text.strip():
            return found.text.strip()
    return ""


def parse_feed(name: str, url: str, category: str, is_google: bool) -> tuple[list[dict], int]:
    raw = fetch(url)
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        # 인코딩 선언이 틀린 피드를 위한 보조 시도
        text = raw.decode("utf-8", errors="replace")
        root = ET.fromstring(text.encode("utf-8"))

    items = root.findall(".//item")
    articles: list[dict] = []

    for item in items:
        title = strip_html(text_of(item, "title"))
        link = text_of(item, "link", "guid")
        if not title or not link:
            continue

        publisher = name
        if is_google:
            src = item.find("source")
            if src is not None and (src.text or "").strip():
                publisher = strip_html(src.text)
                suffix = f" - {publisher}"
                while title.endswith(suffix):
                    title = title[: -len(suffix)].strip()
                # 언론사 표기가 반복되는 경우("... - 머니투데이 - 머니투데이") 정리
                title = re.sub(r"(\s+-\s+[^\-]{1,20})\1+$", r"\1", title)
            if not title:
                continue

        published = parse_date(text_of(item, "pubDate"))
        if published is None:
            # dc:date 등 네임스페이스가 붙은 날짜 필드 찾기
            for child in item:
                if child.tag.split("}")[-1] in ("date", "updated", "published") and child.text:
                    published = parse_date(child.text)
                    if published:
                        break
        if published is None:
            continue  # 날짜가 없는 피드는 최신순 정렬이 불가능하므로 제외

        summary = strip_html(text_of(item, "description", "summary", "content"))
        if is_google:
            summary = ""  # Google 뉴스 요약은 '관련 기사 목록'이라 본문 요약으로 쓰지 않음
        if summary and (summary == title or summary.startswith(title[:20]) and len(summary) < len(title) + 10):
            summary = ""
        if len(summary) > 220:
            summary = summary[:217].rstrip() + "…"

        articles.append(
            {
                "title": title,
                "summary": summary,
                "link": link,
                "publisher": publisher,
                "category": category,
                "published_dt": published,
                "published_at": published.strftime("%Y-%m-%d %H:%M"),
                "published_iso": published.isoformat(timespec="minutes"),
                "ts": int(published.timestamp()),
                "source_feed": name,
            }
        )
    return articles, len(items)


def is_wanted(art: dict) -> bool:
    """국내 뉴스 목록에 넣을 기사인지 판단한다."""
    title = art["title"]
    link = art["link"]
    if len(title) < 10:
        return False
    if SKIP_TITLE_RE.match(title):
        return False
    if any(part in title for part in SKIP_TITLE_PARTS):
        return False
    if any(part in link for part in SKIP_LINK_PARTS):
        return False
    return True


def norm_title(title: str) -> str:
    """중복 판단용 제목 정규화 (기호·공백·대괄호 머리말 제거)."""
    text = unicodedata.normalize("NFKC", title)
    text = TITLE_NOISE_RE.sub("", text)
    text = re.sub(r"[^0-9A-Za-z가-힣]", "", text)
    return text.lower()


def norm_link(link: str) -> str:
    link = link.split("?")[0].rstrip("/")
    return link.replace("http://", "https://", 1)


def main() -> int:
    started = datetime.now(KST)
    log(f"[수집 시작] {started.strftime('%Y-%m-%d %H:%M:%S KST')}")

    collected: list[dict] = []
    feed_status: list[dict] = []

    # 직접 피드를 먼저, Google 뉴스(묶음) 피드를 나중에 처리해
    # 같은 기사가 있으면 언론사 원문 링크가 남도록 한다.
    ordered = sorted(FEEDS, key=lambda f: f[3])
    for name, url, category, is_google in ordered:
        try:
            items, raw_count = parse_feed(name, url, category, is_google)
            collected.extend(items)
            feed_status.append(
                {
                    "feed": name,
                    "url": url,
                    "category": category,
                    "status": 200,
                    "items": raw_count,
                    "collected": len(items),
                }
            )
            log(f"  ✓ {name:<12} {category:<7} {len(items):>4}건  ({url[:70]})")
        except Exception as exc:  # noqa: BLE001
            feed_status.append(
                {
                    "feed": name,
                    "url": url,
                    "category": category,
                    "status": 0,
                    "items": 0,
                    "collected": 0,
                    "error": f"{type(exc).__name__}: {exc}"[:200],
                }
            )
            log(f"  ✗ {name:<12} {category:<7} 실패: {type(exc).__name__}: {exc}")

    # ── 중복 제거 (제목 정규화 / 링크 기준) ──────────────────────────────
    seen_titles: dict[str, dict] = {}
    seen_links: set[str] = set()
    deduped: list[dict] = []
    for art in collected:
        if not HANGUL_RE.search(art["title"]):
            continue  # 한국어 기사만
        if not is_wanted(art):
            continue
        key = norm_title(art["title"])
        lkey = norm_link(art["link"])
        if not key or key in seen_titles or lkey in seen_links:
            # 이미 있는 기사면 요약이 비어 있을 때만 보강
            if key in seen_titles and art["summary"] and not seen_titles[key]["summary"]:
                seen_titles[key]["summary"] = art["summary"]
            continue
        seen_titles[key] = art
        seen_links.add(lkey)
        deduped.append(art)

    if len(deduped) < MIN_ARTICLES:
        log(f"[중단] 수집된 기사가 {len(deduped)}건뿐이라 data/news.json을 덮어쓰지 않습니다.")
        return 1

    # ── AI 기사 분류 (AI 피드 기사 + 일반 피드의 AI 키워드 기사) ─────────
    # AI 피드라도 키워드가 맞지 않으면(예: 엔비디아 주가 기사) AI 뉴스에서 뺀다.
    # 단 AI 전문 매체는 모든 기사를 AI 뉴스로 본다.
    ai_from_general = 0
    ai_feed_kept = 0
    ai_feed_dropped = 0
    classified: list[dict] = []
    for art in deduped:
        art["topic"] = art["category"]  # 원래 수집 섹션 (표시용)
        if art["category"] == AI_CATEGORY:
            if art["source_feed"] in AI_DEDICATED_SOURCES or is_ai_article(art):
                ai_feed_kept += 1
                classified.append(art)
            else:
                ai_feed_dropped += 1
            continue
        if is_ai_article(art):
            art["category"] = AI_CATEGORY
            ai_from_general += 1
        classified.append(art)
    deduped = classified
    log(
        f"[AI 분류] AI 전용 피드 {ai_feed_kept}건(제외 {ai_feed_dropped}건) "
        f"+ 일반 피드 키워드 {ai_from_general}건 = {ai_feed_kept + ai_from_general}건"
    )

    # ── 카테고리별 최신순 정렬 → 언론사 편중을 막으며 상한 적용 ─────────
    deduped.sort(key=lambda a: (a["ts"], a["title"]), reverse=True)
    final: list[dict] = []
    for category in CATEGORIES_ALL:
        limit = MAX_AI if category == AI_CATEGORY else MAX_PER_CATEGORY
        pub_cap = MAX_PER_PUBLISHER_AI if category == AI_CATEGORY else MAX_PER_PUBLISHER
        pool = [a for a in deduped if a["category"] == category]
        bucket: list[dict] = []
        per_pub: dict[str, int] = {}
        deferred: list[dict] = []
        last_pub, run = None, 0
        for art in pool:
            if len(bucket) >= limit:
                break
            if per_pub.get(art["publisher"], 0) >= pub_cap:
                continue
            # 같은 언론사 기사가 연속으로 2건을 넘지 않게 섞는다
            if art["publisher"] == last_pub and run >= 2:
                deferred.append(art)
                continue
            per_pub[art["publisher"]] = per_pub.get(art["publisher"], 0) + 1
            run = run + 1 if art["publisher"] == last_pub else 1
            last_pub = art["publisher"]
            bucket.append(art)
        # 언론사 상한·연속 제한 때문에 자리가 남았다면 남은 기사로 채운다
        if len(bucket) < limit:
            chosen = {id(a) for a in bucket}
            for art in list(deferred) + [a for a in pool if id(a) not in chosen]:
                if len(bucket) >= limit:
                    break
                if id(art) in chosen:
                    continue
                if per_pub.get(art["publisher"], 0) >= pub_cap:
                    continue
                per_pub[art["publisher"]] = per_pub.get(art["publisher"], 0) + 1
                bucket.append(art)
                chosen.add(id(art))
        # 카테고리 안에서는 수집 순서(최신순 + 언론사 섞기)를 그대로 유지한다
        for idx, art in enumerate(bucket):
            art["_rank"] = idx
        final.extend(bucket)

    # 전체 목록은 최신순으로 다시 정렬해 상한 적용
    final.sort(key=lambda a: (a["ts"], a["title"]), reverse=True)
    final = final[:MAX_TOTAL]

    # 카테고리 안에서의 순서(최신순)를 유지한 채 id 부여
    articles = []
    for idx, art in enumerate(final, start=1):
        articles.append(
            {
                "id": idx,
                "title": art["title"],
                "summary": art["summary"],
                "link": art["link"],
                "publisher": art["publisher"],
                "category": art["category"],
                "topic": art.get("topic", art["category"]),
                "is_ai": art["category"] == AI_CATEGORY,
                "published_at": art["published_at"],
                "published_iso": art["published_iso"],
                "ts": art["ts"],
                "rank": art.get("_rank", 0),
            }
        )

    # ── 언론사별 집계 (언론사 필터용) ───────────────────────────────────
    pub_counts: dict[str, int] = {}
    for art in articles:
        pub_counts[art["publisher"]] = pub_counts.get(art["publisher"], 0) + 1
    sources = [
        {"name": name, "count": count}
        for name, count in sorted(pub_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]

    cat_counts = {c: sum(1 for a in articles if a["category"] == c) for c in CATEGORIES_ALL}
    general_count = sum(1 for a in articles if a["category"] != AI_CATEGORY)
    finished = datetime.now(KST)
    feeds_ok = sum(1 for f in feed_status if f["status"] == 200)

    payload = {
        "updated_at_kst": finished.strftime("%Y-%m-%d %H:%M KST"),
        "updated_at_iso": finished.isoformat(timespec="seconds"),
        "total_count": len(articles),
        "categories": [{"key": "전체", "count": len(articles)}]
        + [{"key": c, "count": cat_counts[c]} for c in CATEGORIES_ALL],
        "general_count": general_count,
        "ai_count": cat_counts[AI_CATEGORY],
        "sources": sources,
        "feeds": feed_status,
        "feeds_ok": feeds_ok,
        "feeds_total": len(feed_status),
        "articles": articles,
    }

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1)

    log(
        f"[완료] {len(articles)}건 저장 · 카테고리 "
        + ", ".join(f"{c} {cat_counts[c]}" for c in CATEGORIES_ALL)
        + f" · 피드 {feeds_ok}/{len(feed_status)} 정상 · {OUT_PATH}"
    )
    top_sources = ", ".join("%s %d" % (s["name"], s["count"]) for s in sources[:12])
    log(f"[언론사] {top_sources}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
