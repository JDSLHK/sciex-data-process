"""
SCIEX 定量数据处理 - 工具函数
"""
import os
from typing import Tuple, List


def get_output_folder(input_file: str) -> str:
    """从输入文件路径获取输出目录"""
    return os.path.dirname(os.path.abspath(input_file))


def get_output_path(input_file: str) -> str:
    """获取输出 Excel 文件的完整路径"""
    output_folder = get_output_folder(input_file)
    return os.path.join(output_folder, "Results.xlsx")


def format_log_message(level: str, message: str) -> str:
    """格式化日志消息"""
    from datetime import datetime
    timestamp = datetime.now().strftime("%H:%M:%S")
    return f"[{timestamp}] [{level}] {message}"


def check_file_readable(filepath: str) -> Tuple[bool, str]:
    """检查文件是否可读"""
    if not os.path.exists(filepath):
        return False, f"文件不存在: {filepath}"
    if not os.path.isfile(filepath):
        return False, f"路径不是文件: {filepath}"
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            f.read(1)
        return True, ""
    except UnicodeDecodeError:
        # 尝试其他编码
        try:
            with open(filepath, 'r', encoding='gbk') as f:
                f.read(1)
            return True, ""
        except Exception as e:
            return False, f"文件编码错误: {str(e)}"
    except Exception as e:
        return False, f"无法读取文件: {str(e)}"


def get_file_info(filepath: str) -> dict:
    """获取文件基本信息"""
    import os
    from datetime import datetime

    stat = os.stat(filepath)
    return {
        'name': os.path.basename(filepath),
        'size': stat.st_size,
        'size_human': format_file_size(stat.st_size),
        'modified': datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
    }


def format_file_size(size_bytes: int) -> str:
    """格式化文件大小"""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"
