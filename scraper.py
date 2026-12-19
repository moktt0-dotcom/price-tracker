"""Amazon.sa product scraper with structured extraction and anti-bot awareness."""

from __future__ import annotations

import gzip
import random
import re
import time
import urllib.error
import urllib.request
import zlib
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from config import STATIC_DIR, create_ssl_context

USER_AGENTS = [
    (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36 Edg/130.0.0.0"
    ),
    (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
]

ASIN_RE = re.compile(r"/(?:dp|gp/product)/([A-Z0-9]{10})(?:[/?]|$)", re.IGNORECASE)
PRICE_NUM_RE = re.compile(r"(\d[\d,]*(?:\.\d{1,2})?)")


@dataclass
class ScrapedProduct:
    asin: str
    url: str
    title: str
    price: float
    list_price: Optional[float]
    currency: str
    availability: str
    image_url: str
    rating: Optional[float]
    review_count: Optional[int]


def normalize_amazon_sa_url(raw_url: str) -> tuple[str, str]:
    """Normalize an Amazon.sa URL to its canonical /dp/<ASIN> form and extract ASIN."""
    cleaned = raw_url.strip().strip('"').strip("'")
    if not cleaned.startswith(("http://", "https://")):
        cleaned = "https://" + cleaned.lstrip("/")

    parsed = urlparse(cleaned)
    if "amazon.sa" not in parsed.netloc.lower():
        raise ValueError("URL must be an amazon.sa product link.")

    match = ASIN_RE.search(parsed.path)
    if not match:
        raise ValueError("Could not find a 10-character Amazon ASIN (/dp/XXXXXXXXXX) in the URL.")

    asin = match.group(1).upper()
    canonical = f"https://www.amazon.sa/-/en/dp/{asin}"
    return asin, canonical


def _parse_price(text: str | None) -> Optional[float]:
    if not text:
        return None
    m = PRICE_NUM_RE.search(text.replace("\xa0", " ").strip())
    if not m:
        return None
    try:
        val = float(m.group(1).replace(",", ""))
        return val if val > 0 else None
    except ValueError:
        return None


def _is_captcha_page(html: str, soup: BeautifulSoup) -> bool:
    lowered = html.lower()
    if "validatecaptcha" in lowered or "enter the characters you see below" in lowered:
        return True
    title = soup.title.string.lower() if soup.title and soup.title.string else ""
    return "robot check" in title


def _extract_price(soup: BeautifulSoup) -> Optional[float]:
    selectors = [
        "#corePrice_feature_div .a-price .a-offscreen",
        "#corePriceDisplay_desktop_feature_div .a-price.priceToPay .a-offscreen",
        "#corePriceDisplay_desktop_feature_div .a-price .a-offscreen",
        ".a-price.priceToPay .a-offscreen",
        "#apex_desktop .a-price .a-offscreen",
        "#priceblock_dealprice",
        "#priceblock_ourprice",
        "#priceblock_saleprice",
        ".a-price .a-offscreen",
    ]
    for sel in selectors:
        for el in soup.select(sel):
            val = _parse_price(el.get_text(" ", strip=True))
            if val is not None:
                return val

    # Fallback: combine whole + fraction spans
    for container_sel in ("#corePriceDisplay_desktop_feature_div", "#corePrice_feature_div", "body"):
        container = soup.select_one(container_sel)
        if not container:
            continue
        whole_el = container.select_one(".a-price-whole")
        if whole_el:
            whole_digits = re.sub(r"[^\d]", "", whole_el.get_text(strip=True))
            frac_el = container.select_one(".a-price-fraction")
            frac_digits = re.sub(r"[^\d]", "", frac_el.get_text(strip=True)) if frac_el else "00"
            if whole_digits:
                try:
                    return float(f"{whole_digits}.{frac_digits or '00'}")
                except ValueError:
                    pass
    return None


def _extract_list_price(soup: BeautifulSoup, current_price: float) -> Optional[float]:
    for sel in (
        ".basisPrice .a-price .a-offscreen",
        ".basisPrice .a-offscreen",
        "span[data-a-strike='true'] .a-offscreen",
        "#listPrice",
    ):
        for el in soup.select(sel):
            val = _parse_price(el.get_text(" ", strip=True))
            if val is not None and val > current_price:
                return val
    return None


def _fetch_bytes(url: str, headers: dict[str, str], timeout: float = 25.0) -> tuple[int, bytes]:
    """Fetch URL bytes using stdlib urllib with OS SSL trust store (avoids Windows httpcore WinError 10013)."""
    req = urllib.request.Request(url, headers=headers)
    ctx = create_ssl_context()
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=timeout) as resp:
            raw = resp.read()
            encoding = (resp.headers.get("Content-Encoding") or "").lower()
            if "gzip" in encoding:
                raw = gzip.decompress(raw)
            elif "deflate" in encoding:
                raw = zlib.decompress(raw)
            return resp.status, raw
    except urllib.error.HTTPError as exc:
        return exc.code, b""


def cache_product_image(asin: str, image_url: str) -> str:
    """Download product thumbnail locally to static/cache/<asin>.jpg for reliable offline/sandbox display."""
    if not image_url:
        return ""
    cache_dir = STATIC_DIR / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    local_file = cache_dir / f"{asin}.jpg"
    try:
        status, data = _fetch_bytes(
            image_url,
            headers={"User-Agent": random.choice(USER_AGENTS), "Accept": "image/*,*/*;q=0.8"},
            timeout=15.0,
        )
        if status == 200 and data:
            local_file.write_bytes(data)
            return f"/cache/{asin}.jpg"
    except Exception:
        pass
    return image_url


def scrape_amazon_sa(url: str, max_retries: int = 2) -> ScrapedProduct:
    """Fetch and parse a live Amazon.sa product page."""
    asin, canonical_url = normalize_amazon_sa_url(url)
    target_url = url.strip()
    if not target_url.startswith(("http://", "https://")):
        target_url = "https://" + target_url.lstrip("/")

    last_error: Exception | None = None

    for attempt in range(max_retries + 1):
        headers = {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,ar;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
        }
        try:
            status_code, raw_bytes = _fetch_bytes(target_url, headers=headers, timeout=25.0)
            if status_code == 503 and attempt < max_retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            if status_code >= 400:
                raise RuntimeError(f"HTTP {status_code}")
            html_text = raw_bytes.decode("utf-8", errors="replace")

            soup = BeautifulSoup(html_text, "lxml")
            if _is_captcha_page(html_text, soup):
                raise RuntimeError("Amazon.sa returned a CAPTCHA / anti-bot challenge; retry later.")

            title_el = soup.select_one("#productTitle")
            title = title_el.get_text(" ", strip=True) if title_el else ""
            if not title:
                raise RuntimeError(f"Could not locate #productTitle on Amazon.sa page for {asin}.")

            price = _extract_price(soup)
            if price is None:
                avail_el = soup.select_one("#availability span")
                avail_hint = avail_el.get_text(" ", strip=True) if avail_el else "unavailable"
                raise RuntimeError(f"Price not found on page (availability: {avail_hint}).")

            list_price = _extract_list_price(soup, price)

            avail_el = soup.select_one("#availability span")
            availability = avail_el.get_text(" ", strip=True) if avail_el else "In Stock"
            availability = re.sub(r"\s+", " ", availability).strip() or "In Stock"

            img_el = soup.select_one("#landingImage") or soup.select_one("#imgBlkFront")
            image_url = ""
            if img_el:
                image_url = img_el.get("data-old-hires") or img_el.get("src") or ""

            rating: Optional[float] = None
            rating_el = soup.select_one("#acrPopover .a-icon-alt") or soup.select_one("#acrPopover")
            if rating_el:
                rm = re.search(r"(\d+(?:\.\d+)?)\s*out of\s*5", rating_el.get_text(" ", strip=True))
                if rm:
                    rating = float(rm.group(1))

            review_count: Optional[int] = None
            rev_el = soup.select_one("#acrCustomerReviewText")
            if rev_el:
                digits = re.sub(r"[^\d]", "", rev_el.get_text(strip=True))
                if digits:
                    review_count = int(digits)

            return ScrapedProduct(
                asin=asin,
                url=canonical_url,
                title=title,
                price=price,
                list_price=list_price,
                currency="SAR",
                availability=availability,
                image_url=image_url,
                rating=rating,
                review_count=review_count,
            )
        except Exception as exc:
            last_error = exc
            if attempt < max_retries and "CAPTCHA" not in str(exc):
                time.sleep(1.0 * (attempt + 1))
                continue
            break

    raise RuntimeError(f"Scrape failed for {asin}: {last_error}")
