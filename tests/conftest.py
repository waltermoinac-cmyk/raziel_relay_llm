"""Shared pytest configuration."""
import importlib.util

# The research field test needs the optional academic dependencies from
# requirements.txt and network access; skip collecting it when they are absent
# so the offline suite runs with requirements-server.txt and requirements-dev.txt.
collect_ignore = []
if importlib.util.find_spec("scholarly") is None or importlib.util.find_spec("faiss") is None:
    collect_ignore.append("test_wisdom_research.py")
