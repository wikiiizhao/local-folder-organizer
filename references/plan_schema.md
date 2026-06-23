# 整理方案格式

当需要把用户确认过的整理方案交给 `scripts/apply_plan.py` 执行时，使用这个 JSON 格式。

## 基本结构

```json
{
  "root": "/absolute/path/to/selected/folder",
  "summary": "对已确认整理方案的简短说明。",
  "operations": [
    {
      "op": "move",
      "source": "relative/path/from/root.ext",
      "target": "relative/new/path/from/root.ext",
      "reason": "为什么这个文件应该放到这里。"
    }
  ]
}
```

`source` 和 `target` 必须是 `root` 内部的相对路径。绝对路径和 `..` 路径穿越会被拒绝。

## 操作类型

### move

把文件或文件夹移动到新的相对路径。父文件夹变化时，也用这个操作完成移动和重命名。

```json
{
  "op": "move",
  "source": "Downloads/invoice.pdf",
  "target": "Finance/Invoices/2026-06 - invoice.pdf",
  "reason": "PDF 内容看起来是一张发票。"
}
```

### rename

在当前父文件夹内重命名文件。`target` 仍然是从 `root` 开始的相对路径。

```json
{
  "op": "rename",
  "source": "Screenshots/截屏2026-06-24 10.32.00.png",
  "target": "Screenshots/2026-06-24 - App error state.png",
  "reason": "内容预览和文件名显示这是一张应用错误状态截图。"
}
```

### stage_delete

把文件移动到带时间戳的 `_整理待删除_*` 复核文件夹。只有用户单独二次确认后才能使用。

```json
{
  "op": "stage_delete",
  "source": "Downloads/report (1).pdf",
  "reason": "与 Downloads/report.pdf 哈希一致，是完全重复文件。"
}
```

### needs_review

记录不确定项，不改动文件。执行脚本会跳过这个操作。

```json
{
  "op": "needs_review",
  "source": "unknown/file.dat",
  "reason": "文件类型不清楚，也没有可读内容预览。"
}
```

## 安全检查清单

执行前确认：

- 用户已经确认整体方案。
- 没有任何操作指向 `root` 外部路径。
- 没有任何操作会覆盖已存在文件。
- `stage_delete` 操作已经得到单独二次确认。
- 重要文件只移动，不永久删除。
