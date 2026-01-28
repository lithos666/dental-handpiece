"""
文件名: 05_riann_processor.py
功能: 使用 RIANN 神经网络算法重新处理 CSV 数据 (绝对路径修复版)
"""
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from riann.riann import RIANN 
from scipy.spatial.transform import Rotation as R
import os
import sys

# --- 关键修改：获取脚本所在的绝对路径 ---
# 这样无论你在哪里运行，都能找到旁边的 riann.onnx
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(SCRIPT_DIR, 'datasets') # 假设 datasets 也在同级目录
MODEL_PATH = os.path.join(SCRIPT_DIR, 'riann.onnx') # 强制锁定同级目录下的模型

SAMPLING_RATE = 100

def process_file(filepath):
    print(f"正在处理: {filepath} ...")
    df = pd.read_csv(filepath)
    
    # 1. 准备数据 & 单位转换
    acc_raw = df[['Ax', 'Ay', 'Az']].values * 9.81
    gyr_raw = np.deg2rad(df[['Gx', 'Gy', 'Gz']].values)
    
    # --- 检查模型文件是否存在 ---
    if not os.path.exists(MODEL_PATH):
        print(f"\n❌ 错误: 找不到模型文件！")
        print(f"程序试图查找的绝对路径是: {MODEL_PATH}")
        print("请确认 'riann.onnx' 确实在这个路径下。")
        return

    # 2. RIANN 推理
    print(f"正在加载神经网络模型 ({MODEL_PATH})...")
    
    try:
        # 显式传入绝对路径
        riann = RIANN(onnx_path=MODEL_PATH)
        
        print("正在运行神经网络推理 (Computing)...")
        quats_wxyz = riann.predict(acc_raw, gyr_raw, SAMPLING_RATE)
        
    except Exception as e:
        print(f"\n❌ 推理失败: {e}")
        print("提示: 如果报错是 'No module named onnxruntime'，请运行: pip install onnxruntime")
        return
    
    # 3. 将四元数转换为欧拉角 (Pitch/Roll)
    quats_xyzw = quats_wxyz[:, [1, 2, 3, 0]] 
    r = R.from_quat(quats_xyzw)
    euler_riann = r.as_euler('xyz', degrees=True) 
    pitch_riann = euler_riann[:, 1] 
    
    # 4. 重新计算线性加速度 (LinZ_New)
    g_world = np.array([0, 0, 9.81])
    g_body = r.inv().apply(g_world) 
    lin_acc_riann = acc_raw - g_body
    lin_z_riann = lin_acc_riann[:, 2] / 9.81 

    # 5. 绘图对比
    plot_comparison(df, pitch_riann, lin_z_riann, filepath)

def plot_comparison(df, pitch_riann, lin_z_riann, filename):
    t = df['Timestamp'].values
    pitch_esp = df['Pitch'].values
    lin_z_esp = df['LinZ'].values
    
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), sharex=True)
    
    # 图1: 姿态对比
    ax1.plot(t, pitch_esp, label='ESP32 (Complementary)', color='orange', alpha=0.7)
    ax1.plot(t, pitch_riann, label='RIANN (Neural Net)', color='purple', linestyle='--', linewidth=1.5)
    ax1.set_title(f"Attitude Comparison: {os.path.basename(filename)}")
    ax1.set_ylabel("Pitch (deg)")
    ax1.legend()
    ax1.grid(True)
    
    # 图2: 穿透特征对比
    ax2.plot(t, lin_z_esp, label='ESP32 (Raw-Gravity)', color='blue', alpha=0.6)
    ax2.plot(t, lin_z_riann, label='RIANN (Recalculated)', color='red', linewidth=1.5)
    ax2.set_title("Breakthrough Signal (Linear Acc Z)")
    ax2.set_ylabel("Acceleration (g)")
    ax2.set_xlabel("Time (s)")
    ax2.legend()
    ax2.grid(True)
    
    plt.show()

if __name__ == "__main__":
    # 检查数据目录是否存在 (使用绝对路径)
    if not os.path.exists(DATA_DIR):
        print(f"错误: 找不到数据目录: {DATA_DIR}")
        # 如果找不到，尝试回退到当前目录找找看
        alt_data_dir = './datasets'
        if os.path.exists(alt_data_dir):
            DATA_DIR = alt_data_dir
            print(f"已自动切换到相对路径: {DATA_DIR}")
        else:
            exit()

    files = [f for f in os.listdir(DATA_DIR) if f.endswith('.csv') and 'labeled' not in f]
    files.sort(reverse=True)
    
    print(f"数据目录: {os.path.abspath(DATA_DIR)}")
    print("可用文件:")
    for i, f in enumerate(files):
        print(f"[{i}] {f}")
        
    try:
        idx_input = input("\n选择文件序号进行 RIANN 优化: ")
        if idx_input.strip() == "":
            exit()
        idx = int(idx_input)
        filepath = os.path.join(DATA_DIR, files[idx])
        process_file(filepath)
    except Exception as e:
        print(f"错误: {e}")