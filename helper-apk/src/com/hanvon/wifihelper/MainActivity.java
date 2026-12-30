package com.hanvon.wifihelper;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.wifi.WifiInfo;
import android.net.wifi.WifiManager;
import android.net.wifi.WifiNetworkSuggestion;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.text.InputType;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.util.ArrayList;
import java.util.List;

public class MainActivity extends Activity {

    private static final int REQ_ADD_WIFI = 1001;

    private WifiManager wifiManager;
    private TextView infoView;
    private TextView logView;
    private EditText ssidInput;
    private EditText passInput;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        wifiManager = (WifiManager) getApplicationContext().getSystemService(Context.WIFI_SERVICE);

        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(Color.WHITE);
        scroll.setFillViewport(true);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        int pad = dp(18);
        root.setPadding(pad, pad, pad, pad);
        root.setBackgroundColor(Color.WHITE);

        // Title
        TextView title = new TextView(this);
        title.setText("汉王 Clear7 Wi-Fi 兼容助手");
        title.setTextColor(Color.BLACK);
        title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 22);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        root.addView(title);

        TextView subtitle = new TextView(this);
        subtitle.setText("检测底层加密支持 / 唤起安卓原生设置 / 绕过定制UI添加WPA3");
        subtitle.setTextColor(Color.DKGRAY);
        subtitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        subtitle.setPadding(0, dp(4), 0, dp(12));
        root.addView(subtitle);

        // Hardware / OS capability box
        infoView = new TextView(this);
        infoView.setTextColor(Color.BLACK);
        infoView.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        infoView.setPadding(dp(12), dp(10), dp(12), dp(10));
        infoView.setBackground(makeBorder(Color.parseColor("#F5F5F5"), Color.BLACK, dp(1)));
        root.addView(infoView, matchWrap(0, dp(12)));

        // Section 1: Native Settings Shortcuts
        root.addView(makeSectionTitle("一、唤起安卓原生界面"));

        LinearLayout row1 = makeRow();
        row1.addView(makeButton("原生 Wi-Fi 设置", v -> openNativeWifiSettings()), weightParams(dp(4)));
        row1.addView(makeButton("Wi-Fi 快捷面板", v -> openWifiPanel()), weightParams(dp(4)));
        root.addView(row1, matchWrap(0, dp(8)));

        LinearLayout row2 = makeRow();
        row2.addView(makeButton("原生系统设置", v -> openNativeSettings()), weightParams(dp(4)));
        row2.addView(makeButton("开发者选项 / USB调试", v -> openDevOptions()), weightParams(dp(4)));
        root.addView(row2, matchWrap(0, dp(16)));

        // Section 2: Direct WPA3 / WPA2 Add Network
        root.addView(makeSectionTitle("二、直接向安卓底层添加 Wi-Fi（绕过汉王UI）"));

        ssidInput = makeEditText("输入 Wi-Fi 名称 (SSID，区分大小写)", false);
        root.addView(ssidInput, matchWrap(0, dp(8)));

        passInput = makeEditText("输入 Wi-Fi 密码", false);
        root.addView(passInput, matchWrap(0, dp(10)));

        LinearLayout row3 = makeRow();
        row3.addView(makeButton("强制纯WPA2连接(推荐)", v -> addWifiNetwork(false, true)), weightParams(dp(4)));
        row3.addView(makeButton("以 WPA2-PSK 保存", v -> addWifiNetwork(false, false)), weightParams(dp(4)));
        root.addView(row3, matchWrap(0, dp(8)));

        LinearLayout row4 = makeRow();
        row4.addView(makeButton("以 WPA3-SAE 保存", v -> addWifiNetwork(true, false)), weightParams(dp(4)));
        row4.addView(makeButton("清除建议并刷新", v -> {
            try {
                wifiManager.removeNetworkSuggestions(new ArrayList<>());
                appendLog("已清除本应用所有后台建议网络");
            } catch (Throwable t) {
                appendLog("清除失败：" + t.getMessage());
            }
            refreshDeviceInfo();
        }), weightParams(dp(4)));
        root.addView(row4, matchWrap(0, dp(14)));

        // Log box
        root.addView(makeSectionTitle("操作日志"));
        logView = new TextView(this);
        logView.setTextColor(Color.BLACK);
        logView.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        logView.setPadding(dp(10), dp(10), dp(10), dp(10));
        logView.setBackground(makeBorder(Color.WHITE, Color.GRAY, dp(1)));
        logView.setText("就绪。请先查看上方“WPA3-SAE 底层支持”结果。\n");
        root.addView(logView, matchWrap(0, dp(12)));

        scroll.addView(root);
        setContentView(scroll);

        refreshDeviceInfo();
    }

    private void refreshDeviceInfo() {
        StringBuilder sb = new StringBuilder();
        sb.append("设备型号：").append(Build.MANUFACTURER).append(" ").append(Build.MODEL).append("\n");
        sb.append("安卓版本：Android ").append(Build.VERSION.RELEASE)
          .append(" (API ").append(Build.VERSION.SDK_INT).append(")\n");

        if (wifiManager == null) {
            sb.append("Wi-Fi 服务不可用");
        } else {
            sb.append("Wi-Fi 开关：").append(wifiManager.isWifiEnabled() ? "已开启" : "已关闭").append("\n");
            sb.append("5GHz 频段支持：").append(yesNo(wifiManager.is5GHzBandSupported())).append("\n");
            sb.append("WPA3-SAE 底层支持：").append(yesNo(wifiManager.isWpa3SaeSupported())).append("\n");
            sb.append("WPA3 企业 Suite-B：").append(yesNo(wifiManager.isWpa3SuiteBSupported())).append("\n");
            sb.append("OWE 增强开放支持：").append(yesNo(wifiManager.isEnhancedOpenSupported())).append("\n");
            if (Build.VERSION.SDK_INT >= 30) {
                sb.append("6GHz 频段支持：").append(yesNo(wifiManager.is6GHzBandSupported())).append("\n");
            }
            if (Build.VERSION.SDK_INT >= 31) {
                try {
                    sb.append("WPA3-SAE Hash-to-Element：").append(yesNo(wifiManager.isWpa3SaeH2eSupported())).append("\n");
                } catch (Throwable ignored) {}
            }
            try {
                WifiInfo ci = wifiManager.getConnectionInfo();
                if (ci != null && ci.getNetworkId() != -1) {
                    sb.append("当前连接：").append(ci.getSSID())
                      .append(" (").append(ci.getFrequency()).append("MHz, ")
                      .append(ci.getLinkSpeed()).append("Mbps)");
                } else {
                    sb.append("当前连接：未连接");
                }
            } catch (Throwable t) {
                sb.append("当前连接：无权限读取");
            }
        }
        infoView.setText(sb.toString());
    }

    private void openNativeWifiSettings() {
        // Try explicit AOSP Settings first to bypass Hanvon custom settings
        if (tryStartActivity(new Intent().setComponent(
                new ComponentName("com.android.settings", "com.android.settings.Settings$WifiSettingsActivity")))) {
            appendLog("已打开原生 AOSP Wi-Fi 设置");
            return;
        }
        if (tryStartActivity(new Intent(Settings.ACTION_WIFI_SETTINGS))) {
            appendLog("已打开系统 Wi-Fi 设置");
        } else {
            appendLog("打开 Wi-Fi 设置失败");
        }
    }

    private void openWifiPanel() {
        if (tryStartActivity(new Intent(Settings.Panel.ACTION_WIFI))) {
            appendLog("已唤起安卓原生 Wi-Fi 快捷面板");
            return;
        }
        if (tryStartActivity(new Intent(Settings.Panel.ACTION_INTERNET_CONNECTIVITY))) {
            appendLog("已唤起安卓原生网络面板");
        } else {
            appendLog("当前系统精简了 Settings.Panel");
        }
    }

    private void openNativeSettings() {
        if (tryStartActivity(new Intent().setComponent(
                new ComponentName("com.android.settings", "com.android.settings.Settings")))) {
            appendLog("已打开原生安卓设置");
            return;
        }
        if (tryStartActivity(new Intent(Settings.ACTION_SETTINGS))) {
            appendLog("已打开系统设置");
        } else {
            appendLog("无法打开原生设置");
        }
    }

    private void openDevOptions() {
        if (tryStartActivity(new Intent(Settings.ACTION_APPLICATION_DEVELOPMENT_SETTINGS))) {
            appendLog("已打开开发者选项");
            return;
        }
        if (tryStartActivity(new Intent().setComponent(
                new ComponentName("com.android.settings", "com.android.settings.Settings$DevelopmentSettingsDashboardActivity")))) {
            appendLog("已打开原生开发者选项");
        } else {
            appendLog("未能直接打开开发者选项，请先点“原生系统设置 -> 关于平板 -> 连续点击版本号7次”");
        }
    }

    private void addWifiNetwork(boolean wpa3, boolean useSuggestionApi) {
        String ssid = ssidInput.getText().toString().trim();
        String pass = passInput.getText().toString();
        if (ssid.isEmpty()) {
            appendLog("请先输入 Wi-Fi 名称 (SSID)");
            return;
        }
        if (pass.length() < 8) {
            appendLog("提示：WPA2/WPA3 密码通常至少 8 位（当前 " + pass.length() + " 位）");
        }

        try {
            WifiNetworkSuggestion.Builder builder = new WifiNetworkSuggestion.Builder()
                    .setSsid(ssid);
            if (wpa3) {
                builder.setWpa3Passphrase(pass);
            } else {
                builder.setWpa2Passphrase(pass);
            }
            if (useSuggestionApi) {
                builder.setPriority(100);
            }
            WifiNetworkSuggestion suggestion = builder.build();
            ArrayList<WifiNetworkSuggestion> list = new ArrayList<>();
            list.add(suggestion);

            if (!useSuggestionApi && Build.VERSION.SDK_INT >= 30) {
                Intent intent = new Intent(Settings.ACTION_WIFI_ADD_NETWORKS);
                Bundle bundle = new Bundle();
                bundle.putParcelableArrayList(Settings.EXTRA_WIFI_NETWORK_LIST, list);
                intent.putExtras(bundle);
                try {
                    startActivityForResult(intent, REQ_ADD_WIFI);
                    appendLog("已向系统提交 " + (wpa3 ? "WPA3-SAE" : "WPA2-PSK") + " 保存请求，请在弹窗中点“保存”");
                    return;
                } catch (Throwable t) {
                    appendLog("系统保存弹窗不可用(" + t.getMessage() + ")，改用后台建议API...");
                }
            }

            wifiManager.removeNetworkSuggestions(new ArrayList<>());
            int status = wifiManager.addNetworkSuggestions(list);
            if (status == WifiManager.STATUS_NETWORK_SUGGESTIONS_SUCCESS) {
                appendLog("已添加 " + (wpa3 ? "WPA3-SAE" : "WPA2-PSK") + " 建议网络：" + ssid + "（系统将在几秒内自动尝试连接）");
            } else {
                appendLog("添加建议失败，状态码：" + status + "（可能已存在或底层不支持该加密）");
            }
        } catch (Throwable t) {
            appendLog("操作异常：" + t.getClass().getSimpleName() + " - " + t.getMessage());
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_ADD_WIFI) {
            if (resultCode == RESULT_OK) {
                appendLog("系统已保存该 Wi-Fi 配置！请等待几秒自动连接，或点“刷新状态”查看。");
            } else {
                appendLog("系统未保存（resultCode=" + resultCode + "，可能已取消或底层拒绝此加密）");
            }
            refreshDeviceInfo();
        }
    }

    private boolean tryStartActivity(Intent intent) {
        try {
            startActivity(intent);
            return true;
        } catch (Throwable t) {
            return false;
        }
    }

    private void appendLog(String msg) {
        logView.setText("• " + msg + "\n" + logView.getText());
    }

    private String yesNo(boolean b) {
        return b ? "【支持】" : "【不支持】";
    }

    private TextView makeSectionTitle(String text) {
        TextView tv = new TextView(this);
        tv.setText(text);
        tv.setTextColor(Color.BLACK);
        tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        tv.setTypeface(Typeface.DEFAULT_BOLD);
        tv.setPadding(0, dp(4), 0, dp(8));
        return tv;
    }

    private LinearLayout makeRow() {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        return row;
    }

    private Button makeButton(String text, View.OnClickListener listener) {
        Button btn = new Button(this);
        btn.setText(text);
        btn.setAllCaps(false);
        btn.setTextColor(Color.BLACK);
        btn.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        btn.setBackground(makeBorder(Color.WHITE, Color.BLACK, dp(1.5f)));
        btn.setPadding(dp(8), dp(12), dp(8), dp(12));
        btn.setOnClickListener(listener);
        return btn;
    }

    private EditText makeEditText(String hint, boolean isPassword) {
        EditText et = new EditText(this);
        et.setHint(hint);
        et.setHintTextColor(Color.GRAY);
        et.setTextColor(Color.BLACK);
        et.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        et.setSingleLine(true);
        et.setInputType(isPassword
                ? (InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD)
                : InputType.TYPE_CLASS_TEXT);
        et.setPadding(dp(12), dp(10), dp(12), dp(10));
        et.setBackground(makeBorder(Color.WHITE, Color.BLACK, dp(1)));
        return et;
    }

    private GradientDrawable makeBorder(int fillColor, int strokeColor, int strokeWidth) {
        GradientDrawable gd = new GradientDrawable();
        gd.setColor(fillColor);
        gd.setStroke(strokeWidth, strokeColor);
        gd.setCornerRadius(dp(6));
        return gd;
    }

    private LinearLayout.LayoutParams matchWrap(int topMargin, int bottomMargin) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.topMargin = topMargin;
        lp.bottomMargin = bottomMargin;
        return lp;
    }

    private LinearLayout.LayoutParams weightParams(int hMargin) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        lp.leftMargin = hMargin;
        lp.rightMargin = hMargin;
        return lp;
    }

    private int dp(float v) {
        return (int) TypedValue.applyDimension(
                TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics());
    }
}
