#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成示例测试数据
"""

import pandas as pd
import numpy as np
from pathlib import Path


def generate_time_series_data(n_points=1000, noise_level=0.1):
    """生成时间序列数据"""
    # 时间轴
    time = np.linspace(0, 10, n_points)
    
    # 温度数据 - 带趋势和噪声
    temperature = 25 + 10 * np.sin(time) + 2 * time + np.random.normal(0, noise_level * 5, n_points)
    
    # 压力数据 - 带脉冲
    pressure = 100 + 20 * np.cos(time * 0.5) + np.random.normal(0, noise_level * 10, n_points)
    # 添加一些异常值
    outlier_indices = np.random.choice(n_points, size=10, replace=False)
    pressure[outlier_indices] += np.random.choice([-1, 1], size=10) * np.random.uniform(30, 50, 10)
    
    # 流量数据 - 阶梯变化
    flow_rate = 50 + np.floor(time / 2) * 10 + np.random.normal(0, noise_level * 3, n_points)
    
    # 电压数据 - 衰减振荡
    voltage = 220 + 30 * np.exp(-time / 5) * np.sin(time * 3) + np.random.normal(0, noise_level * 5, n_points)
    
    # 电流数据
    current = 5 + 2 * np.sin(time * 0.8) + np.random.normal(0, noise_level * 0.5, n_points)
    
    # 功率
    power = voltage * current / 1000 + np.random.normal(0, noise_level * 10, n_points)
    
    # 转速
    speed = 3000 + 500 * np.sin(time * 0.3) + np.random.normal(0, noise_level * 50, n_points)
    
    # 创建 DataFrame
    df = pd.DataFrame({
        '时间': time,
        '温度': temperature,
        '压力': pressure,
        '流量': flow_rate,
        '电压': voltage,
        '电流': current,
        '功率': power,
        '转速': speed,
    })
    
    return df


def generate_multi_test_data(n_tests=3, n_points=500):
    """生成多组测试数据"""
    all_data = []
    
    for test_id in range(1, n_tests + 1):
        df = generate_time_series_data(n_points=n_points, noise_level=0.1 + test_id * 0.05)
        df['测试编号'] = f'Test_{test_id}'
        df['批次'] = f'Batch_{(test_id - 1) // 2 + 1}'
        all_data.append(df)
    
    return pd.concat(all_data, ignore_index=True)


def generate_data_with_gaps(n_points=500, gap_ratio=0.1):
    """生成带缺失值的数据"""
    df = generate_time_series_data(n_points=n_points)
    
    # 随机插入缺失值
    n_gaps = int(n_points * gap_ratio)
    for col in ['温度', '压力', '流量']:
        gap_indices = np.random.choice(n_points, size=n_gaps, replace=False)
        df.loc[gap_indices, col] = np.nan
    
    return df


def main():
    # 创建输出目录
    output_dir = Path(__file__).parent / 'sample_data'
    output_dir.mkdir(exist_ok=True)
    
    print("生成示例数据...")
    
    # 1. 基础时间序列数据
    print("1. 生成基础时间序列数据 (sample_data_1.csv)")
    df1 = generate_time_series_data(n_points=1000)
    df1.to_csv(output_dir / 'sample_data_1.csv', index=False, encoding='utf-8-sig')
    
    # 2. 多测试数据
    print("2. 生成多测试数据 (sample_data_multi.xlsx)")
    df2 = generate_multi_test_data(n_tests=3, n_points=500)
    with pd.ExcelWriter(output_dir / 'sample_data_multi.xlsx', engine='openpyxl') as writer:
        # 按测试编号分工作表
        for test_id in df2['测试编号'].unique():
            test_df = df2[df2['测试编号'] == test_id].drop(columns=['测试编号', '批次'])
            test_df.to_excel(writer, sheet_name=test_id, index=False)
    
    # 3. 带缺失值的数据
    print("3. 生成带缺失值的数据 (sample_data_with_gaps.csv)")
    df3 = generate_data_with_gaps(n_points=500, gap_ratio=0.1)
    df3.to_csv(output_dir / 'sample_data_with_gaps.csv', index=False, encoding='utf-8-sig')
    
    # 4. 大文件数据
    print("4. 生成大文件数据 (sample_data_large.csv)")
    df4 = generate_time_series_data(n_points=50000)
    df4.to_csv(output_dir / 'sample_data_large.csv', index=False, encoding='utf-8-sig')
    
    # 5. 英文列名数据（测试字段映射）
    print("5. 生成英文列名数据 (sample_data_english.csv)")
    df5 = generate_time_series_data(n_points=1000)
    df5.columns = ['Time', 'Temperature', 'Pressure', 'FlowRate', 
                   'Voltage', 'Current', 'Power', 'Speed']
    df5.to_csv(output_dir / 'sample_data_english.csv', index=False, encoding='utf-8-sig')
    
    print(f"\n示例数据已生成到: {output_dir}")
    print("\n文件列表:")
    for f in sorted(output_dir.glob('*')):
        size = f.stat().st_size / 1024
        print(f"  - {f.name} ({size:.1f} KB)")


if __name__ == '__main__':
    main()
