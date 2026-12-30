#!/usr/bin/env python3
"""
汉王 Clear7 锦鲤 / 骁龙版 Wi-Fi 兼容修复 全自动一键版向导 (v1.1)
特性：
  - 零第三方依赖，支持 macOS / Windows / Linux
  - 自动下载 Google 官方 platform-tools (adb + fastboot)
  - 支持直接拖入汉王官方 .exe / update.zip / merged-*-ota.zip / payload.bin
  - 默认【全自动一条龙模式】：一路按回车，自动检测状态、自动等重启、跳过已完成步骤
"""

import json
import os
import platform
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
RELEASES_DIR = os.path.join(ROOT_DIR, "releases")
BACKUP_DIR = os.path.join(ROOT_DIR, "backup")
TOOLS_DIR = os.path.join(ROOT_DIR, "tools")
LOCAL_PT_DIR = os.path.join(ROOT_DIR, "platform-tools")

IS_MAC = platform.system() == "Darwin"
IS_WIN = platform.system() == "Windows"

sys.path.insert(0, TOOLS_DIR)
import extract_init_boot  # noqa: E402


def banner():
    print("=" * 64)
    print("  汉王 Clear7 锦鲤 / 骁龙版 Wi-Fi 兼容修复【全自动一键版】")
    print("  开源地址: https://github.com/EpiphyllumLove/hanvon-clear7-wifi-fix")
    print("=" * 64)


def make_env():
    env = os.environ.copy()
    if IS_MAC:
        env["ADB_LIBUSB"] = "1"
    return env


def run_cmd(cmd, capture=False, check=False):
    if not capture:
        print(f"  > {' '.join(cmd)}")
    res = subprocess.run(cmd, env=make_env(), capture_output=capture, text=True)
    if check and res.returncode != 0:
        err = (res.stderr or res.stdout or "").strip()
        raise RuntimeError(f"命令执行失败 ({res.returncode}): {err}")
    return res


def find_tool(name):
    exe = f"{name}.exe" if IS_WIN else name
    local_bin = os.path.join(LOCAL_PT_DIR, exe)
    if os.path.isfile(local_bin):
        return local_bin
    found = shutil.which(name)
    if found:
        return found
    if IS_MAC:
        candidates = [
            os.path.expanduser(f"~/Library/Android/sdk/platform-tools/{name}"),
            f"/opt/homebrew/bin/{name}",
            f"/usr/local/bin/{name}",
        ]
    elif IS_WIN:
        candidates = [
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


def auto_download_platform_tools():
    if IS_MAC:
        url = "https://dl.google.com/android/repository/platform-tools-latest-darwin.zip"
    elif IS_WIN:
        url = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"
    else:
        url = "https://dl.google.com/android/repository/platform-tools-latest-linux.zip"

    print("\n未检测到 adb/fastboot，正在自动从 Google 官方下载 platform-tools（约 7MB）...")
    os.makedirs(BACKUP_DIR, exist_ok=True)
    zip_path = os.path.join(BACKUP_DIR, "platform-tools.zip")
    urllib.request.urlretrieve(url, zip_path)
    print("正在解压 platform-tools...")
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(ROOT_DIR)
    try:
        os.remove(zip_path)
    except OSError:
        pass
    if not IS_WIN:
        for fn in ("adb", "fastboot"):
            p = os.path.join(LOCAL_PT_DIR, fn)
            if os.path.isfile(p):
                os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    print("✓ platform-tools 自动配置完成！")


def get_adb_bin():
    adb = find_tool("adb")
    if not adb:
        auto_download_platform_tools()
        adb = find_tool("adb")
    if not adb:
        raise RuntimeError("自动下载 platform-tools 失败，请检查网络连接。")
    return adb


def wait_for_adb(prompt_if_missing=True, timeout_sec=0):
    adb = get_adb_bin()
    if IS_MAC:
        run_cmd([adb, "start-server"], capture=True)

    start = time.time()
    shown_help = False
    while True:
        res = run_cmd([adb, "get-state"], capture=True)
        if res.returncode == 0 and "device" in res.stdout:
            return adb
        if timeout_sec and (time.time() - start) >= timeout_sec:
            return None
        if not shown_help and prompt_if_missing:
            shown_help = True
            print("\n[等待连接] 还没检测到 Clear7 平板的 USB 调试连接，请检查：")
            print("  1. 用支持传数据的数据线把平板连到电脑（如果弹窗问是否允许调试，点【允许】）")
            print("  2. 如果还没开 USB 调试：")
            print("     - 把本目录 releases/Clear7WiFiHelper.apk 拷进平板根目录并安装")
            print("     - 打开“WiFi兼容助手”→ 点【原生系统设置】→ 关于平板 → 连点版本号 7 次")
            print("     - 回到助手点【开发者选项 / USB调试】→ 打开【USB 调试】→ 重新插拔一次数据线")
            print("\n程序正在自动等待平板接入（插好点允许后会自动继续，按 Ctrl+C 取消）...")
        if IS_MAC and int(time.time() - start) % 10 == 6:
            run_cmd([adb, "kill-server"], capture=True)
            run_cmd([adb, "start-server"], capture=True)
        time.sleep(2)


def get_fastboot_tool():
    if IS_MAC:
        fb_libusb = os.path.join(TOOLS_DIR, "fb_libusb")
        if os.path.isfile(fb_libusb):
            return fb_libusb, True
        fb_src = os.path.join(TOOLS_DIR, "fb_libusb.c")
        if os.path.isfile(fb_src) and os.path.isfile("/opt/homebrew/lib/libusb-1.0.dylib"):
            print("检测到 macOS，正在自动编译 libusb 版 fastboot 工具...")
            r = run_cmd([
                "cc", "-O2", fb_src,
                "-I/opt/homebrew/include", "-L/opt/homebrew/lib",
                "-lusb-1.0", "-Wl,-rpath,/opt/homebrew/lib",
                "-o", fb_libusb,
            ], capture=True)
            if r.returncode == 0:
                return fb_libusb, True
    fb = find_tool("fastboot")
    if not fb:
        auto_download_platform_tools()
        fb = find_tool("fastboot")
    return fb, False


def wait_for_fastbootd(fb, is_custom_libusb, timeout_sec=40):
    print("正在等待平板进入 fastbootd 模式（请勿拔线）...")
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        r = run_cmd([fb, "getvar", "is-userspace"], capture=True)
        combined = (r.stdout or "") + (r.stderr or "")
        if r.returncode == 0 and "yes" in combined.lower():
            print("✓ 已成功进入并连接到 fastbootd！")
            return True
        time.sleep(2)
    print("\n[超时] 未检测到 fastbootd 设备。")
    if IS_WIN:
        print("  Windows 解决：打开【设备管理器】→ 找到带黄色感叹号的 Android 设备 →")
        print("  右键更新驱动 → 手动选择 Google 官方 USB 驱动 (Android Bootloader Interface)。")
    elif IS_MAC and not is_custom_libusb:
        print("  macOS 解决：请先在终端运行 `brew install libusb`，再重新打开本程序即可自动适配。")
    return False


def unwrap_exe_if_needed(input_path, tmp_dir):
    if not input_path.lower().endswith(".exe"):
        return input_path
    print("检测到汉王官方 .exe 自解压包，正在自动尝试解出里面的 update.zip...")
    extractors = [
        (os.path.join(TOOLS_DIR, "7z.exe"), [os.path.join(TOOLS_DIR, "7z.exe"), "e", "-y", f"-o{tmp_dir}", input_path, "*/update.zip", "update.zip"]),
        (os.path.join(TOOLS_DIR, "7zz"), [os.path.join(TOOLS_DIR, "7zz"), "e", "-y", f"-o{tmp_dir}", input_path, "*/update.zip", "update.zip"]),
        ("7zz", ["7zz", "e", "-y", f"-o{tmp_dir}", input_path, "*/update.zip", "update.zip"]),
        ("7z", ["7z", "e", "-y", f"-o{tmp_dir}", input_path, "*/update.zip", "update.zip"]),
        ("unrar", ["unrar", "e", "-y", input_path, "*update.zip", tmp_dir]),
    ]
    if IS_WIN:
        for p in (r"C:\Program Files\7-Zip\7z.exe", r"C:\Program Files (x86)\7-Zip\7z.exe"):
            if os.path.isfile(p):
                extractors.insert(0, (p, [p, "e", "-y", f"-o{tmp_dir}", input_path, "*/update.zip", "update.zip"]))
    elif IS_MAC and os.path.isfile("/opt/homebrew/bin/7zz"):
        extractors.insert(0, ("/opt/homebrew/bin/7zz", ["/opt/homebrew/bin/7zz", "e", "-y", f"-o{tmp_dir}", input_path, "*/update.zip", "update.zip"]))

    for bin_name, cmd in extractors:
        if os.path.isfile(bin_name) or shutil.which(bin_name):
            r = run_cmd(cmd, capture=True)
            candidate = os.path.join(tmp_dir, "update.zip")
            if r.returncode == 0 and os.path.isfile(candidate):
                print("✓ 已自动从 .exe 中解出 update.zip！")
                return candidate
    raise RuntimeError(
        "本机未安装 7-Zip / unrar，无法直接解压 .exe。\n"
        "请先用 7-Zip / WinRAR 手动解压该 .exe，然后把里面的 update.zip 拖进来即可！"
    )


def check_device_status(adb):
    sw = run_cmd([adb, "shell", "getprop", "ro.product.sw.version"], capture=True).stdout.strip()
    hw = run_cmd([adb, "shell", "getprop", "ro.product.hw.version"], capture=True).stdout.strip()
    slot = run_cmd([adb, "shell", "getprop", "ro.boot.slot_suffix"], capture=True).stdout.strip()
    su_out = run_cmd([adb, "shell", "which", "su"], capture=True).stdout.strip()
    is_rooted = bool(su_out)
    ov = run_cmd([adb, "shell", "cmd", "overlay", "list"], capture=True).stdout
    fix_enabled = "[x] com.android.wifi.resources.overlay.clear7fix" in ov
    return hw, sw, slot, is_rooted, fix_enabled


def install_magisk_if_needed(adb):
    pkgs = run_cmd([adb, "shell", "pm", "list", "packages", "com.topjohnwu.magisk"], capture=True).stdout
    if "com.topjohnwu.magisk" in pkgs:
        print("✓ 平板已安装 Magisk。")
        return
    print("正在自动从 GitHub 下载最新版官方 Magisk 并安装到平板...")
    req = urllib.request.Request(
        "https://api.github.com/repos/topjohnwu/Magisk/releases/latest",
        headers={"User-Agent": "hanvon-clear7-wifi-fix"},
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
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
    if not apk_url:
        raise RuntimeError("未能获取 Magisk 下载地址，请手动安装 Magisk。")
    os.makedirs(BACKUP_DIR, exist_ok=True)
    magisk_apk = os.path.join(BACKUP_DIR, "Magisk.apk")
    urllib.request.urlretrieve(apk_url, magisk_apk)
    run_cmd([adb, "install", "-r", magisk_apk], check=True)
    print("✓ 官方 Magisk 安装完成！")


def step1_install_helper():
    adb = wait_for_adb()
    apk = os.path.join(RELEASES_DIR, "Clear7WiFiHelper.apk")
    run_cmd([adb, "install", "-r", apk], check=True)
    run_cmd([adb, "shell", "am", "start", "-n", "com.hanvon.wifihelper/.MainActivity"])
    print("✓ WiFi兼容助手已安装并在平板上打开！")


def step2_extract_and_prepare(adb=None):
    adb = adb or wait_for_adb()
    hw, sw, slot, _, _ = check_device_status(adb)
    print(f"\n当前平板信息：硬件 {hw or '未知'} | 系统 {sw or '未知'} | 槽位 {slot or '未知'}")

    init_boot = os.path.join(BACKUP_DIR, "init_boot.img")
    if os.path.isfile(init_boot) and os.path.getsize(init_boot) == 8 * 1024 * 1024:
        ans = input(f"检测到本地已有备份 {init_boot}，直接使用它吗？[Y/n]: ").strip().lower()
        use_existing = ans in ("", "y", "yes")
    else:
        use_existing = False

    if not use_existing:
        print("\n请把【与平板同版本】的汉王官方升级包直接拖进本窗口，然后按回车：")
        print("（支持 .exe / update.zip / merged-*-ota.zip / payload.bin 任意一种）")
        raw_path = input("拖入文件后按回车: ").strip().strip('"').strip("'")
        if not raw_path or not os.path.isfile(raw_path):
            raise RuntimeError("文件路径无效或不存在。")

        os.makedirs(BACKUP_DIR, exist_ok=True)
        print("\n正在自动解包提取原厂 init_boot.img（约 15 秒，请稍候）...")
        with tempfile.TemporaryDirectory(prefix="hanvon_ota_") as tmp_dir:
            zip_or_payload = unwrap_exe_if_needed(raw_path, tmp_dir)
            payload = extract_init_boot.resolve_payload(zip_or_payload, tmp_dir)
            extract_init_boot.extract_from_payload(payload, {"init_boot", "boot"}, BACKUP_DIR)

    if not os.path.isfile(init_boot):
        raise RuntimeError("未能提取出 init_boot.img。")

    print(f"✓ 原厂 init_boot.img 已备份到: {init_boot}")
    run_cmd([adb, "push", init_boot, "/sdcard/Download/init_boot.img"], check=True)
    install_magisk_if_needed(adb)
    run_cmd([adb, "shell", "am", "start", "-n", "com.topjohnwu.magisk/.ui.MainActivity"])
    print("\n================ 请在平板上点 3 下 ================")
    print("  1. 点 Magisk 上方的【安装】")
    print("  2. 选【选择并修补一个文件】")
    print("  3. 选 Download 里的【init_boot.img】→ 点【开始】")
    print("  看到 All done! 就完成了！")
    print("===================================================")


def step3_flash_patched_init_boot(adb=None):
    adb = adb or wait_for_adb()
    fb, is_custom = get_fastboot_tool()

    slot = run_cmd([adb, "shell", "getprop", "ro.boot.slot_suffix"], capture=True).stdout.strip()
    if slot not in ("_a", "_b"):
        raise RuntimeError(f"无法识别当前槽位: {slot!r}")
    target_part = f"init_boot{slot}"

    patched_remote = run_cmd(
        [adb, "shell", "ls -t /sdcard/Download/magisk_patched*.img 2>/dev/null | head -n 1"],
        capture=True,
    ).stdout.strip()
    if not patched_remote:
        raise RuntimeError("平板 Download 里还没找到 magisk_patched*.img，请先在 Magisk 中修补！")

    os.makedirs(BACKUP_DIR, exist_ok=True)
    local_patched = os.path.join(BACKUP_DIR, "magisk_patched_init_boot.img")
    print(f"\n找到修补镜像: {patched_remote}")
    run_cmd([adb, "pull", patched_remote, local_patched], check=True)

    size = os.path.getsize(local_patched)
    if size != 8 * 1024 * 1024:
        print(f"[警告] 镜像大小为 {size} 字节（标准应为 8MB），请确认没选错文件！")
        if input("仍要继续刷入吗？[y/N]: ").strip().lower() != "y":
            return False

    print(f"正在自动重启平板进 fastbootd 并刷入 {target_part}...")
    run_cmd([adb, "reboot", "fastboot"], check=True)
    if not wait_for_fastbootd(fb, is_custom):
        return False

    run_cmd([fb, "flash", target_part, local_patched], check=True)
    run_cmd([fb, "reboot"], check=True)
    print("✓ 刷入成功！平板正在重启，程序会自动等待它开机连回...")
    time.sleep(8)
    wait_for_adb(prompt_if_missing=False, timeout_sec=60)
    print("✓ 平板已重新开机并连回电脑！")
    return True


def step4_push_wifi_module(adb=None):
    adb = adb or wait_for_adb()
    mod_zip = os.path.join(RELEASES_DIR, "Clear7WifiFix.zip")
    run_cmd([adb, "push", mod_zip, "/sdcard/Download/Clear7WifiFix.zip"], check=True)
    run_cmd([adb, "shell", "am", "start", "-n", "com.topjohnwu.magisk/.ui.MainActivity"])
    print("\n================ 最后一步：请在平板上点 3 下 ================")
    print("  1. 如果 Magisk 弹窗提示“需要修复运行环境”，先点【确定】让它自动重启一次，再点开 Magisk")
    print("  2. 点底部最右侧【模块】→【从本地安装】")
    print("  3. 选 Download 里的【Clear7WifiFix.zip】→ 刷完点【重启】")
    print("=============================================================")


def step5_verify_fix(adb=None):
    adb = adb or wait_for_adb()
    print("\n正在检测修复效果...")
    ov = run_cmd([adb, "shell", "cmd", "overlay", "list"], capture=True).stdout
    ov_ok = "[x] com.android.wifi.resources.overlay.clear7fix" in ov
    print(f"  1. Wi-Fi 修复模块: {'✓ 已启用' if ov_ok else '✗ 未启用'}")

    dump = run_cmd([adb, "shell", "dumpsys", "wifi"], capture=True).stdout
    sae_line = next((l.strip() for l in dump.splitlines() if "mIsWpa3SaeUpgradeEnabled=" in l), "")
    sae_ok = "mIsWpa3SaeUpgradeEnabled=false" in sae_line
    print(f"  2. WPA3 强制升级: {'✓ 已关闭 (false)' if sae_ok else f'✗ 仍开启 ({sae_line})'}")

    status = run_cmd([adb, "shell", "cmd", "wifi", "status"], capture=True).stdout.strip()
    print("\n  3. 当前 Wi-Fi 状态:")
    for line in status.splitlines()[:5]:
        print("     " + line)

    if ov_ok and sae_ok:
        print("\n🎉🎉🎉 恭喜！Wi-Fi 兼容修复已 100% 生效！以后连家里/外面的 WPA2/WPA3 混合 Wi-Fi 都能秒连！")
    return ov_ok and sae_ok


def step6_restore_stock():
    adb = wait_for_adb()
    fb, is_custom = get_fastboot_tool()
    stock_img = os.path.join(BACKUP_DIR, "init_boot.img")
    if not os.path.isfile(stock_img):
        stock_img = input("请拖入原厂 init_boot.img 后按回车: ").strip().strip('"').strip("'")
    if not os.path.isfile(stock_img):
        raise RuntimeError("找不到原厂 init_boot.img。")
    slot = run_cmd([adb, "shell", "getprop", "ro.boot.slot_suffix"], capture=True).stdout.strip()
    target_part = f"init_boot{slot}"
    if input(f"确认把原厂镜像刷回 {target_part} 并取消 Root？[y/N]: ").strip().lower() != "y":
        return
    run_cmd([adb, "reboot", "fastboot"], check=True)
    if not wait_for_fastbootd(fb, is_custom):
        return
    run_cmd([fb, "flash", target_part, stock_img], check=True)
    run_cmd([fb, "reboot"], check=True)
    print("✓ 已还原原厂 init_boot 并重启！")


def full_autopilot():
    print("\n>>> 启动【全自动一条龙修复模式】，全程跟着提示按回车即可 <<<")
    adb = wait_for_adb()
    hw, sw, slot, is_rooted, fix_enabled = check_device_status(adb)
    print(f"\n✓ 已连上 Clear7！硬件: {hw or '未知'} | 系统: {sw or '未知'} | 槽位: {slot} | Root: {'已获取' if is_rooted else '未Root'}")

    if fix_enabled:
        print("检测到 Wi-Fi 修复模块已经处于启用状态，直接为你验证：")
        step5_verify_fix(adb)
        return

    if not is_rooted:
        step2_extract_and_prepare(adb)
        input("\n>>> 平板 Magisk 显示 All done! 后，按【回车键】自动刷入 Root...")
        if not step3_flash_patched_init_boot(adb):
            return
        adb = wait_for_adb()
    else:
        print("✓ 检测到平板已有 Root，自动跳过刷机步骤！")

    step4_push_wifi_module(adb)
    input("\n>>> 平板刷完 Clear7WifiFix.zip 并重启进入桌面后，按【回车键】自动验证结果...")
    adb = wait_for_adb()
    step5_verify_fix(adb)


def main():
    banner()
    while True:
        print("\n请选择模式（小白直接按【回车】即可启动全自动一条龙）：")
        print("  [回车] 🚀 全自动一条龙修复（自动下ADB / 自动解包 / 自动刷Root / 自动装模块 / 自动验证）")
        print("  [1]    仅安装「WiFi兼容助手」APK")
        print("  [2]    仅提取原厂 init_boot.img + 安装 Magisk")
        print("  [3]    仅刷入 Magisk 修补好的 init_boot")
        print("  [4]    仅推送 Wi-Fi 修复模块 (Clear7WifiFix.zip)")
        print("  [5]    仅验证修复是否生效")
        print("  [6]    一键还原原厂 init_boot.img（取消 Root）")
        print("  [0]    退出")
        choice = input("\n直接按回车开始，或输入序号 [0-6]: ").strip()
        try:
            if choice == "":
                full_autopilot()
            elif choice == "1":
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
                print("请输入 0~6 或直接按回车。")
        except KeyboardInterrupt:
            print("\n已取消当前操作。")
        except Exception as e:
            print(f"\n[出错] {e}")


if __name__ == "__main__":
    main()
