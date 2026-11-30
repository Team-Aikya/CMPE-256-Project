"""Product images: downloaded once, cached on disk (data/product_images/), never required.
`get_image(product)` returns image bytes or None (no url, offline, bad response). Set AQUAWATCH_OFFLINE=1 to never
touch the network (tests). Prefetch everything with: python -m recommender.images"""
from __future__ import annotations

import hashlib
import os
import urllib.request
from typing import Optional

from recommender.engine import Product, load_catalog

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(ROOT, "data", "product_images")
MAX_BYTES = 3_000_000
UA = "Mozilla/5.0 (compatible; AquaWatch demo)"


def _path(p: Product) -> str:
    return os.path.join(CACHE_DIR, f"{p.id}-{hashlib.sha1(p.image_url.encode()).hexdigest()[:8]}.img")


def get_image(p: Product, timeout: float = 6.0) -> Optional[bytes]:
    if not p.image_url:
        return None
    path = _path(p)
    if os.path.isfile(path):
        with open(path, "rb") as f:
            return f.read()
    if os.environ.get("AQUAWATCH_OFFLINE") == "1":
        return None
    try:
        req = urllib.request.Request(p.image_url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - https URL from our own catalog
            if not (r.headers.get("Content-Type") or "").startswith("image/"):
                return None
            data = r.read(MAX_BYTES + 1)
        if not data or len(data) > MAX_BYTES:
            return None
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        return data
    except Exception:  # noqa: BLE001 - an image is decoration; never break the page
        return None


if __name__ == "__main__":
    products, _, _ = load_catalog()
    for prod in products:
        print(f"{prod.id:20} {'ok' if get_image(prod) else 'no image'}")
