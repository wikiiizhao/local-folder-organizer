#!/usr/bin/env python3
"""把本地文件夹整理方案渲染成 Markdown 目录树。"""

from __future__ import annotations

import argparse
import json
from pathlib import PurePosixPath
from typing import Any


class Node(dict):
    pass


def child(node: Node, name: str) -> Node:
    children = node.setdefault("children", {})
    if name not in children:
        children[name] = Node(files=0, children={})
    return children[name]


def add_target(root: Node, target: str) -> None:
    path = PurePosixPath(target)
    parts = [part for part in path.parts if part not in {"", "."}]
    if not parts:
        return
    node = root
    for part in parts[:-1]:
        node = child(node, part)
    node["files"] = node.get("files", 0) + 1


def total_files(node: Node) -> int:
    return node.get("files", 0) + sum(total_files(c) for c in node.get("children", {}).values())


def render_node(name: str, node: Node, prefix: str = "", is_last: bool = True) -> list[str]:
    connector = "└── " if is_last else "├── "
    count = total_files(node)
    line = f"{prefix}{connector}📁 {name}/（共 {count} 项）"
    lines = [line]
    next_prefix = prefix + ("    " if is_last else "│   ")
    children = sorted(node.get("children", {}).items(), key=lambda item: item[0].lower())
    for index, (child_name, child_node) in enumerate(children):
        lines.extend(render_node(child_name, child_node, next_prefix, index == len(children) - 1))
    direct_files = node.get("files", 0)
    if direct_files and children:
        lines.append(f"{next_prefix}└── 📁 直接文件（共 {direct_files} 项）")
    return lines


def render(plan: dict[str, Any], root_label: str | None = None) -> str:
    tree = Node(files=0, children={})
    skipped = 0
    for op in plan.get("operations", []):
        op_type = op.get("op")
        if op_type in {"move", "rename"} and op.get("target"):
            add_target(tree, op["target"])
        elif op_type == "stage_delete" and op.get("source"):
            add_target(tree, f"_整理待删除_待确认/{op['source']}")
        else:
            skipped += 1

    label = root_label or "整理后"
    lines = [f"📁 {label}/（共 {total_files(tree)} 项）"]
    children = sorted(tree.get("children", {}).items(), key=lambda item: item[0].lower())
    for index, (name, node) in enumerate(children):
        lines.extend(render_node(name, node, "", index == len(children) - 1))
    if skipped:
        lines.append(f"未纳入目录树的待确认/跳过项：{skipped} 个")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="把整理方案渲染成 Markdown 目录树。", add_help=False)
    required = parser.add_argument_group("位置参数")
    optional = parser.add_argument_group("选项")
    optional.add_argument("-h", "--help", action="help", help="显示帮助信息并退出。")
    required.add_argument("plan_json", help="整理方案 JSON 的路径。")
    optional.add_argument("--root-label", default="整理后", help="目录树根节点名称。")
    args = parser.parse_args()

    with open(args.plan_json, encoding="utf-8") as f:
        plan = json.load(f)
    print(render(plan, args.root_label))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
