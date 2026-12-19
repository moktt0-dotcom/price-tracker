"""Crawl4AI-powered store crawler, DOM pattern learner, and multi-store product extractor."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Optional
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup, Tag

from config import create_ssl_context
from database import utc_now_iso
from scraper import ASIN_RE, ScrapedProduct, scrape_amazon_sa

os.environ.setdefault("CRAWL4AI_NO_CLOUD_NOTICE", "1")

PRICE_REGEX = re.compile(r"(?:SAR|ر\.س|SR)?\s*(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)", re.IGNORECASE)
SAR_STRICT_REGEX = re.compile(
    r"(?:SAR|ر\.س\.?|S\.R\.?)\s*[:\-]?\s*(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)"
    r"|(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)\s*(?:SAR|ر\.س\.?|ريال)",
    re.IGNORECASE,
)

SKIP_LINK_KEYWORDS = (
    "/cart",
    "/checkout",
    "/login",
    "/register",
    "/account",
    "/wishlist",
    "/search",
    "/privacy",
    "/terms",
    "/contact",
    "/about",
    "javascript:",
    "mailto:",
    "#",
)

STRIKE_CLASS_HINTS = ("old", "was", "strike", "compare", "regular", "before", "list-price", "basis")


@dataclass
class LearnedStoreResult:
    name: str
    domain: str
    base_url: str
    currency: str
    pattern: dict[str, Any]
    sample_product: ScrapedProduct
    discovered_from_homepage: bool = False


def extract_domain(url: str) -> tuple[str, str]:
    """Return (clean_domain, base_url) from a raw store or product URL."""
    cleaned = url.strip().strip('"').strip("'")
    if not cleaned.startswith(("http://", "https://")):
        cleaned = "https://" + cleaned.lstrip("/")
    parsed = urlparse(cleaned)
    if not parsed.netloc:
        raise ValueError("Invalid URL: missing domain name.")
    domain = parsed.netloc.lower().split(":")[0].removeprefix("www.")
    base_url = f"{parsed.scheme}://{parsed.netloc}"
    return domain, base_url


def derive_store_name(domain: str) -> str:
    """Turn 'jarir.com' or 'amazon.sa' into a clean display name."""
    parts = domain.split(".")
    if len(parts) >= 2:
        root = parts[0].capitalize()
        tld = parts[-1]
        if root.lower() == "amazon":
            return f"Amazon.{tld}"
        return f"{root}.{tld}"
    return domain.capitalize()


def make_item_code(url: str, domain: str) -> str:
    """Return ASIN for Amazon URLs, or a deterministic short SKU/code for any other store."""
    if "amazon." in domain:
        m = ASIN_RE.search(urlparse(url).path)
        if m:
            return m.group(1).upper()
    digest = hashlib.sha1(url.strip().encode("utf-8")).hexdigest()[:8].upper()
    prefix = re.sub(r"[^A-Z0-9]", "", domain.split(".")[0].upper())[:4] or "ITEM"
    return f"{prefix}-{digest}"


def _parse_number(text: str | None) -> Optional[float]:
    if not text:
        return None
    cleaned = text.replace("\xa0", " ").replace("\u200f", "").strip()
    m = PRICE_REGEX.search(cleaned)
    if not m:
        return None
    try:
        val = float(m.group(1).replace(",", ""))
        return val if 0.5 <= val <= 500000 else None
    except ValueError:
        return None


def _build_css_selector(el: Tag) -> str:
    """Synthesize a clean, reusable CSS selector for a BeautifulSoup Tag."""
    el_id = el.get("id")
    if isinstance(el_id, str) and el_id.strip() and not re.search(r"\d{4,}", el_id):
        return f"#{el_id.strip()}"

    for attr in ("data-testid", "data-qa", "itemprop"):
        val = el.get(attr)
        if isinstance(val, str) and val.strip():
            return f'{el.name}[{attr}="{val.strip()}"]'

    classes = [
        c for c in (el.get("class") or [])
        if isinstance(c, str) and len(c) <= 40 and not re.search(r"[0-9a-f]{6,}|__\w{5,}", c)
    ]
    if classes:
        cls_sel = ".".join(classes[:2])
        if el.parent and isinstance(el.parent, Tag):
            p_classes = [
                c for c in (el.parent.get("class") or [])
                if isinstance(c, str) and len(c) <= 35 and not re.search(r"[0-9a-f]{6,}", c)
            ]
            if p_classes:
                return f".{p_classes[0]} {el.name}.{cls_sel}"
        return f"{el.name}.{cls_sel}"

    return el.name


def _extract_json_ld_product(soup: BeautifulSoup) -> dict[str, Any]:
    """Extract structured schema.org Product info from JSON-LD scripts if present."""
    for script in soup.select('script[type="application/ld+json"]'):
        raw = script.string or script.get_text() or ""
        if not raw.strip():
            continue
        try:
            payload = json.loads(raw)
        except Exception:
            continue

        candidates: list[dict[str, Any]] = []
        stack = payload if isinstance(payload, list) else [payload]
        while stack:
            item = stack.pop(0)
            if isinstance(item, dict):
                if "@graph" in item and isinstance(item["@graph"], list):
                    stack.extend(item["@graph"])
                t = item.get("@type", "")
                types = t if isinstance(t, list) else [t]
                if any(str(x).lower() == "product" for x in types):
                    candidates.append(item)
            elif isinstance(item, list):
                stack.extend(item)

        for prod in candidates:
            offers = prod.get("offers")
            if isinstance(offers, list) and offers:
                offers = offers[0]
            price = None
            currency = "SAR"
            availability = "In Stock"
            if isinstance(offers, dict):
                price = _parse_number(str(offers.get("price") or offers.get("lowPrice") or ""))
                currency = str(offers.get("priceCurrency") or "SAR").upper()
                avail_raw = str(offers.get("availability") or "")
                if "outofstock" in avail_raw.lower():
                    availability = "Out of Stock"
                elif "instock" in avail_raw.lower():
                    availability = "In Stock"

            image = prod.get("image")
            if isinstance(image, list) and image:
                image = image[0]
            if isinstance(image, dict):
                image = image.get("url") or image.get("contentUrl") or ""

            title = str(prod.get("name") or "").strip()
            if title or price:
                return {
                    "title": title,
                    "price": price,
                    "currency": currency,
                    "availability": availability,
                    "image_url": str(image or ""),
                }
    return {}


def _learn_dom_pattern(html: str, page_url: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Analyze Crawl4AI-rendered HTML to learn reusable CSS selectors + JSON-LD extraction."""
    soup = BeautifulSoup(html, "lxml")
    json_ld = _extract_json_ld_product(soup)

    title_selectors: list[str] = []
    price_selectors: list[str] = []
    availability_selectors: list[str] = []
    image_selectors: list[str] = []

    # 1. Title learning
    title_val = json_ld.get("title", "")
    for sel in ("#productTitle", 'h1[itemprop="name"]', "h1.product-title", "h1.page-title", "h1"):
        el = soup.select_one(sel)
        if el and len(el.get_text(" ", strip=True)) >= 4:
            learned = _build_css_selector(el)
            if learned not in title_selectors:
                title_selectors.append(learned)
            if not title_val:
                title_val = el.get_text(" ", strip=True)
    if not title_val:
        og_t = soup.select_one('meta[property="og:title"]')
        if og_t and og_t.get("content"):
            title_val = og_t["content"].strip()
            title_selectors.append('meta[property="og:title"]')
    if not title_selectors:
        title_selectors = ["h1", "#productTitle"]

    # 2. Price learning
    price_val: Optional[float] = json_ld.get("price")
    for sel in (
        '[itemprop="price"]',
        'meta[property="product:price:amount"]',
        "#corePrice_feature_div .a-price .a-offscreen",
        ".a-price .a-offscreen",
        '[data-testid*="price" i]',
        '[class*="final-price" i]',
        '[class*="special-price" i]',
        '[class*="current-price" i]',
        '[class*="product-price" i]',
        '[class*="price" i]',
    ):
        for el in soup.select(sel)[:12]:
            cls_str = " ".join(el.get("class") or []).lower()
            if any(bad in cls_str for bad in STRIKE_CLASS_HINTS):
                continue
            raw_txt = el.get("content") if el.name == "meta" else el.get_text(" ", strip=True)
            parsed = _parse_number(raw_txt)
            if parsed is not None:
                learned = _build_css_selector(el)
                if learned not in price_selectors:
                    price_selectors.append(learned)
                if price_val is None:
                    price_val = parsed
                break
        if len(price_selectors) >= 3:
            break

    # If still no price selector, scan leaf nodes matching SAR / ر.س currency markers
    if not price_selectors or price_val is None:
        for el in soup.find_all(["span", "div", "p", "strong", "b"]):
            if el.find(["span", "div", "p"]) is not None:
                continue
            txt = el.get_text(" ", strip=True)
            if not txt or len(txt) > 45:
                continue
            m = SAR_STRICT_REGEX.search(txt)
            if m:
                num_str = m.group(1) or m.group(2)
                parsed = _parse_number(num_str)
                if parsed is not None:
                    cls_str = " ".join(el.get("class") or []).lower()
                    if any(bad in cls_str for bad in STRIKE_CLASS_HINTS):
                        continue
                    learned = _build_css_selector(el)
                    if learned not in price_selectors:
                        price_selectors.append(learned)
                    if price_val is None:
                        price_val = parsed
                    if len(price_selectors) >= 3:
                        break

    if not price_selectors:
        price_selectors = ['[itemprop="price"]', '[class*="price" i]']

    # 3. Availability learning
    availability_val = json_ld.get("availability") or "In Stock"
    for sel in ("#availability span", '[itemprop="availability"]', '[class*="stock" i]', '[class*="availability" i]'):
        el = soup.select_one(sel)
        if el:
            txt = el.get_text(" ", strip=True)
            if txt and len(txt) <= 60:
                availability_selectors.append(_build_css_selector(el))
                if "out" in txt.lower() or "unavailable" in txt.lower() or "نفذ" in txt:
                    availability_val = "Out of Stock"
                elif "in stock" in txt.lower() or "available" in txt.lower() or "متوفر" in txt:
                    availability_val = "In Stock"
                break

    # 4. Image learning
    image_val = json_ld.get("image_url", "")
    for sel in ("#landingImage", 'img[itemprop="image"]', '[class*="product" i] img', 'meta[property="og:image"]'):
        el = soup.select_one(sel)
        if el:
            src = el.get("content") if el.name == "meta" else (el.get("data-old-hires") or el.get("src") or "")
            if src and not src.startswith("data:"):
                image_selectors.append(_build_css_selector(el))
                if not image_val:
                    image_val = urljoin(page_url, src)
                break

    pattern = {
        "title_selectors": title_selectors,
        "price_selectors": price_selectors,
        "availability_selectors": availability_selectors or ['[class*="stock" i]'],
        "image_selectors": image_selectors or ['meta[property="og:image"]'],
        "uses_json_ld": bool(json_ld.get("price")),
        "uses_browser": True,
        "sample_url": page_url,
        "learned_method": "crawl4ai_dom_jsonld",
        "learned_at": utc_now_iso(),
    }
    extracted = {
        "title": title_val,
        "price": price_val,
        "currency": json_ld.get("currency") or "SAR",
        "availability": availability_val,
        "image_url": image_val,
    }
    return pattern, extracted


def _call_replicate_ai(model_name: str, api_token: str, prompt: str) -> str:
    """Invoke a Replicate model (e.g. openai/gpt-5.6-sol) via Replicate's official predictions API."""
    model_slug = model_name.removeprefix("replicate/").strip() or "openai/gpt-5.6-sol"
    endpoint = f"https://api.replicate.com/v1/models/{model_slug}/predictions"
    headers = {
        "Authorization": f"Bearer {api_token.strip()}",
        "Content-Type": "application/json",
        "Prefer": "wait=30",
    }
    payload = json.dumps({"input": {"prompt": prompt}}).encode("utf-8")
    ctx = create_ssl_context()
    req = urllib.request.Request(endpoint, data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(req, context=ctx, timeout=40.0) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    # Poll briefly if prediction is still running after Prefer: wait
    poll_url = (data.get("urls") or {}).get("get")
    deadline = time.time() + 30.0
    while data.get("status") in ("starting", "processing") and poll_url and time.time() < deadline:
        time.sleep(1.2)
        poll_req = urllib.request.Request(
            poll_url,
            headers={"Authorization": f"Bearer {api_token.strip()}"},
        )
        with urllib.request.urlopen(poll_req, context=ctx, timeout=20.0) as poll_resp:
            data = json.loads(poll_resp.read().decode("utf-8"))

    if data.get("status") != "succeeded":
        raise RuntimeError(data.get("error") or f"Replicate status: {data.get('status')}")

    output = data.get("output")
    if isinstance(output, list):
        return "".join(str(x) for x in output)
    return str(output or "")


def _ai_extract_pattern_with_replicate(
    markdown: str,
    html: str,
    page_url: str,
    api_token: str,
    model_name: str,
) -> dict[str, Any]:
    """Use Replicate AI (e.g. openai/gpt-5.6-sol) to inspect Crawl4AI output and return selectors & product fields."""
    soup = BeautifulSoup(html, "lxml")
    snippet_parts: list[str] = []
    for sel in ("h1", '[class*="price" i]', '[id*="price" i]', '[itemprop="price"]', '[class*="stock" i]'):
        for el in soup.select(sel)[:6]:
            snippet_parts.append(str(el)[:300])
    dom_hints = "\n".join(snippet_parts[:18])
    md_excerpt = (markdown or "")[:3000]

    prompt = (
        f"You are analyzing an e-commerce product page from {page_url}.\n"
        "Return ONLY valid JSON (no markdown fences) with keys:\n"
        '{"title": string, "price": number|null, "currency": "SAR", "availability": string, '
        '"title_css_selector": string, "price_css_selector": string, "availability_css_selector": string}\n\n'
        f"DOM snippets:\n{dom_hints}\n\nPage markdown excerpt:\n{md_excerpt}"
    )
    raw = _call_replicate_ai(model_name, api_token, prompt).strip()
    m = re.search(r"\{[\s\S]*\}", raw)
    if not m:
        return {}
    try:
        parsed = json.loads(m.group(0))
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


async def _crawl4ai_fetch(url: str, llm_api_key: str = "", llm_model: str = "replicate/openai/gpt-5.6-sol") -> dict[str, Any]:
    """Run Crawl4AI AsyncWebCrawler on a URL and return rendered HTML, markdown, links, and optional LLM extraction."""
    from crawl4ai import AsyncWebCrawler, BrowserConfig, CacheMode, CrawlerRunConfig

    browser_cfg = BrowserConfig(headless=True, verbose=False)
    extra_kwargs: dict[str, Any] = {}

    if llm_api_key.strip() and not llm_model.strip().startswith("replicate/"):
        from crawl4ai import LLMConfig
        from crawl4ai.extraction_strategy import LLMExtractionStrategy
        from pydantic import BaseModel

        class ProductSchema(BaseModel):
            title: str = ""
            price: Optional[float] = None
            currency: str = "SAR"
            availability: str = "In Stock"
            image_url: str = ""
            title_css_selector: str = ""
            price_css_selector: str = ""

        extra_kwargs["extraction_strategy"] = LLMExtractionStrategy(
            llm_config=LLMConfig(provider=llm_model, api_token=llm_api_key.strip()),
            schema=ProductSchema.model_json_schema(),
            extraction_type="schema",
            instruction=(
                "Extract the product title, current numeric price, currency, availability, image URL, "
                "and suggest CSS selectors for title and price."
            ),
        )

    run_cfg = CrawlerRunConfig(
        cache_mode=CacheMode.BYPASS,
        wait_until="domcontentloaded",
        delay_before_return_html=2.0,
        verbose=False,
        **extra_kwargs,
    )

    async with AsyncWebCrawler(config=browser_cfg) as crawler:
        result = await crawler.arun(url=url, config=run_cfg)
        md_text = ""
        if result.markdown:
            md_text = getattr(result.markdown, "raw_markdown", None) or str(result.markdown)
        return {
            "success": bool(result.success),
            "url": result.url or url,
            "html": result.html or "",
            "markdown": md_text,
            "links": result.links or {},
            "extracted_content": result.extracted_content,
            "error_message": result.error_message or "",
        }


def _pick_candidate_product_links(base_url: str, links_dict: dict[str, Any]) -> list[str]:
    """Rank internal links from a store homepage/category page to find likely product detail pages."""
    internal = links_dict.get("internal") or []
    candidates: list[tuple[int, str]] = []
    seen: set[str] = set()
    base_domain = urlparse(base_url).netloc.lower()

    for link in internal:
        href = link.get("href") if isinstance(link, dict) else str(link)
        if not href:
            continue
        full = urljoin(base_url, href)
        parsed = urlparse(full)
        if parsed.netloc.lower() != base_domain:
            continue
        low = full.lower()
        if any(skip in low for skip in SKIP_LINK_KEYWORDS):
            continue
        if full in seen or parsed.path in ("", "/"):
            continue
        seen.add(full)

        score = 0
        if any(tok in low for tok in ("/dp/", "/product/", "/p/", "-p-", ".html")):
            score += 5
        if re.search(r"\d{4,}", parsed.path):
            score += 3
        if len(parsed.path.strip("/").split("/")) >= 2:
            score += 1
        if score > 0:
            candidates.append((score, full))

    candidates.sort(key=lambda x: x[0], reverse=True)
    return [u for _, u in candidates[:4]]


def learn_store_with_crawl4ai(
    store_url: str,
    store_name: str = "",
    sample_product_url: str = "",
    currency: str = "SAR",
    llm_api_key: str = "",
    llm_model: str = "replicate/openai/gpt-5.6-sol",
) -> LearnedStoreResult:
    """Use Crawl4AI to crawl a store or product URL, discover a sample item if needed, and learn its pattern."""
    raw_target = (sample_product_url or store_url).strip()
    if not raw_target.startswith(("http://", "https://")):
        raw_target = "https://" + raw_target.lstrip("/")

    domain, base_url = extract_domain(raw_target)
    display_name = store_name.strip() or derive_store_name(domain)

    # Fast path if user specifically supplied an Amazon.sa product URL
    if "amazon.sa" in domain and ASIN_RE.search(urlparse(raw_target).path):
        scraped = scrape_amazon_sa(raw_target)
        pattern = {
            "title_selectors": ["#productTitle", "h1"],
            "price_selectors": [
                "#corePrice_feature_div .a-price .a-offscreen",
                "#corePriceDisplay_desktop_feature_div .a-price.priceToPay .a-offscreen",
                ".a-price .a-offscreen",
            ],
            "availability_selectors": ["#availability span", "#availability"],
            "image_selectors": ["#landingImage", "#imgBlkFront"],
            "uses_json_ld": False,
            "uses_browser": False,
            "sample_url": raw_target,
            "learned_method": "crawl4ai_amazon_verified",
            "learned_at": utc_now_iso(),
        }
        return LearnedStoreResult(
            name=display_name,
            domain=domain,
            base_url=base_url,
            currency=currency or "SAR",
            pattern=pattern,
            sample_product=scraped,
            discovered_from_homepage=False,
        )

    async def _run_learning() -> tuple[str, dict[str, Any], dict[str, Any], bool]:
        crawl = await _crawl4ai_fetch(raw_target, llm_api_key=llm_api_key, llm_model=llm_model)
        if not crawl["success"] or not crawl["html"]:
            raise RuntimeError(f"Crawl4AI could not load {raw_target}: {crawl['error_message']}")

        pattern, extracted = _learn_dom_pattern(crawl["html"], crawl["url"])
        discovered = False

        def _apply_ai_hints(target_crawl: dict[str, Any], pat: dict[str, Any], ext: dict[str, Any]) -> None:
            if not llm_api_key.strip():
                return
            ai_data: dict[str, Any] = {}
            if llm_model.strip().startswith("replicate/"):
                try:
                    ai_data = _ai_extract_pattern_with_replicate(
                        target_crawl.get("markdown", ""),
                        target_crawl.get("html", ""),
                        target_crawl["url"],
                        llm_api_key,
                        llm_model,
                    )
                    if ai_data:
                        pat["learned_method"] = "crawl4ai_replicate_ai"
                        pat["ai_model"] = llm_model.removeprefix("replicate/")
                except Exception:
                    ai_data = {}
            elif target_crawl.get("extracted_content"):
                try:
                    parsed = json.loads(target_crawl["extracted_content"])
                    ai_data = parsed[0] if isinstance(parsed, list) and parsed else parsed
                    if isinstance(ai_data, dict):
                        pat["learned_method"] = "crawl4ai_llm_hybrid"
                        pat["ai_model"] = llm_model
                except Exception:
                    ai_data = {}

            if isinstance(ai_data, dict):
                if ai_data.get("title_css_selector"):
                    sel = str(ai_data["title_css_selector"]).strip()
                    if sel and sel not in pat["title_selectors"]:
                        pat["title_selectors"].insert(0, sel)
                if ai_data.get("price_css_selector"):
                    sel = str(ai_data["price_css_selector"]).strip()
                    if sel and sel not in pat["price_selectors"]:
                        pat["price_selectors"].insert(0, sel)
                if ai_data.get("availability_css_selector"):
                    sel = str(ai_data["availability_css_selector"]).strip()
                    if sel and sel not in pat["availability_selectors"]:
                        pat["availability_selectors"].insert(0, sel)
                if ai_data.get("price") is not None and ext.get("price") is None:
                    ext["price"] = _parse_number(str(ai_data["price"]))
                if ai_data.get("title") and not ext.get("title"):
                    ext["title"] = str(ai_data["title"])

        # If homepage/category URL had no single-product price, crawl discovered product links automatically
        if (extracted.get("price") is None or not extracted.get("title")) and not sample_product_url.strip():
            candidates = _pick_candidate_product_links(base_url, crawl["links"])
            for cand_url in candidates:
                cand_crawl = await _crawl4ai_fetch(cand_url, llm_api_key=llm_api_key, llm_model=llm_model)
                if not cand_crawl["success"] or not cand_crawl["html"]:
                    continue
                cand_pat, cand_ext = _learn_dom_pattern(cand_crawl["html"], cand_crawl["url"])
                _apply_ai_hints(cand_crawl, cand_pat, cand_ext)
                if cand_ext.get("price") is not None and cand_ext.get("title"):
                    pattern = cand_pat
                    extracted = cand_ext
                    discovered = True
                    break
        else:
            _apply_ai_hints(crawl, pattern, extracted)

        return crawl["url"], pattern, extracted, discovered

    final_url, pattern, extracted, discovered = asyncio.run(_run_learning())

    if extracted.get("price") is None:
        raise RuntimeError(
            "Crawl4AI crawled the page but could not detect a product price. "
            "Try providing a direct sample product page URL from this store."
        )

    sample_url = pattern.get("sample_url") or final_url
    item_code = make_item_code(sample_url, domain)
    sample = ScrapedProduct(
        asin=item_code,
        url=sample_url,
        title=extracted.get("title") or f"{display_name} Item {item_code}",
        price=float(extracted["price"]),
        list_price=None,
        currency=(extracted.get("currency") or currency or "SAR").upper(),
        availability=extracted.get("availability") or "In Stock",
        image_url=extracted.get("image_url") or "",
        rating=None,
        review_count=None,
    )
    return LearnedStoreResult(
        name=display_name,
        domain=domain,
        base_url=base_url,
        currency=sample.currency,
        pattern=pattern,
        sample_product=sample,
        discovered_from_homepage=discovered,
    )


def scrape_product_with_store(url: str, store: dict[str, Any] | None = None) -> ScrapedProduct:
    """Scrape a product URL using either fast Amazon.sa parser or Crawl4AI + the store's learned pattern."""
    cleaned = url.strip().strip('"').strip("'")
    if not cleaned.startswith(("http://", "https://")):
        cleaned = "https://" + cleaned.lstrip("/")

    domain, _ = extract_domain(cleaned)
    if "amazon.sa" in domain and (not store or not store.get("pattern", {}).get("uses_browser")):
        return scrape_amazon_sa(cleaned)

    pattern = (store or {}).get("pattern") or {}
    crawl = asyncio.run(_crawl4ai_fetch(cleaned))
    if not crawl["success"] or not crawl["html"]:
        raise RuntimeError(f"Crawl4AI failed for {cleaned}: {crawl['error_message']}")

    soup = BeautifulSoup(crawl["html"], "lxml")
    json_ld = _extract_json_ld_product(soup) if pattern.get("uses_json_ld", True) else {}

    title = json_ld.get("title", "")
    if not title:
        for sel in pattern.get("title_selectors") or ["h1", "#productTitle"]:
            el = soup.select_one(sel)
            if el:
                txt = el.get("content") if el.name == "meta" else el.get_text(" ", strip=True)
                if txt:
                    title = txt.strip()
                    break

    price: Optional[float] = None
    for sel in pattern.get("price_selectors") or ['[itemprop="price"]', '[class*="price" i]']:
        for el in soup.select(sel):
            cls_str = " ".join(el.get("class") or []).lower()
            if any(bad in cls_str for bad in STRIKE_CLASS_HINTS):
                continue
            raw_txt = el.get("content") if el.name == "meta" else el.get_text(" ", strip=True)
            parsed = _parse_number(raw_txt)
            if parsed is not None:
                price = parsed
                break
        if price is not None:
            break

    if price is None:
        price = json_ld.get("price")

    if price is None:
        # Fallback: re-run DOM pattern learner on live rendered HTML
        _, fallback_ext = _learn_dom_pattern(crawl["html"], cleaned)
        price = fallback_ext.get("price")
        if not title:
            title = fallback_ext.get("title", "")

    if price is None:
        raise RuntimeError(f"Could not extract price from {cleaned} using learned store pattern.")

    availability = json_ld.get("availability") or "In Stock"
    for sel in pattern.get("availability_selectors") or []:
        el = soup.select_one(sel)
        if el:
            txt = el.get_text(" ", strip=True)
            if txt and len(txt) <= 60:
                availability = txt
                break

    image_url = json_ld.get("image_url") or ""
    if not image_url:
        for sel in pattern.get("image_selectors") or ['meta[property="og:image"]', "img"]:
            el = soup.select_one(sel)
            if el:
                src = el.get("content") if el.name == "meta" else (el.get("data-old-hires") or el.get("src") or "")
                if src and not src.startswith("data:"):
                    image_url = urljoin(cleaned, src)
                    break

    item_code = make_item_code(cleaned, domain)
    return ScrapedProduct(
        asin=item_code,
        url=cleaned,
        title=title or f"{domain} Item {item_code}",
        price=float(price),
        list_price=None,
        currency=(store or {}).get("currency") or json_ld.get("currency") or "SAR",
        availability=availability,
        image_url=image_url,
        rating=None,
        review_count=None,
    )
