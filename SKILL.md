---
name: local-folder-organizer-agent
description: 当 Codex 需要整理或美化用户指定的本地文件夹时使用。该 skill 会读取文件内容和元数据，先提出安全方案，再在用户确认后执行重命名、归类、移动、去重、待删除归档，或在 macOS 上按自然语言修改文件夹颜色、添加 SF Symbols 系统符号/emoji、恢复默认图标。适用于下载/桌面/项目资料夹、个人文档库、发票收据、截图、图片、PDF、笔记、学习资料、个人知识库，以及“把这个文件夹改成蓝色并加公文包图标”等请求。始终先出方案再执行；任何写入或外观修改都必须得到用户明确确认；任何删除或待删除归档都必须单独二次确认。
---

# 本地文件夹整理与外观 Agent

## 核心约定

只处理用户选择的文件夹，除非用户明确授权其他目标位置。发现和规划阶段绝不修改文件。把移动、重命名、去重、删除和文件夹外观修改都视为写入操作，必须先获得用户确认。

默认采用安全策略：

- 优先把重复文件移动到复核文件夹，而不是永久删除。
- 优先采用可逆的移动/重命名；但除非用户明确要求保留记录，否则不要在用户文件夹里留下整理日志或回滚方案。
- 外观修改前检查目标是否已有自定义图标；默认拒绝覆盖，只有用户明确确认替换后才允许。
- 避免整理隐藏目录和系统目录，除非用户明确要求。
- 绝不推断用户允许删除。任何删除或待删除归档都必须单独二次确认。

## 工作流程

### 1. 确认整理范围

如果用户没有提供目标路径，先询问要处理的文件夹。整理任务要确认是否包含子文件夹、隐藏文件、大文件，以及是否有需要特殊处理的文件类型。纯外观任务只需确认目标文件夹和是否递归，不要无关地扫描内容。

如果目标文件夹不在当前可写范围内，先请求所需的文件系统权限，再扫描或写入。

### 2. 只读扫描，不做改动

用 `scripts/scan_folder.py` 扫描目标文件夹，收集：

- 路径、大小、修改时间、扩展名、MIME 猜测
- 文本类文件、PDF、DOCX、表格等可读取文件的内容预览
- 用于识别完全重复文件的哈希
- 如果 Pillow 可用，读取图片尺寸

结合扫描结果和必要的文件抽样来判断，不要只依赖文件名。

示例：

```bash
python3 scripts/scan_folder.py "/path/to/folder" --max-files 2000 --json "/tmp/folder-scan.json"
```

纯 macOS 外观任务不用运行内容扫描。先用 `scripts/folder_appearance.py` 做 dry-run，检查路径、平台、现有自定义图标和标准化后的颜色/符号；dry-run 不修改目标文件夹，只在系统临时目录生成外观预览图。

### 3. 理解意图并提出方案

根据文件内容、文件夹上下文和用户目标，推断整理意图。常见模式：

- `downloads-cleanup`：安装包、文档、媒体、压缩包、截图、临时文件
- `project-folder`：需求、设计、调研、会议记录、数据、素材、交付物
- `finance-admin`：发票、收据、合同、银行/保险/税务文件
- `learning-materials`：课程、论文、笔记、练习、参考资料
- `personal-knowledge-base`：主题资料、来源、笔记、草稿、附件
- `media-assets`：照片、截图、视频、音频、设计素材

任何写入前，都要先给出简洁方案。优先使用 Markdown 目录树，因为它能清楚展示层级和数量：

- 建议的顶层文件夹结构
- Markdown 目录树：每个文件夹名前加 `📁`，数量用 `共 x 项`
- 移动/重命名数量和示例
- 重复文件分组和建议处理方式
- 需要用户判断的不确定文件
- 高风险操作，尤其是删除或待删除归档
- 哪些文件不会被处理

生成可执行 JSON 方案时，参考 `references/plan_schema.md`。

用 `scripts/plan_tree.py` 把 proposed/approved JSON 方案渲染成 Markdown 目录树。图片整理任务中，只有在缩略图能明显帮助用户判断时，才临时生成缩略图总览。除非用户要求，不要创建额外持久产物。

macOS 外观请求要把自然语言标准化为“目标文件夹 + 颜色 + SF Symbol/emoji + 覆盖或恢复默认”。优先使用 `scripts/folder_appearance.py --list-presets` 中的常用中文/英文别名；如果用户明确给出 SF Symbol 名称，可以直接使用。颜色支持预设名和 `#RRGGBB`。

设置外观的 dry-run 会返回 `preview_path`。确认前必须用绝对路径 Markdown 图片 `![文件夹外观预览](/absolute/path.png)` 直接向用户展示最终的彩色文件夹和图案；文字中的颜色值、符号名称只能作为补充，不能代替图片。详细规则和示例见 `references/folder_appearance.md`。

### 4. 执行前确认

任何会改动文件或文件夹外观的操作，都必须先获得用户明确确认。如果方案不包含删除/待删除归档，用户说“看起来可以”“确认执行”等即可视为普通移动、重命名或外观修改确认。

如果方案包含删除或待删除归档，必须暂停，并要求用户对相关文件或分组做单独二次确认。不要把删除确认混在整体方案确认里。

已有自定义图标时，必须单独说明“替换后恢复默认不会找回旧自定义图标”，并获得明确的覆盖确认；这不是删除确认。

### 5. 可控执行

把已确认方案写成 JSON，并放在用户目标文件夹之外；先用 `scripts/apply_plan.py` 做 dry-run。dry-run 通过后，再加 `--execute` 执行。

示例：

```bash
python3 scripts/apply_plan.py "/path/to/approved-plan.json"
python3 scripts/apply_plan.py "/path/to/approved-plan.json" --execute
```

默认情况下，执行完成后不会在目标文件夹里留下整理日志或回滚方案。如果用户明确要求保留回滚文件，执行时加 `--keep-records`。

对于待删除归档，脚本要求同时传入 `--allow-delete` 和 `--delete-confirm DELETE`。脚本会把文件移动到带时间戳的复核文件夹，而不是永久删除。

外观操作先 dry-run，确认后再执行：

```bash
python3 scripts/folder_appearance.py "/path/to/folder" --color "蓝色" --symbol "公文包"
python3 scripts/folder_appearance.py "/path/to/folder" --color "蓝色" --symbol "公文包" --execute
```

dry-run 后读取 JSON 的 `preview_path`，在聊天中直接嵌入该 PNG，再请求确认。执行阶段默认不重复生成预览。

恢复 Finder 默认图标：

```bash
python3 scripts/folder_appearance.py "/path/to/folder" --reset
python3 scripts/folder_appearance.py "/path/to/folder" --reset --execute
```

如果整理与外观修改同时发生，先执行移动/重命名，再用最终路径重新 dry-run 并执行外观操作。不要把外观操作写入 `apply_plan.py` 的 JSON。

### 6. 验证并交付结果

执行后总结：

- 各类操作改动了多少项
- 外观操作使用的最终颜色、系统符号或 emoji，以及哪些文件夹恢复了默认图标
- 跳过或失败的操作
- 是否保留了本地记录文件
- 如果使用了 `--keep-records`，给出整理日志和回滚方案位置
- 如果涉及待删除归档，给出复核文件夹位置

如果用户之后想回滚，只有在执行时使用 `--keep-records` 保留了回滚方案，才能一键按方案恢复。否则要明确说明没有可用的一键回滚文件。

## 规划规则

- 除非有强理由，否则保留原扩展名。
- 使用稳定、可读的文件名：发票/合同/报告可用 `YYYY-MM-DD - 来源 - 主题.ext`，工作素材可用 `项目 - 素材类型 - 版本.ext`。
- 能从内容识别日期时优先使用内容日期，否则使用文件修改时间。
- 对重复文件，根据质量、命名清晰度、有效版本新旧、元数据完整度推荐保留项。
- 视觉相似图片只作为低风险提示，不作为清理目标。默认保留；只有用户明确要求时，才放入 `needs_review` 或“相似图片待确认”。
- 对含糊文件标记为 `needs_review`，不要硬猜。
- 不确定用户说的颜色、图标含义或目标文件夹时，标记为待确认，不要选择一个“看起来差不多”的符号。
- 外观能力仅用于 macOS。使用公开的 AppKit `NSWorkspace.setIcon` 和 SF Symbols 生成 Finder 自定义图标；它不依赖 Finder GUI 自动化。不要把 Finder 标签颜色冒充文件夹图标颜色。
- macOS 26 及以上具备 Finder 原生“自定文件夹”能力；能够使用原生功能时优先使用，因为系统生成的文件夹材质、颜色融合和符号位置会更自然。脚本预览表示兼容的自定义图标效果，不冒充原生渲染。
- macOS 11–25 没有原生“自定文件夹”能力时，使用兼容的自定义图标方案；叠加的 SF Symbol 默认使用 `#000000`、10% 不透明度，不使用白色。
- 默认不处理 `/System` 等受保护系统目录，也不递归修改子文件夹；递归必须由用户明确要求并在方案中列出数量。
- 大文件夹分批处理，让用户容易确认。
- 默认避开软件包/应用包内部资源，包括 `.app`、`.sketchplugin`、`.fig`、依赖目录和 `Contents/Resources`，除非用户明确要求检查。
- 只保留必要产物：确认前在聊天里给出摘要和 Markdown 目录树；执行用 JSON 方案放在目标文件夹外；执行后默认不在本地留下持久记录。只有在确实有助于确认或用户要求时，才创建 Markdown 文件、缩略图总览、日志、回滚方案或详细报告。

## 资源

- `scripts/scan_folder.py`：只读扫描和内容预览工具。
- `scripts/apply_plan.py`：对已确认 JSON 方案做 dry-run 和执行；包含路径安全检查、可选 `--keep-records` 日志/回滚方案、待删除归档护栏。
- `scripts/plan_tree.py`：把 proposed/approved JSON 方案渲染成带 `📁` 图标和 `共 x 项` 数量的 Markdown 目录树。
- `scripts/folder_appearance.py`：macOS 文件夹颜色、SF Symbols/emoji 和恢复默认图标的安全 dry-run/执行入口。
- `scripts/folder_appearance.js`：使用系统自带 JavaScript for Automation 和 AppKit 渲染预览、生成并设置 Finder 自定义文件夹图标；不要绕过 Python 护栏直接调用。
- `references/plan_schema.md`：JSON 整理方案格式和操作示例。
- `references/folder_appearance.md`：自然语言映射、执行流程、兼容性和限制。
