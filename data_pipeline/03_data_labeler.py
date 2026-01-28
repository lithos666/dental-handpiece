"""
文件名: 03_pro_labeler_strict.py
功能: 专业级数据标注工具 (严格版)。
特性: 
1. 严格防覆盖: 禁止在已有标注的区域再次标注。
2. 撤销/橡皮擦/智能重绘。
"""
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.widgets import SpanSelector
import numpy as np
import os

# --- 配置 ---
DATA_DIR = './datasets'

class ProLabeler:
    def __init__(self, ax, t, data, label_col_name='Label'):
        self.ax = ax
        self.t = t
        self.data = data
        
        self.labels = np.zeros(len(t), dtype=int)
        self.label_col_name = label_col_name
        self.history = []
        self.mode = 1 # 1=标注, 0=擦除
        self.span_artists = []

        # 初始化选择器
        self.selector = SpanSelector(
            ax, self.onselect, 'horizontal', useblit=True,
            props=dict(alpha=0.3, facecolor='red'),
            interactive=False, # <--- 改为 False：松手即焚
            drag_from_anywhere=True
        )
        
        self.redraw_regions()

    def load_existing_labels(self, df):
        if self.label_col_name in df.columns:
            self.labels = df[self.label_col_name].fillna(0).astype(int).values
            self.redraw_regions()
            print("已加载现有标注数据。")

    def onselect(self, xmin, xmax):
        """鼠标框选回调 (增加了碰撞检测)"""
        # 1. 计算索引范围
        indmin, indmax = np.searchsorted(self.t, (xmin, xmax))
        indmax = min(len(self.t) - 1, indmax)
        
        # 容错：防止点击太快导致范围为0
        if indmin >= indmax: return

        # =========================================
        # 🔥 核心修改：碰撞检测 (Collision Check)
        # =========================================
        if self.mode == 1: # 仅在标注模式下检查
            # 检查选区内是否已经有 Label=1 的点
            existing_labels = self.labels[indmin:indmax]
            if np.any(existing_labels == 1):
                print(f"❌ [操作拒绝] 检测到重叠！该区域已有标注。")
                print("   -> 如需修改，请先按 'E' 键切换橡皮擦清除旧标注。")
                # 强制刷新一下图表，消除刚才拉出来的框的残影
                self.ax.figure.canvas.draw_idle()
                return # 直接退出，不保存历史，不修改数据

        # 2. 保存历史 (仅当操作合法时)
        self.history.append(self.labels.copy())
        if len(self.history) > 50: self.history.pop(0)

        # 3. 修改数据
        self.labels[indmin:indmax] = self.mode

        # 4. 重绘
        self.redraw_regions()
        
        action = "标注" if self.mode == 1 else "擦除"
        print(f"✅ [{action}] 区间: {self.t[indmin]:.2f}s - {self.t[indmax]:.2f}s")

    def redraw_regions(self):
        """智能重绘逻辑"""
        for artist in self.span_artists:
            artist.remove()
        self.span_artists = []

        is_labeled = np.concatenate(([0], self.labels, [0]))
        diffs = np.diff(is_labeled)
        starts = np.where(diffs == 1)[0]
        ends = np.where(diffs == -1)[0]

        for start, end in zip(starts, ends):
            if end > len(self.t): end = len(self.t) - 1
            span = self.ax.axvspan(self.t[start], self.t[end-1], color='red', alpha=0.3)
            self.span_artists.append(span)

        self.ax.figure.canvas.draw_idle()

    def undo(self):
        if not self.history:
            print("没有历史记录，无法撤销。")
            return
        print("执行撤销 (Undo)...")
        self.labels = self.history.pop()
        self.redraw_regions()

    def toggle_mode(self):
        if self.mode == 1:
            self.mode = 0
            self.selector.rectprops.update({'facecolor': 'blue'})
            print(">>> 切换到 [橡皮擦模式] (框选以删除)")
        else:
            self.mode = 1
            self.selector.rectprops.update({'facecolor': 'red'})
            print(">>> 切换到 [标注模式] (框选以标记)")

    def get_labels(self):
        return self.labels


# --- 主程序 ---
def on_key_press(event, labeler, df, filepath):
    if event.key == 'z': 
        labeler.undo()
    elif event.key == 'e':
        labeler.toggle_mode()
    elif event.key == 's':
        print("正在保存...")
        df['Label'] = labeler.get_labels()
        save_path = filepath.replace(".csv", "_labeled.csv")
        df.to_csv(save_path, index=False)
        print(f"✅ 保存成功: {save_path}")

if __name__ == "__main__":
    if not os.path.exists(DATA_DIR):
        print(f"错误: 找不到目录 {DATA_DIR}")
        exit()

    files = [f for f in os.listdir(DATA_DIR) if f.endswith('.csv') and 'labeled' not in f]
    files.sort(reverse=True)
    
    if not files:
        print("没有文件。")
        exit()

    print("可用文件列表:")
    for i, f in enumerate(files):
        print(f"[{i}] {f}")
    
    try:
        idx = int(input("\n请输入要标注的文件序号: "))
        filepath = os.path.join(DATA_DIR, files[idx])
    except:
        exit()
    
    print(f"正在加载 {files[idx]} ...")
    df = pd.read_csv(filepath)
    
    # --- 修改点 1: 检查必要的列 ---
    if 'LinZ' not in df.columns:
        print("错误: 找不到 'LinZ' 列。")
        exit()

    t = df['Timestamp'].values
    lin_z = df['LinZ'].values 
    pitch = df['Pitch'].values
    
    # 尝试读取机器状态 (如果录制脚本没给这一列，就用全0代替，防止报错)
    if 'ESP_State' in df.columns:
        esp_state = df['ESP_State'].values
    else:
        esp_state = np.zeros(len(t))

    # --- 绘图布局优化 ---
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 8), sharex=True)
    
    # 图1: 人工标注区
    ax1.plot(t, lin_z, color='blue', linewidth=1, label='LinZ')
    ax1.set_title(f"STRICT Labeler: {files[idx]}\n[Blue: Vibration] [Green Step: Machine Logic]", fontsize=10, fontweight='bold')
    ax1.set_ylabel("Linear Acc Z (g)")
    ax1.grid(True, alpha=0.5)

    # 图2: 姿态 + 机器状态对比
    # 2.1 画 Pitch (橙色)
    ax2.set_xlabel("Time (s)")
    ax2.set_ylabel("Pitch (deg)", color='orange')
    line1, = ax2.plot(t, pitch, color='orange', alpha=0.8, label='Pitch')
    ax2.tick_params(axis='y', labelcolor='orange')
    ax2.grid(True, alpha=0.5)

    # 2.2 --- 修改点 2: 画 ESP_State (绿色阶梯线) ---
    # 使用双 Y 轴 (twinx)，把状态画在右边
    ax2_r = ax2.twinx()
    ax2_r.set_ylabel("ESP State (0=Idle, 2=Break)", color='green')
    # drawstyle='steps-post' 让线变成方波形状，更符合数字信号逻辑
    line2, = ax2_r.plot(t, esp_state, color='green', linewidth=1.5, alpha=0.6, drawstyle='steps-post', label='ESP Auto-Detect')
    ax2_r.tick_params(axis='y', labelcolor='green')
    ax2_r.set_ylim(-0.5, 3.5) #以此控制高度，别挡住 Pitch

    # 合并图例
    lines = [line1, line2]
    labels = [l.get_label() for l in lines]
    ax2.legend(lines, labels, loc='upper left')

    pro_labeler = ProLabeler(ax1, t, lin_z)
    
    potential_labeled_file = filepath.replace(".csv", "_labeled.csv")
    if os.path.exists(potential_labeled_file):
        print("检测到已标注过的文件，正在加载进度...")
        df_labeled = pd.read_csv(potential_labeled_file)
        pro_labeler.load_existing_labels(df_labeled)
    elif 'Label' in df.columns:
        pro_labeler.load_existing_labels(df)

    fig.canvas.mpl_connect('key_press_event', lambda event: on_key_press(event, pro_labeler, df, filepath))
    
    print("\n========= 严格版操作指南 =========")
    print("⚠️  【防重叠机制已开启】")
    print("----------------------------------")
    print("👀 下图绿线：ESP32 当时自动判断的结果 (供参考)")
    print("🖱️ 左键拖拽: 标注 (上图)")
    print("⌨️ Z 键: 撤销")
    print("⌨️ E 键: 橡皮擦")
    print("⌨️ S 键: 保存")
    
    plt.show()