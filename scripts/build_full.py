#!/usr/bin/env python3
"""
build_full.py — Dựng tự động bộ phân phối của unslop-text v7.2.1 (AgentSea · Apache-2.0):
  1. UNSLOP-TEXT-full.md           (bản gộp đầy đủ 1 tệp cho công cụ đọc một file)
  2. dist/unslop-text-compact.md   (bản rút gọn tối ưu token cho hộp thoại ngắn)
  3. dist/unslop-text-skill.zip    (gói ZIP sạch đặt SKILL.md, rules, references, scripts)

Dùng:
    python3 scripts/build_full.py            # dựng cả 3 gói
    python3 scripts/build_full.py --check    # chỉ kiểm kê kích thước, không ghi
"""
from __future__ import annotations

import pathlib
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_FULL = ROOT / "UNSLOP-TEXT-full.md"
DIST_DIR = ROOT / "dist"
OUT_COMPACT = DIST_DIR / "unslop-text-compact.md"
OUT_ZIP = DIST_DIR / "unslop-text-skill.zip"
SKIP = {OUT_FULL.name, "build_full.py", "install_hosts.py"}


def strip_frontmatter(text: str) -> str:
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            return text[end + 4:].lstrip("\n")
    return text


def collect_full() -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    skill = ROOT / "SKILL.md"
    if skill.exists():
        files.append(skill)
    for pat in ("references/*.md", "references/giong/*.md", "rules/*.json", "scripts/*.py", "evals/*.json"):
        files += sorted(p for p in ROOT.glob(pat) if p.name not in SKIP)
    return files


def build_full_doc() -> str:
    parts = [
        "# UNSLOP-TEXT v7.2.1 — bản gộp một tệp (AgentSea · Apache-2.0)\n",
        "Bản gộp tự sinh từ cây gói (https://github.com/teddyloco/unslop-text). Sửa nội dung ở tệp gốc rồi chạy lại "
        "`python3 scripts/build_full.py`; không sửa trực tiếp tệp này.\n",
    ]
    for path in collect_full():
        rel = path.relative_to(ROOT).as_posix()
        text = strip_frontmatter(path.read_text(encoding="utf-8"))
        if path.suffix == ".py":
            body = f"# FILE: {rel}\n\n```python\n{text.strip()}\n```\n"
        elif path.suffix == ".json":
            body = f"# FILE: {rel}\n\n```json\n{text.strip()}\n```\n"
        else:
            body = f"# FILE: {rel}\n\n{text.strip()}\n"
        parts.append(body)
    return "\n\n---\n\n".join(parts)


def build_compact_doc() -> str:
    core_files = [
        ROOT / "SKILL.md",
        ROOT / "references" / "nguoi-that-va-ai.md",
        ROOT / "references" / "anti-slop.md",
        ROOT / "references" / "cong-xuat-ban.md",
        ROOT / "references" / "khuon-viet-va-spacing.md",
        ROOT / "references" / "kich-ban-va-chu-tren-anh.md",
        ROOT / "references" / "chuyen-doi-va-ke-chuyen.md",
        ROOT / "references" / "ghostwriting-va-brand-voice.md",
        ROOT / "references" / "phuong-ngu-3-mien-va-ban-sac.md",
        ROOT / "references" / "market-viral-research-va-concept-matrix.md",
        ROOT / "references" / "tam-ly-va-ban-dia-hoa-quoc-te.md",
        ROOT / "references" / "bai-viet-chuan-xin.md",
    ]
    parts = ["# UNSLOP-TEXT v7.2.1 — bản rút gọn (AgentSea · Apache-2.0)\n"]
    for p in core_files:
        if p.exists():
            rel = p.relative_to(ROOT).as_posix()
            parts.append(f"## {rel}\n\n{strip_frontmatter(p.read_text(encoding='utf-8')).strip()}\n")
    return "\n\n---\n\n".join(parts)


ZIP_INCLUDE_GLOBS = [
    "SKILL.md", "README.md", "LICENSE", "NOTICE", "TRADEMARKS.md", "CITATION.cff", "llms.txt",
    "rules/*.json", "references/*.md", "references/giong/*.md",
    "scripts/*.py", "bin/*", "evals/*.json", "benchmarks/*.json",
]


def _collect_zip_sources() -> list[tuple[str, pathlib.Path]]:
    items: list[tuple[str, pathlib.Path]] = []
    seen: set[str] = set()
    for pat in ZIP_INCLUDE_GLOBS:
        for p in sorted(ROOT.glob(pat)):
            if not p.is_file() or p.name.startswith("."):
                continue
            rel = p.relative_to(ROOT).as_posix()
            if rel in seen:
                continue
            seen.add(rel)
            items.append((f"unslop-text/{rel}", p))
    return items


def build_zip(out_path: pathlib.Path) -> int:
    items = _collect_zip_sources()
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arcname, p in items:
            zf.write(p, arcname=arcname)
    return len(items)


def _zip_matches_sources(zip_path: pathlib.Path) -> bool:
    if not zip_path.exists():
        return False
    expected = _collect_zip_sources()
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            names = [n for n in zf.namelist() if not n.endswith("/")]
            if names != [arc for arc, _ in expected]:
                return False
            for arc, src in expected:
                if zf.read(arc) != src.read_bytes():
                    return False
    except zipfile.BadZipFile:
        return False
    return True


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    full_doc = build_full_doc()
    compact_doc = build_compact_doc()
    print(f"full: {len(collect_full())} tệp, {len(full_doc):,} ký tự | compact: {len(compact_doc):,} ký tự")
    if "--check" in args:
        stale = []
        if not OUT_FULL.exists() or OUT_FULL.read_text(encoding="utf-8") != full_doc:
            stale.append(OUT_FULL.relative_to(ROOT).as_posix())
        if not OUT_COMPACT.exists() or OUT_COMPACT.read_text(encoding="utf-8") != compact_doc:
            stale.append(OUT_COMPACT.relative_to(ROOT).as_posix())
        if not _zip_matches_sources(OUT_ZIP):
            stale.append(OUT_ZIP.relative_to(ROOT).as_posix())
        if stale:
            print(f"STALE: cần chạy lại `python3 scripts/build_full.py` cho: {', '.join(stale)}", file=sys.stderr)
            return 1
        print("OK: các tệp dist khớp 100% với mã nguồn.")
        return 0
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    OUT_FULL.write_text(full_doc, encoding="utf-8")
    OUT_COMPACT.write_text(compact_doc, encoding="utf-8")
    zip_count = build_zip(OUT_ZIP)
    print(f"ghi {OUT_FULL.relative_to(ROOT)} ({OUT_FULL.stat().st_size:,} B)")
    print(f"ghi {OUT_COMPACT.relative_to(ROOT)} ({OUT_COMPACT.stat().st_size:,} B)")
    print(f"ghi {OUT_ZIP.relative_to(ROOT)} ({OUT_ZIP.stat().st_size:,} B, {zip_count} tệp)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
