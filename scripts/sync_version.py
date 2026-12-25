#!/usr/bin/env python3
"""Единый источник версии — version.json в корне репозитория.

Скрипт синхронизирует производные копии версии:
- VERSION (полная строка, напр. 1.0.1-preview.2)
- pubspec.yaml (числовое ядро + build: 1.0.1+2)
- packaging/installer.iss MyAppVersion (только числовое ядро: 1.0.1)
- fallback-версия и тег превью-релиза в python_backend/main.py
- ссылка на релиз в python_backend/static/js/frontend_variants.js и site/index.html

Запуск: python scripts/sync_version.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def replace_once(path: Path, pattern: str, build_replacement, label: str) -> None:
    text = path.read_text(encoding="utf-8-sig")
    new_text, count = re.subn(pattern, build_replacement, text, count=1)
    if count == 0:
        print(f"WARN: не найдено место для {label} в {path.relative_to(ROOT)}")
        return
    if new_text != text:
        path.write_text(new_text, encoding="utf-8")
        print(f"updated {label}: {path.relative_to(ROOT)}")


def main() -> int:
    version_data = json.loads((ROOT / "version.json").read_text(encoding="utf-8-sig"))
    version = str(version_data.get("version", "")).strip().lstrip("v")
    match = re.match(r"(\d+)\.(\d+)\.(\d+)(?:-([A-Za-z]+)\.?(\d+))?", version)
    if not match:
        print(f"ERROR: не разбирается версия в version.json: {version!r}")
        return 1
    core = f"{match.group(1)}.{match.group(2)}.{match.group(3)}"
    build = match.group(5) or "1"
    pubspec_version = f"{core}+{build}"

    (ROOT / "VERSION").write_text(version + "\n", encoding="utf-8")
    print(f"updated VERSION -> {version}")

    replace_once(ROOT / "pubspec.yaml", r"(?m)^version:\s*\S+", lambda m: f"version: {pubspec_version}", "pubspec version")
    replace_once(ROOT / "packaging" / "installer.iss", r'(#define MyAppVersion\s+")([^"]+)(")', lambda m: f"{m.group(1)}{core}{m.group(3)}", "installer version")
    replace_once(
        ROOT / "python_backend" / "main.py",
        r'("version":\s*")[^"]+(")',
        lambda m: f"{m.group(1)}{version}{m.group(2)}",
        "main.py fallback version",
    )
    replace_once(
        ROOT / "python_backend" / "main.py",
        r"(releases/tag/v)[0-9A-Za-z.\-]+",
        lambda m: f"{m.group(1)}{version}",
        "main.py preview release URL",
    )
    replace_once(
        ROOT / "python_backend" / "static" / "js" / "frontend_variants.js",
        r"(releases/tag/v)[0-9A-Za-z.\-]+",
        lambda m: f"{m.group(1)}{version}",
        "web UI release URL",
    )
    replace_once(
        ROOT / "site" / "index.html",
        r"(releases/tag/v)[0-9A-Za-z.\-]+",
        lambda m: f"{m.group(1)}{version}",
        "site release URL",
    )
    print(f"OK: версия {version} (pubspec {pubspec_version}, installer {core})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
