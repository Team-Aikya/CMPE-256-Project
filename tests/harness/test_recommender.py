"""Product recommender (owner: P1)."""
import json
from urllib.parse import quote_plus

import pytest

from core import labels as L
from core.schemas import Alert, Report
from recommender import engine, format_text, load_catalog, recommend


def A(label, sev="warning", conf=0.9):
    return Alert(label=label, severity=sev, confidence=conf, t_start=0, t_end=5)


def names(plan):
    return [r.product.id for r in plan.products]


def test_catalog_is_valid_and_covers_every_label():
    products, steps, disclaimer = load_catalog()
    assert disclaimer and len({p.id for p in products}) == len(products)
    for l in L.ALL_LABELS:
        assert steps.get(l), f"no first steps for {l}"
        assert any(p.treats.get(l, 0) >= 0.5 for p in products), f"no product helps {l}"


def test_no_alerts_means_empty_plan():
    plan = recommend(Report("c"))
    assert plan.issues == [] and plan.products == [] and "No issues" in format_text(plan)[0]


@pytest.mark.parametrize("label,expected", [("white_spots", "ich_med_1"), ("fin_damage", "fin_rot_med"),
                                            ("fungus_patch", "fungus_med"), ("surface_gasping", "air_pump")])
def test_specific_disease_gets_its_specific_product_first(label, expected):
    plan = recommend(Report("c", alerts=[A(label)]))
    assert names(plan)[0] == expected and plan.issues == [label]


def test_severity_and_confidence_change_the_ranking():
    plan = recommend(Report("c", alerts=[A("white_spots", "info", 0.4), A("surface_gasping", "critical", 0.95)]))
    assert plan.issues[0] == "surface_gasping" and names(plan)[0] == "air_pump"


def test_list_is_capped_and_diverse():
    alerts = [A(l) for l in L.ALL_LABELS]
    plan = recommend(Report("c", alerts=alerts))
    assert len(plan.products) <= engine.MAX_PRODUCTS
    cats = [r.product.category for r in plan.products]
    assert all(cats.count(c) <= engine.MAX_PER_CATEGORY for c in set(cats))
    assert all(r.score >= engine.MIN_SCORE and r.helps_with for r in plan.products)


def test_links_are_store_searches_with_the_query():
    plan = recommend(Report("c", alerts=[A("white_spots")]))
    r = plan.products[0]
    assert r.links["Search Amazon"] == "https://www.amazon.com/s?k=" + quote_plus(r.product.query)
    assert r.links["Search Chewy"].startswith("https://www.chewy.com/s?query=")
    json.dumps(plan.to_dict())  # serialisable


def test_unknown_label_and_bad_catalog(tmp_path):
    assert recommend(Report("c", alerts=[A("nonsense")])).products == []
    bad = tmp_path / "c.json"
    bad.write_text(json.dumps({"products": [{"id": "x", "name": "x", "brand": "", "category": "c", "description": "",
                                             "treats": {"made_up": 1.0}}]}))
    with pytest.raises(ValueError):
        load_catalog(str(bad))


def test_verified_urls_are_https_and_listed_first():
    products, _, _ = load_catalog()
    for p in products:
        assert not p.url or p.url.startswith("https://"), p.id
        assert not p.image_url or p.image_url.startswith("https://"), p.id
        links = p.links()
        assert (next(iter(links)) == "View product") == bool(p.url)
