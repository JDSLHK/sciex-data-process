# SciexDataProcess — SCIEX 定量结果快速整理

> **一键把 Mulquant 导出的定量数据变成规范 Excel 报告。** 自动提取标曲、WLS 加权拟合、输出多 sheet 结果表。

![软件界面](docs/screenshot_main.png)

**处理完成的样子**——3 个化合物、WLS 拟合、多 sheet 输出，3 秒内完成：

![处理结果](docs/screenshot_result.png)

**不想装 Python？** 前往 [Releases](../../releases/latest) 下载免安装版 `SciexDataProcess.exe`（Windows）。

## 😤 解决什么问题

SCIEX Triple Quad 的 Mulquant 导出数据是这样：一个几千行的 txt，标曲点、样品、内标全混在一起，每个化合物的标曲要手动挑出来拟合，算完还要排版成报告。

一个 20 化合物的靶向项目，手工整理 30 分钟起步，还容易抄错行。

这个工具把它压到 **3 秒**。

## ✨ 功能

- **读取 Mulquant 导出**：直接读 `.txt`（tab 分隔），自动校验必要列
- **自动识别定量离子对**：名称以 `_q` 结尾的自动识别；没有 `_q` 规则时弹窗多选（支持搜索、全选）
- **WLS 加权最小二乘拟合**：
  - 线性范围 ≤ 100 → 权重 1/x
  - 线性范围 > 100 → 权重 1/x²
  - 自动过滤浓度为 0 或负数的无效点
  - **输出每个标曲点的回算浓度与偏差 %RE**——判断标曲质量看 %RE，别只看 R²
- **多 sheet 结果输出**（`Results.xlsx`）：

| Sheet | 内容 |
|-------|------|
| RawData | 原始数据完整备份 |
| 定量结果表 | 各化合物在各样品中的计算浓度 |
| 标准曲线 | RT、MRM、R²、拟合方程、线性范围汇总 |
| `<化合物名>` | 每个化合物单独的标曲 + QC 明细，**含回算浓度与偏差 %RE**（按点核查标曲质量） |

- **文件拖放**：装不装 `tkinterdnd2` 都能用（装了可拖放，不装点按钮选文件）
- **彩色实时日志 + 后台线程**：处理大文件界面不卡

## 🚀 安装与运行

```bash
pip install -r requirements.txt
python main.py
```

依赖：`pandas`、`statsmodels`、`openpyxl`；可选 `tkinterdnd2`（拖放支持）。

**试跑演示数据**：

```bash
python main.py
# 选择 examples/demo_mulquant.txt，点击"开始处理"
```

`examples/demo_mulquant.txt` 是匿名化的示例数据（3 个化合物、15 个标曲点、8 个样品），可直接用来验证安装是否正常。

## 📋 使用流程

```
Mulquant 导出 .txt  →  选择文件（或拖放）  →  开始处理  →  Results.xlsx
```

1. 在 SCIEX OS / Multiquant 中导出定量结果（tab 分隔 txt）
2. 打开工具，选择或拖入文件
3. 若化合物无 `_q` 命名，在弹窗中勾选定量离子对
4. 同目录生成 `Results.xlsx`

## ⚠️ 注意

- 本工具**与 AB Sciex 公司无关**，是个人开发的第三方数据处理脚本，不提供官方支持
- 输入文件需包含列：`Component Name`、`Sample Name`、`Sample Type`、`Used`、`Area`、`Actual Concentration`、`Calculated Concentration`、`Mass Info`、`Retention Time`
- 标曲点少于 2 个的化合物会提示"标曲点不足"

## 📄 License

[MIT](LICENSE)
