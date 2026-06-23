#!/usr/bin/env python3
"""用于本地文件夹整理规划的只读扫描工具。"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import html
import json
import mimetypes
import os
from pathlib import Path
import re
import sys
import zipfile
from xml.etree import ElementTree


TEXT_EXTENSIONS = {
    ".txt", ".md", ".markdown", ".csv", ".tsv", ".json", ".jsonl", ".yaml", ".yml",
    ".xml", ".html", ".htm", ".css", ".js", ".ts", ".tsx", ".jsx", ".py", ".rb",
    ".go", ".rs", ".java", ".c", ".cpp", ".h", ".hpp", ".sh", ".zsh", ".bash",
    ".sql", ".log", ".ini", ".conf", ".toml", ".rtf",
}

SKIP_DIR_NAMES = {
    ".git", ".svn", ".hg", "node_modules", ".venv", "venv", "__pycache__",
    ".local-folder-organizer-agent",
}

SKIP_DIR_SUFFIXES = {
    ".app", ".bundle", ".framework", ".sketchplugin", ".fig", ".xcassets",
}


def sha256_file(path: Path, max_bytes: int | None = None) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        remaining = max_bytes
        while True:
            if remaining is None:
                chunk = f.read(1024 * 1024)
            elif remaining <= 0:
                break
            else:
                chunk = f.read(min(1024 * 1024, remaining))
                remaining -= len(chunk)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def read_text_file(path: Path, max_chars: int) -> tuple[str, str]:
    raw = path.read_bytes()
    for encoding in ("utf-8", "utf-8-sig", "gb18030", "latin-1"):
        try:
            text = raw.decode(encoding)
            return clean_text(text, max_chars), f"text:{encoding}"
        except UnicodeDecodeError:
            continue
    return "", "unreadable-text"


def clean_text(text: str, max_chars: int) -> str:
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max_chars]


def extract_docx(path: Path, max_chars: int) -> tuple[str, str]:
    try:
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml")
        root = ElementTree.fromstring(xml)
        pieces = []
        for node in root.iter():
            if node.tag.endswith("}t") and node.text:
                pieces.append(node.text)
        return clean_text(" ".join(pieces), max_chars), "docx"
    except Exception as exc:  # noqa: BLE001
        return "", f"docx-error:{type(exc).__name__}"


def extract_xlsx(path: Path, max_chars: int) -> tuple[str, str]:
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            shared = []
            if "xl/sharedStrings.xml" in names:
                root = ElementTree.fromstring(z.read("xl/sharedStrings.xml"))
                for node in root.iter():
                    if node.tag.endswith("}t") and node.text:
                        shared.append(node.text)
            preview = " ".join(shared[:200])
        return clean_text(preview, max_chars), "xlsx-shared-strings"
    except Exception as exc:  # noqa: BLE001
        return "", f"xlsx-error:{type(exc).__name__}"


def extract_pdf(path: Path, max_chars: int) -> tuple[str, str]:
    try:
        from pypdf import PdfReader  # type: ignore

        reader = PdfReader(str(path))
        pieces = []
        for page in reader.pages[:5]:
            pieces.append(page.extract_text() or "")
            if sum(len(p) for p in pieces) >= max_chars:
                break
        return clean_text(" ".join(pieces), max_chars), "pdf:pypdf"
    except Exception as exc:  # noqa: BLE001
        return "", f"pdf-unavailable:{type(exc).__name__}"


def image_info(path: Path) -> dict:
    try:
        from PIL import Image  # type: ignore

        with Image.open(path) as img:
            return {"width": img.width, "height": img.height, "mode": img.mode}
    except Exception:
        return {}


def extract_preview(path: Path, max_chars: int) -> tuple[str, str, dict]:
    ext = path.suffix.lower()
    extra: dict = {}
    if ext in TEXT_EXTENSIONS:
        text, status = read_text_file(path, max_chars)
    elif ext == ".docx":
        text, status = extract_docx(path, max_chars)
    elif ext in {".xlsx", ".xlsm"}:
        text, status = extract_xlsx(path, max_chars)
    elif ext == ".pdf":
        text, status = extract_pdf(path, max_chars)
    elif ext in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".tif", ".tiff", ".bmp", ".heic"}:
        text, status = "", "image"
        extra["image"] = image_info(path)
    else:
        text, status = "", "binary-or-unsupported"
    return text, status, extra


def should_skip_dir(name: str, include_hidden: bool, include_packages: bool) -> bool:
    if name in SKIP_DIR_NAMES:
        return True
    if not include_hidden and name.startswith("."):
        return True
    if not include_packages and any(name.lower().endswith(suffix) for suffix in SKIP_DIR_SUFFIXES):
        return True
    return False


def iter_files(root: Path, include_hidden: bool, include_packages: bool) -> list[Path]:
    files: list[Path] = []
    for current, dirs, names in os.walk(root):
        current_path = Path(current)
        dirs[:] = [
            d for d in dirs
            if not should_skip_dir(d, include_hidden, include_packages)
        ]
        for name in names:
            if not include_hidden and name.startswith("."):
                continue
            files.append(current_path / name)
    return files


def scan(root: Path, max_files: int, max_text_chars: int, include_hidden: bool, include_packages: bool, hash_limit_mb: int) -> dict:
    root = root.resolve()
    all_files = iter_files(root, include_hidden, include_packages)
    limited_files = all_files[:max_files]
    files = []
    hashes: dict[str, list[str]] = {}
    warnings = []
    if len(all_files) > max_files:
        warnings.append(f"发现 {len(all_files)} 个文件；本次只扫描前 {max_files} 个。")

    for path in limited_files:
        try:
            stat = path.stat()
            rel = path.relative_to(root).as_posix()
            digest = sha256_file(path) if stat.st_size <= hash_limit_mb * 1024 * 1024 else None
            if digest:
                hashes.setdefault(digest, []).append(rel)
            preview, status, extra = extract_preview(path, max_text_chars)
            mime, _ = mimetypes.guess_type(path.name)
            record = {
                "path": rel,
                "name": path.name,
                "extension": path.suffix.lower(),
                "size_bytes": stat.st_size,
                "modified_at": dt.datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
                "mime_guess": mime,
                "sha256": digest,
                "content_status": status,
                "text_preview": preview,
            }
            record.update(extra)
            files.append(record)
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"已跳过 {path}：{type(exc).__name__}: {exc}")

    duplicate_groups = [
        {"sha256": digest, "paths": paths}
        for digest, paths in hashes.items()
        if len(paths) > 1
    ]

    return {
        "root": str(root),
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "file_count_seen": len(all_files),
        "file_count_scanned": len(files),
        "warnings": warnings,
        "files": files,
        "duplicate_groups": duplicate_groups,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="为文件夹整理规划做只读扫描。", add_help=False)
    required = parser.add_argument_group("位置参数")
    optional = parser.add_argument_group("选项")
    optional.add_argument("-h", "--help", action="help", help="显示帮助信息并退出。")
    required.add_argument("folder", help="要扫描的文件夹。")
    optional.add_argument("--max-files", type=int, default=1000, help="最多扫描的文件数量。")
    optional.add_argument("--max-text-chars", type=int, default=2000, help="每个文件最多提取的文本预览字符数。")
    optional.add_argument("--include-hidden", action="store_true", help="包含隐藏文件和隐藏文件夹。")
    optional.add_argument("--include-packages", action="store_true", help="扫描 .app、.sketchplugin 等包/应用目录内部资源。")
    optional.add_argument("--hash-limit-mb", type=int, default=256, help="小于等于该大小的文件才计算哈希，单位 MB。")
    optional.add_argument("--json", dest="json_path", help="把扫描结果写入这个 JSON 文件。")
    args = parser.parse_args()

    root = Path(args.folder).expanduser()
    if not root.exists() or not root.is_dir():
        print(f"文件夹不存在，或不是有效文件夹：{root}", file=sys.stderr)
        return 2

    result = scan(root, args.max_files, args.max_text_chars, args.include_hidden, args.include_packages, args.hash_limit_mb)
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if args.json_path:
        Path(args.json_path).expanduser().write_text(payload, encoding="utf-8")
    else:
        print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
