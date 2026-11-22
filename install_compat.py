"""Install the window and opening-movie compatibility patch for Nijyuei."""

import argparse
import ctypes
import hashlib
import os
from pathlib import Path
import struct
import tempfile


BASE_HASH = "57c54b3e05aaa3a99d4be9498b5451c7d000c44dc22249415f02430fd71a80f9"
PATCHED_HASH = "740f149bcbd44fcb812ae5be1576a4ee3b124402824ffbc422362463702181fe"
AUDIO_PROXY_HASH = "16f5af871ec9c1b3f2ee55e008cab878ce01d4409a7db21a7f97d62615975c9f"
DDRAW_HASH = "6094a6a8586eb8f895f5122bb67ade3576943514fff7420c6789b369f69d1195"
PACKAGE = Path(__file__).resolve().parent


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def patch_executable(original: bytes) -> bytes:
    if digest(original) != BASE_HASH:
        raise ValueError("游戏程序版本不匹配。请使用 README 所列汉化补丁。")

    result = bytearray(original)
    # Extend .text into its existing file padding. The activation entry point
    # jumps to the guard, which skips surface restoration until initialization.
    struct.pack_into("<I", result, 0x1F0, 0x26000)
    result[0x1D710:0x1D716] = bytes.fromhex("e9eb97000090")
    guard = bytes.fromhex(
        "8b54240433c085d20f95c0a3c01f430085c07429833df01f4300007420"
        "833dd01f4300007509833df81f430000740e833df41f4300007405e9e867ffff"
        "b801000000c3"
    )
    result[0x26F00:0x26F00 + len(guard)] = guard
    if digest(result) != PATCHED_HASH:
        raise ValueError("补丁输出与预期版本不一致。")
    return bytes(result)


def read_system_winmm() -> bytes:
    if os.name != "nt":
        raise ValueError("请在 Windows 上运行安装脚本。")
    buffer = ctypes.create_unicode_buffer(32768)
    length = ctypes.windll.kernel32.GetSystemWindowsDirectoryW(buffer, len(buffer))
    if not 0 < length < len(buffer) or not buffer.value:
        raise ValueError("找不到 Windows 系统目录。")
    data = (Path(buffer.value) / "SysWOW64" / "winmm.dll").read_bytes()
    header = struct.unpack_from("<I", data, 0x3C)[0]
    if data[header:header + 6] != b"PE\0\0\x4c\x01":
        raise ValueError("系统 WinMM 不是预期的 32 位 x86 DLL。")
    return data


def write_new(path: Path, data: bytes) -> None:
    with path.open("xb") as file:
        file.write(data)


def replace_executable(path: Path, original: bytes, patched: bytes) -> None:
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".nijyuei-", delete=False) as file:
        staged = Path(file.name)
        file.write(patched)
    try:
        if path.read_bytes() != original:
            raise ValueError("游戏程序在安装期间发生了变化。")
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)


def install(folder: Path) -> None:
    exe = folder / "二重影.exe"
    source = exe if exe.exists() else folder / "二重影 - uif.exe"
    original = source.read_bytes()
    candidate = patch_executable(original)

    for name in ("Ksd", "Kgd", "Vox", "Music"):
        if not any((folder / name).glob("*")):
            raise ValueError(f"{name} 文件夹为空或不存在，请先配齐汉化资源。")
    if digest((folder / "winmm.dll").read_bytes()) != AUDIO_PROXY_HASH:
        raise ValueError("汉化音频组件版本不匹配。")

    ddraw = (PACKAGE / "ddraw.dll").read_bytes()
    if digest(ddraw) != DDRAW_HASH:
        raise ValueError("压缩包中的 ddraw.dll 校验失败。")
    support = {
        folder / "ddraw.dll": ddraw,
        folder / "ddraw.ini": (PACKAGE / "ddraw.ini").read_bytes(),
        folder / "WINM0.dll": read_system_winmm(),
    }
    backup = folder / "二重影.exe.compat-original"
    checks = {**support, backup: original}
    for path, data in checks.items():
        if path.is_symlink() or (path.exists() and path.read_bytes() != data):
            raise ValueError(f"发现不同的 {path.name}，请在原汉化版的副本中安装。")
    if exe.is_symlink() or source.is_symlink():
        raise ValueError("游戏程序不能是符号链接。")

    for path, data in checks.items():
        if not path.exists():
            write_new(path, data)
    if source == exe:
        replace_executable(exe, original, candidate)
    else:
        write_new(exe, candidate)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-dir", type=Path, required=True, help="已配置汉化的游戏目录")
    args = parser.parse_args()
    folder = args.game_dir.resolve()
    try:
        install(folder)
    except (OSError, ValueError, struct.error) as error:
        parser.exit(1, f"安装未完成：{error}\n")
    print(f"安装完成，请运行 {folder / '二重影.exe'}。")


if __name__ == "__main__":
    main()
