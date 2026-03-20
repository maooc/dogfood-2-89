import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import os

def generate_sample_data(output_dir: str = "sample_data"):
    os.makedirs(output_dir, exist_ok=True)
    
    np.random.seed(42)
    
    n_points = 1000
    start_time = datetime(2024, 1, 1, 0, 0, 0)
    timestamps = [start_time + timedelta(seconds=i) for i in range(n_points)]
    
    time_base = np.linspace(0, 10, n_points)
    
    temperature = 25 + 5 * np.sin(time_base) + np.random.normal(0, 0.5, n_points)
    temperature[100:105] = np.nan
    temperature[500] = 100
    
    pressure = 101.3 + 2 * np.sin(time_base * 0.5 + 1) + np.random.normal(0, 0.3, n_points)
    
    flow_rate = 10 + 3 * np.cos(time_base * 2) + np.random.normal(0, 0.2, n_points)
    flow_rate[200:210] = np.nan
    
    vibration = 0.5 + 0.2 * np.sin(time_base * 10) + np.random.normal(0, 0.05, n_points)
    
    power = 100 + 20 * np.sin(time_base * 0.3) + np.random.normal(0, 2, n_points)
    
    df = pd.DataFrame({
        "timestamp": timestamps,
        "temperature_C": temperature,
        "pressure_kPa": pressure,
        "flow_rate_Lpm": flow_rate,
        "vibration_mm_s": vibration,
        "power_W": power
    })
    
    csv_path = os.path.join(output_dir, "sensor_data.csv")
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    print(f"CSV文件已生成: {csv_path}")
    
    excel_path = os.path.join(output_dir, "sensor_data.xlsx")
    with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="传感器数据", index=False)
        
        df_summary = pd.DataFrame({
            "统计项": ["均值", "标准差", "最小值", "最大值", "缺失值数量"],
            "温度(°C)": [
                df["temperature_C"].mean(),
                df["temperature_C"].std(),
                df["temperature_C"].min(),
                df["temperature_C"].max(),
                df["temperature_C"].isna().sum()
            ],
            "压力": [
                df["pressure_kPa"].mean(),
                df["pressure_kPa"].std(),
                df["pressure_kPa"].min(),
                df["pressure_kPa"].max(),
                df["pressure_kPa"].isna().sum()
            ],
            "流量": [
                df["flow_rate_Lpm"].mean(),
                df["flow_rate_Lpm"].std(),
                df["flow_rate_Lpm"].min(),
                df["flow_rate_Lpm"].max(),
                df["flow_rate_Lpm"].isna().sum()
            ]
        })
        df_summary.to_excel(writer, sheet_name="统计摘要", index=False)
    
    print(f"Excel文件已生成: {excel_path}")
    
    large_csv_path = os.path.join(output_dir, "large_sensor_data.csv")
    large_n = 50000
    large_timestamps = [start_time + timedelta(seconds=i) for i in range(large_n)]
    large_time_base = np.linspace(0, 50, large_n)
    
    large_df = pd.DataFrame({
        "timestamp": large_timestamps,
        "temperature_C": 25 + 5 * np.sin(large_time_base) + np.random.normal(0, 0.5, large_n),
        "pressure_kPa": 101.3 + 2 * np.sin(large_time_base * 0.5) + np.random.normal(0, 0.3, large_n),
        "flow_rate_Lpm": 10 + 3 * np.cos(large_time_base * 2) + np.random.normal(0, 0.2, large_n),
    })
    large_df.to_csv(large_csv_path, index=False, encoding="utf-8-sig")
    print(f"大文件已生成: {large_csv_path} ({large_n} 行)")
    
    return csv_path, excel_path, large_csv_path


if __name__ == "__main__":
    generate_sample_data()
