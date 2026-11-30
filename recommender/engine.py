"""Product recommender: turn a Report's alerts into explained, ranked product suggestions.

Content-based scoring. Every catalog product says how strongly it helps each issue label (`treats`, 0..1).
An issue's weight is the strongest alert for that label: severity weight x alert confidence. A product's score is
the sum over issues of issue_weight x treats[label]. We then pick the top products with a per-category cap so the
list is not five bottles of the same thing. Links are store SEARCH links built from a query (never a hard-coded
product page, which could go stale or be wrong).
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Iterable, Optional
from urllib.parse import quote_plus

from core import labels as L
from core.schemas import Alert, Report

CATALOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "catalog.json")
SEVERITY_WEIGHT = {"info": 0.5, "warning": 1.0, "critical": 1.5}
STORES = {
    "Amazon": "https://www.amazon.com/s?k={q}",
    "Chewy": "https://www.chewy.com/s?query={q}",
}
MAX_PRODUCTS = 6
MAX_PER_CATEGORY = 2
MIN_SCORE = 0.15


@dataclass
class Product:
    id: str
    name: str
    brand: str
    category: str
    description: str
    treats: dict[str, float]
    how_to: str = ""
    caution: str = ""
    query: str = ""
    url: str = ""          # verified product page (optional; falls back to store searches)
    image_url: str = ""    # verified product image (optional)

    def links(self) -> dict[str, str]:
        """'View product' (if we have a verified page) first, then one search link per store."""
        q = quote_plus(self.query or self.name)
        out = {"View product": self.url} if self.url else {}
        out.update({f"Search {store}": url.format(q=q) for store, url in STORES.items()})
        return out


@dataclass
class Recommendation:
    product: Product
    score: float
    helps_with: list[str]            # issue labels this product addresses for this report
    links: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict:
        p = self.product
        return {"id": p.id, "name": p.name, "brand": p.brand, "category": p.category,
                "description": p.description, "how_to": p.how_to, "caution": p.caution,
                "image_url": p.image_url, "score": round(self.score, 3), "helps_with": self.helps_with,
                "links": self.links}


@dataclass
class Plan:
    issues: list[str]                # labels, most urgent first
    first_steps: dict[str, list[str]]
    products: list[Recommendation]
    disclaimer: str

    def to_dict(self) -> dict:
        return {"issues": self.issues, "first_steps": self.first_steps,
                "products": [r.to_dict() for r in self.products], "disclaimer": self.disclaimer}


def load_catalog(path: str = CATALOG_PATH) -> tuple[list[Product], dict, str]:
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    products = []
    for p in raw["products"]:
        bad = set(p["treats"]) - set(L.ALL_LABELS)
        if bad:
            raise ValueError(f"catalog product {p['id']!r} uses unknown labels {bad}")
        products.append(Product(**p))
    steps = raw.get("first_steps", {})
    bad = set(steps) - set(L.ALL_LABELS)
    if bad:
        raise ValueError(f"catalog first_steps uses unknown labels {bad}")
    return products, steps, raw.get("disclaimer", "")


def issue_weights(alerts: Iterable[Alert]) -> dict[str, float]:
    """label -> weight of its strongest alert (severity weight x confidence)."""
    out: dict[str, float] = {}
    for a in alerts:
        if a.label not in L.ALL_LABELS:
            continue
        w = SEVERITY_WEIGHT.get(a.severity, 1.0) * max(0.0, min(1.0, a.confidence))
        out[a.label] = max(out.get(a.label, 0.0), w)
    return out


def recommend(report: Report, catalog_path: str = CATALOG_PATH, max_products: int = MAX_PRODUCTS) -> Plan:
    """Build a Plan for `report`. No alerts -> an empty plan (nothing to fix)."""
    products, steps, disclaimer = load_catalog(catalog_path)
    weights = issue_weights(report.alerts)
    if not weights:
        return Plan([], {}, [], disclaimer)
    issues = sorted(weights, key=lambda l: -weights[l])
    scored = []
    for p in products:
        score = sum(weights[l] * p.treats.get(l, 0.0) for l in weights)
        if score >= MIN_SCORE:
            scored.append(Recommendation(p, score, [l for l in issues if p.treats.get(l, 0) > 0], p.links()))
    scored.sort(key=lambda r: (-r.score, r.product.id))
    picked, per_cat = [], {}
    for r in scored:
        if len(picked) >= max_products:
            break
        if per_cat.get(r.product.category, 0) >= MAX_PER_CATEGORY:
            continue
        per_cat[r.product.category] = per_cat.get(r.product.category, 0) + 1
        picked.append(r)
    return Plan(issues, {l: steps.get(l, []) for l in issues}, picked, disclaimer)


def format_text(plan: Plan) -> list[str]:
    """Plain-text lines for the CLI."""
    if not plan.issues:
        return ["No issues found, so no products are suggested."]
    lines = ["What you can do:"]
    for l in plan.issues:
        lines.append(f"  {l.replace('_', ' ').capitalize()}:")
        lines += [f"    - {s}" for s in plan.first_steps.get(l, [])]
    lines.append("Suggested products:")
    for r in plan.products:
        lines.append(f"  * {r.product.name} ({r.product.category}) for {', '.join(h.replace('_', ' ') for h in r.helps_with)}")
        for store, url in r.links.items():
            lines.append(f"      {store}: {url}")
        if r.product.caution:
            lines.append(f"      Caution: {r.product.caution}")
    lines.append(plan.disclaimer)
    return lines
