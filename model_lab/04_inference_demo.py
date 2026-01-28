"""
文件名: model_lab/04_inference_demo.py (穿透检测版)
功能: 实时监测 Z 轴的突变信号。
"""
import serial
import time
import numpy as np
from collections import deque

# --- 配置 ---
SERIAL_PORT = 'COM3'
BAUD_RATE = 115200

# --- 算法参数 (需要根据采集的数据微调) ---
WINDOW_SIZE = 10        # 看过去 0.1秒 的数据
THRESHOLD_JERK = 0.5    # 穿透时的加速度突变阈值 (根据实际数据调整！)
COOL_DOWN = 2.0         # 检测到一次穿透后，2秒内不再报警

# 滑动窗口缓存
buffer_Lz = deque(maxlen=WINDOW_SIZE)
last_trigger_time = 0

def parse_line(line):
    data = {}
    try:
        parts = line.split(',')
        for part in parts:
            if ':' in part:
                key, val = part.split(':')
                data[key] = float(val)
    except:
        return None
    return data

def detect_penetration(buffer):
    """
    极简穿透检测算法：
    计算窗口内的 最大值 - 最小值 (Peak-to-Peak)，
    或者计算最新的点与均值的偏差。
    """
    if len(buffer) < WINDOW_SIZE:
        return False
    
    data = np.array(buffer)
    
    # 算法 A: 突变检测 (当前值 - 前一个值)
    # 如果发生穿透，Z轴通常会有一个向前的猛冲，然后迅速拉回
    latest_diff = data[-1] - data[-2]
    
    # 算法 B: 能量骤变 (方差突变)
    # var_now = np.var(data)
    
    # 这里演示算法 A (最直观)
    # abs(latest_diff) 代表瞬间的冲击力
    if abs(latest_diff) > THRESHOLD_JERK:
        return True
    
    return False

def main():
    global last_trigger_time
    try:
        ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=0.1)
        print("穿透检测系统就绪...")
    except Exception as e:
        print(e)
        return

    print("正在监测 Z 轴突变信号...")

    while True:
        try:
            if ser.in_waiting:
                line = ser.readline().decode('utf-8', errors='ignore').strip()
                parsed = parse_line(line)
                
                if parsed and 'Lz' in parsed:
                    val_z = parsed['Lz'] # 假设 Z 轴是钻头轴向
                    buffer_Lz.append(val_z)
                    
                    # 只有在非冷却时间才检测
                    if time.time() - last_trigger_time > COOL_DOWN:
                        if detect_penetration(buffer_Lz):
                            print(f"\n>>> ⚠️ 警告：检测到穿透信号！(强度: {val_z:.2f})")
                            last_trigger_time = time.time() # 进入冷却
                            
                    # 简单的可视化
                    print(f"Z-Axis: {val_z:.3f}", end='\r')
                        
        except KeyboardInterrupt:
            break
        except Exception as e:
            pass

if __name__ == "__main__":
    main()