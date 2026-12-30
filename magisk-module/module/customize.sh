#!/sbin/sh
#################
# Magisk Module Installer Script
#################
SKIPMOUNT=false
PROPFILE=false
POSTFSDATA=false
LATESTARTSERVICE=false
ui_print "Installing Clear7 Wi-Fi WPA2/WPA3 Compatibility Fix..."
set_perm_recursive $MODPATH 0 0 0755 0644
