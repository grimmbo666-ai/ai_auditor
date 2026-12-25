"""Сравнение двух версий документа на уровне абзацев/строк (difflib)."""

import difflib
import re
from typing import Dict, List


def _paragraphs(text: str) -> List[str]:
    return [line.strip() for line in re.split(r"\n\s*\n|\n", text or "") if line.strip()]


def compare_texts(text1: str, text2: str) -> Dict:
    old = _paragraphs(text1)
    new = _paragraphs(text2)

    added: List[Dict] = []
    removed: List[Dict] = []
    changed: List[Dict] = []

    matcher = difflib.SequenceMatcher(a=old, b=new, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        if tag == "delete":
            removed.extend({"text": line, "type": "removed"} for line in old[i1:i2])
        elif tag == "insert":
            added.extend({"text": line, "type": "added"} for line in new[j1:j2])
        elif tag == "replace":
            old_block = old[i1:i2]
            new_block = new[j1:j2]
            for before, after in zip(old_block, new_block):
                changed.append({"before": before, "after": after, "text": after, "type": "changed"})
            removed.extend({"text": line, "type": "removed"} for line in old_block[len(new_block):])
            added.extend({"text": line, "type": "added"} for line in new_block[len(old_block):])

    return {
        "added": added,
        "removed": removed,
        "changed": changed,
        "stats": {
            "total_changes": len(added) + len(removed) + len(changed),
            "added_count": len(added),
            "removed_count": len(removed),
            "changed_count": len(changed),
        },
    }


def compare_documents(text1: str, text2: str) -> Dict:
    """Compare two documents (paragraph-level diff)."""
    return compare_texts(text1, text2)
