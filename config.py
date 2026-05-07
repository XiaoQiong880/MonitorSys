"""
全局配置文件
集中管理：ROI 坐标、夜间时段、模型路径、类别映射、颜色定义
"""

import os

# ==================== 路径配置 ====================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "yolov8n.pt")
DB_PATH = os.path.join(BASE_DIR, "data.db")
EVIDENCE_DIR = os.path.join(BASE_DIR, "evidence")

# ==================== YOLO 配置 ====================
DEVICE = "cpu"          # "cpu" / "cuda" / "0"
CONFIDENCE_THRESHOLD = 0.5

# ==================== 类别映射 (COCO) ====================
CLASS_NAMES = {
    0: "person",
    1: "bicycle",
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
}

# 场景1（教学区/操场）：禁止机动车驶入 — car, bus, truck
SCENE1_TARGET_CLASSES = [2, 5, 7]
# 场景2（停车场）：禁止行人逗留 — person
SCENE2_TARGET_CLASSES = [0]

# ==================== ROI 多边形定义 ====================
# 场景1 教学区/操场 ROI（画面下半部分区域，示例为矩形）
# 实际使用时可根据摄像头画面调整坐标
SCENE1_ROI = [
    (0, 240),       # 左上
    (640, 240),     # 右上
    (640, 480),     # 右下
    (0, 480),       # 左下
]

# 场景2 停车场 ROI（画面全区域）
SCENE2_ROI = [
    (80, 80),
    (560, 80),
    (560, 400),
    (80, 400),
]

# ==================== 夜间时段 ====================
NIGHT_START_HOUR = 18
NIGHT_END_HOUR = 6

# ==================== 颜色定义 (BGR) ====================
COLOR_ALERT = (0, 0, 255)       # 红色 — 报警框
COLOR_NORMAL = (0, 255, 0)      # 绿色 — 正常框
COLOR_ROI = (255, 0, 0)         # 蓝色 — ROI 区域

# ==================== 默认管理员账户 ====================
DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "admin123"

# ==================== 画面尺寸 ====================
FRAME_WIDTH = 640
FRAME_HEIGHT = 480
