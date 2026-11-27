import pandas as pd
import numpy as np
from collections import Counter

def get_grid_center(grid_str, x_min, y_min, r):
    """辅助函数：将网格 ID 还原为真实的中心经纬度 [纬度, 经度]"""
    gx, gy = map(int, grid_str.split('_'))
    lon = x_min + (gx + 0.5) * r
    lat = y_min + (gy + 0.5) * r
    return [lat, lon]

def extract_trips(period_df, r):
    """核心算法 1：行程切割与压缩提取"""
    if period_df.empty:
        return {}, 0, 0
    
    x_min = period_df['Longitude'].min()
    y_min = period_df['Latitude'].min()
    
    # 空间网格化
    period_df['grid'] = np.floor((period_df['Longitude'] - x_min) / r).astype(int).astype(str) + "_" + \
                        np.floor((period_df['Latitude'] - y_min) / r).astype(int).astype(str)
                        
    # 行程切割
    period_df = period_df.sort_values(by=['Id', 'Time'])
    period_df['TimeDiff'] = period_df.groupby('Id')['Time'].diff().dt.total_seconds()
    period_df['NewTrip'] = (period_df['TimeDiff'] > 600).astype(int) # 大于10分钟算新行程
    period_df['TripId'] = period_df.groupby('Id')['NewTrip'].cumsum()
    period_df['GlobalTripId'] = period_df['Id'].astype(str) + "_" + period_df['TripId'].astype(str)

    # 提取并压缩序列
    trip_paths = {}
    for trip_id, group in period_df.groupby('GlobalTripId'):
        raw_seq = group['grid'].tolist()
        if not raw_seq: continue
        
        compressed_seq = [raw_seq[0]]
        for grid in raw_seq[1:]:
            if grid != compressed_seq[-1]:
                compressed_seq.append(grid)
                
        if len(compressed_seq) > 1:
            trip_paths[trip_id] = compressed_seq
            
    return trip_paths, x_min, y_min

def get_f7_frequent_paths(trip_paths, x_min, y_min, r, k=3, x_length=5):
    """核心算法 2：F7 挖掘全城最频繁路径"""
    long_paths = [tuple(seq) for seq in trip_paths.values() if len(seq) > x_length]
    top_k_paths = Counter(long_paths).most_common(k)
    
    results = []
    for path, count in top_k_paths:
        coords = [get_grid_center(g, x_min, y_min, r) for g in path]
        results.append({"path_len": len(path), "count": count, "coords": coords})
    return results

def get_f8_frequent_paths(trip_paths, rect_A, rect_B, x_min, y_min, r, k=3):
    """核心算法 3：F8 挖掘区域 A 到 B 的最频繁路径"""
    def is_in_rect(grid_str, rect):
        gx, gy = map(int, grid_str.split('_'))
        lon = x_min + (gx + 0.5) * r
        lat = y_min + (gy + 0.5) * r
        return (rect['x_min'] <= lon <= rect['x_max'] and rect['y_min'] <= lat <= rect['y_max'])

    ab_paths = []
    for seq in trip_paths.values():
        idx_A = next((i for i, g in enumerate(seq) if is_in_rect(g, rect_A)), -1)
        idx_B = next((i for i in range(idx_A + 1, len(seq)) if is_in_rect(seq[i], rect_B)), -1)

        if idx_A != -1 and idx_B != -1:
            ab_paths.append(tuple(seq[idx_A : idx_B + 1]))

    top_k_ab = Counter(ab_paths).most_common(k)
    
    results = []
    for path, count in top_k_ab:
        coords = [get_grid_center(g, x_min, y_min, r) for g in path]
        results.append({"path_len": len(path), "count": count, "coords": coords})
    return results