"""Shared fixtures for the verification checks."""

from __future__ import annotations

import pytest

from harness import tally
from harness.repo import REPO, variant_of


@pytest.fixture
def repo():
    return REPO


def _variant(ex: str) -> str:
    try:
        return variant_of(ex)
    except LookupError as e:
        message = str(e)
    pytest.fail(message, pytrace=False)


def _ready(variant: str, services: bool = True) -> None:
    """Fail clearly, not with a stack trace, if a toolchain or service is missing."""
    try:
        if variant == "py":
            tally.tally_python()
        else:
            tally.node()
        if services:
            tally.check_services()
    except tally.Unavailable as e:
        pytest.fail(str(e), pytrace=False)


@pytest.fixture
def ver01_variant():
    v = _variant("VER-01")
    _ready(v)
    return v


@pytest.fixture
def ver02_variant():
    v = _variant("VER-02")
    _ready(v, services=False)
    return v


@pytest.fixture
def ver03_variant():
    v = _variant("VER-03")
    _ready(v)
    return v


@pytest.fixture
def ver04_variant():
    return _variant("VER-04")


@pytest.fixture
def ver05_variant():
    v = _variant("VER-05")
    if v == "ts":
        from ver05 import runner
        try:
            runner.node_ready()
        except tally.Unavailable as e:
            pytest.fail(str(e), pytrace=False)
    return v


@pytest.fixture
def ver06_variant():
    v = _variant("VER-06")
    _ready(v)
    return v


@pytest.fixture
def ver07_variant():
    v = _variant("VER-07")
    _ready(v)
    return v


@pytest.fixture
def ver08_variant():
    v = _variant("VER-08")
    _ready(v)
    return v


@pytest.fixture
def ver09_variant():
    v = _variant("VER-09")
    _ready(v)
    return v


@pytest.fixture
def ver10_variant():
    v = _variant("VER-10")
    _ready(v)
    return v


@pytest.fixture
def ver11_variant():
    v = _variant("VER-11")
    _ready(v)
    return v


@pytest.fixture
def ver12_variant():
    v = _variant("VER-12")
    _ready(v)
    return v
