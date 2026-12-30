#!/usr/bin/env bash
cd "$(dirname "$0")"
python3 oneclick_fix.py
echo ""
read -n 1 -s -r -p "按任意键关闭窗口..."
