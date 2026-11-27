import pandas as pd
import numpy as np
import heapq

def get_grid_center(grid_str, x_min, y_min, r):
    """辅助函数：将网格还原为经纬度坐标"""
    gx, gy = map(int, grid_str.split('_'))
    return [y_min + (gy + 0.5) * r, x_min + (gx + 0.5) * r]

def build_time_graph(df, t_start, t_end, r, x_min, y_min):
    """F9 核心 1：构建带权有向图 (权重为通行时间)"""
    mask = (df['Time'] >= t_start) & (df['Time'] < t_end)
    period_df = df[mask].copy()
    
    if period_df.empty:
        return {}

    period_df['grid_x'] = np.floor((period_df['Longitude'] - x_min) / r).astype(int).astype(str)
    period_df['grid_y'] = np.floor((period_df['Latitude'] - y_min) / r).astype(int).astype(str)
    period_df['Node'] = period_df['grid_x'] + "_" + period_df['grid_y']

    period_df = period_df.sort_values(by=['Id', 'Time'])
    period_df['Next_Node'] = period_df.groupby('Id')['Node'].shift(-1)
    period_df['Next_Time'] = period_df.groupby('Id')['Time'].shift(-1)

    edges = period_df.dropna(subset=['Next_Node', 'Next_Time']).copy()
    edges = edges[edges['Node'] != edges['Next_Node']]
    
    edges['Travel_Time'] = (edges['Next_Time'] - edges['Time']).dt.total_seconds()
    edges = edges[edges['Travel_Time'] <= 3600] # 过滤异常数据

    graph_df = edges.groupby(['Node', 'Next_Node'])['Travel_Time'].mean().reset_index()

    graph = {}
    for row in graph_df.itertuples():
        u, v, weight = row.Node, row.Next_Node, row.Travel_Time
        if u not in graph: graph[u] = {}
        graph[u][v] = weight
        
    return graph

def find_shortest_time_path(graph, rect_A, rect_B, x_min, y_min, r):
    """F9 核心 2：多源多汇 Dijkstra 算法"""
    def get_grids_in_rect(rect):
        gx_min, gx_max = int(np.floor((rect['x_min'] - x_min) / r)), int(np.floor((rect['x_max'] - x_min) / r))
        gy_min, gy_max = int(np.floor((rect['y_min'] - y_min) / r)), int(np.floor((rect['y_max'] - y_min) / r))
        return {f"{i}_{j}" for i in range(gx_min, gx_max+1) for j in range(gy_min, gy_max+1)}

    start_nodes = get_grids_in_rect(rect_A)
    end_nodes = get_grids_in_rect(rect_B)

    queue = []
    min_time = {}
    
    for node in start_nodes:
        if node in graph:
            heapq.heappush(queue, (0, node, [node]))
            min_time[node] = 0

    while queue:
        current_time, u, path = heapq.heappop(queue)

        if u in end_nodes:
            # 找到最短路径后，将网格序列转化为真实的经纬度坐标列表返回
            coords = [get_grid_center(node, x_min, y_min, r) for node in path]
            return current_time, coords

        if current_time > min_time.get(u, float('inf')): continue

        if u in graph:
            for v, weight in graph[u].items():
                new_time = current_time + weight
                if new_time < min_time.get(v, float('inf')):
                    min_time[v] = new_time
                    heapq.heappush(queue, (new_time, v, path + [v]))

    return None, []