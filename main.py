"""
主入口：登录窗口，根据角色跳转管理端或安保端
"""

import tkinter as tk
from tkinter import ttk, messagebox
import database
import config


class LoginWindow:
    """登录窗口"""

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("校园智能安防系统 - 登录")
        self.root.geometry("400x300")
        self.root.resizable(False, False)

        # 居中窗口
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - 400) // 2
        y = (sh - 300) // 2
        self.root.geometry(f"+{x}+{y}")

        self._build_ui()

    def _build_ui(self):
        frame = ttk.Frame(self.root, padding=40)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text="校园智能安防系统", font=("Microsoft YaHei", 16, "bold")).pack(pady=(0, 20))

        ttk.Label(frame, text="用户名").pack(anchor=tk.W)
        self.username_entry = ttk.Entry(frame, width=30)
        self.username_entry.pack(pady=(2, 10))
        self.username_entry.insert(0, "admin")

        ttk.Label(frame, text="密码").pack(anchor=tk.W)
        self.password_entry = ttk.Entry(frame, width=30, show="*")
        self.password_entry.pack(pady=(2, 20))
        self.password_entry.insert(0, "admin123")

        ttk.Button(frame, text="登 录", command=self._do_login, width=20).pack()
        self.password_entry.bind("<Return>", lambda e: self._do_login())

        ttk.Label(frame, text="", font=("", 8)).pack()
        ttk.Label(frame, text="默认管理员: admin / admin123", foreground="gray").pack()

    def _do_login(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get()

        if not username or not password:
            messagebox.showwarning("提示", "请输入用户名和密码")
            return

        user = database.authenticate(username, password)
        if user is None:
            messagebox.showerror("登录失败", "用户名或密码错误，或账户已被禁用")
            return

        self.root.destroy()

        if user["role"] == "admin":
            from admin_ui import AdminWindow
            AdminWindow(user)
        else:
            from guard_ui import GuardWindow
            GuardWindow(user)


def main():
    database.init_db()
    import os
    os.makedirs(config.EVIDENCE_DIR, exist_ok=True)
    LoginWindow()
    tk.mainloop()


if __name__ == "__main__":
    main()
