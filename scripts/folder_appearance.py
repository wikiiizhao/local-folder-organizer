#!/usr/bin/env python3
"""Safely preview and apply macOS folder colors and system symbols."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile


MIN_MACOS = (11, 0)
CUSTOM_ICON_FLAG = 0x0400

COLOR_PRESETS = {
    "默认": None,
    "系统默认": None,
    "default": None,
    "system": None,
    "灰": "#8E8E93",
    "灰色": "#8E8E93",
    "gray": "#8E8E93",
    "grey": "#8E8E93",
    "红": "#E94B4B",
    "红色": "#E94B4B",
    "red": "#E94B4B",
    "橙": "#F28C28",
    "橙色": "#F28C28",
    "orange": "#F28C28",
    "黄": "#F2C94C",
    "黄色": "#F2C94C",
    "yellow": "#F2C94C",
    "绿": "#45A857",
    "绿色": "#45A857",
    "green": "#45A857",
    "青": "#38A8B8",
    "青色": "#38A8B8",
    "cyan": "#38A8B8",
    "teal": "#38A8B8",
    "蓝": "#3D8BDB",
    "蓝色": "#3D8BDB",
    "blue": "#3D8BDB",
    "紫": "#8E62C7",
    "紫色": "#8E62C7",
    "purple": "#8E62C7",
    "粉": "#E96BA8",
    "粉色": "#E96BA8",
    "pink": "#E96BA8",
    "棕": "#9A6A4F",
    "棕色": "#9A6A4F",
    "brown": "#9A6A4F",
    "深灰": "#636366",
    "dark gray": "#636366",
    "dark grey": "#636366",
    "深红": "#B93636",
    "dark red": "#B93636",
    "深橙": "#C46A18",
    "dark orange": "#C46A18",
    "深黄": "#B38A20",
    "dark yellow": "#B38A20",
    "深绿": "#2F7D3D",
    "dark green": "#2F7D3D",
    "深青": "#267987",
    "dark cyan": "#267987",
    "dark teal": "#267987",
    "深蓝": "#2867A5",
    "dark blue": "#2867A5",
    "深紫": "#674391",
    "dark purple": "#674391",
    "深粉": "#B94A82",
    "dark pink": "#B94A82",
    "深棕": "#6F4938",
    "dark brown": "#6F4938",
}

SYMBOL_PRESETS = {
    "工作": "briefcase.fill",
    "办公": "briefcase.fill",
    "公文包": "briefcase.fill",
    "work": "briefcase.fill",
    "项目": "square.stack.3d.up.fill",
    "project": "square.stack.3d.up.fill",
    "文档": "doc.fill",
    "文件": "doc.fill",
    "document": "doc.fill",
    "docs": "doc.fill",
    "照片": "photo.fill",
    "图片": "photo.fill",
    "photo": "photo.fill",
    "image": "photo.fill",
    "相机": "camera.fill",
    "camera": "camera.fill",
    "视频": "film.fill",
    "video": "film.fill",
    "音乐": "music.note",
    "music": "music.note",
    "下载": "arrow.down.circle.fill",
    "download": "arrow.down.circle.fill",
    "上传": "arrow.up.circle.fill",
    "upload": "arrow.up.circle.fill",
    "归档": "archivebox.fill",
    "档案": "archivebox.fill",
    "archive": "archivebox.fill",
    "代码": "chevron.left.forwardslash.chevron.right",
    "编程": "chevron.left.forwardslash.chevron.right",
    "code": "chevron.left.forwardslash.chevron.right",
    "设计": "paintpalette.fill",
    "design": "paintpalette.fill",
    "财务": "banknote.fill",
    "钱": "banknote.fill",
    "finance": "banknote.fill",
    "收藏": "star.fill",
    "星标": "star.fill",
    "favorite": "star.fill",
    "重要": "exclamationmark.circle.fill",
    "提醒": "exclamationmark.circle.fill",
    "important": "exclamationmark.circle.fill",
    "私密": "lock.fill",
    "安全": "lock.fill",
    "private": "lock.fill",
    "共享": "person.2.fill",
    "团队": "person.2.fill",
    "shared": "person.2.fill",
    "学习": "graduationcap.fill",
    "教育": "graduationcap.fill",
    "school": "graduationcap.fill",
    "家": "house.fill",
    "家庭": "house.fill",
    "home": "house.fill",
    "旅行": "airplane",
    "travel": "airplane",
    "云": "cloud.fill",
    "云端": "cloud.fill",
    "cloud": "cloud.fill",
    "时间": "clock.fill",
    "最近": "clock.fill",
    "time": "clock.fill",
    "灵感": "lightbulb.fill",
    "想法": "lightbulb.fill",
    "idea": "lightbulb.fill",
    "书": "book.closed.fill",
    "阅读": "book.closed.fill",
    "book": "book.closed.fill",
    "游戏": "gamecontroller.fill",
    "game": "gamecontroller.fill",
    "健康": "heart.fill",
    "爱心": "heart.fill",
    "health": "heart.fill",
    "邮件": "envelope.fill",
    "mail": "envelope.fill",
    "购物": "cart.fill",
    "shopping": "cart.fill",
    "工具": "wrench.and.screwdriver.fill",
    "设置": "gearshape.fill",
    "settings": "gearshape.fill",
}

PROTECTED_EXACT = {
    Path("/"),
    Path("/Applications"),
    Path("/Library"),
    Path("/System"),
    Path("/Users"),
    Path("/bin"),
    Path("/sbin"),
    Path("/usr"),
    Path("/var"),
    Path("/private"),
}

PACKAGE_SUFFIXES = {
    ".app",
    ".bundle",
    ".framework",
    ".plugin",
    ".sketchplugin",
}


class AppearanceError(ValueError):
    """Expected validation or execution error."""


def normalized_key(value: str, suffixes: tuple[str, ...]) -> str:
    key = value.strip().casefold()
    for suffix in suffixes:
        if key.endswith(suffix) and len(key) > len(suffix):
            key = key[: -len(suffix)].strip()
            break
    return key


def normalize_color(value: str | None) -> str | None:
    if value is None:
        return None
    key = normalized_key(value, ("颜色", "色", "color"))
    if key in COLOR_PRESETS:
        return COLOR_PRESETS[key]
    match = re.fullmatch(r"#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})", key)
    if not match:
        raise AppearanceError(f"不支持的颜色：{value!r}。可使用预设名称或 #RRGGBB。")
    digits = match.group(1).upper()
    if len(digits) == 3:
        digits = "".join(char * 2 for char in digits)
    return f"#{digits}"


def normalize_symbol(value: str | None) -> str | None:
    if value is None:
        return None
    key = normalized_key(value, ("系统图标", "图标", "符号", "icon", "symbol"))
    if not key:
        raise AppearanceError("系统符号不能为空。")
    return SYMBOL_PRESETS.get(key, key)


def macos_version() -> tuple[int, int]:
    try:
        raw = subprocess.run(
            ["/usr/bin/sw_vers", "-productVersion"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        raw = platform.mac_ver()[0]
    try:
        major, minor, *_ = (int(part) for part in raw.split("."))
    except (TypeError, ValueError):
        raise AppearanceError("无法读取 macOS 版本。") from None
    return major, minor


def ensure_macos() -> tuple[int, int]:
    if sys.platform != "darwin":
        raise AppearanceError("文件夹外观功能仅支持 macOS。")
    version = macos_version()
    if version < MIN_MACOS:
        raise AppearanceError("文件夹系统符号功能需要 macOS 11 或更高版本。")
    return version


def is_protected(path: Path) -> bool:
    if path in PROTECTED_EXACT:
        return True
    try:
        path.relative_to("/System")
        return True
    except ValueError:
        return False


def validate_folder(path_arg: str) -> Path:
    raw = Path(path_arg).expanduser()
    if raw.is_symlink():
        raise AppearanceError(f"默认不跟随符号链接：{raw}")
    path = raw.resolve()
    if not path.exists():
        raise AppearanceError(f"文件夹不存在：{path}")
    if not path.is_dir():
        raise AppearanceError(f"目标不是文件夹：{path}")
    if is_protected(path):
        raise AppearanceError(f"拒绝修改系统保护目录：{path}")
    if not os.access(path, os.W_OK):
        raise AppearanceError(f"文件夹不可写：{path}")
    return path


def discover_folders(path_args: list[str], recursive: bool) -> list[Path]:
    folders: list[Path] = []
    seen: set[Path] = set()
    for path_arg in path_args:
        root = validate_folder(path_arg)
        candidates = [root]
        if recursive:
            for current, dirnames, _filenames in os.walk(root):
                current_path = Path(current)
                dirnames[:] = sorted(
                    name
                    for name in dirnames
                    if not name.startswith(".")
                    and not (current_path / name).is_symlink()
                    and (current_path / name).suffix.casefold() not in PACKAGE_SUFFIXES
                )
                candidates.extend(current_path / name for name in dirnames)
        for candidate in candidates:
            resolved = candidate.resolve()
            if resolved not in seen:
                validate_folder(str(resolved))
                seen.add(resolved)
                folders.append(resolved)
    return folders


def has_custom_icon(path: Path) -> bool:
    result = subprocess.run(
        ["/usr/bin/xattr", "-px", "com.apple.FinderInfo", str(path)],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        detail = result.stderr.strip()
        if "No such xattr" in detail:
            return False
        raise AppearanceError(f"无法读取 FinderInfo：{path}: {detail}")
    try:
        finder_info = bytes.fromhex("".join(result.stdout.split()))
    except ValueError as exc:
        raise AppearanceError(f"FinderInfo 格式无效：{path}") from exc
    if len(finder_info) < 10:
        return False
    finder_flags = int.from_bytes(finder_info[8:10], byteorder="big")
    return bool(finder_flags & CUSTOM_ICON_FLAG)


def appkit_helper() -> Path:
    helper = Path(__file__).with_name("folder_appearance.js")
    if not helper.exists():
        raise AppearanceError(f"缺少底层脚本：{helper}")
    if not Path("/usr/bin/osascript").exists():
        raise AppearanceError("未找到系统 JavaScript for Automation 运行环境：/usr/bin/osascript")
    return helper


def run_appkit(arguments: list[str]) -> str:
    command = ["/usr/bin/osascript", "-l", "JavaScript", str(appkit_helper()), *arguments]
    result = subprocess.run(command, check=False, capture_output=True, text=True)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise AppearanceError(detail or f"AppKit 操作失败，退出码 {result.returncode}。")
    return result.stdout.strip()


def check_symbol(symbol: str | None) -> None:
    if symbol:
        run_appkit(["check-symbol", symbol])


def preview_destination(requested: str | None, folders: list[Path]) -> tuple[Path, bool]:
    if requested:
        output = Path(requested).expanduser().resolve()
        if output.exists():
            raise AppearanceError(f"预览文件已存在，拒绝覆盖：{output}")
        if not output.parent.exists() or not output.parent.is_dir():
            raise AppearanceError(f"预览目录不存在：{output.parent}")
        if not os.access(output.parent, os.W_OK):
            raise AppearanceError(f"预览目录不可写：{output.parent}")
        is_automatic = False
    else:
        descriptor, name = tempfile.mkstemp(
            prefix="folder-appearance-preview-",
            suffix=".png",
        )
        os.close(descriptor)
        output = Path(name).resolve()
        is_automatic = True

    for folder in folders:
        try:
            output.relative_to(folder)
        except ValueError:
            continue
        if is_automatic:
            output.unlink(missing_ok=True)
        raise AppearanceError(f"预览文件必须位于目标文件夹之外：{output}")
    return output, is_automatic


def render_preview(
    requested: str | None,
    folders: list[Path],
    color: str | None,
    symbol: str | None,
    emoji: str | None,
) -> Path:
    output, is_automatic = preview_destination(requested, folders)
    try:
        run_appkit(
            [
                "render",
                color or "-",
                symbol or "-",
                emoji or "-",
                str(output),
            ]
        )
    except AppearanceError:
        if is_automatic:
            output.unlink(missing_ok=True)
        raise
    return output


def list_presets() -> int:
    colors: dict[str, list[str]] = {}
    for alias, value in COLOR_PRESETS.items():
        label = value or "system-default"
        colors.setdefault(label, []).append(alias)
    symbols: dict[str, list[str]] = {}
    for alias, value in SYMBOL_PRESETS.items():
        symbols.setdefault(value, []).append(alias)
    print(json.dumps({"colors": colors, "symbols": symbols}, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="安全预演或执行 macOS 文件夹颜色/系统符号修改。")
    parser.add_argument("folders", nargs="*", help="一个或多个目标文件夹。")
    parser.add_argument("--color", help="颜色预设（如蓝色、purple）或 #RRGGBB；省略则保留系统底色。")
    icon_group = parser.add_mutually_exclusive_group()
    icon_group.add_argument("--symbol", help="常用别名（如公文包、照片）或 SF Symbol 名称。")
    icon_group.add_argument("--emoji", help="叠加的 emoji。")
    parser.add_argument("--reset", action="store_true", help="恢复 Finder 默认文件夹图标。")
    parser.add_argument("--recursive", action="store_true", help="同时处理所有子文件夹；只在用户明确要求时使用。")
    parser.add_argument("--replace-existing-custom-icon", action="store_true", help="允许覆盖已有自定义图标。")
    parser.add_argument("--execute", action="store_true", help="真正修改文件夹；默认只做 dry-run。")
    preview_group = parser.add_mutually_exclusive_group()
    preview_group.add_argument("--preview-output", help="把外观预览 PNG 写到指定的新文件。")
    preview_group.add_argument("--no-preview", action="store_true", help="不生成预览；仅用于自动化测试或用户明确拒绝时。")
    parser.add_argument("--list-presets", action="store_true", help="输出支持的颜色和系统符号别名。")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if args.list_presets:
        return list_presets()
    if not args.folders:
        raise AppearanceError("至少需要一个目标文件夹。")
    if args.reset and (args.color or args.symbol or args.emoji):
        raise AppearanceError("--reset 不能与 --color、--symbol 或 --emoji 同时使用。")
    if not args.reset and not any((args.color, args.symbol, args.emoji)):
        raise AppearanceError("请指定 --color、--symbol、--emoji，或使用 --reset。")
    if args.emoji is not None and (not args.emoji.strip() or len(args.emoji) > 16):
        raise AppearanceError("--emoji 必须是长度不超过 16 个字符的非空字符串。")

    version = ensure_macos()
    color = normalize_color(args.color)
    symbol = normalize_symbol(args.symbol)
    if not args.reset:
        check_symbol(symbol)
    folders = discover_folders(args.folders, args.recursive)
    preview_path = None
    should_preview = (
        not args.reset
        and not args.no_preview
        and (not args.execute or args.preview_output is not None)
    )
    if should_preview:
        preview_path = render_preview(
            args.preview_output,
            folders,
            color,
            symbol,
            args.emoji,
        )

    operations = []
    blocking_errors = []
    for folder in folders:
        custom_icon = has_custom_icon(folder)
        if custom_icon and not args.reset and not args.replace_existing_custom_icon:
            blocking_errors.append(
                f"{folder} 已有自定义图标；如用户明确确认覆盖，请使用 --replace-existing-custom-icon。"
            )
        operations.append(
            {
                "action": "reset" if args.reset else "set",
                "folder": str(folder),
                "color": None if args.reset else color,
                "symbol": None if args.reset else symbol,
                "emoji": None if args.reset else args.emoji,
                "has_custom_icon": custom_icon,
                "will_replace_custom_icon": bool(
                    custom_icon and not args.reset and args.replace_existing_custom_icon
                ),
            }
        )

    mode = "executed" if args.execute else "dry-run"
    if blocking_errors:
        output = {
            "mode": "blocked",
            "platform": {"macOS": ".".join(map(str, version))},
            "target_count": len(operations),
            "preview_path": str(preview_path) if preview_path else None,
            "operations": operations,
            "errors": blocking_errors,
        }
        print(json.dumps(output, ensure_ascii=False, indent=2))
        return 2

    if args.execute:
        for operation in operations:
            if args.reset:
                run_appkit(["reset", operation["folder"]])
            else:
                run_appkit(
                    [
                        "set",
                        operation["folder"],
                        color or "-",
                        symbol or "-",
                        args.emoji or "-",
                    ]
                )
            operation["status"] = "applied"

    output = {
        "mode": mode,
        "platform": {"macOS": ".".join(map(str, version))},
        "target_count": len(operations),
        "recursive": args.recursive,
        "preview_path": str(preview_path) if preview_path else None,
        "operations": operations,
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AppearanceError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        raise SystemExit(2) from None
