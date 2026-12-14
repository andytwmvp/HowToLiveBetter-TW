"""Resolve pre-rewrite commit IDs without changing historical evidence records."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
REWRITE_MAP = ROOT / "tools/tw/git-history-rewrite-map.json"


@lru_cache(maxsize=1)
def _original_to_rewritten() -> dict[str, str]:
    data = json.loads(REWRITE_MAP.read_text(encoding="utf-8"))
    mapping = data.get("original_to_rewritten")
    if not isinstance(mapping, dict):
        raise ValueError("歷史提交對照表格式不符")
    for original, rewritten in mapping.items():
        if (not isinstance(original, str) or len(original) != 40
                or any(character not in "0123456789abcdef" for character in original)
                or not isinstance(rewritten, str) or len(rewritten) != 40
                or any(character not in "0123456789abcdef" for character in rewritten)):
            raise ValueError("歷史提交對照表含有無效的 Git SHA")
    return mapping


def rewritten_revision(revision: str) -> str:
    """Return the filtered equivalent of a recorded pre-rewrite revision."""
    return _original_to_rewritten().get(revision, revision)


def rewritten_git_object_spec(spec: str) -> str:
    """Resolve ``REV:path`` (or a bare revision) for reads from rewritten history."""
    revision, separator, path = spec.partition(":")
    resolved = rewritten_revision(revision)
    return resolved + separator + path
