# 🚕 城市出租车时空大数据分析系统

基于北京市 10,000+ 辆出租车一周的 GPS 轨迹数据（Microsoft T-Drive 数据集），构建的集**海量时空数据预处理、空间索引与图论算法、交互式 Web 地理可视化**于一体的分析系统。

## ✨ 核心功能（F1–F9 全量覆盖）

* **[F1 & F2] 轨迹可视化与自适应缩放**：按车辆 ID 与时间区间在暗黑底图上渲染真实行车轨迹。
* **[F3] 区域范围查找**：前端滑块实时预览矩形检索区域，毫秒级统计区域内轨迹点与独特车辆数（内置手写 `QuadTree` 四叉树空间索引）。
* **[F4] 区域车流密度分析**：基于 $O(1)$ 哈希网格映射计算全城热点网格，在地图上渲染 Top 10 拥堵区域。
* **[F5] 区域关联分析（OD 分析）**：基于 Pandas 状态转移机制分析两个动态区域间的潮汐车流。
* **[F6] 区域客流辐射分析**：统计目标区域驶入/驶出的 Top 5 来源地与去向地网格。
* **[F7 & F8] 频繁路径挖掘**：基于轨迹离散化与 N-gram 序列统计挖掘全城及指定起终点间的频繁路线，并接入 OSRM 开源路网引擎实现真实道路平滑贴合。
* **[F9] 最短通行时间分析**：基于真实轨迹构建有向带权路网图，使用 **Dijkstra 算法**计算任意两区域间的最短通行时间与导航路线。

## 📂 项目结构

```text
├── .streamlit/
│   └── config.toml           # Streamlit 深色主题配置
├── process_data.py           # 数据预处理：清洗原始 txt 并合并为 Parquet 列式存储
├── quadtree.py               # 手写四叉树（QuadTree）空间索引实现
├── test_f1_gaode.py          # 单车轨迹高德地图渲染脚本
├── test_f3.py                # F3 区域范围检索
├── test_f4.py                # F4 车流密度热点分析
├── test_f5.py                # F5 区域 OD 关联分析
├── test_f6.py                # F6 区域客流辐射分析
├── test_f7_f8.py             # F7/F8 频繁路径挖掘与 OSRM 路网贴合
├── test_f9.py                # F9 有向带权图构建与 Dijkstra 最短通行时间
├── app.py                    # Streamlit 交互式 Web 数据看板入口
├── requirements.txt          # Python 依赖清单
└── README.md
```

## 🚀 快速开始

### 1. 安装依赖

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. 准备数据

本仓库不包含近 1GB 的原始轨迹数据。请从微软开源数据集 [T-Drive Taxi Trajectories](https://www.microsoft.com/en-us/research/publication/t-drive-trajectory-data-sample/) 下载原始 `.txt` 文件并解压至 `taxi_log_2008_by_id/`，然后运行预处理脚本生成 Parquet 数据文件：

```bash
python process_data.py
```

### 3. 启动交互式看板

```bash
streamlit run app.py
```

> 如需单独运行 `test_f1_gaode.py` 生成高德地图轨迹页面，请在脚本中填入你自己的高德 Web 端 JS API Key 与安全密钥。

## 🛠️ 技术栈

* **数据处理与存储**：Python, Pandas, NumPy, PyArrow (Parquet)
* **空间与图论算法**：QuadTree（四叉树）、哈希网格、N-gram 序列挖掘、Dijkstra 最短路、OSRM 路网匹配
* **可视化与前端**：Streamlit, Folium, Leaflet
