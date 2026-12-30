"""
AI Natural Language Search Service (EV-15 — Sprint 3).
Primary AI COTS component: Google Gemini 2.5 Flash REST API (when GEMINI_API_KEY is set).
Reliability backup:
  1. Local rule-based natural language intent parser (works offline / without API key).
  2. Version 1.0 keyword SQL LIKE search (final safety fallback).

Privacy rule: Only the search query string and compact public product fields
(id, name, category, color, price) are sent to Gemini API. User names, emails,
passwords, addresses, and payment details are NEVER sent.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request

import product_service
from db import get_connection

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_TIMEOUT_SEC = float(os.environ.get("GEMINI_TIMEOUT_SEC", "8"))

COLORS = ["red", "black", "blue", "white", "silver", "yellow", "green", "brown", "gold"]

CATEGORY_SYNONYMS = {
    "Shoes": ["shoe", "shoes", "sneaker", "sneakers", "boot", "boots", "trainer", "trainers", "loafer", "loafers", "footwear"],
    "Electronics": ["electronic", "electronics", "earbud", "earbuds", "headphone", "headphones", "audio", "watch", "speaker", "bluetooth", "wireless"],
    "Clothing": ["clothing", "clothes", "shirt", "shirts", "polo", "jacket", "jackets", "hoodie", "hoodies", "winter", "wear", "warm"],
    "Home": ["home", "kitchen", "timer", "braille", "label", "labels", "bottle", "water bottle"],
    "Groceries": ["grocery", "groceries", "food", "tea", "coffee", "honey", "drink"],
}

STOPWORDS = {
    "i", "want", "need", "show", "me", "find", "a", "an", "the", "for", "with",
    "in", "of", "to", "under", "below", "less", "than", "above", "over", "more",
    "cheap", "cheaper", "cheapest", "budget", "affordable", "low", "price",
    "expensive", "best", "good", "please", "give", "some", "my", "is", "are",
    "rs", "pkr", "rupees",
}


def build_gemini_payload(query, catalog):
    compact_catalog = [
        {"id": p["id"], "name": p["name"], "category": p["category"], "color": p["color"], "price": p["price"]}
        for p in catalog
    ]
    prompt = (
        "You are a shopping search assistant for visually impaired users on EchoVision.\n"
        f"User search query: {query}\n"
        f"Available products (JSON): {json.dumps(compact_catalog)}\n\n"
        "Return ONLY valid JSON with keys:\n"
        '  "product_ids": list of matching product integer IDs ranked best first,\n'
        '  "summary": short 1-sentence spoken-friendly summary explaining the match.\n'
    )
    return {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 250},
    }


def _call_gemini_api(query, catalog, api_key):
    model = os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    timeout = float(os.environ.get("GEMINI_TIMEOUT_SEC", str(GEMINI_TIMEOUT_SEC)))
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = build_gemini_payload(query, catalog)
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    raw_text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
    raw_text = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text, flags=re.IGNORECASE).strip()
    parsed = json.loads(raw_text)
    ids = [int(x) for x in parsed.get("product_ids", [])]
    summary = str(parsed.get("summary", "")).strip()
    return ids, summary, model


def parse_local_intent(query):
    q = (query or "").lower().strip()
    filters = {
        "category": None,
        "color": None,
        "max_price": None,
        "min_price": None,
        "sort": None,
        "keywords": [],
    }

    # Price patterns: "under 3000", "below 5000", "less than 2500"
    m_max = re.search(r"(?:under|below|less than|max|budget of)\s*(?:rs\.?|pkr)?\s*(\d{3,6})", q)
    if m_max:
        filters["max_price"] = int(m_max.group(1))

    m_min = re.search(r"(?:above|over|more than|min)\s*(?:rs\.?|pkr)?\s*(\d{3,6})", q)
    if m_min:
        filters["min_price"] = int(m_min.group(1))

    if any(word in q for word in ("cheap", "cheaper", "cheapest", "budget", "affordable", "low price")):
        filters["sort"] = "price_asc"
        if filters["max_price"] is None:
            filters["max_price"] = 3500
    elif any(word in q for word in ("expensive", "premium", "highest price")):
        filters["sort"] = "price_desc"

    for color in COLORS:
        if re.search(rf"\b{color}\b", q):
            filters["color"] = color.capitalize()
            break

    words = re.findall(r"[a-z]+", q)
    for cat, synonyms in CATEGORY_SYNONYMS.items():
        if any(w in synonyms for w in words):
            filters["category"] = cat
            break

    all_syns = {s for syns in CATEGORY_SYNONYMS.values() for s in syns}
    filters["keywords"] = [
        w for w in words
        if w not in STOPWORDS and w not in COLORS and w not in all_syns and len(w) > 2
    ]
    return filters


def _apply_local_filters(catalog, filters):
    matches = []
    for p in catalog:
        score = 0
        if filters["category"]:
            if p["category"].lower() != filters["category"].lower():
                continue
            score += 3
        if filters["color"]:
            if p["color"].lower() != filters["color"].lower():
                continue
            score += 3
        if filters["max_price"] is not None:
            if p["price"] > filters["max_price"]:
                continue
            score += 1
        if filters["min_price"] is not None:
            if p["price"] < filters["min_price"]:
                continue
            score += 1
        if filters["keywords"]:
            hay = f"{p['name']} {p['description']} {p['category']} {p['color']}".lower()
            kw_hits = sum(1 for kw in filters["keywords"] if kw in hay)
            if kw_hits == 0 and not (filters["category"] or filters["color"]):
                continue
            score += kw_hits * 2
        matches.append((score, p))

    if filters["sort"] == "price_asc":
        matches.sort(key=lambda item: (item[1]["price"], -item[0]))
    elif filters["sort"] == "price_desc":
        matches.sort(key=lambda item: (-item[1]["price"], -item[0]))
    else:
        matches.sort(key=lambda item: (-item[0], item[1]["price"]))

    return [p for _, p in matches]


def _log_search(query, mode, result_count, latency_ms, db_path=None):
    try:
        conn = get_connection(db_path)
        conn.execute(
            "INSERT INTO ai_search_logs (query, mode, result_count, latency_ms) VALUES (?, ?, ?, ?)",
            (query, mode, result_count, latency_ms),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass


def ai_search(query, db_path=None, api_key=None):
    start = time.perf_counter()
    query = (query or "").strip()
    if not query:
        return {
            "products": product_service.list_products(db_path=db_path),
            "count": 18,
            "mode": "all",
            "filters": {},
            "summary": "Showing all available products.",
            "latency_ms": 0,
        }

    catalog = product_service.list_products(db_path=db_path)
    key = api_key if api_key is not None else os.environ.get("GEMINI_API_KEY", "").strip()
    mode = "local-nlp-fallback"
    results = []
    filters = {}
    summary = ""
    warning = None
    model_used = None

    # 1. Try live Gemini API if configured
    if key:
        try:
            ids, ai_summary, model_used = _call_gemini_api(query, catalog, key)
            by_id = {p["id"]: p for p in catalog}
            results = [by_id[i] for i in ids if i in by_id]
            mode = "gemini-api"
            summary = ai_summary or f"Found {len(results)} matching product(s) using Gemini AI."
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError, json.JSONDecodeError) as exc:
            warning = f"Gemini API unavailable ({exc.__class__.__name__}); switched to backup search."

    # 2. Local rule-based natural language fallback
    if mode != "gemini-api":
        filters = parse_local_intent(query)
        has_intent = any([
            filters["category"], filters["color"],
            filters["max_price"] is not None, filters["min_price"] is not None,
            bool(filters["keywords"]),
        ])
        if has_intent:
            results = _apply_local_filters(catalog, filters)
            mode = "local-nlp-fallback"
            parts = []
            if filters["color"]:
                parts.append(f"color {filters['color']}")
            if filters["category"]:
                parts.append(f"category {filters['category']}")
            if filters["max_price"] is not None:
                parts.append(f"price under Rs. {filters['max_price']:,}")
            if filters["min_price"] is not None:
                parts.append(f"price above Rs. {filters['min_price']:,}")
            if filters["sort"] == "price_asc":
                parts.append("sorted lowest price first")
            if results:
                detail = ", ".join(parts) if parts else f"'{query}'"
                summary = f"Found {len(results)} item(s) matching {detail}."
            else:
                # 3. Final keyword safety fallback
                results = product_service.list_products(query=query, db_path=db_path)
                if results:
                    mode = "keyword-fallback"
                    summary = f"Showing {len(results)} keyword match(es) for '{query}'."
                else:
                    summary = f"No items found matching {', '.join(parts) if parts else query}."
        else:
            results = product_service.list_products(query=query, db_path=db_path)
            mode = "keyword-fallback"
            summary = f"Showing {len(results)} keyword match(es) for '{query}'."

    latency_ms = round((time.perf_counter() - start) * 1000, 1)
    _log_search(query, mode, len(results), latency_ms, db_path=db_path)

    return {
        "products": results,
        "count": len(results),
        "mode": mode,
        "model": model_used,
        "filters": filters,
        "summary": summary,
        "warning": warning,
        "latency_ms": latency_ms,
    }
