from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

import httpx
from bs4 import BeautifulSoup
from readability import Document


@dataclass
class ExtractedPaper:
    abstract: str
    fulltext: Optional[str]


def _clean_text(txt: str) -> str:
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


async def fetch_html(url: str, timeout_s: float = 20.0) -> str:
    headers = {
        "User-Agent": "skyolo/0.1 (learning tool)",
        "Accept": "text/html,application/xhtml+xml",
    }
    async with httpx.AsyncClient(timeout=timeout_s, follow_redirects=True, headers=headers) as client:
        r = await client.get(url)
        r.raise_for_status()
        return r.text


def extract_abstract_and_fulltext(html: str) -> ExtractedPaper:
    soup = BeautifulSoup(html, "lxml")

    # Abstract: try common Nature patterns + meta fallbacks
    abstract = ""
    abs_node = soup.select_one("div#Abs1-content, div.c-article-section__content#Abs1-content")
    if abs_node:
        abstract = abs_node.get_text(" ", strip=True)

    if not abstract:
        # sometimes abstract is under section with aria-label
        abs2 = soup.select_one("[aria-labelledby='Abs1']") or soup.select_one("section[data-title='Abstract']")
        if abs2:
            abstract = abs2.get_text(" ", strip=True)

    if not abstract:
        meta = soup.find("meta", attrs={"name": "dc.description"})
        if meta and meta.get("content"):
            abstract = meta["content"]

    if not abstract:
        meta = soup.find("meta", attrs={"name": "description"})
        if meta and meta.get("content"):
            abstract = meta["content"]

    abstract = _clean_text(abstract)

    # Fulltext: readability is robust-ish across layouts
    # If paywalled, it tends to return very short content.
    fulltext = None
    try:
        doc = Document(html)
        main_html = doc.summary()
        main_soup = BeautifulSoup(main_html, "lxml")
        text = main_soup.get_text("\n", strip=True)
        text = re.sub(r"\n{2,}", "\n", text).strip()
        # Kill nav junk-ish lines
        lines = [ln.strip() for ln in text.splitlines() if len(ln.strip()) > 0]
        text = "\n".join(lines)
        text = text.strip()
        if text:
            fulltext = text
    except Exception:
        fulltext = None

    return ExtractedPaper(abstract=abstract, fulltext=fulltext)

