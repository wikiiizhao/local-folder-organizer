# 本地文件夹整理与外观 Agent

一个轻量级 Agent Skill，用于帮助支持 Skill 机制的 AI Agent 安全整理用户指定的本地文件夹，并在 macOS 上通过自然语言修改文件夹颜色和图标。

它的核心原则是：先扫描或预演、先出方案、用户确认后再执行；涉及删除、待删除归档或覆盖已有自定义图标时，必须单独确认。

## 能力

- 选择并扫描本地文件夹
- 读取文件元数据、文本预览、图片尺寸和文件哈希
- 按内容、文件名、时间、类型提出整理方案
- 用 Markdown 目录树展示整理后的层级
- 用户确认后移动、重命名、归类文件
- 在 macOS 上理解“把这个文件夹改成绿色，并加照片图标”等自然语言请求
- 修改 Finder 文件夹颜色，叠加 SF Symbols 系统符号或 emoji
- 确认前直接展示最终文件夹图标预览，而不只显示符号名称
- 恢复 Finder 默认文件夹图标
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

## macOS 自然语言自定义文件夹外观

可以直接向 Agent 描述目标文件夹、颜色和图标，例如：

```text
把桌面「截图整理」文件夹改成绿色，并选择一个合适的照片图标。
把项目资料文件夹改成 #6E5AE6，并加公文包图标。
给“旅行照片”加一个相机图标，颜色保持不变。
恢复“截图整理”的默认文件夹图标。
```

Agent 会把请求标准化为“目标文件夹 + 颜色 + SF Symbol/emoji + 是否覆盖或恢复默认”，先执行 dry-run 并直接展示生成的文件夹图标预览。只有用户明确确认后才会修改 Finder 外观；如果目标已有自定义图标，还会额外说明覆盖风险并要求明确确认。

兼容性说明：

- macOS 26 及以上：优先使用 Finder 原生“自定文件夹”能力，颜色融合、材质和符号位置更自然。
- macOS 11–25：使用公开的 AppKit `NSWorkspace.setIcon` API 生成兼容的 Finder 自定义图标；SF Symbol 默认使用 `#000000`、10% 不透明度，不使用白色。
- 外观功能修改的是真实文件夹图标，不会把 Finder 标签颜色冒充文件夹颜色。
- 默认只修改用户指定的文件夹，不递归处理子文件夹。

## 文件结构

```text
local-folder-organizer-agent/
├── SKILL.md
├── agents/
│   └── openai.yaml
├── references/
│   ├── plan_schema.md
│   └── folder_appearance.md
└── scripts/
    ├── scan_folder.py
    ├── plan_tree.py
    ├── apply_plan.py
    ├── folder_appearance.py
    └── folder_appearance.js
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

也可以直接提出 macOS 外观请求：

```text
使用 $local-folder-organizer-agent 把桌面「截图整理」改成绿色并加照片图标，先展示预览，等我确认后再执行。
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

查看支持的颜色和图标别名：

```bash
python3 scripts/folder_appearance.py --list-presets
```

预演文件夹外观并生成预览：

```bash
python3 scripts/folder_appearance.py "/path/to/folder" --color "绿色" --symbol "照片"
```

用户确认后正式应用：

```bash
python3 scripts/folder_appearance.py "/path/to/folder" --color "绿色" --symbol "照片" --execute
```

恢复 Finder 默认图标：

```bash
python3 scripts/folder_appearance.py "/path/to/folder" --reset
python3 scripts/folder_appearance.py "/path/to/folder" --reset --execute
```

如果文件夹已有自定义图标，只有在用户明确确认覆盖后才使用：

```bash
python3 scripts/folder_appearance.py "/path/to/folder" --color "绿色" --symbol "照片" --replace-existing-custom-icon --execute
```

## 安全设计

- 默认只读扫描，不修改文件
- 执行前必须 dry-run
- 外观修改前生成预览并获得用户确认
- 已有自定义图标时默认拒绝覆盖
- 所有操作路径必须位于用户选择的根目录内
- 不覆盖已有目标文件
- 默认跳过 `.app`、`.sketchplugin`、`.fig` 等包目录内部资源
- `stage_delete` 需要单独二次确认，并且只是移动到待删除复核文件夹，不做永久删除

## 许可证

暂未指定许可证。
