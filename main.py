"""
SCIEX 定量结果快速整理
基于 Mulquant 导出数据，自动提取标准曲线、定量结果
"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import os
import sys
import threading
import queue

# tkinterdnd2 拖放支持
try:
    from tkinterdnd2 import TkinterDnD, DND_FILES
    HAS_DND = True
except ImportError:
    HAS_DND = False

# 添加当前目录到路径，确保导入成功
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core import (
    read_input_file, validate_columns, filter_quantitative_compounds,
    get_unique_compounds, process_data, REQUIRED_COLUMNS
)
from utils import (
    get_output_path, get_output_folder, format_log_message,
    check_file_readable, get_file_info
)
from dialogs import CompoundSelectorDialog, ErrorDialog


class Theme:
    """现代化配色方案 - 科学工具风格"""
    BG = "#f0f2f5"
    CARD = "#ffffff"
    PRIMARY = "#2563eb"
    PRIMARY_HOVER = "#1d4ed8"
    SUCCESS = "#059669"
    DANGER = "#dc2626"
    WARNING = "#d97706"
    TEXT = "#1f2937"
    TEXT_MUTED = "#6b7280"
    BORDER = "#e5e7eb"
    HEADER_BG = "#1e40af"
    ACCENT = "#0891b2"
    INPUT_BG = "#fafafa"
    LOG_BG = "#1e293b"
    LOG_TEXT = "#e2e8f0"
    LOG_INFO = "#60a5fa"
    LOG_SUCCESS = "#34d399"
    LOG_WARNING = "#fbbf24"
    LOG_ERROR = "#f87171"


class SciexProcessorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("SCIEX 定量结果快速整理")
        self.root.geometry("900x700")
        self.root.configure(bg=Theme.BG)
        self.root.minsize(700, 500)

        # DPI 感知
        try:
            from ctypes import windll
            windll.shcore.SetProcessDpiAwareness(1)
        except:
            pass

        # 字体
        self.font_main = ("Microsoft YaHei UI", 10)
        self.font_header = ("Microsoft YaHei UI", 11, "bold")
        self.font_title = ("Microsoft YaHei UI", 16, "bold")
        self.font_mono = ("Consolas", 10)
        self.font_small = ("Microsoft YaHei UI", 9)
        self.font_log = ("Consolas", 10)

        self.setup_styles()
        self.create_widgets()

        # 状态变量
        self.current_file = None
        self.is_processing = False
        self.dialog_queue = queue.Queue()  # 用于线程间对话框通信

        # 拖放支持
        self.setup_drag_drop()

    def setup_styles(self):
        style = ttk.Style()
        style.theme_use('clam')

        style.configure("Card.TFrame", background=Theme.CARD)
        style.configure("Title.TLabel", background=Theme.BG, foreground=Theme.TEXT, font=self.font_title)
        style.configure("Header.TLabel", background=Theme.BG, foreground=Theme.TEXT, font=self.font_header)
        style.configure("Normal.TLabel", background=Theme.BG, foreground=Theme.TEXT, font=self.font_main)

        style.configure("Primary.TButton",
                       background=Theme.PRIMARY, foreground="white", font=self.font_main, padding=(20, 8))
        style.map("Primary.TButton", background=[("active", Theme.PRIMARY_HOVER)])

        style.configure("Secondary.TButton",
                       background=Theme.CARD, foreground=Theme.TEXT, font=self.font_main, padding=(16, 6))
        style.map("Secondary.TButton", background=[("active", Theme.BORDER)])

    def create_widgets(self):
        # 主框架
        main = tk.Frame(self.root, bg=Theme.BG)
        main.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(2, weight=1)

        # === 标题栏 ===
        header = tk.Frame(main, bg=Theme.HEADER_BG, height=56)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        header.pack_propagate(False)
        header.columnconfigure(0, weight=1)

        tk.Label(header, text="SCIEX 定量结果快速整理", bg=Theme.HEADER_BG, fg="white",
                font=self.font_title).pack(side=tk.LEFT, padx=16, pady=8)
        tk.Label(header, text="Mulquant 导出数据 · 自动拟合 · 一键整理",
                bg=Theme.HEADER_BG, fg="#93c5fd", font=self.font_small).pack(side=tk.LEFT, padx=4, pady=8)

        # === 文件选择区域 ===
        file_card = tk.Frame(main, bg=Theme.CARD, highlightbackground=Theme.BORDER,
                             highlightthickness=1, bd=0)
        file_card.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        file_card.columnconfigure(0, weight=1)

        file_header = tk.Frame(file_card, bg=Theme.PRIMARY, height=40)
        file_header.pack(fill=tk.X)
        file_header.pack_propagate(False)
        tk.Label(file_header, text="数据文件", bg=Theme.PRIMARY, fg="white",
                font=self.font_header).pack(side=tk.LEFT, padx=12, pady=6)

        file_content = tk.Frame(file_card, bg=Theme.CARD)
        file_content.pack(fill=tk.X, padx=12, pady=12)
        file_content.columnconfigure(1, weight=1)

        # 文件路径
        tk.Label(file_content, text="文件路径:", bg=Theme.CARD, font=self.font_main).grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.file_path_var = tk.StringVar(value="请将 Mulquant 导出的 .txt 文件拖放到此处，或点击选择")
        self.file_entry = tk.Entry(file_content, textvariable=self.file_path_var, font=self.font_mono,
                                  relief=tk.SOLID, bd=1, bg=Theme.INPUT_BG, state="readonly")
        self.file_entry.grid(row=0, column=1, sticky="ew", padx=(0, 8))

        tk.Button(file_content, text="选择文件", command=self.select_file,
                 bg=Theme.PRIMARY, fg="white", font=self.font_small,
                 relief=tk.FLAT, padx=16, pady=4, cursor="hand2",
                 activebackground=Theme.PRIMARY_HOVER).grid(row=0, column=2)

        # 文件信息
        self.file_info_var = tk.StringVar(value="")
        tk.Label(file_content, textvariable=self.file_info_var, bg=Theme.CARD,
                fg=Theme.TEXT_MUTED, font=self.font_small).grid(row=1, column=0, columnspan=3, sticky="w", pady=(8, 0))

        # === 日志区域 ===
        log_card = tk.Frame(main, bg=Theme.LOG_BG, highlightbackground=Theme.BORDER,
                            highlightthickness=1, bd=0)
        log_card.grid(row=2, column=0, sticky="nsew", pady=(0, 10))
        log_card.rowconfigure(1, weight=1)
        log_card.columnconfigure(0, weight=1)

        log_header = tk.Frame(log_card, bg="#0f172a", height=36)
        log_header.grid(row=0, column=0, sticky="ew")
        log_header.pack_propagate(False)
        tk.Label(log_header, text="处理日志", bg="#0f172a", fg="#94a3b8",
                font=self.font_header).pack(side=tk.LEFT, padx=12, pady=6)

        # 日志文本框
        self.log_text = tk.Text(log_card, wrap=tk.WORD, font=self.font_log,
                               bg=Theme.LOG_BG, fg=Theme.LOG_TEXT, relief=tk.FLAT,
                               padx=10, pady=10, state=tk.DISABLED)
        self.log_text.grid(row=1, column=0, sticky="nsew")

        log_scrollbar = ttk.Scrollbar(log_card, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scrollbar.set)
        log_scrollbar.grid(row=1, column=1, sticky="ns")

        # === 按钮区域 ===
        btn_frame = tk.Frame(main, bg=Theme.BG)
        btn_frame.grid(row=3, column=0, sticky="ew", pady=(0, 10))

        self.process_btn = tk.Button(btn_frame, text="▶ 开始处理", command=self.start_processing,
                                    bg=Theme.SUCCESS, fg="white", font=self.font_header,
                                    relief=tk.FLAT, padx=32, pady=10, cursor="hand2",
                                    activebackground="#047857")
        self.process_btn.pack(side=tk.LEFT, padx=(0, 12))

        self.open_folder_btn = tk.Button(btn_frame, text="打开结果文件夹", command=self.open_result_folder,
                                        bg=Theme.CARD, fg=Theme.TEXT, font=self.font_main,
                                        relief=tk.SOLID, bd=1, padx=20, pady=8, cursor="hand2",
                                        state=tk.DISABLED)
        self.open_folder_btn.pack(side=tk.LEFT)

        # === 状态栏 ===
        status_frame = tk.Frame(main, bg=Theme.CARD)
        status_frame.grid(row=4, column=0, sticky="ew")
        status_frame.columnconfigure(0, weight=1)

        self.status_var = tk.StringVar(value="就绪 - 请选择数据文件")
        tk.Label(status_frame, textvariable=self.status_var, bg=Theme.CARD, fg=Theme.TEXT_MUTED,
                font=self.font_small, anchor=tk.W, padx=10, pady=8).grid(row=0, column=0, sticky="w")

    def setup_drag_drop(self):
        """设置拖放支持"""
        if HAS_DND:
            self.root.drop_target_register(DND_FILES)
            self.root.dnd_bind('<<Drop>>', self.on_drop)
        else:
            self.log_warning("拖放功能未启用，请安装 tkinterdnd2: pip install tkinterdnd2")

    def on_drop(self, event):
        """处理文件拖放"""
        filepath = event.data.strip('{}').strip('"')
        if filepath.lower().endswith('.txt'):
            self.load_file(filepath)
        else:
            messagebox.showwarning("提示", "请拖放 .txt 格式的 Mulquant 导出文件")

    def select_file(self):
        """打开文件选择对话框"""
        filepath = filedialog.askopenfilename(
            title="选择 Mulquant 导出文件",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        if filepath:
            self.load_file(filepath)

    def load_file(self, filepath: str):
        """加载文件"""
        # 检查文件可读性
        ok, err = check_file_readable(filepath)
        if not ok:
            messagebox.showerror("错误", f"无法读取文件:\n{err}")
            return

        self.current_file = filepath
        self.file_path_var.set(filepath)

        # 显示文件信息
        info = get_file_info(filepath)
        self.file_info_var.set(f"文件名: {info['name']}  |  大小: {info['size_human']}  |  修改时间: {info['modified']}")

        self.log_clear()
        self.log_info(f"已选择文件: {filepath}")
        self.log_info(f"文件大小: {info['size_human']}")
        self.status_var.set("文件已加载，点击「开始处理」")

        # 启用处理按钮
        self.process_btn.config(state=tk.NORMAL)

    def start_processing(self):
        """开始处理数据"""
        if not self.current_file:
            messagebox.showwarning("提示", "请先选择数据文件")
            return

        if self.is_processing:
            return

        # 在后台线程中处理，避免阻塞 GUI
        thread = threading.Thread(target=self.process_worker, daemon=True)
        thread.start()

    def process_worker(self):
        """处理数据的工作线程"""
        self.is_processing = True
        self.root.after(0, self.set_processing_ui, True)

        try:
            self.log_info("=" * 50)
            self.log_info("开始处理数据...")

            # 1. 读取文件
            self.log_info("正在读取数据文件...")
            df = read_input_file(self.current_file)
            self.log_success(f"成功读取数据，共 {len(df)} 行，{len(df.columns)} 列")

            # 2. 验证列名
            self.log_info("正在验证文件格式...")
            ok, missing_cols, actual_cols = validate_columns(df)
            if not ok:
                details = f"缺少的列:\n"
                for col in missing_cols:
                    details += f"  ✗ {col}\n"
                details += f"\n文件实际包含的列 ({len(actual_cols)} 个):\n"
                for col in actual_cols:
                    mark = "✓" if col in REQUIRED_COLUMNS else "○"
                    details += f"  {mark} {col}\n"
                details += f"\n期望的列 ({len(REQUIRED_COLUMNS)} 个):\n"
                for col in REQUIRED_COLUMNS:
                    mark = "✓" if col in actual_cols else "✗"
                    details += f"  {mark} {col}\n"

                self.root.after(0, lambda: self.show_error_dialog(
                    f"缺少必要列: {', '.join(missing_cols)}", details
                ))
                return

            self.log_success("文件格式验证通过")

            # 3. 获取所有化合物
            self.log_info("正在提取化合物信息...")
            all_compounds = get_unique_compounds(df)
            self.log_info(f"共检测到 {len(all_compounds)} 个不重复化合物")

            # 4. 筛选定量离子对
            df_q = filter_quantitative_compounds(df)
            cpt_names = df_q['Component Name'].unique().tolist()

            if cpt_names:
                self.log_success(f"检测到 {len(cpt_names)} 个定量离子对 (_q)")
                for name in cpt_names:
                    self.log_info(f"  • {name}")
            else:
                self.log_warning("未检测到以 '_q' 结尾的定量离子对")
                self.log_info("弹出化合物选择对话框...")

                # 在主线程中弹出对话框，使用 queue 等待结果
                self.dialog_queue = queue.Queue()

                def show_dialog():
                    dialog = CompoundSelectorDialog(self.root, all_compounds)
                    result = dialog.get_result()
                    self.dialog_queue.put(result)

                self.root.after(0, show_dialog)

                # 等待对话框结果
                result = self.dialog_queue.get(block=True)

                if result is None:
                    self.log_info("用户取消了选择")
                    return

                cpt_names = result
                # 筛选选中的化合物
                df_q = df[df['Component Name'].isin(cpt_names)]
                self.log_success(f"用户选择了 {len(cpt_names)} 个化合物")

            # 5. 导出原始数据
            output_path = get_output_path(self.current_file)
            self.log_info(f"结果将保存至: {output_path}")

            self.log_info("正在导出原始数据...")
            df.to_excel(output_path, sheet_name='RawData', index=None)
            self.log_success("原始数据导出完成")

            # 6. 逐个化合物处理
            self.log_info("正在逐个化合物处理...")
            self.log_info("-" * 40)

            results = self.process_compounds(df_q, cpt_names, output_path)

            # 7. 完成
            self.log_info("-" * 40)
            self.log_success("处理完成！")
            self.log_info(f"成功: {results['success']} 个化合物")
            if results['failed'] > 0:
                self.log_warning(f"失败: {results['failed']} 个化合物")

            self.log_info(f"结果文件: {output_path}")
            self.log_info("=" * 50)

            self.root.after(0, lambda: self.status_var.set(
                f"处理完成！成功 {results['success']} 个，失败 {results['failed']} 个"
            ))
            self.root.after(0, lambda: self.open_folder_btn.config(state=tk.NORMAL))

        except Exception as e:
            self.log_error(f"处理过程中发生错误: {str(e)}")
            import traceback
            self.log_error(traceback.format_exc())
            self.root.after(0, lambda: self.status_var.set(f"处理失败: {str(e)}"))

        finally:
            self.is_processing = False
            self.root.after(0, self.set_processing_ui, False)

    def process_compounds(self, df_q, cpt_names, output_path):
        """逐个处理化合物（在主线程中调用 core.process_data）"""
        # 由于 pandas ExcelWriter 需要在线程中小心使用，这里直接调用
        results = {
            'total': len(cpt_names),
            'success': 0,
            'failed': 0,
            'details': []
        }

        from core import pick_std, linear_fit, pick_unknown
        import pandas as pd

        infolists_sp = []
        cols_sp = []
        infolists_std = []
        cols_std = ['Name', 'RT', 'Mass Info', 'R2', '拟合方程', 'Range']

        # 收集每个化合物的详细 DataFrame，用于写入单独 sheet
        compound_sheets = {}

        for i, cpt_name in enumerate(cpt_names):
            self.log_info(f"[{i+1}/{len(cpt_names)}] 正在处理: {cpt_name} ...")

            try:
                # 获取标品信息（标曲 + QC）
                rt, mrm, df_std = pick_std(df_q, cpt_name)

                # 获取标准曲线拟合信息
                fit_result = linear_fit(df_q, cpt_name)
                r2, slope, intercept, equation, range_str = fit_result

                # 保存该化合物的详细数据到单独 sheet，附加回算偏差列
                if not df_std.empty:
                    df_out = df_std.copy()
                    if slope is not None and intercept is not None and slope != 0:
                        mask = (
                            (df_out['Used'] == True) &
                            (df_out['Actual Concentration'] > 0) &
                            (df_out['Area'] > 0)
                        )
                        if mask.any():
                            actual = df_out.loc[mask, 'Actual Concentration'].astype(float)
                            back = (df_out.loc[mask, 'Area'].astype(float) - intercept) / slope
                            re = (back - actual) / actual * 100
                            df_out.loc[mask, '回算浓度'] = back.round(4)
                            df_out.loc[mask, '偏差%RE'] = re.round(2)
                    compound_sheets[cpt_name] = df_out
                    self.log_info(f"  已提取标曲/QC 数据: {len(df_out)} 行")

                if r2 is not None:
                    self.log_success(f"  拟合方程: {equation}")
                    self.log_info(f"  R² = {r2}, 线性范围: {range_str}")
                else:
                    self.log_warning(f"  拟合失败: {equation}")

                # 整合标准曲线信息
                infolists_std.append([cpt_name, rt, mrm, r2, equation, range_str])

                # 获取未知样品信息
                cols_sp, info_list = pick_unknown(df_q, cpt_name)
                cols_sp.append('Retention Time')
                info_list.append(rt)
                infolists_sp.append(info_list)

                results['success'] += 1

            except Exception as e:
                self.log_error(f"  处理失败: {str(e)}")
                results['failed'] += 1

        # 生成 DataFrame 并写入 Excel（包含每个化合物的单独 sheet）
        try:
            rlt_sp = pd.DataFrame(infolists_sp, columns=cols_sp)
            rlt_std = pd.DataFrame(infolists_std, columns=cols_std)

            with pd.ExcelWriter(output_path, engine="openpyxl", mode='a', if_sheet_exists='replace') as writer:
                rlt_sp.to_excel(writer, sheet_name="定量结果表", index=None)
                rlt_std.to_excel(writer, sheet_name="标准曲线", index=None)
                # 写入每个化合物的详细数据到单独 sheet
                for cpt_name, df_cpt in compound_sheets.items():
                    df_cpt.to_excel(writer, sheet_name=cpt_name, index=None)

            self.log_success(f"定量结果表和标准曲线已写入 Excel")
            self.log_success(f"共写入 {len(compound_sheets)} 个化合物详细数据 sheet")
        except Exception as e:
            self.log_error(f"写入 Excel 失败: {str(e)}")

        return results

    def set_processing_ui(self, processing: bool):
        """设置处理中的 UI 状态"""
        if processing:
            self.process_btn.config(text="⏳ 处理中...", state=tk.DISABLED, bg=Theme.WARNING)
            self.status_var.set("正在处理数据，请稍候...")
        else:
            self.process_btn.config(text="▶ 开始处理", state=tk.NORMAL, bg=Theme.SUCCESS)

    def show_error_dialog(self, message: str, details: str):
        """显示详细错误对话框"""
        ErrorDialog(self.root, "文件格式错误", message, details)

    def open_result_folder(self):
        """打开结果文件夹"""
        if self.current_file:
            folder = get_output_folder(self.current_file)
            os.startfile(folder)

    # === 日志方法 ===
    def log_clear(self):
        """清空日志"""
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)

    def log_append(self, message: str, color: str = None):
        """追加日志"""
        self.log_text.config(state=tk.NORMAL)
        if color:
            # 使用标签设置颜色
            tag_name = f"color_{color.lstrip('#')}"
            if tag_name not in self.log_text.tag_names():
                self.log_text.tag_config(tag_name, foreground=color)
            self.log_text.insert(tk.END, message + "\n", tag_name)
        else:
            self.log_text.insert(tk.END, message + "\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def log_info(self, message: str):
        self.log_append(format_log_message("INFO", message), Theme.LOG_INFO)

    def log_success(self, message: str):
        self.log_append(format_log_message("OK", message), Theme.LOG_SUCCESS)

    def log_warning(self, message: str):
        self.log_append(format_log_message("WARN", message), Theme.LOG_WARNING)

    def log_error(self, message: str):
        self.log_append(format_log_message("ERR", message), Theme.LOG_ERROR)


def main():
    if HAS_DND:
        root = TkinterDnD.Tk()
    else:
        root = tk.Tk()
    app = SciexProcessorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
