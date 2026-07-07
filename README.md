# 本地文件夹整理 Agent

一个轻量级 Agent Skill，用于帮助支持 Skill 机制的 AI Agent 安全整理用户指定的本地文件夹。

它的核心原则是：先扫描、先出方案、用户确认后再执行；涉及删除或待删除归档时必须二次确认。

## 能力

- 选择并扫描本地文件夹
- 读取文件元数据、文本预览、图片尺寸和文件哈希
- 按内容、文件名、时间、类型提出整理方案
- 用 Markdown 目录树展示整理后的层级
- 用户确认后移动、重命名、归类文件
- 默认不删除文件
- 默认不在用户文件夹里留下整理日志或回滚文件
- 可选保留整理记录：执行时使用 `--keep-records`

目录树预览示例：

```text
📁 桌面/截图整理预览/（共 58 项）
└── 📁 截图整理/（共 58 项）
    ├── 📁 2024-05/（共 10 项）
    ├── 📁 2024-06/（共 5 项）
    └── 📁 2026-06/（共 2 项）
```

## 文件结构

```text
local-folder-organizer-agent/
├── SKILL.md
├── agents/
│   └── openai.yaml
├── references/
│   └── plan_schema.md
└── scripts/
    ├── scan_folder.py
    ├── plan_tree.py
    └── apply_plan.py
```

## 使用方式

把本仓库放到你的 Agent 运行环境可识别的 skills 目录下。不同 Agent 的安装位置可能不同；以 Codex 为例：

```bash
~/.codex/skills/local-folder-organizer-agent
```

之后可以在支持 Skill 调用的 Agent 中这样使用：

```text
使用 $local-folder-organizer-agent 整理我的下载文件夹里的散落图片，先给我方案，等我确认后再执行。
```

## 脚本说明

只读扫描：

```bash
python3 scripts/scan_folder.py "/path/to/folder" --json "/tmp/folder-scan.json"
```

渲染目录树：

```bash
python3 scripts/plan_tree.py "/tmp/approved-plan.json" --root-label "整理预览"
```

预演执行：

```bash
python3 scripts/apply_plan.py "/tmp/approved-plan.json"
```

正式执行：

```bash
python3 scripts/apply_plan.py "/tmp/approved-plan.json" --execute
```

保留整理日志和回滚方案：

```bash
python3 scripts/apply_plan.py "/tmp/approved-plan.json" --execute --keep-records
```

## 安全设计

- 默认只读扫描，不修改文件
- 执行前必须 dry-run
- 所有操作路径必须位于用户选择的根目录内
- 不覆盖已有目标文件
- 默认跳过 `.app`、`.sketchplugin`、`.fig` 等包目录内部资源
- `stage_delete` 需要单独二次确认，并且只是移动到待删除复核文件夹，不做永久删除

## 许可证

暂未指定许可证。
