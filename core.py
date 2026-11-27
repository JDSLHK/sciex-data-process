"""
SCIEX 定量数据处理核心逻辑
从 sciex_process_HMO.py 提取并封装
"""
import pandas as pd
import statsmodels.api as sm
from typing import List, Dict, Tuple, Optional


# 期望的列名（用于验证）
REQUIRED_COLUMNS = [
    'Component Name',
    'Sample Name',
    'Sample Type',
    'Used',
    'Area',
    'Actual Concentration',
    'Calculated Concentration',
    'Mass Info',
    'Retention Time',
]

SAMPLE_TYPES = ['Standard', 'Unknown', 'Quality Control', 'Solvent']


def validate_columns(df: pd.DataFrame) -> Tuple[bool, List[str], List[str]]:
    """
    验证 DataFrame 是否包含必要的列

    Returns:
        (是否通过, 缺失列列表, 实际列列表)
    """
    actual_cols = df.columns.tolist()
    missing_cols = [col for col in REQUIRED_COLUMNS if col not in actual_cols]
    return len(missing_cols) == 0, missing_cols, actual_cols


def read_input_file(filepath: str) -> pd.DataFrame:
    """读取 Mulquant 导出的 txt 文件"""
    df = pd.read_table(filepath)
    return df


def get_unique_compounds(df: pd.DataFrame) -> pd.DataFrame:
    """
    获取所有不重复的化合物信息
    返回包含 Component Name, Mass Info, Retention Time 的 DataFrame
    """
    compounds = df[['Component Name', 'Mass Info', 'Retention Time']].drop_duplicates()
    compounds = compounds.reset_index(drop=True)
    return compounds


def filter_quantitative_compounds(df: pd.DataFrame) -> pd.DataFrame:
    """筛选名称以 _q 结尾的定量离子对"""
    return df.loc[df['Component Name'].str.endswith('_q')]


def wls_fit(x: pd.Series, y: pd.Series) -> List:
    """
    加权最小二乘拟合

    Returns:
        [r_squared, slope, intercept, range_str]
    """
    X = sm.add_constant(x)
    x_list = x.tolist()
    linear_range = max(x_list) / min(x_list)
    range_str = f'{min(x_list)}-{max(x_list)}'

    if linear_range <= 100:
        weights = 1 / x
    else:
        weights = 1 / (x ** 2)

    wls_model = sm.WLS(y, X, weights=weights)
    results = wls_model.fit()

    rsquared = round(results.rsquared, 5)
    intercept = round(results.params.iloc[0], 5)
    slope = round(results.params.iloc[1], 5)

    return [rsquared, slope, intercept, range_str]


def linear_fit(df: pd.DataFrame, cpt_name: str) -> List:
    """
    获取指定化合物的标准曲线拟合信息

    Returns:
        [r_squared, slope, intercept, equation_str, range_str]
    """
    df_pick = df.loc[
        (df['Used'] == True) &
        (df['Component Name'] == cpt_name) &
        (df['Sample Type'] == SAMPLE_TYPES[0])
    ]

    if df_pick.empty:
        return [None, None, None, "无标曲数据", "N/A"]

    X = df_pick['Actual Concentration']
    Y = df_pick['Area']

    # 过滤掉浓度为0或负数的点
    valid = (X > 0) & (Y > 0)
    X = X[valid]
    Y = Y[valid]

    if len(X) < 2:
        return [None, None, None, "标曲点不足", "N/A"]

    rsquared, slope, intercept, range_str = wls_fit(X, Y)
    equation = f'Y = {slope} X + {intercept}'
    return [rsquared, slope, intercept, equation, range_str]


def pick_unknown(df: pd.DataFrame, cpt_name: str) -> Tuple[List[str], List]:
    """
    提取未知样品的浓度计算结果

    Returns:
        (columns_list, info_list)
    """
    df_pick = df.loc[
        (df['Used'] == True) &
        (df['Component Name'] == cpt_name) &
        (df['Sample Type'] == SAMPLE_TYPES[1])
    ]

    sp_names = df_pick['Sample Name'].tolist()
    mass_info = df_pick['Mass Info'].iloc[0] if not df_pick.empty else ""
    cal_con = df_pick['Calculated Concentration'].tolist()

    columns = ['Component Name', 'Mass Info'] + sp_names
    info_list = [cpt_name, mass_info] + cal_con
    return columns, info_list


def pick_std(df: pd.DataFrame, cpt_name: str) -> Tuple[float, str, pd.DataFrame]:
    """
    提取标曲和质控样品信息

    Returns:
        (RT, MRM_info, df_pick)
    """
    df_pick = df.loc[
        (df['Used'] == True) &
        (df['Component Name'] == cpt_name) &
        (df['Sample Type'] != SAMPLE_TYPES[1])
    ]

    if df_pick.empty:
        return 0.0, "", df_pick

    rt = df_pick['Retention Time'].iloc[0]
    mrm = df_pick['Mass Info'].iloc[0]
    return rt, mrm, df_pick


def process_data(df: pd.DataFrame, cpt_names: List[str], output_path: str) -> Dict:
    """
    处理数据并生成 Excel 结果文件

    Args:
        df: 筛选后的定量离子 DataFrame
        cpt_names: 要处理的化合物名称列表
        output_path: 输出 Excel 文件路径

    Returns:
        处理结果统计信息
    """
    infolists_sp = []
    cols_sp = []
    infolists_std = []
    cols_std = ['Name', 'RT', 'Mass Info', 'R2', '拟合方程', 'Range']

    results = {
        'total': len(cpt_names),
        'success': 0,
        'failed': 0,
        'details': []
    }

    # 收集每个化合物的详细 DataFrame，用于写入单独 sheet
    compound_sheets = {}  # {sheet_name: df}

    for cpt_name in cpt_names:
        try:
            # 获取标品信息（标曲 + QC）
            rt, mrm, df_std = pick_std(df, cpt_name)

            # 获取标准曲线拟合信息
            fit_result = linear_fit(df, cpt_name)
            r_squared, slope, intercept, equation, range_str = fit_result

            # 保存该化合物的详细数据到单独 sheet，并附加回算偏差列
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

            # 整合标准曲线信息
            infolists_std.append([cpt_name, rt, mrm, r_squared, equation, range_str])

            # 获取未知样品信息
            cols_sp, info_list = pick_unknown(df, cpt_name)
            cols_sp.append('Retention Time')
            info_list.append(rt)
            infolists_sp.append(info_list)

            results['success'] += 1
            results['details'].append({
                'name': cpt_name,
                'status': 'success',
                'r2': r_squared,
                'equation': equation
            })
        except Exception as e:
            results['failed'] += 1
            results['details'].append({
                'name': cpt_name,
                'status': 'failed',
                'error': str(e)
            })

    # 生成 DataFrame
    rlt_sp = pd.DataFrame(infolists_sp, columns=cols_sp)
    rlt_std = pd.DataFrame(infolists_std, columns=cols_std)

    # 写入 Excel（包含每个化合物的单独 sheet）
    with pd.ExcelWriter(output_path, engine="openpyxl", mode='a', if_sheet_exists='replace') as writer:
        rlt_sp.to_excel(writer, sheet_name="定量结果表", index=None)
        rlt_std.to_excel(writer, sheet_name="标准曲线", index=None)
        # 写入每个化合物的详细数据
        for cpt_name, df_cpt in compound_sheets.items():
            df_cpt.to_excel(writer, sheet_name=cpt_name, index=None)

    return results
