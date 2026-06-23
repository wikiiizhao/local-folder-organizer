#!/usr/bin/env python3
"""带安全护栏地执行已确认的本地文件夹整理方案。"""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
import shutil
import sys


SUPPORTED_OPS = {"move", "rename", "stage_delete", "needs_review"}


def timestamp() -> str:
    return dt.datetime.now().strftime("%Y%m%d_%H%M%S")


def safe_join(root: Path, rel: str) -> Path:
    if not rel or Path(rel).is_absolute():
        raise ValueError(f"路径必须是相对路径：{rel!r}")
    candidate = (root / rel).resolve()
    root_resolved = root.resolve()
    try:
        candidate.relative_to(root_resolved)
    except ValueError as exc:
        raise ValueError(f"路径越出了整理根目录：{rel!r}") from exc
    return candidate


def ensure_plan(plan: dict) -> tuple[Path, list[dict]]:
    if "root" not in plan:
        raise ValueError("整理方案必须包含 root。")
    root = Path(plan["root"]).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise ValueError(f"root 不存在或不是文件夹：{root}")
    operations = plan.get("operations")
    if not isinstance(operations, list):
        raise ValueError("整理方案中的 operations 必须是列表。")
    for i, op in enumerate(operations, start=1):
        if op.get("op") not in SUPPORTED_OPS:
            raise ValueError(f"第 {i} 个操作类型不支持：{op.get('op')!r}")
        if "source" not in op:
            raise ValueError(f"第 {i} 个操作缺少 source。")
        safe_join(root, op["source"])
        if op.get("op") in {"move", "rename"}:
            if "target" not in op:
                raise ValueError(f"第 {i} 个操作缺少 target。")
            safe_join(root, op["target"])
    return root, operations


def build_action(root: Path, op: dict, delete_root: Path | None) -> dict:
    op_type = op["op"]
    source = safe_join(root, op["source"])
    if op_type in {"move", "rename"}:
        target = safe_join(root, op["target"])
    elif op_type == "stage_delete":
        if delete_root is None:
            raise ValueError("stage_delete 操作需要 delete_root。")
        target = delete_root / op["source"]
    else:
        target = None
    return {
        "op": op_type,
        "source": source,
        "target": target,
        "reason": op.get("reason", ""),
        "source_rel": op["source"],
        "target_rel": op.get("target"),
    }


def validate_actions(actions: list[dict], allow_delete: bool) -> list[str]:
    errors = []
    planned_targets = set()
    for action in actions:
        op_type = action["op"]
        source: Path = action["source"]
        target: Path | None = action["target"]
        if op_type == "needs_review":
            continue
        if op_type == "stage_delete" and not allow_delete:
            errors.append(f"stage_delete 需要 --allow-delete：{action['source_rel']}")
            continue
        if not source.exists():
            errors.append(f"源文件不存在：{action['source_rel']}")
            continue
        if target is None:
            continue
        if target.exists():
            errors.append(f"目标路径已存在：{target}")
        if str(target) in planned_targets:
            errors.append(f"两个操作指向同一个目标路径：{target}")
        planned_targets.add(str(target))
    return errors


def move_path(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(source), str(target))


def write_logs(root: Path, log: dict, undo_plan: dict) -> tuple[Path, Path]:
    log_dir = root / "_整理记录"
    log_dir.mkdir(parents=True, exist_ok=True)
    stamp = timestamp()
    log_path = log_dir / f"organize_log_{stamp}.json"
    undo_path = log_dir / f"undo_plan_{stamp}.json"
    log_path.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
    undo_path.write_text(json.dumps(undo_plan, ensure_ascii=False, indent=2), encoding="utf-8")
    return log_path, undo_path


def apply(plan_path: Path, execute: bool, allow_delete: bool, delete_confirm: str | None, keep_records: bool) -> int:
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    root, operations = ensure_plan(plan)

    if any(op.get("op") == "stage_delete" for op in operations):
        if not allow_delete or delete_confirm != "DELETE":
            print(
                "拒绝执行待删除归档操作。请在用户单独二次确认后，使用 --allow-delete --delete-confirm DELETE 重新运行。",
                file=sys.stderr,
            )
            return 3

    delete_root = root / f"_整理待删除_{timestamp()}" if allow_delete else None
    actions = [build_action(root, op, delete_root) for op in operations]
    errors = validate_actions(actions, allow_delete)
    if errors:
        print("整理方案校验失败：", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 2

    preview = []
    for action in actions:
        if action["op"] == "needs_review":
            preview.append({"op": "needs_review", "source": action["source_rel"], "reason": action["reason"]})
        elif action["op"] == "stage_delete":
            preview.append({"op": "stage_delete", "source": action["source_rel"], "target": str(action["target"]), "reason": action["reason"]})
        else:
            preview.append({"op": action["op"], "source": action["source_rel"], "target": action["target_rel"], "reason": action["reason"]})

    if not execute:
        print(json.dumps({"mode": "dry-run", "root": str(root), "operations": preview}, ensure_ascii=False, indent=2))
        return 0

    applied = []
    skipped = []
    undo_ops = []
    for action in actions:
        op_type = action["op"]
        if op_type == "needs_review":
            skipped.append({"op": op_type, "source": action["source_rel"], "reason": action["reason"]})
            continue
        source: Path = action["source"]
        target: Path = action["target"]
        try:
            move_path(source, target)
            applied.append({"op": op_type, "source": str(source), "target": str(target), "reason": action["reason"]})
            undo_ops.insert(0, {
                "op": "move",
                "source": str(target.relative_to(root)),
                "target": str(source.relative_to(root)),
                "reason": f"撤销 {op_type}：{action['reason']}",
            })
        except Exception as exc:  # noqa: BLE001
            skipped.append({"op": op_type, "source": action["source_rel"], "target": str(target), "error": f"{type(exc).__name__}: {exc}"})

    log = {
        "root": str(root),
        "plan_path": str(plan_path),
        "executed_at": dt.datetime.now().isoformat(timespec="seconds"),
        "applied": applied,
        "skipped": skipped,
        "delete_review_folder": str(delete_root) if delete_root and delete_root.exists() else None,
    }
    undo_plan = {
        "root": str(root),
        "summary": "由 local-folder-organizer-agent 生成的回滚方案。",
        "operations": undo_ops,
    }
    log_path = None
    undo_path = None
    if keep_records:
        log_path, undo_path = write_logs(root, log, undo_plan)

    print(json.dumps({
        "mode": "executed",
        "applied_count": len(applied),
        "skipped_count": len(skipped),
        "records_retained": keep_records,
        "log_path": str(log_path) if log_path else None,
        "undo_plan_path": str(undo_path) if undo_path else None,
        "undo_available": keep_records,
        "delete_review_folder": log["delete_review_folder"],
    }, ensure_ascii=False, indent=2))
    return 0 if not skipped else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="执行已确认的本地文件夹整理方案。", add_help=False)
    required = parser.add_argument_group("位置参数")
    optional = parser.add_argument_group("选项")
    optional.add_argument("-h", "--help", action="help", help="显示帮助信息并退出。")
    required.add_argument("plan_json", help="已确认整理方案 JSON 的路径。")
    optional.add_argument("--execute", action="store_true", help="真正执行方案；默认只做 dry-run 预演。")
    optional.add_argument("--allow-delete", action="store_true", help="用户二次确认后，允许 stage_delete 待删除归档操作。")
    optional.add_argument("--delete-confirm", help="执行 stage_delete 时必须精确传入 DELETE。")
    optional.add_argument("--keep-records", action="store_true", help="在目标文件夹下保留整理日志和回滚方案；默认不留下本地记录文件。")
    args = parser.parse_args()
    return apply(Path(args.plan_json).expanduser(), args.execute, args.allow_delete, args.delete_confirm, args.keep_records)


if __name__ == "__main__":
    raise SystemExit(main())
