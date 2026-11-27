import pandas as pd
import time

def run_f5_od_analysis():
    print("1. 正在加载 Parquet 轨迹数据...")
    start_time = time.time()
    df = pd.read_parquet('beijing_taxi_data.parquet')
    print(f"   ✅ 加载完成，用时: {time.time() - start_time:.2f} 秒。")

    # --- 1. 定义两个区域 (以北京为例) ---
    # 区域 A: 假设是 中关村 (IT 互联网公司聚集地)
    rect_A = {'name': '中关村', 'x_min': 116.30, 'x_max': 116.34, 'y_min': 39.97, 'y_max': 40.00}
    # 区域 B: 假设是 国贸CBD (金融与商业中心)
    rect_B = {'name': '国贸CBD', 'x_min': 116.44, 'x_max': 116.48, 'y_min': 39.89, 'y_max': 39.92}

    # --- 2. 定义对比时间段 ---
    time_periods = {
        "早高峰 (07:00-09:00)": ("2008-02-04 07:00:00", "2008-02-04 09:00:00"),
        "晚高峰 (17:00-19:00)": ("2008-02-04 17:00:00", "2008-02-04 19:00:00"),
        "午夜闲时 (01:00-03:00)": ("2008-02-04 01:00:00", "2008-02-04 03:00:00")
    }

    print(f"\n2. 正在分析 [{rect_A['name']}] 与 [{rect_B['name']}] 之间的车流关联...")

    for period_name, (t_start, t_end) in time_periods.items():
        # 截取特定时间段
        mask_time = (df['Time'] >= t_start) & (df['Time'] < t_end)
        period_df = df[mask_time].copy()

        if period_df.empty:
            continue

        # --- 3. 空间过滤：给在 A 区和 B 区的点打标签 ---
        in_A = (period_df['Longitude'] >= rect_A['x_min']) & (period_df['Longitude'] <= rect_A['x_max']) & \
               (period_df['Latitude'] >= rect_A['y_min']) & (period_df['Latitude'] <= rect_A['y_max'])
               
        in_B = (period_df['Longitude'] >= rect_B['x_min']) & (period_df['Longitude'] <= rect_B['x_max']) & \
               (period_df['Latitude'] >= rect_B['y_min']) & (period_df['Latitude'] <= rect_B['y_max'])

        # 只保留经过 A 或 B 的数据，大幅降低计算量
        ab_df = period_df[in_A | in_B].copy()
        
        # 赋值区域标签
        ab_df['Region'] = 'A'
        ab_df.loc[in_B, 'Region'] = 'B'

        # --- 4. 核心算法：状态转移检测 ---
        # 确保数据按车辆 ID 和 时间 升序排列
        ab_df = ab_df.sort_values(by=['Id', 'Time'])

        # 获取每一辆车下一个经过的区域
        ab_df['Next_Region'] = ab_df.groupby('Id')['Region'].shift(-1)

        # 统计 A -> B 的通行次数 (当前是 A，且紧接着下一个记录到的有效区域是 B)
        a_to_b_trips = ab_df[(ab_df['Region'] == 'A') & (ab_df['Next_Region'] == 'B')]
        
        # 统计 B -> A 的通行次数
        b_to_a_trips = ab_df[(ab_df['Region'] == 'B') & (ab_df['Next_Region'] == 'A')]

        # 计算不同车辆数 (去重)
        a_to_b_count = a_to_b_trips['Id'].nunique()
        b_to_a_count = b_to_a_trips['Id'].nunique()

        print(f"\n   ⏳ {period_name}:")
        print(f"      🚗 {rect_A['name']} -> {rect_B['name']} : {a_to_b_count} 辆车")
        print(f"      🚙 {rect_B['name']} -> {rect_A['name']} : {b_to_a_count} 辆车")

if __name__ == "__main__":
    run_f5_od_analysis()