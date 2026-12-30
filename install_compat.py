"""Install the Nijyuei compatibility and Chinese translation update."""

import argparse
import configparser
import ctypes
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import tempfile
import zlib


BASE_HASH = "57c54b3e05aaa3a99d4be9498b5451c7d000c44dc22249415f02430fd71a80f9"
PATCHED_HASH = "740f149bcbd44fcb812ae5be1576a4ee3b124402824ffbc422362463702181fe"
AUDIO_PROXY_HASH = "16f5af871ec9c1b3f2ee55e008cab878ce01d4409a7db21a7f97d62615975c9f"
OLD_DDRAW_HASH = "6094a6a8586eb8f895f5122bb67ade3576943514fff7420c6789b369f69d1195"
DDRAW_HASH = "0c7e30f19e08882ff4fda549498cfd76338847cad6cc861744493772c872c586"
UI_HASH = "7adf2f0e7f66d95fc3d91046821745f48a184772616db98f1db3b4411d039312"
SCRIPT_HASH = "d58533e42ce23a4a42ea1c78120425099b7b5b1d614f60a53d1d7931334a353c"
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


def read_deltas(filename, expected, names):
    data = (PACKAGE / filename).read_bytes()
    if digest(data) != expected:
        raise ValueError(f"{filename} 校验失败，请重新解压完整补丁。")
    stream = io.BytesIO(zlib.decompress(data))
    records = {}
    for name in names:
        source, target = stream.read(32).hex(), stream.read(32).hex()
        size, = struct.unpack("<I", stream.read(4))
        edits = []
        while True:
            offset, count = struct.unpack("<II", stream.read(8))
            if not count:
                break
            data = stream.read(count)
            if len(data) != count or offset + count > size:
                raise ValueError(f"{name} 差分范围异常。")
            edits.append((offset, data))
        records[name] = (source, target, size, edits)
    if stream.read():
        raise ValueError(f"{filename} 差分长度异常。")
    return records


def apply_delta(name, data, record):
    source, target, size, edits = record
    current = digest(data)
    if current == target:
        return data
    if current != source:
        raise ValueError(f"{name} 版本不匹配，请使用指定的汉化版、v1.0.0 或 v1.1.0。")
    result = bytearray(data.ljust(size, b"\0"))
    for offset, content in edits:
        result[offset:offset + len(content)] = content
    if len(result) != size or digest(result) != target:
        raise ValueError(f"{name} 输出校验失败。")
    return bytes(result)


def update_character_map(raw):
    # The original table also substitutes three characters meant to display literally.
    # Relocate only their wire codes; preserve all other user options and formatting.
    config = json.loads(raw.decode("utf-8-sig"))
    try:
        mapping = config["character_substitution"]
        source = mapping["source_characters"].encode("utf-8")
        target = mapping["target_characters"].encode("utf-8")
        enabled = mapping["enable"]
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("uif_config.json 缺少汉化字表。") from exc
    if not enabled or digest(target) != "c7416ca296e2b4edfca2e8dd8d90eeed4a0ee679ac4d9078afff1d924a57d4ad":
        raise ValueError("汉化字表未启用或版本不匹配。")
    updated = "77a869e18de7fe4ae2431d003b5f2cbe36a61096a09c4b5044aae887726f2016"
    if digest(source) == updated:
        return raw
    if digest(source) != "81072a4abc1f6a72343a68b1aaf949ca3bd54723f3c0ded06d16088343885922":
        raise ValueError("uif_config.json 字表版本不匹配。")
    text = mapping["source_characters"].translate(str.maketrans("鬘薙兇", "燮愆戡"))
    if digest(text.encode("utf-8")) != updated:
        raise ValueError("汉化字表更新失败。")
    mapping["source_characters"] = text
    if raw.count(source) == 1:
        result = raw.replace(source, text.encode("utf-8"))
    else:
        # Some JSON editors escape all non-ASCII characters.
        result = json.dumps(config, ensure_ascii=False, indent=2).encode("utf-8")
    if json.loads(result.decode("utf-8-sig")) != config:
        raise ValueError("汉化字表回读校验失败。")
    return result


def update_plan(folder, original):
    volume = (PACKAGE / "NijyueiVolume.dll").read_bytes()
    if digest(volume) != "997d32543686cf5ad21f9d1e8b608816897700663e1a1c50a3a7cd6827a6b600":
        raise ValueError("音量组件校验失败。")
    numbers = list(range(1, 47)) + list(range(101, 119))
    scripts = [f"Ksd/{i:03}.ksd" for i in numbers]
    legacy = read_deltas("update.delta", UI_HASH, ["二重影.exe", "Kgd/T_02.kgd"] + scripts)
    revision = read_deltas("script.delta", SCRIPT_HASH, scripts)
    plan = {}
    for name, record in legacy.items():
        path = folder / name
        data = original if name == "二重影.exe" else path.read_bytes()
        if name == "二重影.exe" and digest(data) == BASE_HASH:
            data = patch_executable(data)
        # Apply both releases in memory. Already updated files must not be downgraded.
        if name not in revision or digest(data) != revision[name][1]:
            data = apply_delta(name, data, record)
        if name in revision:
            data = apply_delta(name, data, revision[name])
        plan[path] = data
    table = folder / "uif_config.json"
    plan[table] = update_character_map(table.read_bytes())
    plan[folder / "NijyueiVolume.dll"] = volume
    return plan


def display_settings(path):
    cfg = configparser.ConfigParser(interpolation=None)
    try:
        cfg.read_string((path if path.exists() else PACKAGE / "ddraw.ini").read_text("utf-8-sig"))
    except configparser.Error as exc:
        raise ValueError("请先备份并移走不兼容的 ddraw.ini。") from exc
    if not cfg.has_section("ddraw"):
        raise ValueError("ddraw.ini 缺少 ddraw 节。")
    settings = cfg["ddraw"]
    settings.update(windowed="true", renderer="gdi", maintas="true", aspect_ratio="4:3",
                    toggle_borderless="true", resizable="true", border="true",
                    boxing="false", adjmouse="true", fixchilds="0", minfps="30")
    settings.setdefault("keytogglefullscreen2", "0x7A")
    output = io.StringIO()
    cfg.write(output, space_around_delimiters=False)
    return output.getvalue().encode("utf-8")


def add_blank_system_data(folder, executable, plan):
    # Only a fresh install needs the empty flag table. Never replace player data.
    saves = folder / "Sav"
    system = saves / "system.dat"
    if saves.is_symlink() or saves.resolve() != saves or system.is_symlink():
        raise ValueError("存档目录或系统数据路径被重定向。")
    if system.exists():
        return
    if saves.exists() and any(saves.glob("save_*.dat")):
        raise ValueError("检测到存档但缺少 Sav/system.dat，请先从自己的备份恢复该文件。")
    # Read the game's fixed SYS1 message from the verified executable, not a user save.
    data = b"SYS1" + executable[0x299A8:0x299F6] + bytes(258)
    if digest(data) != "38fbe0d20ea6afb599ceffc0957b048412441b410458856c8c263c4d0e839391":
        raise ValueError("无法创建空白系统数据。")
    plan[system] = data


def replaceable_component(path, old):
    if path.name == "ddraw.dll":
        return digest(old) == OLD_DDRAW_HASH
    if path.name == "WINM0.dll":
        # A Windows update can change the system copy since the previous install.
        # Only refresh a WinMM copy; never load a DLL from the game directory here.
        return (old.startswith(b"MZ") and len(old) >= 64
                and old[struct.unpack_from("<I", old, 0x3C)[0]:].startswith(b"PE\0\0\x4c\x01")
                and "WINMM.DLL".encode("utf-16le") in old
                and "Microsoft Corporation".encode("utf-16le") in old)
    return False


def install(folder: Path) -> None:
    exe = folder / "二重影.exe"
    source = exe if exe.exists() else folder / "二重影 - uif.exe"
    if source.is_symlink() or source.resolve() != source:
        raise ValueError("游戏程序不能是重定向路径。")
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
    plan[ini] = display_settings(ini)
    plan[folder / "ddraw.dll"] = ddraw
    plan[folder / "WINM0.dll"] = read_system_winmm()
    add_blank_system_data(folder, plan[exe], plan)
    plan[exe] = plan.pop(exe)
    changes = []
    for path, data in plan.items():
        if path.is_symlink() or path.resolve() != path:
            raise ValueError(f"不支持重定向路径：{path}")
        old = path.read_bytes() if path.exists() else None
        if old == data:
            continue
        if old is not None and path.name == "system.dat":
            raise ValueError("系统数据发生变化，已停止安装。")
        if old is not None and path.suffix.lower() == ".dll" and not replaceable_component(path, old):
            raise ValueError(f"发现其他版本的 {path.name}，请在干净副本中安装。")
        changes.append((path, old, data))
    if not changes:
        return
    backup = Path(tempfile.mkdtemp(prefix="backup-v1.2.0-", dir=folder))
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
                path.parent.mkdir(exist_ok=True)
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
    except (OSError, ValueError, struct.error, zlib.error) as error:
        parser.exit(1, f"安装未完成：{error}\n")
    print(f"安装完成，请运行 {folder / '二重影.exe'}。")


if __name__ == "__main__":
    main()
