"""LOCKED (owner: P1). Switch each stage between MOCK and REAL.

Select real stages with the env var REAL (comma list of stage names or member ids, or "all"):
    REAL=perception,behavior      REAL=p2,p3      REAL=all      (unset -> everything is a mock)
Real classes are imported from the paths below. Do not import member packages anywhere else.
"""
from __future__ import annotations

import importlib
import os
from typing import Iterable, Optional

from core import interfaces

STAGES = ("perception", "behavior", "disease", "fusion")

# EXACT class names and file paths the registry imports. Constructors take no arguments.
REAL_PATHS = {
    "perception": "p2.perception:Perception",
    "behavior": "p3.behavior:BehaviorAnalyzer",
    "disease": "p4.disease:DiseaseClassifier",
    "fusion": "p3.fusion:AlertFusion",
}
MOCK_PATHS = {
    "perception": "core.mocks:MockPerception",
    "behavior": "core.mocks:MockBehaviorAnalyzer",
    "disease": "core.mocks:MockDiseaseClassifier",
    "fusion": "core.mocks:MockAlertFusion",
}
OWNER = {"perception": "p2", "behavior": "p3", "disease": "p4", "fusion": "p3"}
MEMBER_STAGES = {
    "p1": [],
    "p2": ["perception"],
    "p3": ["behavior", "fusion"],
    "p4": ["disease"],
}


class RegistryMissing(Exception):
    """The real module/class does not exist yet (member has not written it)."""


class RegistryError(Exception):
    """The real module exists but is broken (import error inside it, bad constructor, wrong base class)."""


def parse_real(spec: Optional[str]) -> set[str]:
    if not spec:
        return set()
    out: set[str] = set()
    for tok in (t.strip().lower() for t in spec.split(",") if t.strip()):
        if tok == "all":
            out |= set(STAGES)
        elif tok in STAGES:
            out.add(tok)
        elif tok in MEMBER_STAGES:
            out |= set(MEMBER_STAGES[tok])
        else:
            raise ValueError(f"unknown stage/member in REAL: {tok!r}")
    return out


def load_class(path: str, stage: str, *, real: bool):
    mod_name, cls_name = path.split(":")
    try:
        mod = importlib.import_module(mod_name)
    except ModuleNotFoundError as e:
        top = mod_name.split(".")
        if e.name in {mod_name, top[0]}:  # the member's own module is absent -> not written yet
            raise RegistryMissing(f"{mod_name} not found") from e
        raise RegistryError(f"{mod_name} failed to import: {e!r}") from e
    except Exception as e:  # syntax errors etc.
        raise RegistryError(f"{mod_name} failed to import: {e!r}") from e
    cls = getattr(mod, cls_name, None)
    if cls is None:
        raise RegistryMissing(f"{mod_name}.{cls_name} not found")
    if not (isinstance(cls, type) and issubclass(cls, interfaces.INTERFACES[stage])):
        raise RegistryError(f"{path} must subclass core.interfaces.{interfaces.INTERFACES[stage].__name__}")
    return cls


def make(stage: str, real: bool):
    cls = load_class((REAL_PATHS if real else MOCK_PATHS)[stage], stage, real=real)
    try:
        return cls()
    except Exception as e:
        raise RegistryError(f"{stage}: constructor must take no args and not raise: {e!r}") from e


class Registry:
    """`Registry()` reads env REAL; `Registry(real={"perception"})` is explicit; `Registry(real=set())` all mocks."""

    def __init__(self, real: Optional[Iterable[str]] = None):
        self.real: set[str] = set(real) if real is not None else parse_real(os.environ.get("REAL"))
        bad = self.real - set(STAGES)
        if bad:
            raise ValueError(f"unknown stages: {bad}")
        self._inst: dict = {}

    def get(self, stage: str):
        if stage not in self._inst:
            self._inst[stage] = make(stage, stage in self.real)
        return self._inst[stage]

    def modes(self) -> dict[str, str]:
        return {s: ("real" if s in self.real else "mock") for s in STAGES}
