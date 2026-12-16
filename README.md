<img width="1680" height="1015" alt="snapshot" src="https://github.com/user-attachments/assets/26e50f9a-e8a6-4847-a2b6-3707a880d132" />
# 演棋

这是一个使用 Godot 4 重写的 19×19 汉字棋盘游戏。

## 运行

1. 安装 Godot 4。
   默认设计尺寸为 1920×1080；调整窗口大小时，棋盘会自动适配可用空间。
2. 在 Godot Project Manager 中选择本目录，或运行：
   ```bash
   godot --path . --editor
   ```
3. 在编辑器中按 **F6** 运行主场景，或按编辑器顶部的运行按钮。

## 操作

- 左键：在棋盘交点落子
- 右键：悔棋
- “切棋”：切换下一颗棋子的汉字
- “换棋”：清空棋盘并重新开始
- 鼠标悬停棋子：右侧显示古汉语词典释义
- 悬停棋子时滚动鼠标滚轮或 macOS 触控板双指上下滑动：滚动右侧释义

词典已在迁移时离线转换为 `Assets/dictionary.json`，运行 Godot 项目不再需要 Python 或 MDX 依赖。
