"""Offline regression tests for query classification, routing and fallback."""

import pytest

from core.router import IntelligentRouter, QueryComplexity, route_query


CASES = [
    ("Hola", QueryComplexity.SIMPLE, (True, False, False)),
    ("¿Cómo estás?", QueryComplexity.SIMPLE, (True, False, False)),
    ("¿Puedes explicarme cómo funciona un algoritmo?",
     QueryComplexity.MODERATE, (True, True, False)),
    ("Necesito optimizar el performance de mi aplicación",
     QueryComplexity.MODERATE, (True, True, False)),
    ("def factorial(n): return 1 if n == 0 else n * factorial(n-1). ¿Cómo optimizar esto?",
     QueryComplexity.COMPLEX, (True, True, False)),
    ("Tengo un sistema con algoritmos complejos y estructuras de datos avanzadas",
     QueryComplexity.COMPLEX, (True, True, False)),
    ("¿Qué dice el Sefer Raziel sobre la iluminación espiritual?",
     QueryComplexity.MYSTICAL, (True, True, True)),
    ("Cuéntame sobre la sabiduría del ángel Raziel y la transformación de la conciencia",
     QueryComplexity.MYSTICAL, (True, True, True)),
]


def models(decision):
    return decision.use_gemini, decision.use_gpt4o, decision.use_claude


@pytest.fixture
def router():
    return IntelligentRouter()


@pytest.mark.parametrize("query,expected,expected_models", CASES)
def test_classification(router, query, expected, expected_models):
    complexity, keywords = router.classify_query(query)
    assert complexity == expected
    assert isinstance(keywords, list)


@pytest.mark.parametrize("tier", ["free", "premium"])
@pytest.mark.parametrize("query,expected,expected_models", CASES)
def test_routing(query, expected, expected_models, tier):
    decision = route_query(query, tier)
    assert decision.complexity == expected
    assert models(decision) == expected_models
    expected_tier = {
        QueryComplexity.SIMPLE: "free",
        QueryComplexity.MODERATE: tier,
        QueryComplexity.COMPLEX: "premium",
        QueryComplexity.MYSTICAL: "premium",
    }[expected]
    assert decision.tier == expected_tier


@pytest.mark.parametrize(
    "failed,expected_models,expected_tier",
    [
        ("claude", (True, True, False), "premium"),
        ("gemini", (False, True, True), "premium"),
        ("gpt4o", (True, False, False), "free"),
    ],
)
def test_fallback(router, failed, expected_models, expected_tier):
    original = router.make_routing_decision("¿Qué dice el Sefer Raziel?", "premium")
    fallback = router.handle_fallback(original, failed, RuntimeError("test failure"))
    assert fallback is not original
    assert fallback.complexity == original.complexity
    assert models(fallback) == expected_models
    assert fallback.tier == expected_tier
    assert models(original) == (True, True, True)
    assert original.tier == "premium"
    assert router.get_fallback_stats() == {
        "total_fallbacks": 1, "by_model": {failed: 1}
    }


def test_fallback_statistics(router):
    assert router.get_fallback_stats() == {"total_fallbacks": 0, "by_model": {}}
    original = router.make_routing_decision("¿Qué dice el Sefer Raziel?", "premium")
    for failed in ("claude", "claude", "gemini"):
        router.handle_fallback(original, failed, RuntimeError("test failure"))
    assert router.get_fallback_stats() == {
        "total_fallbacks": 3, "by_model": {"claude": 2, "gemini": 1}
    }
    assert IntelligentRouter().get_fallback_stats() == {
        "total_fallbacks": 0, "by_model": {}
    }
