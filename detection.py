"""
检测模块：YOLOv8 模型加载、ROI 判断、违规检测规则引擎
"""

from datetime import datetime
import cv2
import numpy as np
from ultralytics import YOLO
import config


class Detector:
    """YOLOv8 检测器（单例模式，场景间共享）"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._model = None
        return cls._instance

    def load_model(self):
        """加载 YOLO 模型"""
        if self._model is None:
            self._model = YOLO(config.MODEL_PATH)
        return self._model

    @property
    def model(self):
        if self._model is None:
            self.load_model()
        return self._model

    def detect(self, frame):
        """
        对单帧执行检测，返回检测结果列表
        每项: {class_id, class_name, bbox: [x1,y1,x2,y2], confidence}
        """
        results = self.model(frame, device=config.DEVICE, verbose=False)
        detections = []

        for r in results:
            if r.boxes is None:
                continue
            for box in r.boxes:
                class_id = int(box.cls[0])
                conf = float(box.conf[0])
                if conf < config.CONFIDENCE_THRESHOLD:
                    continue
                xyxy = box.xyxy[0].tolist()
                detections.append({
                    "class_id": class_id,
                    "class_name": config.CLASS_NAMES.get(class_id, f"class_{class_id}"),
                    "bbox": [int(v) for v in xyxy],
                    "confidence": round(conf, 3),
                })

        return detections


def is_inside_roi(point, roi):
    """
    判断点是否在 ROI 多边形内
    point: (x, y)
    roi: [(x1,y1), (x2,y2), ...] 多边形顶点列表
    """
    if len(roi) < 3:
        return False
    contour = np.array(roi, dtype=np.float32).reshape(-1, 1, 2)
    return cv2.pointPolygonTest(contour, point, False) >= 0


def _bbox_center(bbox):
    """计算检测框中心点"""
    x1, y1, x2, y2 = bbox
    return ((x1 + x2) // 2, (y1 + y2) // 2)


def _is_night_time():
    """判断当前是否为夜间时段"""
    now = datetime.now()
    hour = now.hour
    if config.NIGHT_START_HOUR > config.NIGHT_END_HOUR:
        # 跨天情况（如 18:00-06:00）
        return hour >= config.NIGHT_START_HOUR or hour < config.NIGHT_END_HOUR
    else:
        return config.NIGHT_START_HOUR <= hour < config.NIGHT_END_HOUR


def check_violations(detections, roi, target_class_ids, check_night=False):
    """
    规则引擎：检测违规目标

    参数:
        detections: Detector.detect() 返回的检测结果列表
        roi: ROI 多边形顶点列表
        target_class_ids: 目标类别 ID 列表
        check_night: 是否检查夜间时段

    返回:
        违规检测列表 [{class_id, class_name, bbox, confidence, center}]
    """
    if check_night and not _is_night_time():
        return []

    violations = []
    for det in detections:
        if det["class_id"] not in target_class_ids:
            continue
        center = _bbox_center(det["bbox"])
        if is_inside_roi(center, roi):
            violations.append({**det, "center": center})

    return violations
