"""Regression tests for the `force_claude` routing parameter.

`force_claude` must actually force Claude on for every query class; before
the fix it had no effect (`use_claude=True or force_claude` is always True
and the other branches hardcoded `False`).
"""

import pytest

from core.router import IntelligentRouter, QueryComplexity


@pytest.fixture
def router():
    return IntelligentRouter()


def test_force_claude_enables_claude_on_simple_query(router):
    decision = router.make_routing_decision("Hola", force_claude=True)
    assert decision.complexity == QueryComplexity.SIMPLE
    assert decision.use_claude is True


def test_force_claude_enables_claude_on_moderate_query(router):
    decision = router.make_routing_decision("explain algoritmo", force_claude=True)
    assert decision.complexity == QueryComplexity.MODERATE
    assert decision.use_claude is True


def test_force_claude_enables_claude_on_complex_query(router):
    decision = router.make_routing_decision("def foo(): pass", force_claude=True)
    assert decision.complexity == QueryComplexity.COMPLEX
    assert decision.use_claude is True


def test_force_claude_false_keeps_default_routing(router):
    simple = router.make_routing_decision("Hola", force_claude=False)
    assert simple.use_claude is False
    complex_ = router.make_routing_decision("def foo(): pass", force_claude=False)
    assert complex_.use_claude is False


def test_mystical_queries_always_use_claude(router):
    decision = router.make_routing_decision(
        "sefer raziel kabbalah", force_claude=False
    )
    assert decision.complexity == QueryComplexity.MYSTICAL
    assert decision.use_claude is True
