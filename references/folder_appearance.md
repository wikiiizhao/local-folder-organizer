# macOS 文件夹外观

只在用户请求修改文件夹颜色、添加系统符号/emoji 或恢复默认图标时读取本文件。

## 行为

`scripts/folder_appearance.py` 把自然语言中已经识别出的颜色和图标意图标准化，再调用 AppKit：

- 颜色：常用中文/英文预设或 `#RGB`、`#RRGGBB`
- 系统符号：常用中文/英文别名或有效的 SF Symbol 名称
- emoji：一个简短 emoji 字符串
- 恢复：移除自定义图标，回到 Finder 默认文件夹图标

脚本默认只做 dry-run，并在系统临时目录（通常是 `/tmp` 或 `$TMPDIR`）生成最终外观的临时 PNG。只有用户看过预览图和逐项方案并明确确认后，才传 `--execute`。

## 自然语言解析

把用户请求拆成以下字段：

1. 目标：精确文件夹路径；默认不递归。
2. 动作：设置外观或恢复默认。
3. 颜色：例如“蓝色”“深绿”“粉色”或十六进制色值；未提颜色则保留系统默认文件夹底色。
4. 图标：系统符号或 emoji，二选一；未提则只改颜色。
5. 覆盖：目标已有自定义图标时，默认否。

示例：

```text
“把项目资料改成紫色，加公文包图标”
→ --color 紫色 --symbol 公文包

“给照片文件夹加个相机，颜色不变”
→ --symbol 相机

“把归档文件夹换成橙色的盒子”
→ --color 橙色 --symbol 归档

“恢复这个文件夹原来的系统样式”
→ --reset
```

使用 `--list-presets` 查看脚本当前支持的别名。用户明确给出类似 `folder.fill.badge.gearshape` 的 SF Symbol 名称时，不需要强行映射成预设；dry-run 会验证当前 macOS 是否支持该符号。

## 安全流程

```bash
python3 scripts/folder_appearance.py "/path/to/folder" --color "紫色" --symbol "公文包"
```

向用户展示 JSON 中的规范化颜色、规范化符号、目标路径、现有自定义图标状态和警告。确认后使用完全相同的参数追加 `--execute`。

设置外观时，JSON 顶层会返回 `preview_path`。必须用绝对路径直接嵌入图片：

```markdown
![文件夹外观预览](/tmp/folder-appearance-preview-xxxx.png)
```

不要只展示 `photo.fill`、`briefcase.fill` 等内部名称。图片是主要确认信息，名称和色值只作为无障碍说明与精确记录。多个文件夹使用同一套外观时展示一张预览；外观不同则分别 dry-run 并逐张展示。

如果不需要预览，可显式传 `--no-preview`；只有自动化测试或用户明确拒绝预览时才这样做。需要指定临时路径时使用 `--preview-output /tmp/name.png`，目标文件已存在时脚本会拒绝覆盖。

如果 `has_custom_icon` 为 `true`，先说明替换风险并获得明确确认，再追加 `--replace-existing-custom-icon --execute`。恢复默认图标不需要这个选项，但会移除当前自定义图标。

多个目标可以在一次命令里传入。只有用户明确要求“所有子文件夹”等递归意图时才使用 `--recursive`；执行前必须报告实际目标数量。递归模式默认跳过隐藏文件夹、符号链接和 `.app`/插件等软件包内部目录。

## 兼容性和限制

- 仅支持 macOS 11 或更高版本；使用系统自带的 JavaScript for Automation/AppKit 运行环境。
- macOS 26 及以上的 Finder 提供原生“自定文件夹”界面。可控制该原生功能时优先使用，其文件夹材质、颜色融合和符号位置更自然。
- 脚本使用公开的 `NSWorkspace.setIcon` API 创建兼容的 Finder 自定义图标，因此也能覆盖 macOS 11–25；它不写入未公开的 Finder 私有元数据。兼容模式中的 SF Symbol 默认使用 `#000000`、10% 不透明度，不使用白色。
- `preview_path` 展示的是脚本兼容模式效果；不要把它描述成 macOS 26 的原生渲染结果。
- SF Symbol 是否可用取决于当前 macOS。无效或版本过新的符号会在 dry-run 阶段失败。
- 预览 PNG 是临时确认产物，不写入目标文件夹；执行阶段默认不重复生成。
- 脚本不会修改 Finder 标签。标签颜色和文件夹图标颜色是两种不同能力。
- 系统保护目录、根目录、符号链接和不可写文件夹会被拒绝。
- 替换已有自定义图标不会自动备份旧图标；恢复默认只会移除当前自定义图标。
