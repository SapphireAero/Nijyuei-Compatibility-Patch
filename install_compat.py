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


def replace_file(path: Path, original: bytes, patched: bytes) -> None:
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".nijyuei-", delete=False) as file:
        staged = Path(file.name)
        file.write(patched)
    try:
        if path.read_bytes() != original:
            raise ValueError("文件在安装期间发生了变化。")
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)


def update_plan(folder, original):
    import io
    import zlib

    delta = (PACKAGE / "update.delta").read_bytes()
    volume = (PACKAGE / "NijyueiVolume.dll").read_bytes()
    if digest(delta) != "7adf2f0e7f66d95fc3d91046821745f48a184772616db98f1db3b4411d039312":
        raise ValueError("剧本与界面差分校验失败。")
    if digest(volume) != "997d32543686cf5ad21f9d1e8b608816897700663e1a1c50a3a7cd6827a6b600":
        raise ValueError("音量组件校验失败。")
    stream = io.BytesIO(zlib.decompress(delta))
    numbers = list(range(1, 47)) + list(range(101, 119))
    plan = {}
    for name in ["二重影.exe", "Kgd/T_02.kgd"] + [f"Ksd/{i:03}.ksd" for i in numbers]:
        path = folder / name
        before = original if name == "二重影.exe" else path.read_bytes()
        if name == "二重影.exe" and digest(before) == BASE_HASH:
            before = patch_executable(before)
        source, target = stream.read(32).hex(), stream.read(32).hex()
        size, = struct.unpack("<I", stream.read(4))
        if digest(before) not in (source, target):
            raise ValueError(f"{name} 版本不匹配，请使用原语音移植汉化版或 v1.0.0。")
        buf = bytearray(before.ljust(size, b"\0"))
        while True:
            offset, count = struct.unpack("<II", stream.read(8))
            if not count:
                break
            buf[offset:offset + count] = stream.read(count)
        if digest(buf) != target:
            raise ValueError(f"{name} 输出校验失败。")
        plan[path] = bytes(buf)
    if stream.read():
        raise ValueError("差分长度异常。")
    plan[folder / "NijyueiVolume.dll"] = volume
    return plan


def install(folder: Path) -> None:
    exe = folder / "二重影.exe"
    source = exe if exe.exists() else folder / "二重影 - uif.exe"
    if source.is_symlink():
        raise ValueError("游戏程序不能是符号链接。")
    for name in ("Ksd", "Kgd", "Vox", "Music"):
        if not any((folder / name).glob("*")):
            raise ValueError(f"请先配齐 {name} 资源。")
    if digest((folder / "winmm.dll").read_bytes()) != AUDIO_PROXY_HASH:
        raise ValueError("汉化音频组件版本不匹配。")
    plan = update_plan(folder, source.read_bytes())
    ddraw = (PACKAGE / "ddraw.dll").read_bytes()
    if digest(ddraw) != DDRAW_HASH:
        raise ValueError("ddraw.dll 校验失败。")
    ini = folder / "ddraw.ini"
    import configparser
    import io
    cfg = configparser.ConfigParser(interpolation=None)
    try:
        cfg.read_string((ini if ini.exists() else PACKAGE / "ddraw.ini").read_text("utf-8-sig"))
    except configparser.Error as exc:
        raise ValueError("请先备份并移走不兼容的 ddraw.ini。") from exc
    if not cfg.has_section("ddraw"):
        raise ValueError("ddraw.ini 缺少 ddraw 节。")
    cfg["ddraw"].update(maintas="true", aspect_ratio="4:3", toggle_borderless="true")
    output = io.StringIO()
    cfg.write(output, space_around_delimiters=False)
    plan[ini] = output.getvalue().encode("utf-8")
    plan[folder / "ddraw.dll"] = ddraw
    plan[folder / "WINM0.dll"] = read_system_winmm()
    plan[exe] = plan.pop(exe)
    changes = []
    for path, data in plan.items():
        if path.is_symlink() or path.resolve() != path:
            raise ValueError(f"不支持重定向路径：{path}")
        old = path.read_bytes() if path.exists() else None
        if old == data:
            continue
        if old is not None and path.suffix.lower() == ".dll":
            raise ValueError(f"发现其他版本的 {path.name}，请在干净副本中安装。")
        changes.append((path, old, data))
    if not changes:
        return
    backup = Path(tempfile.mkdtemp(prefix="backup-v1.1.0-", dir=folder))
    print(f"备份目录：{backup}")
    for path, old, _ in changes:
        if old is not None:
            dest = backup / path.relative_to(folder)
            dest.parent.mkdir(parents=True, exist_ok=True)
            write_new(dest, old)
    created = [str(path.relative_to(folder)) for path, old, _ in changes if old is None]
    write_new(backup / "new-files.txt", "\n".join(created).encode("utf-8"))
    done = []
    try:
        for path, old, data in changes:
            if old is None:
                write_new(path, data)
            else:
                replace_file(path, old, data)
            done.append((path, old, data))
            if path.read_bytes() != data:
                raise ValueError(f"写入校验失败：{path}")
    except BaseException:
        for path, old, data in reversed(done):
            if path.read_bytes() == data:
                if old is None:
                    path.unlink()
                else:
                    replace_file(path, data, old)
        raise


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
