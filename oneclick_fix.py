#!/usr/bin/env python3
"""
汉王 Clear7 锦鲤 / 骁龙版 Wi-Fi 修复 & Root 傻瓜一键向导
支持 macOS / Windows / Linux（零第三方依赖，仅需 Python 3 + adb/fastboot）
"""

import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.request
import json

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
RELEASES_DIR = os.path.join(ROOT_DIR, "releases")
BACKUP_DIR = os.path.join(ROOT_DIR, "backup")
TOOLS_DIR = os.path.join(ROOT_DIR, "tools")

IS_MAC = platform.system() == "Darwin"
IS_WIN = platform.system() == "Windows"

sys.path.insert(0, TOOLS_DIR)
import extract_init_boot  # noqa: E402


def banner():
    print("=" * 60)
    print("  汉王 Clear7 锦鲤 / 骁龙版 Wi-Fi 兼容修复 傻瓜一键向导")
    print("  仓库: https://github.com/EpiphyllumLove/hanvon-clear7-wifi-fix")
    print("=" * 60)


def find_tool(name):
    found = shutil.which(name)
    if found:
        return found
    candidates = []
    if IS_MAC:
        candidates = [
            os.path.expanduser(f"~/Library/Android/sdk/platform-tools/{name}"),
            f"/opt/homebrew/bin/{name}",
            f"/usr/local/bin/{name}",
        ]
    elif IS_WIN:
        exe = f"{name}.exe"
        candidates = [
            os.path.join(ROOT_DIR, "platform-tools", exe),
            os.path.expandvars(rf"%LOCALAPPDATA%\Android\Sdk\platform-tools\{exe}"),
            rf"C:\platform-tools\{exe}",
        ]
    else:
        candidates = [
            os.path.expanduser(f"~/Android/Sdk/platform-tools/{name}"),
            f"/usr/bin/{name}",
        ]
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


def make_env():
    env = os.environ.copy()
    if IS_MAC:
        env["ADB_LIBUSB"] = "1"
    return env


def run_cmd(cmd, capture=False, check=False):
    if not capture:
        print(f"  > {' '.join(cmd)}")
    res = subprocess.run(
        cmd,
        env=make_env(),
        capture_output=capture,
        text=True,
    )
    if check and res.returncode != 0:
        err = (res.stderr or res.stdout or "").strip()
        raise RuntimeError(f"命令执行失败 ({res.returncode}): {err}")
    return res


def ensure_adb():
    adb = find_tool("adb")
    if not adb:
        print("\n[错误] 未找到 adb！请先下载 Google 官方 platform-tools 并加入 PATH，")
        print("       或把 platform-tools 文件夹直接放到本程序同级目录下。")
        print("       下载地址: https://developer.android.com/tools/releases/platform-tools")
        return None
    res = run_cmd([adb, "get-state"], capture=True)
    if res.returncode != 0 or "device" not in res.stdout:
        if IS_MAC:
            run_cmd([adb, "kill-server"], capture=True)
            run_cmd([adb, "start-server"], capture=True)
            res = run_cmd([adb, "get-state"], capture=True)
        if res.returncode != 0 or "device" not in res.stdout:
            print("\n[提示] 未检测到已授权的 ADB 设备！")
            print("  1. 请确认数据线已连接平板（非纯充电线）")
            print("  2. 在平板上打开“开发者选项 -> USB 调试”，弹窗点“允许”")
            print("  3. 如果汉王设置里找不到开发者选项，请先将 releases/Clear7WiFiHelper.apk")
            print("     拷到平板根目录安装，用它一键打开“原生系统设置”！")
            return None
    return adb


def get_fastboot_tool():
    if IS_MAC:
        fb_libusb = os.path.join(TOOLS_DIR, "fb_libusb")
        if os.path.isfile(fb_libusb):
            return fb_libusb, True
        fb_src = os.path.join(TOOLS_DIR, "fb_libusb.c")
        if os.path.isfile(fb_src) and os.path.isfile("/opt/homebrew/lib/libusb-1.0.dylib"):
            print("检测到 macOS + Homebrew libusb，正在自动编译 fb_libusb...")
            r = run_cmd([
                "cc", "-O2", fb_src,
                "-I/opt/homebrew/include", "-L/opt/homebrew/lib",
                "-lusb-1.0", "-Wl,-rpath,/opt/homebrew/lib",
                "-o", fb_libusb,
            ], capture=True)
            if r.returncode == 0:
                return fb_libusb, True
    fb = find_tool("fastboot")
    return fb, False


def wait_for_fastbootd(fb, is_custom_libusb, timeout_sec=30):
    print("正在等待设备进入 fastbootd 模式（请勿拔线）...")
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        r = run_cmd([fb, "getvar", "is-userspace"], capture=True)
        combined = (r.stdout or "") + (r.stderr or "")
        if r.returncode == 0 and "yes" in combined.lower():
            print("✓ 已成功连接到 fastbootd！")
            return True
        time.sleep(2)
    print("\n[超时] 30 秒内未检测到 fastbootd 设备。")
    if IS_WIN:
        print("  Windows 提示：请打开设备管理器，检查 Android 设备是否有黄色感叹号，")
        print("  如有请手动更新为 Google 官方 USB 驱动 (Android Bootloader Interface)。")
    elif IS_MAC and not is_custom_libusb:
        print("  macOS 提示：如官方 fastboot 识别不到，可先执行 `brew install libusb` 再重跑本脚本。")
    return False


def step1_install_helper():
    adb = ensure_adb()
    if not adb:
        return
    apk = os.path.join(RELEASES_DIR, "Clear7WiFiHelper.apk")
    if not os.path.isfile(apk):
        print(f"[错误] 找不到 {apk}")
        return
    print("\n正在安装 WiFi兼容助手...")
    run_cmd([adb, "install", "-r", apk], check=True)
    run_cmd([adb, "shell", "am", "start", "-n", "com.hanvon.wifihelper/.MainActivity"])
    print("✓ 安装完成并已在平板上打开！你可以用它一键进入原生设置或查看底层 Wi-Fi 支持。")


def step2_extract_and_prepare():
    adb = ensure_adb()
    if not adb:
        return

    sw = run_cmd([adb, "shell", "getprop", "ro.product.sw.version"], capture=True).stdout.strip()
    hw = run_cmd([adb, "shell", "getprop", "ro.product.hw.version"], capture=True).stdout.strip()
    print(f"\n当前平板版本：硬件 {hw or '未知'} / 系统 {sw or '未知'}")
    print("请把对应版本的汉王官方 update.zip（或 merged-*-ota.zip / payload.bin）拖入窗口后按回车：")
    print("（如果是官方 .exe 升级包，请先用 7-Zip/WinRAR 解压出里面的 update.zip）")
    raw_path = input("文件路径: ").strip().strip('"').strip("'")
    if not raw_path or not os.path.isfile(raw_path):
        print("[错误] 文件不存在，请检查路径。")
        return

    os.makedirs(BACKUP_DIR, exist_ok=True)
    print("\n正在解包提取原厂 init_boot.img 和 boot.img（约需 10~20 秒）...")
    import tempfile
    with tempfile.TemporaryDirectory(prefix="hanvon_ota_") as tmp_dir:
        payload = extract_init_boot.resolve_payload(raw_path, tmp_dir)
        extract_init_boot.extract_from_payload(payload, {"init_boot", "boot"}, BACKUP_DIR)

    init_boot = os.path.join(BACKUP_DIR, "init_boot.img")
    if not os.path.isfile(init_boot):
        print("[错误] 未能提取出 init_boot.img。")
        return

    print(f"\n✓ 原厂镜像已备份到: {BACKUP_DIR}")
    print("正在将原厂 init_boot.img 推送到平板 Download 目录...")
    run_cmd([adb, "push", init_boot, "/sdcard/Download/init_boot.img"], check=True)

    # Check if Magisk is already installed
    pkgs = run_cmd([adb, "shell", "pm", "list", "packages", "com.topjohnwu.magisk"], capture=True).stdout
    if "com.topjohnwu.magisk" not in pkgs:
        ans = input("\n平板似乎未安装 Magisk，是否自动从 GitHub 下载并安装官方 Magisk？[Y/n]: ").strip().lower()
        if ans in ("", "y", "yes"):
            print("正在获取最新版 Magisk 下载地址...")
            req = urllib.request.Request(
                "https://api.github.com/repos/topjohnwu/Magisk/releases/latest",
                headers={"User-Agent": "hanvon-clear7-wifi-fix"},
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                rel = json.loads(resp.read().decode("utf-8"))
            apk_url = None
            for a in rel.get("assets", []):
                if a["name"].endswith(".apk") and "release" in a["name"].lower():
                    apk_url = a["browser_download_url"]
                    break
            if not apk_url:
                for a in rel.get("assets", []):
                    if a["name"].endswith(".apk"):
                        apk_url = a["browser_download_url"]
                        break
            if apk_url:
                magisk_apk = os.path.join(BACKUP_DIR, "Magisk.apk")
                print(f"正在下载 Magisk: {apk_url}")
                urllib.request.urlretrieve(apk_url, magisk_apk)
                run_cmd([adb, "install", "-r", magisk_apk], check=True)
                print("✓ Magisk 安装完成！")

    run_cmd([adb, "shell", "am", "start", "-n", "com.topjohnwu.magisk/.ui.MainActivity"])
    print("\n================ 下一步请在平板上操作 ================")
    print("  1. 在 Magisk 中点击右上角/上方的【安装】")
    print("  2. 选择【选择并修补一个文件】")
    print("  3. 选 Download 目录里的【init_boot.img】→ 点【开始】")
    print("  4. 看到 All done! 后，回到本程序选菜单 [3] 刷入即可！")
    print("======================================================\n")


def step3_flash_patched_init_boot():
    adb = ensure_adb()
    if not adb:
        return
    fb, is_custom = get_fastboot_tool()
    if not fb:
        print("[错误] 未找到 fastboot 工具！请先安装 Android platform-tools。")
        return

    slot = run_cmd([adb, "shell", "getprop", "ro.boot.slot_suffix"], capture=True).stdout.strip()
    if slot not in ("_a", "_b"):
        print(f"[错误] 无法识别当前槽位 (ro.boot.slot_suffix={slot!r})，中止刷入以策安全。")
        return
    target_part = f"init_boot{slot}"

    patched_remote = run_cmd(
        [adb, "shell", "ls -t /sdcard/Download/magisk_patched*.img 2>/dev/null | head -n 1"],
        capture=True,
    ).stdout.strip()
    if not patched_remote:
        print("[错误] 在平板 /sdcard/Download/ 中未找到 magisk_patched*.img！")
        print("       请先在平板 Magisk 中修补 Download/init_boot.img。")
        return

    os.makedirs(BACKUP_DIR, exist_ok=True)
    local_patched = os.path.join(BACKUP_DIR, "magisk_patched_init_boot.img")
    print(f"\n找到修补镜像: {patched_remote}")
    run_cmd([adb, "pull", patched_remote, local_patched], check=True)

    size = os.path.getsize(local_patched)
    print(f"镜像大小: {size:,} 字节 ({size // 1024} KB)")
    if size != 8 * 1024 * 1024:
        print("[警告] init_boot.img 通常为 8MB (8,388,608 字节)，当前大小异常！")
        if input("仍要继续刷入吗？[y/N]: ").strip().lower() != "y":
            return

    print(f"\n即将重启进入 fastbootd 并刷入分区: {target_part}")
    if input("确认继续？[Y/n]: ").strip().lower() not in ("", "y", "yes"):
        return

    run_cmd([adb, "reboot", "fastboot"], check=True)
    if not wait_for_fastbootd(fb, is_custom):
        return

    print(f"\n正在刷入 {target_part}...")
    run_cmd([fb, "flash", target_part, local_patched], check=True)
    print("✓ 刷入成功！正在重启平板...")
    run_cmd([fb, "reboot"], check=True)
    print("✓ 平板正在重启，开机后请回到本程序选菜单 [4] 推送 Wi-Fi 修复模块！")


def step4_push_wifi_module():
    adb = ensure_adb()
    if not adb:
        return
    mod_zip = os.path.join(RELEASES_DIR, "Clear7WifiFix.zip")
    if not os.path.isfile(mod_zip):
        print(f"[错误] 找不到模块文件: {mod_zip}")
        return
    print("\n正在推送 Clear7WifiFix.zip 到平板 Download 目录...")
    run_cmd([adb, "push", mod_zip, "/sdcard/Download/Clear7WifiFix.zip"], check=True)
    run_cmd([adb, "shell", "am", "start", "-n", "com.topjohnwu.magisk/.ui.MainActivity"])
    print("\n================ 下一步请在平板上操作 ================")
    print("  1. 如果 Magisk 提示“需要修复运行环境”，点【确定】重启一次再进 Magisk")
    print("  2. 点底部【模块】→【从本地安装】")
    print("  3. 选择 Download 目录里的【Clear7WifiFix.zip】→ 刷完点【重启】")
    print("  4. 重启后回到本程序选菜单 [5] 验证修复效果！")
    print("======================================================\n")


def step5_verify_fix():
    adb = ensure_adb()
    if not adb:
        return
    print("\n正在检测修复模块与 Wi-Fi 状态...")
    ov = run_cmd([adb, "shell", "cmd", "overlay", "list"], capture=True).stdout
    ov_ok = "[x] com.android.wifi.resources.overlay.clear7fix" in ov
    print(f"  1. RRO 修复模块状态: {'✓ 已启用' if ov_ok else '✗ 未启用（请确认已在 Magisk 刷入并重启）'}")

    dump = run_cmd([adb, "shell", "dumpsys", "wifi"], capture=True).stdout
    sae_line = ""
    for line in dump.splitlines():
        if "mIsWpa3SaeUpgradeEnabled=" in line:
            sae_line = line.strip()
            break
    sae_ok = "mIsWpa3SaeUpgradeEnabled=false" in sae_line
    print(f"  2. WPA3 自动升级开关: {sae_line or '未读取到'} {'(✓ 已关闭)' if sae_ok else '(✗ 仍开启)'}")

    status = run_cmd([adb, "shell", "cmd", "wifi", "status"], capture=True).stdout.strip()
    print("\n  3. 当前 Wi-Fi 状态:")
    for line in status.splitlines()[:6]:
        print("     " + line)

    if ov_ok and sae_ok:
        print("\n🎉 修复已完全生效！现在可以直接在平板上连接任意 WPA2/WPA3 混合 Wi-Fi 了！")


def step6_restore_stock():
    adb = ensure_adb()
    if not adb:
        return
    fb, is_custom = get_fastboot_tool()
    if not fb:
        print("[错误] 未找到 fastboot 工具！")
        return

    stock_img = os.path.join(BACKUP_DIR, "init_boot.img")
    if not os.path.isfile(stock_img):
        print(f"未在默认备份路径找到原厂镜像 ({stock_img})。")
        stock_img = input("请拖入原厂 init_boot.img 路径: ").strip().strip('"').strip("'")
        if not os.path.isfile(stock_img):
            print("[错误] 文件不存在。")
            return

    slot = run_cmd([adb, "shell", "getprop", "ro.boot.slot_suffix"], capture=True).stdout.strip()
    if slot not in ("_a", "_b"):
        print(f"[错误] 无法识别槽位: {slot!r}")
        return
    target_part = f"init_boot{slot}"

    print(f"\n即将把原厂 {stock_img} 刷回 {target_part}（取消 Root）")
    if input("确认还原？[y/N]: ").strip().lower() != "y":
        return

    run_cmd([adb, "reboot", "fastboot"], check=True)
    if not wait_for_fastbootd(fb, is_custom):
        return

    run_cmd([fb, "flash", target_part, stock_img], check=True)
    run_cmd([fb, "reboot"], check=True)
    print("✓ 已还原原厂 init_boot 并重启！")


def main():
    banner()
    while True:
        print("\n请选择要执行的操作（首次使用按 1 -> 2 -> 3 -> 4 -> 5 顺序即可）：")
        print("  [1] 安装「WiFi兼容助手」APK（方便唤起原生设置/开USB调试）")
        print("  [2] 提取官方包原厂 init_boot.img + 推送到平板 + 安装 Magisk")
        print("  [3] 拉取 Magisk 修补镜像 → 进 fastbootd 刷入 init_boot（获取 Root）")
        print("  [4] 推送 Wi-Fi 修复模块 (Clear7WifiFix.zip) 到平板")
        print("  [5] 一键验证 Wi-Fi 修复是否生效")
        print("  [6] 还原原厂 init_boot.img（取消 Root / 官方 OTA 前使用）")
        print("  [0] 退出")
        choice = input("\n请输入序号 [0-6]: ").strip()
        try:
            if choice == "1":
                step1_install_helper()
            elif choice == "2":
                step2_extract_and_prepare()
            elif choice == "3":
                step3_flash_patched_init_boot()
            elif choice == "4":
                step4_push_wifi_module()
            elif choice == "5":
                step5_verify_fix()
            elif choice == "6":
                step6_restore_stock()
            elif choice == "0":
                print("再见！")
                break
            else:
                print("请输入 0~6 之间的数字。")
        except Exception as e:
            print(f"\n[出错] {e}")


if __name__ == "__main__":
    main()
