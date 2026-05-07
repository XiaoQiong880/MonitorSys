"""
安保端：双标签页实时监控界面 + 报警处理
"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
import threading
import cv2
import numpy as np
from PIL import Image, ImageTk

import config
import database
from detection import Detector, check_violations
from utils import save_evidence_frame


class GuardWindow:
    """安保端主窗口"""

    def __init__(self, user):
        self.user = user
        self.detector = Detector()
        self.detector.load_model()

        # 每个场景的运行时状态
        self.scenes = {
            "scene1": {"running": False, "cap": None, "thread": None, "mode": None},
            "scene2": {"running": False, "cap": None, "thread": None, "mode": None},
        }

        self.root = tk.Toplevel()
        self.root.title(f"校园智能安防系统 - 安保端 (用户: {user['username']})")
        self.root.geometry("1100x750")
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._build_ui()
        self._refresh_alert_logs()

    # ==================== UI 构建 ====================

    def _build_ui(self):
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self.tab1 = self._create_scene_tab(
            "教学区/操场 — 机动车禁行监控",
            config.SCENE1_ROI,
            config.SCENE1_TARGET_CLASSES,
            "教学区",
            "scene1",
        )
        self.tab2 = self._create_scene_tab(
            "停车场 — 夜间行人入侵监控",
            config.SCENE2_ROI,
            config.SCENE2_TARGET_CLASSES,
            "停车场",
            "scene2",
        )

        self.notebook.add(self.tab1, text="教学区/操场")
        self.notebook.add(self.tab2, text="停车场")

    def _create_scene_tab(self, title, roi, target_classes, scene_name, scene_key):
        frame = ttk.Frame(self.notebook, padding=8)

        # 上部：左侧画布 + 右侧信息
        top_frame = ttk.Frame(frame)
        top_frame.pack(fill=tk.BOTH, expand=True)

        # 左侧画布
        canvas_frame = ttk.LabelFrame(top_frame, text="监控画面", padding=4)
        canvas_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.scenes[scene_key]["canvas"] = tk.Canvas(
            canvas_frame, width=config.FRAME_WIDTH, height=config.FRAME_HEIGHT, bg="black"
        )
        self.scenes[scene_key]["canvas"].pack()

        # 右侧 ROI 信息
        info_frame = ttk.LabelFrame(top_frame, text="ROI 设置", padding=8)
        info_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=(8, 0))

        roi_text = "\n".join([f"  ({x}, {y})" for x, y in roi])
        target_text = ", ".join([config.CLASS_NAMES.get(c, str(c)) for c in target_classes])
        info = f"场景: {scene_name}\n\n检测目标:\n  {target_text}\n\nROI 顶点:\n{roi_text}"
        ttk.Label(info_frame, text=info, font=("Microsoft YaHei", 9), justify=tk.LEFT).pack(anchor=tk.N)

        # 控制按钮区域
        ctrl_frame = ttk.LabelFrame(frame, text="控制面板", padding=6)
        ctrl_frame.pack(fill=tk.X, pady=(6, 0))

        self.scenes[scene_key]["btn_start"] = ttk.Button(
            ctrl_frame, text="启动监控",
            command=lambda sk=scene_key: self._start_monitor(sk)
        )
        self.scenes[scene_key]["btn_start"].pack(side=tk.LEFT, padx=3)

        self.scenes[scene_key]["btn_stop"] = ttk.Button(
            ctrl_frame, text="停止监控", state=tk.DISABLED,
            command=lambda sk=scene_key: self._stop_monitor(sk)
        )
        self.scenes[scene_key]["btn_stop"].pack(side=tk.LEFT, padx=3)

        ttk.Separator(ctrl_frame, orient=tk.VERTICAL).pack(side=tk.LEFT, padx=8, fill=tk.Y)

        ttk.Button(
            ctrl_frame, text="加载视频文件",
            command=lambda sk=scene_key: self._load_video(sk)
        ).pack(side=tk.LEFT, padx=3)

        ttk.Button(
            ctrl_frame, text="加载图片",
            command=lambda sk=scene_key, sn=scene_name, tc=target_classes: self._load_image(sk, sn, tc)
        ).pack(side=tk.LEFT, padx=3)

        self.scenes[scene_key]["status_label"] = ttk.Label(ctrl_frame, text="状态：待机", foreground="gray")
        self.scenes[scene_key]["status_label"].pack(side=tk.RIGHT, padx=10)

        # 报警日志
        alert_frame = ttk.LabelFrame(frame, text="报警日志", padding=6)
        alert_frame.pack(fill=tk.BOTH, expand=True, pady=(6, 0))

        columns = ("time", "scene", "type", "confidence", "status", "id")
        tree = ttk.Treeview(alert_frame, columns=columns, show="headings", height=6)
        tree.heading("time", text="时间")
        tree.heading("scene", text="场景")
        tree.heading("type", text="类型")
        tree.heading("confidence", text="置信度")
        tree.heading("status", text="状态")
        tree.heading("id", text="ID")
        tree.column("time", width=160)
        tree.column("scene", width=80)
        tree.column("type", width=80)
        tree.column("confidence", width=70)
        tree.column("status", width=70)
        tree.column("id", width=40)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(alert_frame, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.scenes[scene_key]["tree"] = tree

        # 处理按钮
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill=tk.X, pady=(4, 0))
        ttk.Button(
            btn_frame, text="处理选中报警",
            command=lambda sk=scene_key: self._handle_alert(sk)
        ).pack(side=tk.LEFT)
        ttk.Button(
            btn_frame, text="刷新日志",
            command=self._refresh_alert_logs
        ).pack(side=tk.LEFT, padx=4)

        return frame

    # ==================== 监控控制 ====================

    def _start_monitor(self, scene_key):
        scene = self.scenes[scene_key]
        if scene["running"]:
            return

        # 尝试打开摄像头（默认0号）
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            messagebox.showerror("错误", f"无法打开摄像头（index=0）\n请先使用'加载视频文件'测试，或检查摄像头连接")
            return

        scene["cap"] = cap
        scene["mode"] = "camera"
        self._run_monitor(scene_key)

    def _load_video(self, scene_key):
        path = filedialog.askopenfilename(
            title="选择视频文件",
            filetypes=[("视频文件", "*.mp4 *.avi *.mov *.mkv"), ("所有文件", "*.*")]
        )
        if not path:
            return

        scene = self.scenes[scene_key]
        if scene["running"]:
            self._stop_monitor(scene_key)

        cap = cv2.VideoCapture(path)
        if not cap.isOpened():
            messagebox.showerror("错误", "无法打开视频文件")
            return

        scene["cap"] = cap
        scene["mode"] = "video"
        self._run_monitor(scene_key)

    def _load_image(self, scene_key, scene_name, target_classes):
        path = filedialog.askopenfilename(
            title="选择图片文件",
            filetypes=[("图片文件", "*.jpg *.jpeg *.png *.bmp"), ("所有文件", "*.*")]
        )
        if not path:
            return

        frame = cv2.imread(path)
        if frame is None:
            messagebox.showerror("错误", "无法读取图片文件")
            return

        roi = config.SCENE1_ROI if scene_name == "教学区" else config.SCENE2_ROI
        check_night = (scene_name == "停车场")

        detections = self.detector.detect(frame)
        violations = check_violations(detections, roi, target_classes, check_night)

        # 在画面上绘制结果
        display = self._draw_detections(frame, detections, violations, roi)
        self._show_frame(scene_key, display)

        if violations:
            for v in violations:
                self._trigger_alert(scene_name, v, display)
        else:
            self.scenes[scene_key]["status_label"].config(
                text=f"图片检测完成：发现 {len(detections)} 个目标，0 个违规", foreground="green"
            )

    def _run_monitor(self, scene_key):
        scene = self.scenes[scene_key]
        scene["running"] = True
        scene["btn_start"].config(state=tk.DISABLED)
        scene["btn_stop"].config(state=tk.NORMAL)
        scene["status_label"].config(text="状态：运行中", foreground="green")

        if scene_key == "scene1":
            roi = config.SCENE1_ROI
            target_classes = config.SCENE1_TARGET_CLASSES
            scene_name = "教学区"
            check_night = False
        else:
            roi = config.SCENE2_ROI
            target_classes = config.SCENE2_TARGET_CLASSES
            scene_name = "停车场"
            check_night = True

        thread = threading.Thread(
            target=self._process_stream,
            args=(scene_key, roi, target_classes, scene_name, check_night),
            daemon=True,
        )
        scene["thread"] = thread
        thread.start()

    def _stop_monitor(self, scene_key):
        scene = self.scenes[scene_key]
        scene["running"] = False

        if scene["cap"]:
            scene["cap"].release()
            scene["cap"] = None

        scene["btn_start"].config(state=tk.NORMAL)
        scene["btn_stop"].config(state=tk.DISABLED)
        scene["status_label"].config(text="状态：已停止", foreground="gray")

    def _process_stream(self, scene_key, roi, target_classes, scene_name, check_night):
        """在独立线程中处理视频流"""
        scene = self.scenes[scene_key]
        cap = scene["cap"]
        frame_count = 0

        # 报警冷却计数器（避免同一目标持续报警）
        alert_cooldown = 0

        while scene["running"]:
            ret, frame = cap.read()
            if not ret:
                if scene["mode"] == "video":
                    self.root.after(0, lambda: messagebox.showinfo("提示", "视频播放结束"))
                else:
                    self.root.after(0, lambda: messagebox.showwarning("提示", "摄像头读取失败"))
                self.root.after(0, lambda sk=scene_key: self._stop_monitor(sk))
                break

            frame_count += 1
            # 每3帧检测一次以提高性能
            if frame_count % 3 != 0:
                continue

            detections = self.detector.detect(frame)
            violations = check_violations(detections, roi, target_classes, check_night)

            # 绘制
            display = self._draw_detections(frame, detections, violations, roi)
            self.root.after(0, lambda d=display, sk=scene_key: self._show_frame(sk, d))

            # 报警逻辑（带冷却，约3秒后重新报警）
            if violations and alert_cooldown <= 0:
                for v in violations:
                    self.root.after(0, lambda sn=scene_name, v=v, f=display.copy(): self._trigger_alert(sn, v, f))
                alert_cooldown = 30  # ~3秒冷却（30次×3帧间隔×~30ms）
            elif alert_cooldown > 0:
                alert_cooldown -= 1

        # 清理
        if cap:
            cap.release()
            scene["cap"] = None

    # ==================== 画面处理 ====================

    def _draw_detections(self, frame, detections, violations, roi):
        """在帧上绘制检测框、ROI和违规标记"""
        display = frame.copy()
        roi_pts = np.array(roi, dtype=np.int32).reshape(-1, 1, 2)
        cv2.polylines(display, [roi_pts], True, config.COLOR_ROI, 2)

        violation_keys = {(v["class_id"], tuple(v["bbox"])) for v in violations}

        for det in detections:
            x1, y1, x2, y2 = det["bbox"]
            is_violation = (det["class_id"], tuple(det["bbox"])) in violation_keys
            color = config.COLOR_ALERT if is_violation else config.COLOR_NORMAL
            cv2.rectangle(display, (x1, y1), (x2, y2), color, 2)
            label = f"{det['class_name']} {det['confidence']:.2f}"
            cv2.putText(display, label, (x1, y1 - 6),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

        return display

    def _show_frame(self, scene_key, frame):
        """在 Canvas 上显示帧"""
        # 缩放帧以适配画布
        h, w = frame.shape[:2]
        canvas_w = config.FRAME_WIDTH
        canvas_h = config.FRAME_HEIGHT
        scale = min(canvas_w / w, canvas_h / h)
        new_w, new_h = int(w * scale), int(h * scale)
        resized = cv2.resize(frame, (new_w, new_h))

        # 转为 RGB 再转为 PhotoImage
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(rgb)
        photo = ImageTk.PhotoImage(img)

        canvas = self.scenes[scene_key]["canvas"]
        canvas.delete("all")
        canvas.create_image(canvas_w // 2, canvas_h // 2, image=photo, anchor=tk.CENTER)
        # 保持引用防止垃圾回收
        canvas._photo = photo

    # ==================== 报警处理 ====================

    def _trigger_alert(self, scene_name, violation, frame=None):
        """触发报警：弹窗 + 保存截图 + 写数据库"""
        class_name = violation["class_name"]
        conf = violation["confidence"]

        # 保存证据截图
        image_path = None
        if frame is not None:
            image_path = save_evidence_frame(frame, scene_name, class_name)

        # 弹窗
        self.root.after(0, lambda: messagebox.showwarning(
            "报警！",
            f"【{scene_name}】检测到违规目标：{class_name}\n置信度：{conf:.2%}\n请立即处置！"
        ))

        # 插数据库
        database.insert_alert(scene_name, class_name, conf, image_path)
        self.root.after(0, self._refresh_alert_logs)

    def _refresh_alert_logs(self):
        """刷新所有报警日志"""
        alerts = database.get_recent_alerts(100)
        for sk in ["scene1", "scene2"]:
            tree = self.scenes[sk]["tree"]
            for item in tree.get_children():
                tree.delete(item)
            for alert in alerts:
                tag = "new" if alert["status"] == "未处理" else "done"
                tree.insert("", tk.END, values=(
                    alert["timestamp"],
                    alert["scene"],
                    alert["object_class"],
                    f"{alert['confidence']:.2f}" if alert["confidence"] else "-",
                    alert["status"],
                    alert["id"],
                ), tags=(tag,))
            tree.tag_configure("new", background="#ffeeee")
            tree.tag_configure("done", background="#eeffee")

    def _handle_alert(self, scene_key):
        """处理选中的报警"""
        tree = self.scenes[scene_key]["tree"]
        selection = tree.selection()
        if not selection:
            messagebox.showinfo("提示", "请先在报警日志中选择一条记录")
            return

        values = tree.item(selection[0])["values"]
        alert_id = values[5]
        alert_status = values[4]

        if alert_status == "已处理":
            messagebox.showinfo("提示", "该报警已经处理过了")
            return

        remark = simpledialog.askstring(
            "报警处理", f"请输入处置备注（报警ID: {alert_id}）：", parent=self.root
        )
        if remark is None:
            return

        database.handle_alert(alert_id, self.user["id"], remark)
        self._refresh_alert_logs()
        messagebox.showinfo("提示", "报警已处理")

    def _on_close(self):
        for sk in ["scene1", "scene2"]:
            self._stop_monitor(sk)
        self.root.destroy()
