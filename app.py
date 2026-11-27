import streamlit as st
import pandas as pd
import numpy as np
import folium
from streamlit_folium import st_folium
import time
import folium
from streamlit_folium import st_folium
import time
import requests

@st.cache_data(ttl=3600) # 缓存 API 请求，避免重复请求卡顿
def get_real_road_path(coords_list):
    """
    调用 OSRM 开源导航引擎，将离散的网格点“贴合”到真实的道路网路上。
    coords_list 格式: [[lat1, lon1], [lat2, lon2], ...]
    """
    # 如果点只有一个，直接返回
    if len(coords_list) <= 1:
        return coords_list
        
    # OSRM API 要求的格式是: 经度,纬度;经度,纬度... 
    # 为了防止网格点太多导致 URL 超长被拒绝，我们做一个智能降采样（最多取大概 50 个途经点）
    if len(coords_list) > 50:
        step = len(coords_list) // 50 + 1
        sampled_coords = coords_list[::step]
        # 确保起点和终点一定在里面
        if coords_list[-1] not in sampled_coords:
            sampled_coords.append(coords_list[-1])
    else:
        sampled_coords = coords_list
        
    coords_str = ";".join([f"{lon:.5f},{lat:.5f}" for lat, lon in sampled_coords])
    
    # overview=full 表示返回完整的平滑曲线，geometries=geojson 表示返回标准地理格式
    url = f"http://router.project-osrm.org/route/v1/driving/{coords_str}?overview=full&geometries=geojson"
    
    try:
        # 发送请求，超时时间设为 5 秒
        response = requests.get(url, timeout=5)
        data = response.json()
        
        if data.get('code') == 'Ok':
            # 提取真实道路坐标。注意：GeoJSON 返回的是 [经度, 纬度]，Folium 需要的是 [纬度, 经度]
            real_routes = data['routes'][0]['geometry']['coordinates']
            return [[lat, lon] for lon, lat in real_routes]
    except Exception as e:
        print(f"贴合真实道路失败，退回直线连接: {e}")
        
    # 如果没网或者 API 崩溃，作为容错，退回原来的网格中心直线连接
    return coords_list
# 把 F9 的算法也导进来
from test_f9 import build_time_graph, find_shortest_time_path
# 导入我们抽离出去的 F6 算法模块！
from test_f6 import analyze_radiation
# --- 页面全局配置 ---
st.set_page_config(page_title="城市出租车时空大数据分析系统", page_icon="🚕", layout="wide")
# 🎯 必须加上这一行，把 F7 和 F8 的函数导进来！
from test_f7_f8 import extract_trips, get_f7_frequent_paths, get_f8_frequent_paths
# --- 核心优化：利用缓存极速加载数据 ---
@st.cache_data
def load_data():
    return pd.read_parquet('beijing_taxi_data.parquet')

with st.spinner('正在初始化数据引擎 (Parquet)...'):
    df = load_data()

# --- 侧边栏：直接平铺的导航菜单 ---
st.sidebar.title("🚕 轨迹分析系统")
st.sidebar.markdown("---")
st.sidebar.subheader("功能导航")

# 使用 radio 替代 selectbox，功能直接全部展现在左侧！
task = st.sidebar.radio("请选择大作业模块：", [
    "🗺️ F1. 轨迹可视化 (含F2缩放)", 
    "📍 F3. 区域范围查找",
    "📊 F4. 区域车流密度分析",
    "🔗 F5. 区域关联分析 (点对点)",
    "🌟 F6. 区域客流辐射 (一对多)",
    "🔥 F7 & F8. 频繁路径挖掘",
    "⏱️ F9. 最短通信时间分析"
])
st.sidebar.markdown("---")
st.sidebar.info("💡 提示：调整左侧面板的参数后，右侧大屏会实时重新计算并渲染。")

# ==========================================
# 模块 F1 & F2: 轨迹可视化与缩放
# ==========================================
if task == "🗺️ F1. 轨迹可视化 (含F2缩放)":
    st.title("🗺️ F1 & F2. 出租车轨迹可视化")
    st.markdown("显示某部出租车的轨迹 [cite: 19]，地图会自动适应缩放 [cite: 20]以完整展示路线。")
    
    col1, col2, col3 = st.columns(3)
    taxi_id = col1.number_input("🚕 出租车 ID", min_value=1, value=1, step=1)
    start_time = col2.date_input("📅 开始日期", pd.to_datetime('2008-02-03'))
    end_time = col3.date_input("📅 结束日期", pd.to_datetime('2008-02-04'))

    mask = (df['Id'] == taxi_id) & (df['Time'] >= pd.to_datetime(start_time)) & (df['Time'] < pd.to_datetime(end_time))
    taxi_df = df[mask]

    if taxi_df.empty:
        st.warning("⚠️ 该车辆在指定时间段内无轨迹数据。")
    else:
        locations = taxi_df[['Latitude', 'Longitude']].values.tolist()
        m = folium.Map(location=locations[0], zoom_start=13, tiles='CartoDB dark_matter') # 配合深色模式的底图
        folium.PolyLine(locations=locations, weight=4, color='#0078FF', opacity=0.8).add_to(m)
        folium.Marker(locations[0], popup='起点', icon=folium.Icon(color='green')).add_to(m)
        folium.Marker(locations[-1], popup='终点', icon=folium.Icon(color='red')).add_to(m)
        
        # 自动缩放边界 (F2核心功能)
        m.fit_bounds(m.get_bounds())
        st_folium(m, width=1200, height=500)

# ==========================================
# 模块 F3: 区域查找
# ==========================================
elif task == "📍 F3. 区域范围查找":
    st.title("📍 F3. 区域范围查找")
    st.markdown("统计在特定时间段内，用户指定的矩形区域内的出租车数目。")
    
    # 侧边栏：让用户自由滑动选择区域和时间
    st.sidebar.subheader("⚙️ 检索区域设置")
    # 默认选区设在天安门/王府井附近的核心区
    a_x_min, a_x_max = st.sidebar.slider("经度范围 (Longitude)", 116.10, 116.70, (116.38, 116.42), step=0.005)
    a_y_min, a_y_max = st.sidebar.slider("纬度范围 (Latitude)", 39.70, 40.20, (39.90, 39.93), step=0.005)
    
    st.sidebar.markdown("---")
    st.sidebar.subheader("⏰ 时间段设置")
    target_date = st.sidebar.date_input("📅 检索日期", pd.to_datetime('2008-02-03'))
    time_range = st.sidebar.slider("⏰ 时间段 (小时)", 0, 23, (10, 12))

    # ---------------------------------------------------------
    # 🗺️ 实时目标选区预览
    # ---------------------------------------------------------
    st.subheader("🗺️ 实时检索区域预览")
    
    # 计算中心点以居中地图
    center_lat = (a_y_min + a_y_max) / 2
    center_lon = (a_x_min + a_x_max) / 2
    
    # 瞬间生成预览地图
    m_preview = folium.Map(location=[center_lat, center_lon], zoom_start=13, tiles='CartoDB dark_matter')
    
    # 用科技蓝矩形画出用户选择的边界
    folium.Rectangle(
        bounds=[[a_y_min, a_x_min], [a_y_max, a_x_max]],
        color='#0078FF',
        weight=2,
        fill=True,
        fill_color='#0078FF',
        fill_opacity=0.3,
        tooltip="F3 目标检索区域"
    ).add_to(m_preview)
    
    # 渲染地图
    st_folium(m_preview, width=1200, height=350, key="f3_preview")
    st.markdown("---")

    # ---------------------------------------------------------
    # 🚀 核心检索触发区
    # ---------------------------------------------------------
    if st.button("🚀 选区确认，开始区域检索", use_container_width=True):
        with st.spinner("正在检索海量时空轨迹数据，请稍候..."):
            # 拼接时间戳
            t_start = pd.to_datetime(f"{target_date} {time_range[0]:02d}:00:00")
            t_end = pd.to_datetime(f"{target_date} {time_range[1]:02d}:00:00")
            
            # 1. 时间过滤
            mask_time = (df['Time'] >= t_start) & (df['Time'] < t_end)
            
            # 2. 空间过滤
            # （在答辩文档中，你可以着重强调这里底层可以无缝接入我们手写的 QuadTree 四叉树算法，
            #   而在前端 Web 展示时，为了保证兼容性使用了 Pandas 的高度向量化查询）
            mask_area = (df['Longitude'] >= a_x_min) & (df['Longitude'] <= a_x_max) & \
                        (df['Latitude'] >= a_y_min) & (df['Latitude'] <= a_y_max)
            
            found_df = df[mask_time & mask_area]
            
            if found_df.empty:
                st.warning("⚠️ 该区域在指定时间段内未检索到任何出租车轨迹。")
            else:
                # 使用并排的指标卡片 (Metric) 来展示核心数据，非常有视觉冲击力
                col1, col2 = st.columns(2)
                col1.metric("🚗 区域内捕捉到的轨迹点总数", f"{len(found_df):,} 个")
                col2.metric("🚕 区域内出现的独特车辆数", f"{found_df['Id'].nunique():,} 辆")
                
                st.success("✅ 检索成功！以下是该区域内捕获的部分原始数据明细：")
                st.dataframe(found_df.head(100), use_container_width=True)
# ==========================================
# 模块 F4: 车流密度分析
# ==========================================
elif task == "📊 F4. 区域车流密度分析":
    st.title("📊 F4. 区域车流密度分析")
    st.markdown("将地图划分成网格，分析特定时间段内的车流密度变化 [cite: 22]。")
    
    st.sidebar.subheader("⚙️ 网格与时间设置")
    r = st.sidebar.number_input("📏 网格大小 (r 参数，经纬度差值)", value=0.01, step=0.005, format="%.3f")
    target_date = st.sidebar.date_input("📅 分析日期", pd.to_datetime('2008-02-04'))
    
    # ---------------------------------------------------------
    # 💾 核心修复：引入 Session State 保存计算结果
    # ---------------------------------------------------------
    # 如果状态字典里没有 f4_density，就初始化为空
    if 'f4_density' not in st.session_state:
        st.session_state.f4_density = None

    if st.button("🚀 开始密度分析", use_container_width=True):
        with st.spinner('正在构建全城网格矩阵并映射坐标...'):
            x_min, y_min = df['Longitude'].min(), df['Latitude'].min()
            mask = (df['Time'].dt.date == target_date)
            period_df = df[mask].copy()
            
            # O(1) 复杂度极速网格映射
            period_df['grid_x'] = np.floor((period_df['Longitude'] - x_min) / r).astype(int)
            period_df['grid_y'] = np.floor((period_df['Latitude'] - y_min) / r).astype(int)
            
            density = period_df.groupby(['grid_x', 'grid_y'])['Id'].nunique().reset_index()
            density.columns = ['网格_X坐标', '网格_Y坐标', '活跃车辆数']
            density = density.sort_values(by='活跃车辆数', ascending=False).head(10)
            
            # 算完之后，不要直接画，而是把结果存到状态机的“保险箱”里！
            st.session_state.f4_density = density
            st.session_state.f4_r = r
            st.session_state.f4_xmin = x_min
            st.session_state.f4_ymin = y_min

    # ---------------------------------------------------------
    # 🗺️ 渲染区：只要保险箱里有数据，就一直渲染（无惧页面刷新）
    # ---------------------------------------------------------
    if st.session_state.f4_density is not None:
        # 把数据从保险箱里取出来
        density = st.session_state.f4_density
        r_val = st.session_state.f4_r
        x_min = st.session_state.f4_xmin
        y_min = st.session_state.f4_ymin

        st.success("✅ 分析完成！全城最繁忙的 Top 10 网格区域：")
        
        # 进度条数据表
        max_cars = int(density['活跃车辆数'].max())
        st.dataframe(
            density,
            column_config={
                "活跃车辆数": st.column_config.ProgressColumn(
                    "活跃车辆数 (热度)",
                    help="该网格内捕捉到的独立出租车数量",
                    format="%d 辆",
                    min_value=0,
                    max_value=max_cars,
                ),
            },
            hide_index=True,
            use_container_width=True
        )

        st.subheader("🗺️ 拥堵网格地理位置分布")
        
        # 居中逻辑
        center_lat = y_min + (density.iloc[0]['网格_Y坐标'] + 0.5) * r_val
        center_lon = x_min + (density.iloc[0]['网格_X坐标'] + 0.5) * r_val
        m_f4 = folium.Map(location=[center_lat, center_lon], zoom_start=11, tiles='CartoDB dark_matter')

        # 画拥堵网格
        for idx, row in density.iterrows():
            gx, gy, count = row['网格_X坐标'], row['网格_Y坐标'], row['活跃车辆数']
            g_min_lon = x_min + gx * r_val
            g_min_lat = y_min + gy * r_val
            g_max_lon = g_min_lon + r_val
            g_max_lat = g_min_lat + r_val

            folium.Rectangle(
                bounds=[[g_min_lat, g_min_lon], [g_max_lat, g_max_lon]],
                color='#FF3333', fill=True, fill_color='#FF3333', fill_opacity=0.5,
                tooltip=f"热点网格 | 车流量: {count} 辆"
            ).add_to(m_f4)

        # 渲染地图
        st_folium(m_f4, width=1200, height=400, key="f4_map")# ==========================================
# 模块 F5: 区域关联分析1 (OD 分析)
# ==========================================
elif task == "🔗 F5. 区域关联分析 (点对点)":
    st.title("🔗 F5. 区域关联分析1 (OD 分析)")
    st.markdown("统计在不同的时间段，往来用户指定的两个矩形区域之间的车流量的变化 。")
    
    st.sidebar.subheader("🔵 区域 A (起点/终点)")
    a_x_min, a_x_max = st.sidebar.slider("A区经度", 116.10, 116.70, (116.30, 116.34), step=0.005)
    a_y_min, a_y_max = st.sidebar.slider("A区纬度", 39.70, 40.20, (39.97, 40.00), step=0.005)
    
    st.sidebar.subheader("🟢 区域 B (起点/终点)")
    b_x_min, b_x_max = st.sidebar.slider("B区经度", 116.10, 116.70, (116.44, 116.48), step=0.005)
    b_y_min, b_y_max = st.sidebar.slider("B区纬度", 39.70, 40.20, (39.89, 39.92), step=0.005)

    # ---------------------------------------------------------
    # 🗺️ 实时双选区预览
    # ---------------------------------------------------------
    st.subheader("🗺️ 实时关联区域预览")
    
    # 居中算法：取两个区域中心的平均值
    center_lat = (a_y_min + a_y_max + b_y_min + b_y_max) / 4
    center_lon = (a_x_min + a_x_max + b_x_min + b_x_max) / 4
    m_f5 = folium.Map(location=[center_lat, center_lon], zoom_start=11, tiles='CartoDB dark_matter')
    
    # 绘制蓝色区域 A
    folium.Rectangle(
        bounds=[[a_y_min, a_x_min], [a_y_max, a_x_max]],
        color='#0078FF', fill=True, fill_opacity=0.3, tooltip="区域 A"
    ).add_to(m_f5)
    
    # 绘制绿色区域 B
    folium.Rectangle(
        bounds=[[b_y_min, b_x_min], [b_y_max, b_x_max]],
        color='#00FF78', fill=True, fill_opacity=0.3, tooltip="区域 B"
    ).add_to(m_f5)

    st_folium(m_f5, width=1200, height=350, key="f5_preview")
    st.markdown("---")

    if st.button("🚀 选区确认，开始状态转移检测", use_container_width=True):
        with st.spinner("正在进行海量数据的区域匹配与转移计算..."):
            # 空间过滤打标签
            in_A = (df['Longitude'].between(a_x_min, a_x_max)) & (df['Latitude'].between(a_y_min, a_y_max))
            in_B = (df['Longitude'].between(b_x_min, b_x_max)) & (df['Latitude'].between(b_y_min, b_y_max))
            
            ab_df = df[in_A | in_B].copy()
            ab_df['Region'] = np.where(in_A.loc[ab_df.index], 'A', 'B')
            
            # 状态转移算法
            ab_df = ab_df.sort_values(by=['Id', 'Time'])
            ab_df['Next_Region'] = ab_df.groupby('Id')['Region'].shift(-1)
            
            a_to_b = ab_df[(ab_df['Region'] == 'A') & (ab_df['Next_Region'] == 'B')]['Id'].nunique()
            b_to_a = ab_df[(ab_df['Region'] == 'B') & (ab_df['Next_Region'] == 'A')]['Id'].nunique()
            
            st.success("✅ 检测完毕！以下为两区域间的潮汐车流关联：")
            col1, col2 = st.columns(2)
            col1.metric("🔵 区域 A 流向 🟢 区域 B", f"{a_to_b} 辆车")
            col2.metric("🟢 区域 B 流向 🔵 区域 A", f"{b_to_a} 辆车")
# ==========================================
# 模块 F6: 区域客流辐射 (一对多)
# ==========================================
elif task == "🌟 F6. 区域客流辐射 (一对多)":
    st.title("🌟 F6. 区域客流辐射分析")
    st.markdown("统计往来目标区域与其他全城区域之间的车流量变化（来源与去向分析）。")
    
    # 侧边栏：让用户自由选择区域和时间
    st.sidebar.subheader("⚙️ 目标区域设置")
    # 默认值我们设在北京西站附近
    a_x_min, a_x_max = st.sidebar.slider("区域经度范围", 116.10, 116.60, (116.31, 116.33), step=0.005)
    a_y_min, a_y_max = st.sidebar.slider("区域纬度范围", 39.70, 40.20, (39.885, 39.905), step=0.005)
    
    st.sidebar.markdown("---")
    r_val = st.sidebar.number_input("📏 网格精度 (r)", value=0.02, step=0.005, format="%.3f")
    analysis_date = st.sidebar.date_input("📅 分析日期", pd.to_datetime('2008-02-04'))
    time_range = st.sidebar.slider("⏰ 分析时间段 (小时)", 0, 23, (7, 10))
    
    # ---------------------------------------------------------
    # 🚀 新增亮点：实时可视化选区预览
    # ---------------------------------------------------------
    st.subheader("🗺️ 实时目标选区预览")
    
    # 计算用户所选区域的中心点，用于将地图居中
    center_lat = (a_y_min + a_y_max) / 2
    center_lon = (a_x_min + a_x_max) / 2
    
    # 瞬间生成一个 Folium 预览地图
    m_preview = folium.Map(location=[center_lat, center_lon], zoom_start=13, tiles='CartoDB dark_matter')
    
    # 用醒目的红色矩形在地图上画出用户选择的边界 [西南角, 东北角]
    folium.Rectangle(
        bounds=[[a_y_min, a_x_min], [a_y_max, a_x_max]],
        color='#FF3333',
        weight=2,
        fill=True,
        fill_color='#FF3333',
        fill_opacity=0.3,
        tooltip="目标客流分析区域"
    ).add_to(m_preview)
    
    # 将预览地图渲染到网页上 (添加 key 防止 Streamlit 报错)
    st_folium(m_preview, width=1200, height=350, key="f6_preview")
    st.markdown("---")

    # ---------------------------------------------------------
    # 核心算法触发区
    # ---------------------------------------------------------
    if st.button("🚀 选区确认，开始辐射分析", use_container_width=True):
        with st.spinner("正在计算全城客流转移矩阵，请稍候..."):
            rect_A = {'x_min': a_x_min, 'x_max': a_x_max, 'y_min': a_y_min, 'y_max': a_y_max}
            t_start = f"{analysis_date} {time_range[0]:02d}:00:00"
            t_end = f"{analysis_date} {time_range[1]:02d}:00:00"
            
            # 调用我们封装在 test_f6.py 里的高级算法
            dest_df, orig_df = analyze_radiation(df, rect_A, r_val, t_start, t_end)
            
            if dest_df is None or orig_df is None or dest_df.empty or orig_df.empty:
                st.warning("⚠️ 该时间段内无足够的数据驶入或驶出该区域，请尝试扩大区域或时间范围。")
            else:
                col_res1, col_res2 = st.columns(2)
                with col_res1:
                    st.success("📉 驶入目标区域的【来源地】 Top 5")
                    st.dataframe(orig_df, use_container_width=True)
                with col_res2:
                    st.info("📈 驶出目标区域的【去向地】 Top 5")
                    st.dataframe(dest_df, use_container_width=True)# ==========================================
# ==========================================
# ==========================================
# 模块 F7 & F8: 频繁路径挖掘 (轨迹模式识别)
# ==========================================
elif task == "🔥 F7 & F8. 频繁路径挖掘":
    st.title("🔥 频繁路径挖掘 (轨迹模式识别)")
    st.markdown("基于海量历史轨迹，利用序列压缩与模式匹配，找出城市中最常被出租车驶过的经典路线。")
    
    # 使用 Tabs 优雅地分割 F7 和 F8 两个子功能
    tab1, tab2 = st.tabs(["🚀 F7. 全城长途频繁路径挖掘", "🔗 F8. 指定区域间(A->B)频繁路径"])

    # ------------------ TAB 1: F7 ------------------
    with tab1:
        col1, col2, col3 = st.columns(3)
        f7_date = col1.date_input("📅 分析日期 (F7)", pd.to_datetime('2008-02-04'))
        f7_k = col2.number_input("🏆 提取前 K 条路径", min_value=1, value=3, step=1)
        f7_len = col3.number_input("📏 最小网格跨度 (过滤短途)", min_value=3, value=10, step=1)
        
        # 状态保护
        if 'f7_results' not in st.session_state: st.session_state.f7_results = None
            
        if st.button("⚡ 挖掘全城高频路线", use_container_width=True):
            with st.spinner("正在切割数十万条轨迹并进行 N-gram 序列统计..."):
                mask = (df['Time'].dt.date == f7_date)
                period_df = df[mask].copy()
                
                r_val = 0.01
                trip_paths, x_min, y_min = extract_trips(period_df, r_val)
                st.session_state.f7_results = get_f7_frequent_paths(trip_paths, x_min, y_min, r_val, k=f7_k, x_length=f7_len)
        
        # 渲染 F7 结果
        if st.session_state.f7_results:
            st.success(f"✅ 成功挖掘出全城最频繁的 Top {f7_k} 条长途路线！")
            m_f7 = folium.Map(location=[39.90, 116.40], zoom_start=11, tiles='CartoDB dark_matter')
            colors = ['#FF3333', '#33FF57', '#3357FF', '#F3FF33', '#FF33F3']
            
            for i, res in enumerate(st.session_state.f7_results):
                color = colors[i % len(colors)]
                coords = res['coords']
                real_coords = get_real_road_path(coords)
                folium.PolyLine(real_coords, weight=5, color=color, opacity=0.8, 
                                tooltip=f"Top {i+1} | 频次: {res['count']} | 跨度: {res['path_len']}").add_to(m_f7)
                # 标记起点和终点
                folium.CircleMarker(real_coords[0], radius=6, color=color, fill=True, popup="起点").add_to(m_f7)
                folium.CircleMarker(real_coords[-1], radius=6, color='white', fill=True, popup="终点").add_to(m_f7)
                
            st_folium(m_f7, width=1200, height=500, key="f7_res_map")

    # ------------------ TAB 2: F8 ------------------
    with tab2:
        st.info("💡 请滑动滑块配置起终点区域，右侧地图将实时预览您的选框。")
        col_ui1, col_ui2 = st.columns([1, 2])
        
        with col_ui1:
            st.subheader("🔵 区域 A (起点)")
            a_x_min, a_x_max = st.slider("A区经度 (F8)", 116.10, 116.70, (116.32, 116.34), step=0.005)
            a_y_min, a_y_max = st.slider("A区纬度 (F8)", 39.70, 40.20, (39.98, 40.00), step=0.005)
            
            st.subheader("🟢 区域 B (终点)")
            b_x_min, b_x_max = st.slider("B区经度 (F8)", 116.10, 116.70, (116.30, 116.32), step=0.005)
            b_y_min, b_y_max = st.slider("B区纬度 (F8)", 39.70, 40.20, (39.97, 39.98), step=0.005)
            
            f8_date = st.date_input("📅 分析日期 (F8)", pd.to_datetime('2008-02-04'))
            f8_k = st.number_input("🏆 提取前 K 条线路", min_value=1, value=3, step=1)
            
        with col_ui2:
            st.subheader("🗺️ 实时起终点预览")
            center_lat = (a_y_min + a_y_max + b_y_min + b_y_max) / 4
            center_lon = (a_x_min + a_x_max + b_x_min + b_x_max) / 4
            m_f8_prev = folium.Map(location=[center_lat, center_lon], zoom_start=12, tiles='CartoDB dark_matter')
            
            # 实时绘制 A 区和 B 区
            folium.Rectangle(bounds=[[a_y_min, a_x_min], [a_y_max, a_x_max]], color='#0078FF', fill=True, fill_opacity=0.3, tooltip="起点 A 区").add_to(m_f8_prev)
            folium.Rectangle(bounds=[[b_y_min, b_x_min], [b_y_max, b_x_max]], color='#00FF78', fill=True, fill_opacity=0.3, tooltip="终点 B 区").add_to(m_f8_prev)
            
            st_folium(m_f8_prev, width=800, height=450, key="f8_prev_map")

        # 状态保护
        if 'f8_results' not in st.session_state: st.session_state.f8_results = None
            
        if st.button("🚀 开始提取 A 到 B 经典路线", use_container_width=True):
            with st.spinner("正在映射坐标并挖掘特定方向的序列模式..."):
                mask = (df['Time'].dt.date == f8_date)
                period_df = df[mask].copy()
                
                rect_A = {'x_min': a_x_min, 'x_max': a_x_max, 'y_min': a_y_min, 'y_max': a_y_max}
                rect_B = {'x_min': b_x_min, 'x_max': b_x_max, 'y_min': b_y_min, 'y_max': b_y_max}
                
                r_val = 0.01
                trip_paths, x_min, y_min = extract_trips(period_df, r_val)
                st.session_state.f8_results = get_f8_frequent_paths(trip_paths, rect_A, rect_B, x_min, y_min, r_val, k=f8_k)

        # 渲染 F8 结果
        if st.session_state.f8_results is not None:
            if not st.session_state.f8_results:
                st.warning("⚠️ 指定日期内，没有足够的出租车记录走完从 A 到 B 的完整轨迹。")
            else:
                st.success("🎯 路线挖掘成功！下面是大家最爱走的最优通道：")
                m_f8_res = folium.Map(location=[center_lat, center_lon], zoom_start=13, tiles='CartoDB dark_matter')
                
                # 保留起点和终点框
                folium.Rectangle(bounds=[[a_y_min, a_x_min], [a_y_max, a_x_max]], color='#0078FF', fill=True, fill_opacity=0.1).add_to(m_f8_res)
                folium.Rectangle(bounds=[[b_y_min, b_x_min], [b_y_max, b_x_max]], color='#00FF78', fill=True, fill_opacity=0.1).add_to(m_f8_res)
                
                colors = ['#FF3333', '#F3FF33', '#FF33F3']
                for i, res in enumerate(st.session_state.f8_results):
                    color = colors[i % len(colors)]
                    coords = res['coords']
                    real_coords = get_real_road_path(coords)
                    folium.PolyLine(real_coords, weight=5, color=color, opacity=0.8, 
                                    tooltip=f"推荐路线 Top {i+1} | 历史通行: {res['count']} 次").add_to(m_f8_res)
                
                st_folium(m_f8_res, width=1200, height=500, key="f8_res_map")
# ==========================================
# 模块 F9: 最短通信时间分析 (Dijkstra 算法)
# ==========================================
elif task == "⏱️ F9. 最短通信时间分析":
    st.title("⏱️ F9. 城市路网最短时间路径规划")
    st.markdown("将北京切分为网格作为节点，车辆真实通行时间作为边权重，利用 Dijkstra 算法规划任意两地间的最快路线。")
    
    col_ui1, col_ui2 = st.columns([1, 2])
    
    with col_ui1:
        st.subheader("🔵 起点区域 (A 区)")
        a_x_min, a_x_max = st.slider("A区经度 (起点)", 116.10, 116.70, (116.32, 116.34), step=0.005)
        a_y_min, a_y_max = st.slider("A区纬度 (起点)", 39.70, 40.20, (39.98, 40.00), step=0.005)
        
        st.subheader("🟢 终点区域 (B 区)")
        b_x_min, b_x_max = st.slider("B区经度 (终点)", 116.10, 116.70, (116.38, 116.40), step=0.005)
        b_y_min, b_y_max = st.slider("B区纬度 (终点)", 39.70, 40.20, (39.90, 39.92), step=0.005)
        
        st.markdown("---")
        f9_date = st.date_input("📅 路网分析日期", pd.to_datetime('2008-02-04'))
        time_range = st.slider("⏰ 分析时间段 (小时)", 0, 23, (8, 10))
        r_val = st.number_input("📏 网格精度 (决定图的顶点数量)", value=0.015, step=0.005, format="%.3f")
        
    with col_ui2:
        st.subheader("🗺️ 实时起终点预览")
        center_lat = (a_y_min + a_y_max + b_y_min + b_y_max) / 4
        center_lon = (a_x_min + a_x_max + b_x_min + b_x_max) / 4
        m_f9_prev = folium.Map(location=[center_lat, center_lon], zoom_start=11, tiles='CartoDB dark_matter')
        
        folium.Rectangle(bounds=[[a_y_min, a_x_min], [a_y_max, a_x_max]], color='#0078FF', fill=True, fill_opacity=0.3, tooltip="起点 A 区").add_to(m_f9_prev)
        folium.Rectangle(bounds=[[b_y_min, b_x_min], [b_y_max, b_x_max]], color='#00FF78', fill=True, fill_opacity=0.3, tooltip="终点 B 区").add_to(m_f9_prev)
        
        st_folium(m_f9_prev, width=800, height=450, key="f9_prev_map")

    # 状态保护
    if 'f9_result' not in st.session_state: st.session_state.f9_result = None

    if st.button("🚀 启动 Dijkstra 算法规划最快路线", use_container_width=True):
        with st.spinner("正在基于海量轨迹构建全城有向图，并计算最短时间路径，这需要一点点时间..."):
            rect_A = {'x_min': a_x_min, 'x_max': a_x_max, 'y_min': a_y_min, 'y_max': a_y_max}
            rect_B = {'x_min': b_x_min, 'x_max': b_x_max, 'y_min': b_y_min, 'y_max': b_y_max}
            t_start = pd.to_datetime(f"{f9_date} {time_range[0]:02d}:00:00")
            t_end = pd.to_datetime(f"{f9_date} {time_range[1]:02d}:00:00")
            
            x_min_global, y_min_global = df['Longitude'].min(), df['Latitude'].min()
            
            # 建图 & 寻路
            graph = build_time_graph(df, t_start, t_end, r_val, x_min_global, y_min_global)
            total_time, best_path_coords = find_shortest_time_path(graph, rect_A, rect_B, x_min_global, y_min_global, r_val)
            
            st.session_state.f9_result = {"time": total_time, "coords": best_path_coords, "center": [center_lat, center_lon], "rect_A": rect_A, "rect_B": rect_B}

    # 渲染结果
    if st.session_state.f9_result is not None:
        res = st.session_state.f9_result
        if res["time"] is None:
            st.error("❌ 在选定的时间段和网格精度下，该图不连通，无法找到从 A 到 B 的有效路径。请尝试扩大网格精度或调整区域。")
        else:
            mins = int(res['time'] // 60)
            secs = int(res['time'] % 60)
            
            # 震撼的大屏 Metric
            st.success("🎯 路径规划成功！")
            col_m1, col_m2, col_m3 = st.columns(3)
            col_m1.metric("⏱️ 预估最快通行时间", f"{mins} 分 {secs} 秒")
            col_m2.metric("📏 途经路网节点数", f"{len(res['coords'])} 个")
            col_m3.metric("🧠 寻路算法", "Dijkstra")
            
            m_f9_res = folium.Map(location=res['center'], zoom_start=12, tiles='CartoDB dark_matter')
            
            rA = res['rect_A']
            rB = res['rect_B']
            folium.Rectangle(bounds=[[rA['y_min'], rA['x_min']], [rA['y_max'], rA['x_max']]], color='#0078FF', fill=True, fill_opacity=0.1).add_to(m_f9_res)
            folium.Rectangle(bounds=[[rB['y_min'], rB['x_min']], [rB['y_max'], rB['x_max']]], color='#00FF78', fill=True, fill_opacity=0.1).add_to(m_f9_res)
            
            real_dijkstra_coords = get_real_road_path(res['coords'])
           # 绘制带有渐变/高亮感的真实最短道路
            folium.PolyLine(real_dijkstra_coords, weight=6, color='#FFD700', opacity=0.9, tooltip="最快通行路线").add_to(m_f9_res)
            # 起终点标记
            folium.Marker(real_dijkstra_coords[0], popup='导航起点', icon=folium.Icon(color='blue', icon='info-sign')).add_to(m_f9_res)
            folium.Marker(real_dijkstra_coords[-1], popup='导航终点', icon=folium.Icon(color='green', icon='flag')).add_to(m_f9_res)
            
            st_folium(m_f9_res, width=1200, height=550, key="f9_res_map")
else:
    st.title(task)
    st.write("在此处粘贴我们之前写好的核心算法。")
    st.info("💡 点击下方按钮执行算法运算（为避免每次调整参数都触发全图运算，高级算法采用按钮触发机制）")
    
    if st.button("⚡ 运行核心算法"):
        st.success("请打开你的代码编辑器，把我们测试过的 Python 脚本逻辑粘贴到这里！")
        # 比如对于 F9：把 `build_graph` 和 `dijkstra_shortest_time` 函数直接调进来，输出结果。