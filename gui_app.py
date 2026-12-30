#!/usr/bin/env python3
"""
汉王 Clear7 锦鲤 / 骁龙版 Wi-Fi 兼容修复 图形化一键版工具 (GUI)
- 零命令行、零环境预装（通过 GitHub Actions 打包为 Windows 单文件 .exe 与 macOS .app）
- 自动后台下载 Google 官方 adb/fastboot 与 7-Zip，自动适配 macOS libusb
- 纯大按钮 + 弹窗文件选择 + 白话中文引导
"""

import os
import platform
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk


def resource_base_dir():
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))


def writable_base_dir():
    if getattr(sys, "frozen", False):
        if platform.system() == "Darwin":
            d = os.path.expanduser("~/Library/Application Support/Clear7WifiFix")
        else:
            d = os.path.dirname(os.path.abspath(sys.executable))
        os.makedirs(d, exist_ok=True)
        return d
    return os.path.dirname(os.path.abspath(__file__))


RES_DIR = resource_base_dir()
WORK_DIR = writable_base_dir()

sys.path.insert(0, RES_DIR)
sys.path.insert(0, os.path.join(RES_DIR, "tools"))

import oneclick_fix as core  # noqa: E402

# Point core paths to bundled resources vs writable working folder
core.ROOT_DIR = WORK_DIR
core.RELEASES_DIR = os.path.join(RES_DIR, "releases")
core.TOOLS_DIR = os.path.join(RES_DIR, "tools")
core.BACKUP_DIR = os.path.join(WORK_DIR, "backup")
core.LOCAL_PT_DIR = os.path.join(WORK_DIR, "platform-tools")


class QueueWriter:
    def __init__(self, q):
        self.q = q

    def write(self, s):
        if s:
            self.q.put(s)

    def flush(self):
        pass


class Clear7FixApp:
    def __init__(self, root):
        self.root = root
        self.root.title("汉王 Clear7 Wi-Fi 一键修复工具 v1.1")
        self.root.geometry("640x620")
        self.root.minsize(600, 560)
        self.root.configure(bg="#F8F9FA")

        self.log_q = queue.Queue()
        self.busy = False
        self.adb_bin = None

        self._build_ui()
        self._poll_logs()
        self._start_device_monitor()

    def _build_ui(self):
        header = tk.Frame(self.root, bg="#1E293B", padx=18, pady=14)
        header.pack(fill="x")
        tk.Label(
            header,
            text="汉王 Clear7 锦鲤 Wi-Fi 兼容修复工具",
            font=("PingFang SC" if core.IS_MAC else "Microsoft YaHei", 16, "bold"),
            fg="white",
            bg="#1E293B",
        ).pack(anchor="w")
        tk.Label(
            header,
            text="解决连不上家里 WPA2/WPA3 混合 Wi-Fi 的问题 · 按 1 → 2 → 3 → 4 顺序点击即可",
            font=("PingFang SC" if core.IS_MAC else "Microsoft YaHei", 10),
            fg="#CBD5E1",
            bg="#1E293B",
        ).pack(anchor="w", pady=(3, 0))

        # Status bar
        status_card = tk.Frame(self.root, bg="white", bd=1, relief="solid", padx=14, pady=10)
        status_card.pack(fill="x", padx=16, pady=(12, 8))
        self.status_var = tk.StringVar(value="正在检测平板连接（首次启动会自动准备驱动工具，请稍候）...")
        self.status_label = tk.Label(
            status_card,
            textvariable=self.status_var,
            font=("PingFang SC" if core.IS_MAC else "Microsoft YaHei", 11, "bold"),
            fg="#B45309",
            bg="white",
            anchor="w",
            justify="left",
            wraplength=580,
        )
        self.status_label.pack(fill="x")

        # Main 4-step buttons
        btn_frame = tk.Frame(self.root, bg="#F8F9FA")
        btn_frame.pack(fill="x", padx=16, pady=4)

        self.buttons = []
        steps = [
            (
                "第 1 步：选择汉王官方升级包（自动解包 + 装 Magisk）",
                "点此选择从汉王官网下载的 .exe 或 update.zip 升级包",
                self.on_step1_extract,
            ),
            (
                "第 2 步：一键刷入 Root（自动进 fastbootd）",
                "在平板 Magisk 点完修补并看到 All done! 后，点这里自动刷入",
                self.on_step2_flash,
            ),
            (
                "第 3 步：一键推送 Wi-Fi 修复模块",
                "自动把修复包传到平板并打开 Magisk，在【模块】里安装重启",
                self.on_step3_push_mod,
            ),
            (
                "第 4 步：一键检查是否修好",
                "平板重启开机后点这里，确认 Wi-Fi 修复已彻底生效",
                self.on_step4_verify,
            ),
        ]

        font_btn = ("PingFang SC" if core.IS_MAC else "Microsoft YaHei", 11, "bold")
        font_sub = ("PingFang SC" if core.IS_MAC else "Microsoft YaHei", 9)

        for title, sub, cmd in steps:
            card = tk.Frame(btn_frame, bg="white", bd=1, relief="solid")
            card.pack(fill="x", pady=4)
            b = tk.Button(
                card,
                text=title,
                command=cmd,
                font=font_btn,
                bg="#2563EB",
                fg="white",
                activebackground="#1D4ED8",
                activeforeground="white",
                relief="flat",
                padx=12,
                pady=7,
                cursor="hand2",
                anchor="w",
            )
            b.pack(fill="x", padx=8, pady=(8, 2))
            tk.Label(card, text=sub, font=font_sub, fg="#475569", bg="white", anchor="w").pack(
                fill="x", padx=10, pady=(0, 6)
            )
            self.buttons.append(b)

        # Secondary helper buttons
        aux = tk.Frame(self.root, bg="#F8F9FA")
        aux.pack(fill="x", padx=16, pady=(6, 4))
        b_helper = tk.Button(
            aux,
            text="装「WiFi兼容助手」(开原生设置)",
            command=self.on_install_helper,
            font=font_sub,
            padx=10,
            pady=5,
        )
        b_helper.pack(side="left", padx=(0, 8))
        b_restore = tk.Button(
            aux,
            text="还原原厂镜像 (取消 Root)",
            command=self.on_restore,
            font=font_sub,
            padx=10,
            pady=5,
        )
        b_restore.pack(side="left")
        self.buttons.extend([b_helper, b_restore])

        # Progress bar
        self.progress = ttk.Progressbar(self.root, mode="indeterminate")
        self.progress.pack(fill="x", padx=16, pady=(6, 4))

        # Log area
        tk.Label(
            self.root,
            text="运行进度与提示：",
            font=font_sub,
            fg="#334155",
            bg="#F8F9FA",
            anchor="w",
        ).pack(fill="x", padx=16)
        self.log_box = scrolledtext.ScrolledText(
            self.root,
            height=9,
            font=("Menlo" if core.IS_MAC else "Consolas", 9),
            bg="#0F172A",
            fg="#E2E8F0",
            state="disabled",
            wrap="word",
        )
        self.log_box.pack(fill="both", expand=True, padx=16, pady=(2, 12))

    def log(self, text):
        self.log_q.put(text.rstrip("\n") + "\n")

    def _poll_logs(self):
        try:
            while True:
                msg = self.log_q.get_nowait()
                self.log_box.configure(state="normal")
                self.log_box.insert("end", msg)
                self.log_box.see("end")
                self.log_box.configure(state="disabled")
        except queue.Empty:
            pass
        self.root.after(120, self._poll_logs)

    def _set_busy(self, busy):
        self.busy = busy
        state = "disabled" if busy else "normal"
        for b in self.buttons:
            b.configure(state=state)
        if busy:
            self.progress.start(12)
        else:
            self.progress.stop()

    def _run_bg(self, fn):
        if self.busy:
            return
        self._set_busy(True)

        def worker():
            old_out, old_err = sys.stdout, sys.stderr
            writer = QueueWriter(self.log_q)
            sys.stdout = writer
            sys.stderr = writer
            try:
                fn()
            except Exception as e:
                self.log(f"\n[出错] {e}")
                self.root.after(0, lambda err=str(e): messagebox.showerror("操作未完成", err))
            finally:
                sys.stdout, sys.stderr = old_out, old_err
                self.root.after(0, lambda: self._set_busy(False))

        threading.Thread(target=worker, daemon=True).start()

    def _start_device_monitor(self):
        def loop():
            while True:
                if not self.busy:
                    try:
                        adb = core.find_tool("adb")
                        if not adb:
                            self.root.after(
                                0,
                                lambda: (
                                    self.status_var.set("🟡 首次运行：点任意步骤将自动下载 Google 官方连接工具"),
                                    self.status_label.configure(fg="#B45309"),
                                ),
                            )
                        else:
                            res = core.run_cmd([adb, "get-state"], capture=True)
                            if res.returncode == 0 and "device" in res.stdout:
                                hw, sw, slot, is_rooted, fix_ok = core.check_device_status(adb)
                                root_txt = "已 Root" if is_rooted else "未 Root"
                                fix_txt = " · Wi-Fi 已修复 ✅" if fix_ok else ""
                                msg = f"🟢 已连接 Clear7（版本 {sw or '未知'} / 槽位 {slot} / {root_txt}{fix_txt}）"
                                self.root.after(
                                    0,
                                    lambda m=msg: (
                                        self.status_var.set(m),
                                        self.status_label.configure(fg="#15803D"),
                                    ),
                                )
                            else:
                                self.root.after(
                                    0,
                                    lambda: (
                                        self.status_var.set("🔴 未检测到平板：请插上数据线并打开平板【USB 调试】（弹窗点允许）"),
                                        self.status_label.configure(fg="#B91C1C"),
                                    ),
                                )
                    except Exception:
                        pass
                time.sleep(3)

        threading.Thread(target=loop, daemon=True).start()

    def on_install_helper(self):
        def task():
            adb = core.wait_for_adb(timeout_sec=15)
            if not adb:
                raise RuntimeError("未检测到平板，请先插上数据线并开启 USB 调试。")
            apk = os.path.join(core.RELEASES_DIR, "Clear7WiFiHelper.apk")
            core.run_cmd([adb, "install", "-r", apk], check=True)
            core.run_cmd([adb, "shell", "am", "start", "-n", "com.hanvon.wifihelper/.MainActivity"])
            self.log("✓ 已安装并打开「WiFi兼容助手」！")
            self.root.after(0, lambda: messagebox.showinfo("完成", "已在平板上打开「WiFi兼容助手」！"))

        self._run_bg(task)

    def on_step1_extract(self):
        path = filedialog.askopenfilename(
            title="选择汉王 Clear7 官方升级包 (.exe / update.zip / payload.bin)",
            filetypes=[
                ("汉王升级包", "*.exe *.zip *.bin"),
                ("所有文件", "*.*"),
            ],
        )
        if not path:
            return

        def task():
            import tempfile
            adb = core.wait_for_adb(timeout_sec=20)
            if not adb:
                raise RuntimeError("未检测到平板，请先连上数据线并打开 USB 调试。")
            os.makedirs(core.BACKUP_DIR, exist_ok=True)
            self.log(f"已选择文件：{path}")
            self.log("正在解包提取原厂 init_boot.img（约 15 秒，请稍候）...")
            with tempfile.TemporaryDirectory(prefix="hanvon_ota_") as tmp_dir:
                z_or_p = core.unwrap_exe_if_needed(path, tmp_dir)
                payload = core.extract_init_boot.resolve_payload(z_or_p, tmp_dir)
                core.extract_init_boot.extract_from_payload(payload, {"init_boot", "boot"}, core.BACKUP_DIR)

            init_boot = os.path.join(core.BACKUP_DIR, "init_boot.img")
            if not os.path.isfile(init_boot):
                raise RuntimeError("未能从升级包中提取出 init_boot.img。")
            self.log(f"✓ 原厂 init_boot.img 已备份到：{init_boot}")
            core.run_cmd([adb, "push", init_boot, "/sdcard/Download/init_boot.img"], check=True)
            core.install_magisk_if_needed(adb)
            core.run_cmd([adb, "shell", "am", "start", "-n", "com.topjohnwu.magisk/.ui.MainActivity"])
            self.root.after(
                0,
                lambda: messagebox.showinfo(
                    "第 1 步完成！请在平板上操作",
                    "Magisk 已在平板上自动打开，请点 3 下：\n\n"
                    "1. 点上方的【安装】\n"
                    "2. 选【选择并修补一个文件】\n"
                    "3. 选 Download 里的【init_boot.img】→ 点【开始】\n\n"
                    "看到平板屏幕显示 All done! 后，回来点【第 2 步】即可！",
                ),
            )

        self._run_bg(task)

    def on_step2_flash(self):
        if not messagebox.askyesno(
            "确认刷入 Root",
            "请确认平板 Magisk 已经显示 All done!（生成了修补文件）。\n\n"
            "点击【是】后，程序会自动把平板重启进 fastbootd 并刷入 init_boot，期间请不要拔掉数据线！",
        ):
            return

        def task():
            adb = core.wait_for_adb(timeout_sec=15)
            if not adb:
                raise RuntimeError("未检测到平板，请检查数据线连接。")
            ok = core.step3_flash_patched_init_boot(adb)
            if ok:
                self.root.after(
                    0,
                    lambda: messagebox.showinfo(
                        "第 2 步完成！",
                        "Root 镜像已刷入成功且平板已重启开机！\n现在请点击【第 3 步】安装 Wi-Fi 修复模块。",
                    ),
                )

        self._run_bg(task)

    def on_step3_push_mod(self):
        def task():
            adb = core.wait_for_adb(timeout_sec=15)
            if not adb:
                raise RuntimeError("未检测到平板，请检查数据线连接。")
            core.step4_push_wifi_module(adb)
            self.root.after(
                0,
                lambda: messagebox.showinfo(
                    "第 3 步完成！请在平板上点 3 下",
                    "修复包已传到平板并自动打开了 Magisk：\n\n"
                    "1. 如弹窗提示“修复运行环境”，先点【确定】让它自动重启一次，再打开 Magisk\n"
                    "2. 点底部最右侧【模块】→【从本地安装】\n"
                    "3. 选 Download 里的【Clear7WifiFix.zip】→ 刷完点【重启】\n\n"
                    "重启进桌面后，回来点【第 4 步】检查是否修好！",
                ),
            )

        self._run_bg(task)

    def on_step4_verify(self):
        def task():
            adb = core.wait_for_adb(timeout_sec=15)
            if not adb:
                raise RuntimeError("未检测到平板，请等平板重启开机后再点。")
            ok = core.step5_verify_fix(adb)
            if ok:
                self.root.after(
                    0,
                    lambda: messagebox.showinfo(
                        "🎉 修复成功！",
                        "Wi-Fi 兼容模块已彻底生效！\n\n现在可以直接在平板里连你家的 5G / 2.4G Wi-Fi 了！",
                    ),
                )
            else:
                self.root.after(
                    0,
                    lambda: messagebox.showwarning(
                        "尚未生效",
                        "检测到模块还没生效，请确认你已在 Magisk 的【模块】里刷入了 Clear7WifiFix.zip 并且重启了平板。",
                    ),
                )

        self._run_bg(task)

    def on_restore(self):
        stock_img = os.path.join(core.BACKUP_DIR, "init_boot.img")
        if not os.path.isfile(stock_img):
            stock_img = filedialog.askopenfilename(
                title="选择之前备份的原厂 init_boot.img",
                filetypes=[("镜像文件", "*.img"), ("所有文件", "*.*")],
            )
            if not stock_img:
                return
        if not messagebox.askyesno("确认还原原厂", f"确认把原厂镜像刷回平板并取消 Root？\n\n文件：{stock_img}"):
            return

        def task():
            adb = core.wait_for_adb(timeout_sec=15)
            if not adb:
                raise RuntimeError("未检测到平板。")
            fb, is_custom = core.get_fastboot_tool()
            slot = core.run_cmd([adb, "shell", "getprop", "ro.boot.slot_suffix"], capture=True).stdout.strip()
            target_part = f"init_boot{slot}"
            core.run_cmd([adb, "reboot", "fastboot"], check=True)
            if not core.wait_for_fastbootd(fb, is_custom):
                raise RuntimeError("未能进入 fastbootd。")
            core.run_cmd([fb, "flash", target_part, stock_img], check=True)
            core.run_cmd([fb, "reboot"], check=True)
            self.log("✓ 已还原原厂 init_boot 并重启！")
            self.root.after(0, lambda: messagebox.showinfo("还原完成", "已还原原厂镜像，平板正在重启！"))

        self._run_bg(task)


def main():
    root = tk.Tk()
    Clear7FixApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
