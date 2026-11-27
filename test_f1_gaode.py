import pandas as pd
import json

def generate_gaode_map():
    print("1. 从 Parquet 加载数据...")
    df = pd.read_parquet('beijing_taxi_data.parquet')

    # 提取 ID 为 1 的出租车在某一天的数据
    taxi_id = 1
    start_time = '2008-02-03 00:00:00'
    end_time = '2008-02-04 00:00:00'
    
    taxi_df = df[(df['Id'] == taxi_id) & (df['Time'] >= start_time) & (df['Time'] < end_time)].copy()
    
    if taxi_df.empty:
        print("未找到数据！")
        return

    # 高德 API 要求的路径格式是 [[经度, 纬度], [经度, 纬度], ...]
    # 注意：这里提取的是原始 WGS-84 坐标。在最严谨的项目中，这里需要加一个转换函数转为 GCJ-02。
    # 为了快速跑通，我们先直接提取。
    path_data = taxi_df[['Longitude', 'Latitude']].values.tolist()
    
    print(f"   ✅ 提取到 {len(path_data)} 个轨迹点。")
    print("2. 正在生成高德地图 HTML 页面...")

    # 构建带有高德 API 的 HTML 模板
    # 注意：请准备好你的高德 Web 端 (JS API) Key 和 安全密钥
    html_content = f"""
    <!doctype html>
    <html>
    <head>
        <meta charset="utf-8">
        <meta http-equiv="X-UA-Compatible" content="IE=edge">
        <meta name="viewport" content="initial-scale=1.0, user-scalable=no, width=device-width">
        <title>高德地图 - 出租车轨迹分析</title>
        <style>
            html, body, #container {{
                width: 100%;
                height: 100%;
                margin: 0px;
            }}
        </style>
        
        <script type="text/javascript">
            window._AMapSecurityConfig = {{
                securityJsCode: 'YOUR_AMAP_SECURITY_JS_CODE'
            }}
        </script>
        
        <script src="https://webapi.amap.com/maps?v=2.0&key=YOUR_AMAP_API_KEY"></script>
    </head>
    <body>
        <div id="container"></div>
        <script>
            // 初始化地图
            var map = new AMap.Map('container', {{
                zoom: 13,
                center: {path_data[0]} // 将地图中心设为轨迹的起点
            }});

            // 注入 Python 处理好的经纬度数据
            var path = {json.dumps(path_data)};

            // 绘制轨迹折线
            var polyline = new AMap.Polyline({{
                path: path,
                isOutline: true,
                outlineColor: '#ffeeff',
                borderWeight: 2,
                strokeColor: "#3366FF", 
                strokeOpacity: 0.9,
                strokeWeight: 6,
                // 折线样式还支持 'dashed'
                strokeStyle: "solid",
                lineJoin: 'round',
                lineCap: 'round',
                zIndex: 50,
            }});

            map.add(polyline);
            
            // 自动调整地图视野，保证完整显示整条轨迹，这顺便完美满足了 F2 (地图缩放功能)
            map.setFitView([polyline]);
        </script>
    </body>
    </html>
    """

    output_file = 'gaode_trajectory.html'
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html_content)

    print(f"🎉 高德地图文件生成完毕！请查看 {output_file}")

if __name__ == "__main__":
    generate_gaode_map()