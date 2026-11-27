"""
SCIEX 定量数据处理 - 对话框模块
"""
import tkinter as tk
from tkinter import ttk, messagebox
from typing import List, Optional


class Theme:
    """配色方案 - 与主程序保持一致"""
    BG = "#f0f2f5"
    CARD = "#ffffff"
    PRIMARY = "#2563eb"
    PRIMARY_HOVER = "#1d4ed8"
    SUCCESS = "#059669"
    DANGER = "#dc2626"
    TEXT = "#1f2937"
    TEXT_MUTED = "#6b7280"
    BORDER = "#e5e7eb"
    HEADER_BG = "#1e40af"
    INPUT_BG = "#fafafa"


class CompoundSelectorDialog(tk.Toplevel):
    """
    化合物多选对话框
    当未检测到 _q 定量离子对时，供用户手动选择
    """

    def __init__(self, parent, compounds_df, title="选择定量化合物"):
        super().__init__(parent)
        self.title(title)
        self.geometry("700x500")
        self.configure(bg=Theme.BG)
        self.minsize(500, 350)

        # 模态对话框
        self.transient(parent)
        self.grab_set()
        self.focus_set()

        self.compounds_df = compounds_df
        self.selected_names = []
        self.result = None  # None = 取消, list = 选中的名称

        self.font_main = ("Microsoft YaHei UI", 10)
        self.font_header = ("Microsoft YaHei UI", 11, "bold")
        self.font_small = ("Microsoft YaHei UI", 9)

        self.setup_styles()
        self.create_widgets()
        self.populate_data()

        # 居中显示
        self.update_idletasks()
        x = (self.winfo_screenwidth() - self.winfo_width()) // 2
        y = (self.winfo_screenheight() - self.winfo_height()) // 2
        self.geometry(f"+{x}+{y}")

    def setup_styles(self):
        style = ttk.Style()
        style.theme_use('clam')

        style.configure("Dialog.Treeview", background=Theme.CARD, foreground=Theme.TEXT,
                       fieldbackground=Theme.CARD, font=self.font_main, rowheight=28)
        style.configure("Dialog.Treeview.Heading", background=Theme.PRIMARY, foreground="white",
                       font=self.font_header, padding=(5, 6))
        style.map("Dialog.Treeview.Heading", background=[("active", Theme.PRIMARY_HOVER)])

    def create_widgets(self):
        # 主框架
        main = tk.Frame(self, bg=Theme.BG)
        main.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(2, weight=1)

        # 提示信息
        info_frame = tk.Frame(main, bg="#fef3c7", highlightbackground="#f59e0b",
                              highlightthickness=1, bd=0)
        info_frame.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        tk.Label(info_frame,
                text="⚠ 未检测到名称以 '_q' 结尾的定量离子对，请手动选择需要定量的化合物",
                bg="#fef3c7", fg="#92400e", font=self.font_main, padx=10, pady=8).pack(fill=tk.X)

        # 搜索框
        search_frame = tk.Frame(main, bg=Theme.BG)
        search_frame.grid(row=1, column=0, sticky="ew", pady=(0, 8))

        tk.Label(search_frame, text="搜索:", bg=Theme.BG, font=self.font_main).pack(side=tk.LEFT, padx=(0, 6))
        self.search_var = tk.StringVar()
        self.search_var.trace('w', self.on_search)
        search_entry = tk.Entry(search_frame, textvariable=self.search_var, font=self.font_main,
                               relief=tk.SOLID, bd=1, bg=Theme.INPUT_BG)
        search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # 表格区域
        tree_frame = tk.Frame(main, bg=Theme.CARD, highlightbackground=Theme.BORDER,
                              highlightthickness=1, bd=0)
        tree_frame.grid(row=2, column=0, sticky="nsew", pady=(0, 10))
        tree_frame.rowconfigure(0, weight=1)
        tree_frame.columnconfigure(0, weight=1)

        # Treeview
        columns = ("select", "name", "mass_info", "rt")
        self.tree = ttk.Treeview(tree_frame, columns=columns, show="headings",
                                style="Dialog.Treeview")

        self.tree.heading("select", text="选择")
        self.tree.heading("name", text="Component Name")
        self.tree.heading("mass_info", text="Mass Info")
        self.tree.heading("rt", text="Retention Time")

        self.tree.column("select", width=60, anchor=tk.CENTER)
        self.tree.column("name", width=250, anchor=tk.W)
        self.tree.column("mass_info", width=180, anchor=tk.CENTER)
        self.tree.column("rt", width=120, anchor=tk.CENTER)

        # 滚动条
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        vsb.grid(row=0, column=1, sticky="ns", pady=10)

        # 绑定点击事件
        self.tree.bind('<Button-1>', self.on_tree_click)
        self.tree.bind('<space>', self.on_space_press)

        # 底部按钮
        btn_frame = tk.Frame(main, bg=Theme.BG)
        btn_frame.grid(row=3, column=0, sticky="ew")

        tk.Button(btn_frame, text="全选", command=self.select_all,
                 bg=Theme.CARD, fg=Theme.TEXT, font=self.font_small,
                 relief=tk.SOLID, bd=1, padx=16, pady=4, cursor="hand2").pack(side=tk.LEFT, padx=(0, 6))

        tk.Button(btn_frame, text="取消全选", command=self.deselect_all,
                 bg=Theme.CARD, fg=Theme.TEXT, font=self.font_small,
                 relief=tk.SOLID, bd=1, padx=16, pady=4, cursor="hand2").pack(side=tk.LEFT, padx=(0, 6))

        self.count_label = tk.Label(btn_frame, text="已选择: 0", bg=Theme.BG,
                                   fg=Theme.TEXT_MUTED, font=self.font_small)
        self.count_label.pack(side=tk.LEFT, padx=(20, 0))

        tk.Button(btn_frame, text="确认", command=self.on_confirm,
                 bg=Theme.PRIMARY, fg="white", font=self.font_main,
                 relief=tk.FLAT, padx=24, pady=6, cursor="hand2",
                 activebackground=Theme.PRIMARY_HOVER).pack(side=tk.RIGHT, padx=(6, 0))

        tk.Button(btn_frame, text="取消", command=self.on_cancel,
                 bg=Theme.CARD, fg=Theme.TEXT, font=self.font_main,
                 relief=tk.SOLID, bd=1, padx=24, pady=6, cursor="hand2").pack(side=tk.RIGHT)

    def populate_data(self):
        """填充数据到表格"""
        self.tree.delete(*self.tree.get_children())
        self.selected_names = []

        for idx, row in self.compounds_df.iterrows():
            name = str(row['Component Name'])
            mass = str(row['Mass Info'])
            rt = str(row['Retention Time'])
            self.tree.insert("", tk.END, iid=str(idx), values=("☐", name, mass, rt))

        self.update_count()

    def on_tree_click(self, event):
        """处理表格点击事件"""
        region = self.tree.identify_region(event.x, event.y)
        if region != "cell":
            return

        column = self.tree.identify_column(event.x)
        if column != "#1":  # 不是选择列
            return

        item = self.tree.identify_row(event.y)
        if not item:
            return

        self.toggle_selection(item)

    def on_space_press(self, event):
        """处理空格键切换选择"""
        selected = self.tree.selection()
        if selected:
            self.toggle_selection(selected[0])

    def toggle_selection(self, item):
        """切换选中状态"""
        values = self.tree.item(item, "values")
        name = values[1]

        if name in self.selected_names:
            self.selected_names.remove(name)
            self.tree.item(item, values=("☐",) + values[1:])
        else:
            self.selected_names.append(name)
            self.tree.item(item, values=("☑",) + values[1:])

        self.update_count()

    def select_all(self):
        """全选"""
        self.selected_names = []
        for item in self.tree.get_children():
            values = self.tree.item(item, "values")
            name = values[1]
            self.selected_names.append(name)
            self.tree.item(item, values=("☑",) + values[1:])
        self.update_count()

    def deselect_all(self):
        """取消全选"""
        self.selected_names = []
        for item in self.tree.get_children():
            values = self.tree.item(item, "values")
            self.tree.item(item, values=("☐",) + values[1:])
        self.update_count()

    def update_count(self):
        """更新选择计数"""
        self.count_label.config(text=f"已选择: {len(self.selected_names)}")

    def on_search(self, *args):
        """搜索过滤"""
        keyword = self.search_var.get().lower()

        # 清空表格
        for item in self.tree.get_children():
            self.tree.delete(item)

        # 重新填充匹配的数据
        for idx, row in self.compounds_df.iterrows():
            name = str(row['Component Name']).lower()
            mass = str(row['Mass Info']).lower()

            if keyword in name or keyword in mass:
                mass_info = str(row['Mass Info'])
                rt = str(row['Retention Time'])
                checked = "☑" if str(row['Component Name']) in self.selected_names else "☐"
                self.tree.insert("", tk.END, iid=str(idx), values=(checked, row['Component Name'], mass_info, rt))

    def on_confirm(self):
        """确认选择"""
        if not self.selected_names:
            messagebox.showwarning("提示", "请至少选择一个化合物", parent=self)
            return
        self.result = self.selected_names
        self.destroy()

    def on_cancel(self):
        """取消"""
        self.result = None
        self.destroy()

    def get_result(self):
        """获取选择结果"""
        self.wait_window()
        return self.result


class ErrorDialog(tk.Toplevel):
    """详细错误信息对话框"""

    def __init__(self, parent, title: str, message: str, details: str = ""):
        super().__init__(parent)
        self.title(title)
        self.geometry("550x400")
        self.configure(bg=Theme.BG)
        self.minsize(400, 300)

        self.transient(parent)
        self.grab_set()

        self.font_main = ("Microsoft YaHei UI", 10)
        self.font_header = ("Microsoft YaHei UI", 11, "bold")
        self.font_mono = ("Consolas", 10)

        # 居中
        self.update_idletasks()
        x = (self.winfo_screenwidth() - self.winfo_width()) // 2
        y = (self.winfo_screenheight() - self.winfo_height()) // 2
        self.geometry(f"+{x}+{y}")

        self.create_widgets(message, details)

    def create_widgets(self, message: str, details: str):
        main = tk.Frame(self, bg=Theme.BG)
        main.pack(fill=tk.BOTH, expand=True, padx=16, pady=16)
        main.rowconfigure(2, weight=1)
        main.columnconfigure(0, weight=1)

        # 错误图标 + 主消息
        header = tk.Frame(main, bg=Theme.BG)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 12))

        tk.Label(header, text="❌", bg=Theme.BG, fg=Theme.DANGER,
                font=("Microsoft YaHei UI", 24)).pack(side=tk.LEFT, padx=(0, 12))

        msg_frame = tk.Frame(header, bg=Theme.BG)
        msg_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)

        tk.Label(msg_frame, text="文件格式错误", bg=Theme.BG, fg=Theme.DANGER,
                font=self.font_header).pack(anchor=tk.W)
        tk.Label(msg_frame, text=message, bg=Theme.BG, fg=Theme.TEXT,
                font=self.font_main, wraplength=400, justify=tk.LEFT).pack(anchor=tk.W, pady=(4, 0))

        # 详细信息
        if details:
            tk.Label(main, text="详细信息:", bg=Theme.BG, fg=Theme.TEXT_MUTED,
                    font=("Microsoft YaHei UI", 9, "bold")).grid(row=1, column=0, sticky="w", pady=(8, 4))

            text_widget = tk.Text(main, wrap=tk.WORD, font=self.font_mono,
                                 bg=Theme.CARD, fg=Theme.TEXT, relief=tk.SOLID, bd=1,
                                 padx=8, pady=8, height=10)
            text_widget.grid(row=2, column=0, sticky="nsew")
            text_widget.insert(tk.END, details)
            text_widget.config(state=tk.DISABLED)

            scrollbar = ttk.Scrollbar(main, orient="vertical", command=text_widget.yview)
            text_widget.configure(yscrollcommand=scrollbar.set)
            scrollbar.grid(row=2, column=1, sticky="ns")

        # 确定按钮
        btn_frame = tk.Frame(main, bg=Theme.BG)
        btn_frame.grid(row=3, column=0, columnspan=2, sticky="e", pady=(12, 0))

        tk.Button(btn_frame, text="确定", command=self.destroy,
                 bg=Theme.PRIMARY, fg="white", font=self.font_main,
                 relief=tk.FLAT, padx=24, pady=6, cursor="hand2",
                 activebackground=Theme.PRIMARY_HOVER).pack()
