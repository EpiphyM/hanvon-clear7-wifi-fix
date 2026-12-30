# 汉王 Clear7 锦鲤 / 骁龙版 Wi-Fi 兼容修复工具包 (`hanvon-clear7-wifi-fix`)

一套专为 **汉王 Clear7 锦鲤 / Clear7 Turbo+（高通骁龙 `bengal_515` + Android 14）** 打造的开源工具包，用于：

1. **彻底修复连接 WPA2/WPA3 混合加密路由器（含 Wi-Fi 7 路由器）时反复失败 / 提示“密码错误”的固件 Bug**；
2. **一键唤起被汉王系统隐藏的安卓原生设置 / 开发者选项 / USB 调试**；
3. **跨平台无依赖从汉王官方 OTA 包中提取原厂 `init_boot.img` / `boot.img`**；
4. **提供 macOS 专用 `libusb` Fastboot 工具**（绕过部分新版 macOS 上官方 `fastboot` 识别不到 `fastbootd` 的问题）。

> ⚠️ **免责声明**：本仓库仅包含开源脚本、源码与 8KB 的系统配置叠加层（RRO），**不包含任何汉王闭源固件镜像**。刷机与 Root 存在一定风险，操作前请务必备份重要数据与原厂 `init_boot.img`。

---

## 🚀 零门槛图形界面版（完全不需要懂电脑，直接下载双击！）

**不用装 Python、不用装 ADB、不用装 7-Zip、不用看任何黑框命令行！**

1. 前往 [**Releases 最新版**](https://github.com/EpiphyllumLove/hanvon-clear7-wifi-fix/releases/latest) 直接下载对应电脑的独立软件：
   - **Windows 电脑**：直接下载 **`Clear7WifiFix-Windows.exe`**，双击打开即可！
   - **苹果 Mac 电脑**：直接下载 **`Clear7WifiFix-macOS.zip`**，解压后双击 **`Clear7WifiFix.app`**（如提示“来自身份不明的开发者”，右键点图标 → 打开）。
2. 插上数据线，窗口顶部会自动变绿显示 `🟢 已连接 Clear7`。
3. 照着窗口里 **4 个大按钮** 从上往下点完就行：
   - **第 1 步**：弹窗选一下你对应版本的汉王官方升级包（`.exe` / `update.zip` 都行，内置解包工具，自动下载 ADB 和 Magisk）
     - 📥 汉王官方系统固件阿里云盘合集：https://www.alipan.com/s/FsrLDHWfpK9 （提取码：`e5a9`）
   - **第 2 步**：平板点完修补后，一键自动进 `fastbootd` 刷入 Root 并等开机
   - **第 3 步**：一键把 `Clear7WifiFix.zip` 推到平板并打开 Magisk
   - **第 4 步**：一键检测是否修好，弹窗提示成功！
   - *(底部还自带 **「装 WiFi兼容助手」** 和 **「一键还原原厂取消 Root」** 按钮)*

> 💡 习惯用命令行的进阶用户也可以克隆本仓库直接运行 `python3 oneclick_fix.py`，或在 [**Releases**](https://github.com/EpiphyllumLove/hanvon-clear7-wifi-fix/releases) 单独下载 `Clear7WifiFix.zip`（8KB）和 `Clear7WiFiHelper.apk`（16KB）。

---

## 一、问题根因分析（为什么有些 Wi-Fi 连不上？）

通过实机抓取 `wpa_supplicant` 与 `SupplicantStaNetworkHalAidlImpl` 底层日志，发现 Clear7 锦鲤（Android 13 Vendor + Android 14 System）存在一个明确的固件 Bug：

1. 当路由器开启 **WPA2/WPA3 混合加密**（广播 `RSN-PSK+SAE`）时，Android 14 默认开启了 `config_wifiSaeUpgradeEnabled=true`，会自动将 WPA2 网络升级为 **`WPA3-SAE`** 连接。
2. 密码校验（SAE Commit/Confirm）其实已经通过（`SME: SAE completed`），但固件底层 `SupplicantStaNetworkHalAidlImpl` 错误地向 `wpa_supplicant` 下发了 **`setRequirePmf: false`** 且 **`GroupMgmtCiphers` 为空（`0x0`）**。
3. 导致平板发给路由器的 RSN IE Capabilities 为 `00 00`（未开启 802.11w PMF），路由器严格按 IEEE 802.11 标准拒绝关联并返回 **`CTRL-EVENT-ASSOC-REJECT status_code=31`（`ROBUST_MGMT_FRAME_POLICY_VIOLATION`）**，最终被系统误判为“密码错误”。

### 解决思路
通过一个极简的 Magisk 无损叠加层模块（`Clear7WifiFix.zip`），仅将 `com.android.wifi.resources` 中的 `config_wifiSaeUpgradeEnabled` 设为 `false`，**不修改任何原厂系统分区**。重启后平板连接 WPA2/WPA3 混合路由器时直接走稳定的 **WPA2-PSK**（5GHz / 2.4GHz 均可秒连），不再触发 WPA3 PMF Bug。

> 💡 **不想 Root 的替代方案**：如果只解决家里 Wi-Fi，也可以直接在路由器后台把 5G Wi-Fi（或单独开一个 5G 访客/IoT Wi-Fi）的加密方式改为 **纯 WPA2-PSK（AES）**。

---

## 二、仓库目录结构

```text
hanvon-clear7-wifi-fix/
├── oneclick_fix.py                # 跨平台傻瓜一键向导（macOS / Windows / Linux）
├── 双击运行_macOS.command          # macOS 双击启动入口
├── 双击运行_Windows.bat            # Windows 双击启动入口
├── releases/
│   ├── Clear7WifiFix.zip          # Magisk 模块（8KB，直接刷入）
│   └── Clear7WiFiHelper.apk       # 墨水屏工具 App（16KB，一键开原生设置/诊断Wi-Fi）
├── magisk-module/                 # Clear7WifiFix.zip 完整源码与构建脚本
├── helper-apk/                    # Clear7WiFiHelper.apk 完整源码与构建脚本
└── tools/
    ├── extract_init_boot.py       # 零依赖 Python 脚本：从官方 OTA 包提取 init_boot.img
    ├── fb_libusb.c                # macOS libusb 版 Fastboot 工具源码
    └── mtp_push_root.c            # macOS MTP 根目录上传工具源码
```

---

## 三、完整操作与避坑指南

### 必看避坑清单
1. **必须修补并刷入 `init_boot`（8MB），不要刷 `boot`**！Clear7 锦鲤是 Android 13/14 GKI 2.0 架构，ramdisk 位于 `init_boot_a` / `init_boot_b`。
2. **必须进入 `fastbootd`（`adb reboot fastboot`），不要进 `bootloader`（`adb reboot bootloader`）**！汉王在 ABL Bootloader 里屏蔽了 `flash` 和 `boot` 命令（会报 `unknown command`），必须在用户态 `fastbootd` 下才能刷入 `init_boot`。
3. **Windows 驱动问题**：进 `fastbootd` 后若设备管理器里 Android 设备带黄色感叹号，需要安装 Google 官方通用 USB 驱动（Android Bootloader Interface）。
4. **macOS 识别问题**：新版 macOS 若 `adb` 识别不到设备，尝试 `ADB_LIBUSB=1 adb devices`；若官方 `fastboot` 卡在 `< waiting for any device >`，可编译使用本仓库的 `tools/fb_libusb.c`。

---

### 步骤 1：打开开发者选项与 USB 调试
汉王新系统隐藏了安卓原生设置：
1. 将 `releases/Clear7WiFiHelper.apk` 拷入平板**内部存储根目录**并安装。
2. 打开 **“WiFi兼容助手”** → 点 **“原生系统设置”** → **关于平板电脑** → 连续点击 **版本号** 7 次开启开发者模式。
3. 回到 **“WiFi兼容助手”** → 点 **“开发者选项 / USB调试”** → 打开 **USB 调试**。
4. 数据线连接电脑，平板弹窗点 **允许**，电脑端执行 `adb devices` 确认已识别。

### 步骤 2：提取与你当前系统同版本的原厂 `init_boot.img`
1. 准备好与你平板当前版本一致的汉王官方升级包（如 `clear7锦鲤硬件版本19.50系统版本1.00.40升级包.exe` 或解压出的 `update.zip` / `merged-qssi_bengal-ota.zip` / `payload.bin`）。
   - 若是 `.exe`（WinRAR 自解压包），先用 7-Zip / WinRAR 解出里面的 `update.zip`。
2. 运行本仓库的零依赖 Python 脚本提取 `init_boot.img`（自动穿透嵌套 zip 解包 `payload.bin`）：
   ```bash
   python3 tools/extract_init_boot.py /path/to/update.zip ./extracted
   ```
   成功后会在 `./extracted/` 目录生成原厂 `init_boot.img`（8MB，请妥善保存作还原备份！）和 `boot.img`。

### 步骤 3：用 Magisk 修补 `init_boot.img`
1. 安装官方 [Magisk](https://github.com/topjohnwu/Magisk/releases) 到平板，并将原厂 `init_boot.img` 推送到平板：
   ```bash
   adb push ./extracted/init_boot.img /sdcard/Download/init_boot.img
   ```
2. 在平板上打开 Magisk → **安装** → **选择并修补一个文件** → 选中 `Download/init_boot.img` → **开始**。
3. 将生成的修补镜像拉回电脑：
   ```bash
   adb pull /sdcard/Download/magisk_patched-xxxxx.img ./magisk_patched_init_boot.img
   ```

### 步骤 4：进入 `fastbootd` 并刷入 `init_boot`
1. 先查看当前激活槽位（通常是 `a` 或 `b`）：
   ```bash
   adb shell getprop ro.boot.slot_suffix
   ```
2. 重启进入 **`fastbootd`**（注意是 `fastboot` 不是 `bootloader`！）：
   ```bash
   adb reboot fastboot
   ```
3. 刷入对应槽位（以 `_b` 槽为例；若上一步是 `_a` 则改为 `init_boot_a`）：
   ```bash
   fastboot flash init_boot_b ./magisk_patched_init_boot.img
   fastboot reboot
   ```
   *(macOS 若官方 `fastboot` 无法识别，可编译本仓库的 `fb_libusb`：)*
   ```bash
   cc -O2 tools/fb_libusb.c -I/opt/homebrew/include -L/opt/homebrew/lib -lusb-1.0 -Wl,-rpath,/opt/homebrew/lib -o tools/fb_libusb
   ./tools/fb_libusb flash init_boot_b ./magisk_patched_init_boot.img
   ./tools/fb_libusb reboot
   ```

### 步骤 5：刷入 `Clear7WifiFix.zip` 模块
1. 将 `releases/Clear7WifiFix.zip` 推送到平板：
   ```bash
   adb push releases/Clear7WifiFix.zip /sdcard/Download/Clear7WifiFix.zip
   ```
2. 打开平板上的 **Magisk**（如提示修复运行环境，按提示确认重启一次）。
3. 进入底部 **模块** → **从本地安装** → 选中 `Download/Clear7WifiFix.zip` → 安装完成后 **重启**。

### 步骤 6：验证修复效果
重启后可用 ADB 验证（可选）：
```bash
adb shell cmd overlay list | grep clear7fix
# 预期输出：[x] com.android.wifi.resources.overlay.clear7fix

adb shell dumpsys wifi | grep mIsWpa3SaeUpgradeEnabled
# 预期输出：mIsWpa3SaeUpgradeEnabled=false
```
现在直接连接你家的 **WPA2/WPA3 混合 5GHz / 2.4GHz Wi-Fi**，即可秒连！

---

## 四、如何卸载或还原原厂

- **仅停用 Wi-Fi 修复模块**：在 Magisk → 模块中关闭或删除 `Clear7 Wi-Fi WPA2/WPA3 Compatibility Fix` 并重启即可。
- **完全取消 Root（例如接收官方 OTA 更新前）**：
  - 方法 1：在 Magisk 内点击“卸载 Magisk → 还原原厂镜像”。
  - 方法 2：进入 `fastbootd`（`adb reboot fastboot`），将步骤 2 备份的原厂 `init_boot.img` 刷回原槽位：
    ```bash
    fastboot flash init_boot_b ./extracted/init_boot.img
    fastboot reboot
    ```

---

## 五、自行从源码编译

需要本机已安装 JDK 与 Android SDK（`android-34` + `build-tools/34.0.0`）：

```bash
# 编译 Magisk 模块（需先从设备拉取一次 ServiceWifiResources.apk）
cd magisk-module && ./build_module.sh /path/to/ServiceWifiResources.apk

# 编译 WiFi兼容助手 APK
cd helper-apk && ./build_apk.sh
```

## 致谢 / Credits

- 感谢 B 站 UP 主 [**万象更新_技术实验室**](https://www.bilibili.com/video/BV18ZtdzFEeB) 分享的汉王骁龙芯片 Root 教程与社区资料整理；
- 感谢 **@BuringStraw** 分享的汉王官方系统固件阿里云盘链接（https://www.alipan.com/s/FsrLDHWfpK9 ，提取码：`e5a9`）；
- 感谢评论区各位先行者踩坑总结的 `init_boot` 与 `fastbootd` 关键经验。

![致谢截图](assets/credits.png)

## License

MIT License
