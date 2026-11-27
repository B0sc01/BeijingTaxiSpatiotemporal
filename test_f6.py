import pandas as pd
import numpy as np

def analyze_radiation(df, rect_A, r, t_start, t_end):
    """
    核心算法：F6 区域客流辐射分析 (一对多)
    接收: 全局数据df, 目标区域rect_A, 网格大小r, 开始时间t_start, 结束时间t_end
    返回: (驶出目的地Top5_DataFrame, 驶入来源地Top5_DataFrame)
    """
    # 1. 截取时间段
    mask_time = (df['Time'] >= t_start) & (df['Time'] < t_end)
    period_df = df[mask_time].copy()
    
    if period_df.empty:
        return None, None

    # 获取全图基准点
    x_min_global = df['Longitude'].min()
    y_min_global = df['Latitude'].min()

    # 2. 空间映射
    in_A = (period_df['Longitude'] >= rect_A['x_min']) & (period_df['Longitude'] <= rect_A['x_max']) & \
           (period_df['Latitude'] >= rect_A['y_min']) & (period_df['Latitude'] <= rect_A['y_max'])
    
    period_df['grid_x'] = np.floor((period_df['Longitude'] - x_min_global) / r).astype(int).astype(str)
    period_df['grid_y'] = np.floor((period_df['Latitude'] - y_min_global) / r).astype(int).astype(str)
    period_df['grid_id'] = period_df['grid_x'] + "_" + period_df['grid_y']

    period_df['Loc_State'] = np.where(in_A, 'TARGET_A', period_df['grid_id'])

    # 3. 状态转移计算
    period_df = period_df.sort_values(by=['Id', 'Time'])
    period_df['Prev_Loc'] = period_df.groupby('Id')['Loc_State'].shift(1)
    period_df['Next_Loc'] = period_df.groupby('Id')['Loc_State'].shift(-1)

    leaving_A = period_df[(period_df['Loc_State'] == 'TARGET_A') & 
                          (period_df['Next_Loc'].notna()) & 
                          (period_df['Next_Loc'] != 'TARGET_A')]
    
    entering_A = period_df[(period_df['Loc_State'] == 'TARGET_A') & 
                           (period_df['Prev_Loc'].notna()) & 
                           (period_df['Prev_Loc'] != 'TARGET_A')]

    # 4. 统计并格式化为 DataFrame 方便 Web 端展示
    dest_counts = leaving_A['Next_Loc'].value_counts().head(5).reset_index()
    dest_counts.columns = ['网格ID', '驶出车次']
    
    orig_counts = entering_A['Prev_Loc'].value_counts().head(5).reset_index()
    orig_counts.columns = ['网格ID', '驶入车次']
    
    # 辅助函数：把抽象的网格ID还原成中心经纬度
    def get_center(grid_id):
        gx, gy = map(int, grid_id.split('_'))
        return f"{x_min_global + (gx + 0.5) * r:.4f}, {y_min_global + (gy + 0.5) * r:.4f}"
        
    dest_counts['中心经纬度'] = dest_counts['网格ID'].apply(get_center)
    orig_counts['中心经纬度'] = orig_counts['网格ID'].apply(get_center)

    return dest_counts, orig_counts