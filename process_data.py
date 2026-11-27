import pandas as pd
import os
from pathlib import Path
import time

def merge_taxi_data():
    # 你的数据存放路径
    source_dir = 'taxi_log_2008_by_id'
    output_file = 'beijing_taxi_data.parquet'
    
    # 任务书定义的列名：用户标识Id, 时间Time, 经度longitude, 纬度latitude [cite: 17]
    column_names = ['Id', 'Time', 'Longitude', 'Latitude']
    
    print(f"🚀 开始处理数据文件夹: {source_dir}")
    start_time = time.time()
    
    # 获取目录下所有txt文件
    files = list(Path(source_dir).glob('*.txt'))
    total_files = len(files)
    print(f"📂 找到 {total_files} 个文件")

    all_data = []
    
    for i, file_path in enumerate(files):
        try:
            # 批量读取并忽略坏行 [cite: 12, 17]
            df = pd.read_csv(file_path, header=None, names=column_names, on_bad_lines='skip')
            all_data.append(df)
            
            # 每处理500个文件打印一次进度
            if (i + 1) % 500 == 0:
                print(f"⏳ 已处理: {i + 1}/{total_files}...")
                
        except Exception as e:
            print(f"⚠️ 警告: 无法读取文件 {file_path.name}, 错误: {e}")

    if not all_data:
        print("❌ 错误: 未发现有效数据，请检查文件夹路径。")
        return

    print("📊 正在合并数据并转换格式...")
    full_df = pd.concat(all_data, ignore_index=True)
    
    # 转换时间格式，这对后续的 F3-F9 功能至关重要 [cite: 21, 27]
    full_df['Time'] = pd.to_datetime(full_df['Time'])
    
    # 按照 ID 和 时间 排序，方便后续做轨迹分析 [cite: 19]
    full_df = full_df.sort_values(by=['Id', 'Time'])
    
    print(f"💾 正在保存为 Parquet 格式 (共 {len(full_df)} 条记录)...")
    full_df.to_parquet(output_file, index=False)
    
    end_time = time.time()
    print(f"✅ 处理完成！用时: {end_time - start_time:.2f} 秒")
    print(f"📂 结果已生成: {output_file}")

if __name__ == "__main__":
    merge_taxi_data()