"""
文件名: 01_instant_recorder.py
功能: 适配 ESP32 全量协议 (9列数据) 的录制脚本。
      包含: 原始6轴数据 (用于RIANN训练) + 姿态/LinZ (用于标注)
"""
import serial
import time
import csv
import os
import sys

# --- 配置 ---
SERIAL_PORT = 'COM3'   # 请修改为实际端口
BAUD_RATE = 115200
DATA_DIR = './datasets'

# 自动创建文件夹
if not os.path.exists(DATA_DIR):
    os.makedirs(DATA_DIR)

def instant_record():
    # 自动生成文件名
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    filename = f"{timestamp}.csv"
    filepath = os.path.join(DATA_DIR, filename)

    print(f"\n>>> 准备就绪。按 [回车] 开始录制: {filename}")
    try:
        input() # 等待回车
    except KeyboardInterrupt:
        print("\n退出程序。")
        sys.exit(0)

    try:
        # 打开串口
        ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
        ser.reset_input_buffer()
        
        with open(filepath, 'w', newline='') as f:
            writer = csv.writer(f)
            
            # --- 修改点 1: 全量表头 (11列) ---
            # Timestamp: 时间
            # Ax...Gz: 原始数据 (未来给 RIANN 用)
            # Pitch: 姿态参考 (标注用)
            # LinZ: 核心特征 (标注用)
            # ESP_State: 机器判断
            # Label: 人工标注
            header = ['Timestamp', 
                      'Ax', 'Ay', 'Az', 'Gx', 'Gy', 'Gz', 
                      'Pitch', 'LinZ', 'ESP_State', 'Label']
            writer.writerow(header)
            
            start_time = time.time()
            count = 0
            print(f"🔴 全量录制中... (Raw + Algo)")
            
            while True:
                if ser.in_waiting:
                    try:
                        line = ser.readline().decode('utf-8', errors='ignore').strip()
                        
                        # --- 修改点 2: 解析 9 个数据 ---
                        if ',' in line:
                            parts = line.split(',')
                            
                            # 确保接收到完整的 9 个数据
                            if len(parts) >= 9:
                                row_data = [
                                    time.time() - start_time, # Timestamp
                                    float(parts[0]), # Ax
                                    float(parts[1]), # Ay
                                    float(parts[2]), # Az
                                    float(parts[3]), # Gx
                                    float(parts[4]), # Gy
                                    float(parts[5]), # Gz
                                    float(parts[6]), # Pitch
                                    float(parts[7]), # LinZ
                                    int(parts[8]),   # ESP_State
                                    0                # Label (默认为0)
                                ]
                                writer.writerow(row_data)
                                count += 1
                                
                                # 状态反馈 (只显示核心指标 LinZ, 避免刷屏)
                                if count % 50 == 0:
                                    lin_z_val = row_data[8] # LinZ 是列表第8个元素 (索引8)
                                    state_val = row_data[9]
                                    sys.stdout.write(f"\rCaptured: {count} lines | LinZ: {lin_z_val:.2f} | State: {state_val}")
                                    sys.stdout.flush()
                                    
                    except Exception:
                        pass
                        
    except KeyboardInterrupt:
        print(f"\n✅ 保存成功: {filepath} ({count} 行)")
        if 'ser' in locals() and ser.is_open:
            ser.close()
        return 
    except Exception as e:
        print(f"\n❌ 发生错误: {e}")
        if 'ser' in locals() and ser.is_open:
            ser.close()

if __name__ == "__main__":
    print(f"--- 全量录制模式 (保存路径: {os.path.abspath(DATA_DIR)}) ---")
    while True:
        try:
            instant_record()
        except KeyboardInterrupt:
            print("\n程序结束。")
            break
        except SystemExit:
            break