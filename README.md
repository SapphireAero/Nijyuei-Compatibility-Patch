# 《二重影》Windows 兼容补丁

适用于ケロQ《二重影》语音移植汉化版。修复序章结束后播放片头时闪退、过场自动切换至全屏，以及窗口模式下画面错色、错位的问题。

似乎有人也完成了重复造轮子的工程，使用相同的汉化补丁相同的补充数据但是未知的方案。

## v1.1.0 更新

- 汉化菜单和设置界面，修复背景音乐与音效无法独立调节的问题。
- 全屏保持 4:3，宽屏两侧留黑。
- 对照日文校订 64 份剧本，修正部分错译、残句、角色名称和分支选项。尚未逐条路线实机验证。

发布包包含兼容组件及汉化差分，不含游戏本体、完整剧本、语音或 CG。已有 v1.0.0 的用户可直接执行第 3 步。安装前请退出游戏并备份游戏目录。

## 安装

1. 安装游戏并备份游戏目录。在副本中按[汉化补丁发布页](https://2dfmax.top/downloads/22429)安装汉化补丁和音频组件。
2. 下载发布页列出的[移植语音](https://drive.google.com/drive/folders/1MMvA8k8tal3h6U4hwnW04e3lv066tYhq)和[补充 CG](https://drive.google.com/drive/folders/1BjcOJ1DyLqLQnqyrM4gnU0PocGN4yKh8)。解压后将 WAV 放入游戏的 `Vox/`，KGD 放入 `Kgd/`。
3. 从 [Releases](https://github.com/SapphireAero/Nijyuei-Compatibility-Patch/releases/latest) 下载兼容补丁 ZIP 并解压。在解压目录打开终端，用 Python 3.8 或更新版本执行下方命令。将示例路径替换为实际游戏目录。

```powershell
py -3 .\install_compat.py --game-dir "D:\Games\二重影"
```

安装完成后运行游戏目录中的 `二重影.exe`。安装程序会更新 `ddraw.ini` 并从本机 Windows 读取所需的 32 位 WinMM，不修改 `Sav/` 存档。

如需回退，退出游戏，按游戏目录下 `backup-v1.1.0-*/new-files.txt` 的清单移走本次新增文件，再将同一备份目录中的原文件按原路径复制回去。

## 来源与许可

- 原作及游戏资源归各自权利人所有。[ケロQ 官方支持页](https://www.keromakura.net/support/support/download.html)
- 汉化补丁由本项目作者使用 GPT 制作。移植语音和补充 CG 的下载地址见上文。
- `ddraw.dll` 基于 FunkyFr3sh 的 [cnc-ddraw 7.1.0.0](https://github.com/FunkyFr3sh/cnc-ddraw/releases/tag/v7.1.0.0)。[上游许可与组件声明](LICENSE-cnc-ddraw.txt)
- 本项目的原创兼容代码及安装脚本采用 [MIT 许可证](LICENSE)，不涵盖游戏资源及汉化差分。
