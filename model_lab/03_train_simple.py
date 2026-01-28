"""
文件名: model_lab/03_train_simple.py
功能: 读取 CSV，训练随机森林模型，保存为文件。
"""
import pandas as pd
import glob
import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score

DATA_DIR = '../datasets/raw'
MODEL_PATH = '../saved_models/dental_rf_model.pkl'

def train():
    # 1. 加载所有 CSV 文件
    files = glob.glob(f"{DATA_DIR}/*.csv")
    if not files:
        print("错误: 没有找到数据文件，请先运行 data_pipeline/01_serial_collector.py")
        return

    print(f"找到 {len(files)} 个数据文件，正在加载...")
    
    df_list = []
    for f in files:
        df = pd.read_csv(f)
        df_list.append(df)
    
    full_df = pd.concat(df_list, ignore_index=True)
    
    # 2. 准备特征 (X) 和 标签 (y)
    # 这里的特征直接使用瞬时值。
    # 进阶做法是计算滑动窗口的 std/mean，但随机森林处理原始震动数据也很强。
    features = ['Lx', 'Ly', 'Lz', 'Gx', 'Gy', 'Gz']
    X = full_df[features]
    y = full_df['Label']
    
    # 3. 划分训练集和测试集
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    
    # 4. 训练模型
    print("正在训练随机森林模型...")
    clf = RandomForestClassifier(n_estimators=50, max_depth=10)
    clf.fit(X_train, y_train)
    
    # 5. 验证
    y_pred = clf.predict(X_test)
    acc = accuracy_score(y_test, y_pred)
    print(f"训练完成！模型准确率: {acc * 100:.2f}%")
    
    # 6. 保存
    import os
    os.makedirs('../saved_models', exist_ok=True)
    joblib.dump(clf, MODEL_PATH)
    print(f"模型已保存至: {MODEL_PATH}")

if __name__ == "__main__":
    train()