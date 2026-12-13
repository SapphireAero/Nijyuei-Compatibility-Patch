# 《二重影》Windows 兼容补丁

适用于ケロQ《二重影》的语音移植版 ChatGPT 汉化。修复序章后播放片头时闪退、过场突然切全屏，以及窗口画面错色和错位。
似乎有人也完成了重复造轮子的工程，使用相同的汉化补丁相同的补充数据但是未知的方案。

## 安装

1. 安装你持有的游戏，在游戏目录副本中按[原发布页](https://2dfmax.top/downloads/22429)安装汉化补丁和音频组件。
2. 下载原发布页列出的[移植语音](https://drive.google.com/drive/folders/1MMvA8k8tal3h6U4hwnW04e3lv066tYhq)和[补充 CG](https://drive.google.com/drive/folders/1BjcOJ1DyLqLQnqyrM4gnU0PocGN4yKh8)。解压后将 WAV 放入游戏的 `Vox/`，KGD 放入 `Kgd/`。
3. 从 [Releases](https://github.com/SapphireAero/Nijyuei-Compatibility-Patch/releases/latest) 下载兼容补丁 ZIP 并解压。在解压目录打开终端，用 Python 3.8 或更新版本执行下方命令。把示例路径换成你的游戏目录。

```powershell
py -3 .\install_compat.py --game-dir "D:\Games\二重影"
```

安装完成后运行游戏目录中的 `二重影.exe`。安装程序把原程序保存为 `二重影.exe.compat-original`，并从当前 Windows 读取所需的 32 位 WinMM。游戏进度保存在原有的 `Sav/`。

## 来源与许可

- 原作及游戏资源归各自权利人所有。[ケロQ 官方支持页](https://www.keromakura.net/support/support/download.html)
- 汉化和语音、补充 CG 由上方原始入口提供。Release ZIP 包含兼容补丁。
- `ddraw.dll` 基于 FunkyFr3sh 的 [cnc-ddraw 7.1.0.0](https://github.com/FunkyFr3sh/cnc-ddraw/releases/tag/v7.1.0.0)。[上游许可与组件声明](LICENSE-cnc-ddraw.txt)
- 本项目的原创兼容修改及安装脚本采用 [MIT 许可证](LICENSE)。
