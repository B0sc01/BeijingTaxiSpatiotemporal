import pandas as pd
import numpy as np
import time

def run_f4_density_analysis():
    print("1. 正在加载高压缩比 Parquet 数据...")
    start_load = time.time()
    df = pd.read_parquet('beijing_taxi_data.parquet')
    print(f"   ✅ 加载完成，用时: {time.time() - start_load:.2f} 秒。")

    # --- 核心参数设定 ---
    # 假设 r = 0.01 度 (在北京，经纬度 0.01 度大约相当于 1 公里 x 1 公里的实际物理范围)
    r = 0.01 
    
    # 设定我们要对比的两个时间段 (例如：早高峰 vs 午夜)
    time_periods = {
        "早高峰 (08:00-10:00)": ("2008-02-04 08:00:00", "2008-02-04 10:00:00"),
        "午夜闲时 (02:00-04:00)": ("2008-02-04 02:00:00", "2008-02-04 04:00:00")
    }

    # 获取全图的经纬度极值，作为网格系统的原点 (x_min, y_min)
    x_min = df['Longitude'].min()
    y_min = df['Latitude'].min()

    for period_name, (start_time, end_time) in time_periods.items():
        print(f"\n2. 正在分析 [{period_name}] 的车流密度...")
        
        # 截取该时间段的数据
        mask = (df['Time'] >= start_time) & (df['Time'] < end_time)
        period_df = df[mask].copy()
        
        if period_df.empty:
            print("   ⚠️ 该时间段内无数据。")
            continue
            
        # 核心算法：O(1) 复杂度将经纬度映射为二维网格坐标 (i, j)
        period_df['grid_x'] = np.floor((period_df['Longitude'] - x_min) / r).astype(int)
        period_df['grid_y'] = np.floor((period_df['Latitude'] - y_min) / r).astype(int)
        
        # 统计每个网格内的唯一出租车数量 (车流密度)
        # 按照 (grid_x, grid_y) 分组，统计不同的 Id 数量
        density = period_df.groupby(['grid_x', 'grid_y'])['Id'].nunique().reset_index()
        density.rename(columns={'Id': 'taxi_count'}, inplace=True)
        
        # 按照车流量降序排列，找出最拥堵的网格
        density = density.sort_values(by='taxi_count', ascending=False)
        
        # 打印排名前 3 的热点网格
        print(f"   🔥 该时间段最繁忙的 3 个网格区域 (网格大小 {r}x{r} 度):")
        for index, row in density.head(3).iterrows():
            grid_center_lon = x_min + (row['grid_x'] + 0.5) * r
            grid_center_lat = y_min + (row['grid_y'] + 0.5) * r
            print(f"      - 网格坐标 ({int(row['grid_x'])}, {int(row['grid_y'])}) "
                  f"| 中心经纬度: ({grid_center_lon:.4f}, {grid_center_lat:.4f}) "
                  f"| 活跃车辆数: {int(row['taxi_count'])}")

if __name__ == "__main__":
    run_f4_density_analysis()