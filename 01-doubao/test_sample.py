#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试脚本：生成测试数据并验证程序功能
"""
import pandas as pd
import numpy as np
import os

def generate_test_data(output_path='test_data.csv'):
    """生成测试数据"""
    np.random.seed(42)
    
    # 时间序列
    time = pd.date_range(start='2024-01-01 00:00:00', periods=1000, freq='100ms')
    
    # 生成带噪声的信号
    t = np.linspace(0, 10, 1000)
    
    # 电压信号（带噪声）
    voltage = 220 + 10 * np.sin(2 * np.pi * 1 * t) + np.random.normal(0, 2, 1000)
    
    # 电流信号（带噪声和一些异常值）
    current = 5 + 2 * np.sin(2 * np.pi * 0.5 * t) + np.random.normal(0, 0.3, 1000)
    current[200:210] = current[200:210] * 1.5  # 添加一些异常值
    
    # 功率信号
    power = voltage * current / 1000
    
    # 温度信号
    temperature = 25 + 10 * np.sin(2 * np.pi * 0.1 * t) + np.random.normal(0, 0.5, 1000)
    
    # 压力信号
    pressure = 1.0 + 0.2 * np.sin(2 * np.pi * 0.2 * t) + np.random.normal(0, 0.02, 1000)
    
    # 创建DataFrame
    df = pd.DataFrame({
        '时间': time,
        '电压(V)': voltage,
        '电流(A)': current,
        '功率(kW)': power,
        '温度(℃)': temperature,
        '压力(MPa)': pressure
    })
    
    # 添加一些缺失值
    df.loc[100:105, '电压(V)'] = np.nan
    df.loc[300:302, '电流(A)'] = np.nan
    
    # 保存为CSV
    df.to_csv(output_path, index=False, encoding='utf-8-sig')
    print(f"测试数据已生成: {output_path}")
    print(f"数据形状: {df.shape}")
    print("\n数据预览:")
    print(df.head())
    
    # 保存为Excel
    excel_path = output_path.replace('.csv', '.xlsx')
    df.to_excel(excel_path, index=False)
    print(f"\nExcel格式已生成: {excel_path}")
    
    return df

def test_core_modules():
    """测试核心模块"""
    print("\n=== 测试核心模块 ===")
    
    # 测试数据导入
    from app.core.data_importer import DataImporter
    importer = DataImporter()
    
    df = importer.import_file_sync('test_data.csv')
    print(f"\n数据导入测试: {len(df)} 行")
    
    # 测试数据处理
    from app.core.data_processor import DataProcessor
    processor = DataProcessor()
    
    # 缺失值处理
    df_clean = DataProcessor.handle_missing_values(df, strategy='interpolate')
    print(f"缺失值处理后: {df_clean.isnull().sum().sum()} 个缺失值")
    
    # 异常值过滤
    df_filtered = DataProcessor.filter_outliers(df_clean, columns=['电流(A)'])
    print(f"异常值过滤后: {len(df_filtered)} 行")
    
    # 数据平滑
    df_smoothed = DataProcessor.smooth_data(df_filtered, columns=['电压(V)', '电流(A)'], window_size=11)
    print(f"数据平滑完成")
    
    # 测试统计计算
    stats = DataProcessor.calculate_statistics(df_smoothed, columns=['电压(V)', '电流(A)', '功率(kW)'])
    print("\n统计信息:")
    for col, s in stats.items():
        print(f"  {col}: 均值={s['mean']:.2f}, 标准差={s['std']:.2f}")
    
    print("\n=== 所有模块测试通过 ===")

if __name__ == '__main__':
    generate_test_data()
    test_core_modules()
