"""
管理端：用户管理、报警查询、数据仪表盘
"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import os
from datetime import datetime, timedelta
from collections import defaultdict

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.font_manager as fm

import database
import config


class AdminWindow:
    """管理端主窗口"""

    def __init__(self, user):
        self.user = user

        self.root = tk.Toplevel()
        self.root.title(f"校园智能安防系统 - 管理端 (用户: {user['username']})")
        self.root.geometry("1050x700")

        self._setup_matplotlib_font()
        self._build_ui()

    def _setup_matplotlib_font(self):
        """尝试设置中文字体"""
        font_candidates = ["Microsoft YaHei", "SimHei", "SimSun", "KaiTi", "Arial"]
        available = [f.name for f in fm.fontManager.ttflist]
        for font in font_candidates:
            if font in available:
                matplotlib.rcParams["font.sans-serif"] = [font]
                break
        matplotlib.rcParams["axes.unicode_minus"] = False

    # ==================== UI 构建 ====================

    def _build_ui(self):
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self.tab_users = self._create_user_tab()
        self.tab_alerts = self._create_alert_tab()
        self.tab_dashboard = self._create_dashboard_tab()

        self.notebook.add(self.tab_users, text="用户管理")
        self.notebook.add(self.tab_alerts, text="报警查询")
        self.notebook.add(self.tab_dashboard, text="数据仪表盘")

    # ==================== 标签页1：用户管理 ====================

    def _create_user_tab(self):
        frame = ttk.Frame(self.notebook, padding=10)

        # 操作按钮
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill=tk.X)

        ttk.Button(btn_frame, text="新增安保员", command=self._add_guard).pack(side=tk.LEFT, padx=3)
        ttk.Button(btn_frame, text="禁用/启用", command=self._toggle_guard).pack(side=tk.LEFT, padx=3)
        ttk.Button(btn_frame, text="删除安保员", command=self._delete_guard).pack(side=tk.LEFT, padx=3)
        ttk.Button(btn_frame, text="刷新列表", command=self._refresh_users).pack(side=tk.LEFT, padx=3)

        # 用户列表
        tree_frame = ttk.Frame(frame)
        tree_frame.pack(fill=tk.BOTH, expand=True, pady=8)

        columns = ("id", "username", "status", "created_at")
        self.user_tree = ttk.Treeview(tree_frame, columns=columns, show="headings")
        self.user_tree.heading("id", text="ID")
        self.user_tree.heading("username", text="用户名")
        self.user_tree.heading("status", text="状态")
        self.user_tree.heading("created_at", text="创建时间")
        self.user_tree.column("id", width=50)
        self.user_tree.column("username", width=150)
        self.user_tree.column("status", width=80)
        self.user_tree.column("created_at", width=180)
        self.user_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.user_tree.yview)
        self.user_tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self._refresh_users()
        return frame

    def _refresh_users(self):
        for item in self.user_tree.get_children():
            self.user_tree.delete(item)
        guards = database.get_guards()
        for g in guards:
            status_text = "正常" if g["is_active"] else "已禁用"
            tag = "active" if g["is_active"] else "inactive"
            self.user_tree.insert("", tk.END, values=(
                g["id"], g["username"], status_text, g["created_at"]
            ), tags=(tag,))
        self.user_tree.tag_configure("inactive", foreground="gray")

    def _add_guard(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("新增安保员")
        dialog.geometry("300x200")
        dialog.transient(self.root)
        dialog.grab_set()

        ttk.Label(dialog, text="用户名:").pack(pady=(15, 0))
        username_entry = ttk.Entry(dialog)
        username_entry.pack(pady=(2, 8))

        ttk.Label(dialog, text="密码:").pack()
        password_entry = ttk.Entry(dialog, show="*")
        password_entry.pack(pady=(2, 12))

        def _confirm():
            username = username_entry.get().strip()
            password = password_entry.get()
            if not username or not password:
                messagebox.showwarning("提示", "用户名和密码不能为空", parent=dialog)
                return
            success, msg = database.create_guard(username, password)
            if success:
                messagebox.showinfo("成功", msg, parent=dialog)
                dialog.destroy()
                self._refresh_users()
            else:
                messagebox.showerror("失败", msg, parent=dialog)

        ttk.Button(dialog, text="确认创建", command=_confirm).pack()

    def _toggle_guard(self):
        selection = self.user_tree.selection()
        if not selection:
            messagebox.showinfo("提示", "请先选择一个安保员")
            return
        values = self.user_tree.item(selection[0])["values"]
        guard_id = values[0]
        is_active = values[2] == "正常"
        action = "禁用" if is_active else "启用"
        if messagebox.askyesno("确认", f"确定要{action}该安保员吗？"):
            database.set_guard_active(guard_id, not is_active)
            self._refresh_users()

    def _delete_guard(self):
        selection = self.user_tree.selection()
        if not selection:
            messagebox.showinfo("提示", "请先选择一个安保员")
            return
        values = self.user_tree.item(selection[0])["values"]
        guard_id = values[0]
        if messagebox.askyesno("确认删除", f"确定要删除安保员\"{values[1]}\"吗？\n此操作不可恢复！"):
            database.delete_guard(guard_id)
            self._refresh_users()

    # ==================== 标签页2：报警查询 ====================

    def _create_alert_tab(self):
        frame = ttk.Frame(self.notebook, padding=10)

        # 筛选区域
        filter_frame = ttk.LabelFrame(frame, text="筛选条件", padding=8)
        filter_frame.pack(fill=tk.X)

        ttk.Label(filter_frame, text="场景:").grid(row=0, column=0, padx=2)
        self.filter_scene = ttk.Combobox(filter_frame, values=["全部", "教学区", "停车场"], state="readonly", width=10)
        self.filter_scene.grid(row=0, column=1, padx=2)
        self.filter_scene.current(0)

        ttk.Label(filter_frame, text="状态:").grid(row=0, column=2, padx=2)
        self.filter_status = ttk.Combobox(filter_frame, values=["全部", "未处理", "已处理"], state="readonly", width=10)
        self.filter_status.grid(row=0, column=3, padx=2)
        self.filter_status.current(0)

        ttk.Label(filter_frame, text="起始时间:").grid(row=0, column=4, padx=2)
        self.filter_start = ttk.Entry(filter_frame, width=18)
        self.filter_start.grid(row=0, column=5, padx=2)
        default_start = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d %H:%M")
        self.filter_start.insert(0, default_start)

        ttk.Label(filter_frame, text="结束时间:").grid(row=0, column=6, padx=2)
        self.filter_end = ttk.Entry(filter_frame, width=18)
        self.filter_end.grid(row=0, column=7, padx=2)

        ttk.Button(filter_frame, text="查询", command=self._query_alerts).grid(row=0, column=8, padx=6)
        ttk.Button(filter_frame, text="刷新", command=self._query_alerts).grid(row=0, column=9)

        # 结果列表
        tree_frame = ttk.Frame(frame)
        tree_frame.pack(fill=tk.BOTH, expand=True, pady=8)

        columns = ("id", "time", "scene", "type", "conf", "status", "handler", "remark")
        self.alert_tree = ttk.Treeview(tree_frame, columns=columns, show="headings")
        self.alert_tree.heading("id", text="ID")
        self.alert_tree.heading("time", text="时间")
        self.alert_tree.heading("scene", text="场景")
        self.alert_tree.heading("type", text="类型")
        self.alert_tree.heading("conf", text="置信度")
        self.alert_tree.heading("status", text="状态")
        self.alert_tree.heading("handler", text="处理人")
        self.alert_tree.heading("remark", text="处置备注")
        self.alert_tree.column("id", width=40)
        self.alert_tree.column("time", width=160)
        self.alert_tree.column("scene", width=80)
        self.alert_tree.column("type", width=80)
        self.alert_tree.column("conf", width=70)
        self.alert_tree.column("status", width=70)
        self.alert_tree.column("handler", width=100)
        self.alert_tree.column("remark", width=200)
        self.alert_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.alert_tree.yview)
        self.alert_tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # 操作按钮
        action_frame = ttk.Frame(frame)
        action_frame.pack(fill=tk.X)
        ttk.Button(action_frame, text="查看证据截图", command=self._view_evidence).pack(side=tk.LEFT, padx=3)
        ttk.Label(action_frame, text="（管理端不可删除报警记录）", foreground="gray").pack(side=tk.RIGHT)

        return frame

    def _query_alerts(self):
        for item in self.alert_tree.get_children():
            self.alert_tree.delete(item)

        scene = self.filter_scene.get()
        status = self.filter_status.get()
        start = self.filter_start.get().strip() or None
        end = self.filter_end.get().strip() or None

        if scene == "全部":
            scene = None
        if status == "全部":
            status = None

        alerts = database.get_alerts(scene=scene, status=status, start_time=start, end_time=end)

        for a in alerts:
            handler_name = ""
            if a["handler_id"]:
                handler_name = f"ID:{a['handler_id']}"
            tag = "new" if a["status"] == "未处理" else "done"
            self.alert_tree.insert("", tk.END, values=(
                a["id"], a["timestamp"], a["scene"], a["object_class"],
                f"{a['confidence']:.2f}" if a["confidence"] else "-",
                a["status"], handler_name, a["remark"] or ""
            ), tags=(tag,))
        self.alert_tree.tag_configure("new", background="#ffeeee")
        self.alert_tree.tag_configure("done", background="#eeffee")

    def _view_evidence(self):
        selection = self.alert_tree.selection()
        if not selection:
            messagebox.showinfo("提示", "请先选择一条报警记录")
            return

        values = self.alert_tree.item(selection[0])["values"]
        alert_id = values[0]

        alerts = database.get_alerts()
        alert = next((a for a in alerts if a["id"] == alert_id), None)
        if not alert:
            messagebox.showerror("错误", "找不到该报警记录")
            return

        image_path = alert.get("image_path")
        if not image_path or not os.path.exists(image_path):
            messagebox.showinfo("提示", "该报警没有保存截图证据")
            return

        # 在新窗口中显示截图
        import cv2
        from PIL import Image, ImageTk
        img_window = tk.Toplevel(self.root)
        img_window.title(f"证据截图 - 报警ID: {alert_id}")
        img_window.geometry("700x550")

        frame = cv2.imread(image_path)
        if frame is None:
            messagebox.showerror("错误", "无法读取截图文件")
            img_window.destroy()
            return

        h, w = frame.shape[:2]
        scale = min(640 / w, 480 / h)
        new_w, new_h = int(w * scale), int(h * scale)
        resized = cv2.resize(frame, (new_w, new_h))
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(rgb)
        photo = ImageTk.PhotoImage(img)

        canvas = tk.Canvas(img_window, width=640, height=480, bg="black")
        canvas.pack(pady=10)
        canvas.create_image(320, 240, image=photo, anchor=tk.CENTER)
        canvas._photo = photo

        ttk.Label(img_window, text=f"场景: {alert['scene']} | "
                  f"类型: {alert['object_class']} | "
                  f"时间: {alert['timestamp']}").pack()

    # ==================== 标签页3：数据仪表盘 ====================

    def _create_dashboard_tab(self):
        frame = ttk.Frame(self.notebook, padding=10)

        ttk.Button(frame, text="刷新图表", command=self._draw_dashboard).pack(anchor=tk.E, pady=(0, 8))

        # matplotlib 嵌入区域
        self.dashboard_canvas_frame = ttk.Frame(frame)
        self.dashboard_canvas_frame.pack(fill=tk.BOTH, expand=True)

        self._draw_dashboard()
        return frame

    def _draw_dashboard(self):
        for widget in self.dashboard_canvas_frame.winfo_children():
            widget.destroy()

        stats = database.get_alert_stats(days=7)

        # 整理数据
        dates_set = set()
        scene1_counts = defaultdict(int)
        scene2_counts = defaultdict(int)
        scene1_total = 0
        scene2_total = 0

        for s in stats:
            dates_set.add(s["day"])
            if s["scene"] == "教学区":
                scene1_counts[s["day"]] = s["cnt"]
                scene1_total += s["cnt"]
            else:
                scene2_counts[s["day"]] = s["cnt"]
                scene2_total += s["cnt"]

        dates = sorted(dates_set)
        # 确保有至少7天的横轴
        if not dates:
            today = datetime.now().strftime("%Y-%m-%d")
            dates = [(datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(6, -1, -1)]

        fig = Figure(figsize=(10, 5), dpi=100)

        # 子图1：柱状图 — 各场景总报警量对比
        ax1 = fig.add_subplot(1, 2, 1)
        scenes = ["教学区", "停车场"]
        totals = [scene1_total, scene2_total]
        colors_bar = ["#E74C3C", "#3498DB"]
        bars = ax1.bar(scenes, totals, color=colors_bar, width=0.4)
        ax1.set_title("近7天各场景报警量对比")
        ax1.set_ylabel("报警数量")
        for bar, val in zip(bars, totals):
            ax1.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.3,
                     str(val), ha="center", va="bottom", fontweight="bold")

        # 子图2：折线图 — 近7天每日报警趋势
        ax2 = fig.add_subplot(1, 2, 2)
        s1_vals = [scene1_counts.get(d, 0) for d in dates]
        s2_vals = [scene2_counts.get(d, 0) for d in dates]

        ax2.plot(dates, s1_vals, "o-", color="#E74C3C", label="教学区", linewidth=2)
        ax2.plot(dates, s2_vals, "s-", color="#3498DB", label="停车场", linewidth=2)
        ax2.set_title("近7天每日报警趋势")
        ax2.set_ylabel("报警数量")
        ax2.legend()
        # 旋转日期标签
        for label in ax2.get_xticklabels():
            label.set_rotation(30)
            label.set_fontsize(8)

        fig.tight_layout()

        canvas_widget = FigureCanvasTkAgg(fig, master=self.dashboard_canvas_frame)
        canvas_widget.draw()
        canvas_widget.get_tk_widget().pack(fill=tk.BOTH, expand=True)
