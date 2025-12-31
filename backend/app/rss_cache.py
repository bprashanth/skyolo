from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional

import feedparser

from .extract import ExtractedPaper, extract_abstract_and_fulltext, fetch_html


@dataclass
class FeedItem:
    id: str
    title: str
    url: str
    access: str  # "full" or "abstract"


def _stable_id(url: str) -> str:
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]


def _ensure_dirs(root: Path) -> None:
    (root / "papers").mkdir(parents=True, exist_ok=True)


async def refresh_feed(
    feed_url: str,
    root_dir: str,
    min_fulltext_chars: int,
    min_abstract_chars: int,
) -> List[FeedItem]:
    root = Path(root_dir)
    _ensure_dirs(root)

    parsed = feedparser.parse(feed_url)
    items: List[FeedItem] = []

    # Keep it simple: process top N
    for entry in parsed.entries[:50]:
        title = (entry.get("title") or "").strip()
        url = (entry.get("link") or "").strip()
        if not title or not url:
            continue

        pid = _stable_id(url)
        paper_path = root / "papers" / f"{pid}.json"

        # If we already have it cached, don't re-fetch aggressively
        if paper_path.exists():
            try:
                cached = json.loads(paper_path.read_text(encoding="utf-8"))
                access = cached.get("access", "abstract")
                items.append(FeedItem(id=pid, title=title, url=url, access=access))
                continue
            except Exception:
                pass

        abstract = ""
        fulltext: Optional[str] = None
        access = "abstract"

        try:
            html = await fetch_html(url)
            extracted: ExtractedPaper = extract_abstract_and_fulltext(html)
            abstract = extracted.abstract or ""
            fulltext = extracted.fulltext

            # Decide access level
            if fulltext and len(fulltext) >= min_fulltext_chars:
                access = "full"
            else:
                fulltext = None
                if len(abstract) < min_abstract_chars:
                    # still store whatever we found; but treat as abstract
                    access = "abstract"
        except Exception:
            access = "abstract"

        payload: Dict = {
            "id": pid,
            "title": title,
            "url": url,
            "access": access,
            "abstract": abstract,
            "fulltext": fulltext,
        }
        paper_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        items.append(FeedItem(id=pid, title=title, url=url, access=access))

    # Write feed index cache (title-only + access)
    feed_path = root / "feed_cache.json"
    feed_path.write_text(
        json.dumps([asdict(i) for i in items], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return items


def load_feed(root_dir: str) -> List[FeedItem]:
    feed_path = Path(root_dir) / "feed_cache.json"
    if not feed_path.exists():
        return []
    raw = json.loads(feed_path.read_text(encoding="utf-8"))
    return [FeedItem(**x) for x in raw]


def load_paper(root_dir: str, paper_id: str) -> Dict:
    paper_path = Path(root_dir) / "papers" / f"{paper_id}.json"
    if not paper_path.exists():
        return {}
    return json.loads(paper_path.read_text(encoding="utf-8"))

