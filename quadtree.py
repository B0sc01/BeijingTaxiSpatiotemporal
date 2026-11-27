class Point:
    """表示地图上的一个轨迹点"""
    def __init__(self, x, y, taxi_id, time):
        self.x = x            # 经度 (Longitude)
        self.y = y            # 纬度 (Latitude)
        self.taxi_id = taxi_id # 出租车 ID
        self.time = time      # 记录时间

class Rectangle:
    """表示一个矩形边界 (也就是地图上的一个区块)"""
    def __init__(self, x_min, y_min, x_max, y_max):
        self.x_min = x_min # 左边界 (最小经度)
        self.y_min = y_min # 下边界 (最小纬度)
        self.x_max = x_max # 右边界 (最大经度)
        self.y_max = y_max # 上边界 (最大纬度)

    def contains(self, point):
        """判断一个点是否在这个矩形内部"""
        if (point.x >= self.x_min and point.x <= self.x_max and
            point.y >= self.y_min and point.y <= self.y_max):
            return True
        return False

    def intersects(self, other_rect):
        """判断当前矩形是否与另一个矩形相交 (用于快速剪枝)"""
        # 如果一个矩形在另一个的完全左边、右边、上边或下边，则不相交
        if (self.x_max < other_rect.x_min or self.x_min > other_rect.x_max or
            self.y_max < other_rect.y_min or self.y_min > other_rect.y_max):
            return False
        return True

class QuadTree:
    """四叉树核心实现"""
    def __init__(self, boundary, capacity):
        self.boundary = boundary # 当前树节点的负责区域 (Rectangle)
        self.capacity = capacity # 当前区域最多容纳几个点，超过就分裂
        self.points = []         # 存储当前区域内的点
        self.divided = False     # 标记是否已经分裂成了四个子区域
        
        # 四个子区域的指针
        self.northeast = None # 东北
        self.northwest = None # 西北
        self.southeast = None # 东南
        self.southwest = None # 西南

    def subdivide(self):
        """将当前区域等分成四个小矩形"""
        x_min = self.boundary.x_min
        y_min = self.boundary.y_min
        x_max = self.boundary.x_max
        y_max = self.boundary.y_max
        
        mid_x = (x_min + x_max) / 2.0
        mid_y = (y_min + y_max) / 2.0

        ne_rect = Rectangle(mid_x, mid_y, x_max, y_max)
        nw_rect = Rectangle(x_min, mid_y, mid_x, y_max)
        se_rect = Rectangle(mid_x, y_min, x_max, mid_y)
        sw_rect = Rectangle(x_min, y_min, mid_x, mid_y)

        self.northeast = QuadTree(ne_rect, self.capacity)
        self.northwest = QuadTree(nw_rect, self.capacity)
        self.southeast = QuadTree(se_rect, self.capacity)
        self.southwest = QuadTree(sw_rect, self.capacity)
        
        self.divided = True

    def insert(self, point):
        """向树中插入一个点"""
        # 如果点不在当前区域内，直接拒绝
        if not self.boundary.contains(point):
            return False

        # 如果当前区域还没满，直接存进来
        if len(self.points) < self.capacity:
            self.points.append(point)
            return True
        
        # 如果满了，且还没分裂，就先分裂
        if not self.divided:
            self.subdivide()

        # 尝试塞进四个子区域中的一个
        if self.northeast.insert(point): return True
        if self.northwest.insert(point): return True
        if self.southeast.insert(point): return True
        if self.southwest.insert(point): return True

        return False

    def query(self, search_range, found_points):
        """查找某个指定矩形区域内的所有点"""
        # 核心优化：如果不相交，直接结束（剪枝）
        if not self.boundary.intersects(search_range):
            return

        # 检查当前区域内存在的点
        for point in self.points:
            if search_range.contains(point):
                found_points.append(point)

        # 如果已经分裂，递归去四个子区域里找
        if self.divided:
            self.northeast.query(search_range, found_points)
            self.northwest.query(search_range, found_points)
            self.southeast.query(search_range, found_points)
            self.southwest.query(search_range, found_points)