#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# --------------------------------------------------------------------
# 在 I2C LCD (16x2) 上顯示「光敏電阻」與「搖桿」的數值，
# 並在操作時導引改變趨勢：
#   光感 -> Light / Dark
#   搖桿 -> UP / DOWN / LEFT / RIGHT / PRESSED
#
# 硬體接腳 (沿用範例):
#   MCP3008  : 光感 ch0, 搖桿 VRx ch1, VRy ch2, SW ch3
#   I2C LCD  : 位址 0x27 (沿用 LCD_1220.py 內定義)
# --------------------------------------------------------------------

import os
import sys
import time

import spidev

# 將 LCD 子目錄加入搜尋路徑後，重用現成的 LCD 驅動模組
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "LCD"))
import LCD_1220 as lcd  # noqa: E402

# ---------- MCP3008 (SPI) 設定 ----------
spi = spidev.SpiDev()
spi.open(0, 0)
spi.max_speed_hz = 1000000

# 感測器對應的 MCP3008 通道
# 註: 光敏電阻經 adc_scan.py 實測確認接在 CH3 (遮光時數值會變化)
LIGHT_CH = 3   # 光敏電阻 (實測通道)
# 搖桿尚未接線; 接好後請用 adc_scan.py 確認各軸實際通道再修改下列數值
VRX_CH = 0     # 搖桿 X 軸 (待確認)
VRY_CH = 1     # 搖桿 Y 軸 (待確認)
SWT_CH = 2     # 搖桿按鈕 (待確認)

# ---------- 趨勢判斷參數 ----------
JOY_CENTER = 512        # 搖桿靜止時約略的中心值
JOY_THRESHOLD = 200     # 超過此偏移量才視為「有推動方向」
SWT_THRESHOLD = 200     # SW 讀值低於此值視為「被按下」
LIGHT_THRESHOLD = 80    # 光感變化超過此值才視為「變亮/變暗」

DELAY = 0.2             # 每次更新間隔 (秒)

# LCD I2C 位址 (沿用 LCD_1220.py 文件內接腳)
LCD_ADDR = 0x27


def read_channel(channel):
    """讀取 MCP3008 指定通道的 10-bit ADC 數值 (0~1023)。"""
    adc = spi.xfer2([1, (8 + channel) << 4, 0])
    data = ((adc[1] & 3) << 8) + adc[2]
    return data


def get_light_trend(light, prev_light):
    """以與前一次讀值的差異判斷光線變化趨勢。"""
    diff = light - prev_light
    if diff > LIGHT_THRESHOLD:
        return "Light"   # 數值上升 -> 變亮
    if diff < -LIGHT_THRESHOLD:
        return "Dark"    # 數值下降 -> 變暗
    return ""            # 變化不明顯 -> 留白


def get_joystick_trend(vrx, vry, swt):
    """依搖桿相對中心的偏移量與按鈕狀態判斷導引方向。"""
    # 按鈕優先：被按下時直接回報 PRESSED
    if swt < SWT_THRESHOLD:
        return "PRESS"

    dx = vrx - JOY_CENTER
    dy = vry - JOY_CENTER

    # 取偏移量較大的軸作為主要方向
    if abs(dx) < JOY_THRESHOLD and abs(dy) < JOY_THRESHOLD:
        return ""        # 維持中心 -> 無方向

    if abs(dx) >= abs(dy):
        return "RIGHT" if dx > 0 else "LEFT"
    return "UP" if dy > 0 else "DOWN"


def format_light_line(light, trend):
    """組出第 0 行: 光感數值 + 趨勢，靠左並補滿 16 字元。"""
    return "Light:{:>4} {}".format(light, trend).ljust(16)[:16]


def format_joystick_line(vrx, vry, trend):
    """組出第 1 行: 搖桿 X/Y 數值 + 趨勢，靠左並補滿 16 字元。"""
    return "X{:>4}Y{:>4} {}".format(vrx, vry, trend).ljust(16)[:16]


def main():
    # 初始化 LCD；失敗時提示並結束
    if not lcd.init(LCD_ADDR, 1):
        print("LCD init failed, please check I2C wiring/address.")
        return

    lcd.clear()

    # 記錄前一次光感讀值，用於計算變化趨勢
    prev_light = read_channel(LIGHT_CH)

    try:
        while True:
            # 讀取各感測器數值
            light = read_channel(LIGHT_CH)
            vrx = read_channel(VRX_CH)
            vry = read_channel(VRY_CH)
            swt = read_channel(SWT_CH)

            # 計算趨勢導引
            light_trend = get_light_trend(light, prev_light)
            joy_trend = get_joystick_trend(vrx, vry, swt)

            # 更新 LCD 顯示
            lcd.write(0, 0, format_light_line(light, light_trend))
            lcd.write(0, 1, format_joystick_line(vrx, vry, joy_trend))

            # 同步輸出到終端機方便除錯
            print("Light:{} {} | X:{} Y:{} SW:{} {}".format(
                light, light_trend, vrx, vry, swt, joy_trend))

            prev_light = light
            time.sleep(DELAY)

    except KeyboardInterrupt:
        # Ctrl+C 結束時清除畫面並釋放資源
        lcd.clear()
        spi.close()
        print("\nStopped.")


if __name__ == "__main__":
    main()
