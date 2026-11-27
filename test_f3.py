import pandas as pd
import time
# 导入我们刚刚写的四叉树模块
from quadtree import QuadTree, Point, Rectangle

def run_f3_analysis():
    print("1. 正在加载 Parquet 数据 (享受秒开的快感)...")
    start_load = time.time()
    # 因为已经转成了 Parquet，加载 10000 辆车的数据会非常迅速
    df = pd.read_parquet('beijing_taxi_data.parquet')
    print(f"   ✅ 加载完成，用时: {time.time() - start_load:.2f} 秒，共读取了 {len(df)} 条记录。")

    # --- 满足 F3 要求：选定特定时间段 ---
    target_start = '2008-02-03 10:00:00'
    target_end = '2008-02-03 12:00:00'
    print(f"\n2. 正在利用 pandas 筛选时间段: {target_start} 到 {target_end}...")
    
    mask = (df['Time'] >= target_start) & (df['Time'] <= target_end)
    filtered_df = df[mask]
    print(f"   ✅ 该两小时内，全北京共有 {len(filtered_df)} 个活跃轨迹点。")

    # --- 构建空间索引 ---
    print("\n3. 正在构建北京全城的四叉树空间索引...")
    # 设定北京城区的经纬度大边界 (x_min, y_min, x_max, y_max)
    beijing_boundary = Rectangle(115.4, 39.4, 117.6, 41.1) 
    # 节点容量设为 50，即某个区域内超过 50 个点，树就会向下分裂
    qt = QuadTree(beijing_boundary, capacity=50)

    build_start = time.time()
    # 这里使用了 itertuples，在遍历超大 DataFrame 时比常规方法快十倍以上
    for row in filtered_df.itertuples(index=False):
        # row的默认顺序: Id, Time, Longitude, Latitude
        p = Point(row.Longitude, row.Latitude, row.Id, row.Time)
        qt.insert(p)
    print(f"   ✅ 四叉树构建完成，用时: {time.time() - build_start:.2f} 秒。")

    # --- 满足 F3 要求：用户指定的矩形区域查找 ---
    # 假设用户框选了天安门、王府井附近的繁华核心区
    # 按照任务书，给出左上角和右下角来确定矩形。
    # 转换到我们的系统里就是：最小经度 116.38, 最小纬度 39.90, 最大经度 116.42, 最大纬度 39.93
    search_area = Rectangle(116.38, 39.90, 116.42, 39.93)
    
    print(f"\n4. 正在执行 QuadTree 空间查询 (天安门附近区域)...")
    found_points = []
    
    # 计时开始！
    query_start = time.time()
    qt.query(search_area, found_points)
    query_time = time.time() - query_start

    print(f"   🎯 查询结束！耗时仅仅: {query_time:.6f} 秒！(体验一下空间剪枝的威力)")
    print(f"   📊 结果概览：该区域在该时间段内，共捕捉到 {len(found_points)} 个轨迹点。")
    
    # 进一步分析：这些轨迹点到底来自多少辆不同的出租车？
    unique_taxis = set(p.taxi_id for p in found_points)
    print(f"   🚕 总计包含 {len(unique_taxis)} 辆不同的出租车。")

if __name__ == "__main__":
    run_f3_analysis()