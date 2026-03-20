#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
字段映射功能 - 将源字段映射到标准字段
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass


@dataclass
class FieldMapping:
    """字段映射定义"""
    source_field: str
    target_field: str
    transform: Optional[Callable] = None
    data_type: str = "auto"  # auto, numeric, datetime, string, boolean
    unit: str = ""
    description: str = ""


class FieldMapper:
    """字段映射器"""
    
    # 常用标准字段定义
    STANDARD_FIELDS = {
        'time': {'type': 'datetime', 'unit': '', 'description': '时间'},
        'timestamp': {'type': 'datetime', 'unit': '', 'description': '时间戳'},
        'temperature': {'type': 'numeric', 'unit': 'C', 'description': '温度'},
        'pressure': {'type': 'numeric', 'unit': 'Pa', 'description': '压力'},
        'flow_rate': {'type': 'numeric', 'unit': 'm3/s', 'description': '流量'},
        'voltage': {'type': 'numeric', 'unit': 'V', 'description': '电压'},
        'current': {'type': 'numeric', 'unit': 'A', 'description': '电流'},
        'power': {'type': 'numeric', 'unit': 'W', 'description': '功率'},
        'speed': {'type': 'numeric', 'unit': 'rpm', 'description': '转速'},
        'torque': {'type': 'numeric', 'unit': 'N.m', 'description': '扭矩'},
        'force': {'type': 'numeric', 'unit': 'N', 'description': '力'},
        'displacement': {'type': 'numeric', 'unit': 'mm', 'description': '位移'},
        'acceleration': {'type': 'numeric', 'unit': 'm/s2', 'description': '加速度'},
        'frequency': {'type': 'numeric', 'unit': 'Hz', 'description': '频率'},
    }
    
    def __init__(self):
        self._mappings: Dict[str, FieldMapping] = {}
        self._auto_mappings: Dict[str, str] = {}
        
    def add_mapping(self, mapping: FieldMapping):
        """添加字段映射"""
        self._mappings[mapping.target_field] = mapping
        
    def remove_mapping(self, target_field: str):
        """移除字段映射"""
        if target_field in self._mappings:
            del self._mappings[target_field]
            
    def clear_mappings(self):
        """清空所有映射"""
        self._mappings.clear()
        
    def get_mappings(self) -> Dict[str, FieldMapping]:
        """获取所有映射"""
        return self._mappings.copy()
        
    def auto_detect_mappings(self, df: pd.DataFrame, 
                            target_fields: Optional[List[str]] = None) -> Dict[str, FieldMapping]:
        """
        自动检测字段映射
        
        Args:
            df: 数据框
            target_fields: 目标字段列表，None 表示使用所有标准字段
            
        Returns:
            检测到的映射字典
        """
        mappings = {}
        source_columns = df.columns.tolist()
        fields_to_check = target_fields or list(self.STANDARD_FIELDS.keys())
        
        for target in fields_to_check:
            # 1. 精确匹配（忽略大小写）
            for source in source_columns:
                if source.lower() == target.lower():
                    mappings[target] = FieldMapping(
                        source_field=source,
                        target_field=target,
                        data_type=self.STANDARD_FIELDS.get(target, {}).get('type', 'auto'),
                        unit=self.STANDARD_FIELDS.get(target, {}).get('unit', ''),
                        description=self.STANDARD_FIELDS.get(target, {}).get('description', '')
                    )
                    break
                    
            if target in mappings:
                continue
                
            # 2. 关键词匹配
            info = self.STANDARD_FIELDS.get(target, {})
            keywords = self._get_keywords(target, info.get('description', ''))
            
            best_match = None
            best_score = 0
            
            for source in source_columns:
                score = self._calculate_match_score(source.lower(), keywords)
                if score > best_score and score > 0.5:
                    best_score = score
                    best_match = source
                    
            if best_match:
                mappings[target] = FieldMapping(
                    source_field=best_match,
                    target_field=target,
                    data_type=info.get('type', 'auto'),
                    unit=info.get('unit', ''),
                    description=info.get('description', '')
                )
                
        return mappings
        
    def _get_keywords(self, field_name: str, description: str) -> List[str]:
        """获取字段关键词"""
        keywords = [field_name.lower()]
        
        # 添加中文关键词映射
        keyword_map = {
            'time': ['时间', '时刻', '日期', 'timestamp'],
            'temperature': ['温度', 'temp', 'thermal'],
            'pressure': ['压力', '压强', 'press'],
            'flow_rate': ['流量', '流速', 'flow'],
            'voltage': ['电压', 'volt', '电位'],
            'current': ['电流', 'current'],
            'power': ['功率', 'power', 'pwr'],
            'speed': ['转速', '速度', 'speed', 'rpm'],
            'torque': ['扭矩', '转矩', 'torque'],
            'force': ['力', 'force', 'load'],
            'displacement': ['位移', '行程', 'displacement', 'position'],
            'acceleration': ['加速度', 'acceleration', 'accel'],
            'frequency': ['频率', 'freq', 'frequency'],
        }
        
        if field_name in keyword_map:
            keywords.extend(keyword_map[field_name])
            
        if description:
            keywords.append(description.lower())
            
        return keywords
        
    def _calculate_match_score(self, source: str, keywords: List[str]) -> float:
        """计算匹配分数"""
        max_score = 0.0
        
        for keyword in keywords:
            # 完全匹配
            if keyword in source or source in keyword:
                return 1.0
                
            # 部分匹配
            keyword_parts = keyword.split()
            source_parts = source.split('_')
            
            matches = sum(1 for kp in keyword_parts if any(kp in sp for sp in source_parts))
            if keyword_parts:
                score = matches / len(keyword_parts)
                max_score = max(max_score, score)
                
        return max_score
        
    def apply_mappings(self, df: pd.DataFrame, 
                      mappings: Optional[Dict[str, FieldMapping]] = None) -> pd.DataFrame:
        """
        应用字段映射
        
        Args:
            df: 数据框
            mappings: 映射字典，None 使用已添加的映射
            
        Returns:
            映射后的数据框
        """
        result = df.copy()
        mappings_to_apply = mappings or self._mappings
        
        for target, mapping in mappings_to_apply.items():
            if mapping.source_field not in df.columns:
                continue
                
            # 获取数据
            data = df[mapping.source_field].copy()
            
            # 类型转换
            if mapping.data_type == 'numeric':
                data = pd.to_numeric(data, errors='coerce')
            elif mapping.data_type == 'datetime':
                data = pd.to_datetime(data, errors='coerce')
            elif mapping.data_type == 'string':
                data = data.astype(str)
            elif mapping.data_type == 'boolean':
                data = data.astype(bool)
            elif mapping.data_type == 'auto':
                # 自动检测类型
                data = self._auto_convert_type(data)
                
            # 应用转换函数
            if mapping.transform:
                data = data.apply(mapping.transform)
                
            # 重命名列
            result[target] = data
            
            # 如果源字段和目标字段不同，删除源字段
            if mapping.source_field != target and mapping.source_field in result.columns:
                result = result.drop(columns=[mapping.source_field])
                
        return result
        
    def _auto_convert_type(self, series: pd.Series) -> pd.Series:
        """自动转换数据类型"""
        # 尝试转换为数值
        try:
            numeric = pd.to_numeric(series, errors='coerce')
            if numeric.notna().sum() / len(series) > 0.8:
                return numeric
        except:
            pass
            
        # 尝试转换为日期时间
        try:
            datetime = pd.to_datetime(series, errors='coerce')
            if datetime.notna().sum() / len(series) > 0.8:
                return datetime
        except:
            pass
            
        return series
        
    def get_column_info(self, df: pd.DataFrame) -> Dict[str, Dict[str, Any]]:
        """
        获取列信息
        
        Args:
            df: 数据框
            
        Returns:
            列信息字典
        """
        info = {}
        
        for col in df.columns:
            col_info = {
                'name': col,
                'dtype': str(df[col].dtype),
                'non_null': df[col].notna().sum(),
                'null_count': df[col].isna().sum(),
                'unique_count': df[col].nunique(),
            }
            
            # 数值列统计
            if pd.api.types.is_numeric_dtype(df[col]):
                col_info.update({
                    'min': df[col].min(),
                    'max': df[col].max(),
                    'mean': df[col].mean(),
                    'std': df[col].std(),
                })
            else:
                col_info['sample_values'] = df[col].dropna().head(5).tolist()
                
            info[col] = col_info
            
        return info


def create_mapping_from_dict(mapping_dict: Dict[str, str]) -> Dict[str, FieldMapping]:
    """
    从字典创建字段映射
    
    Args:
        mapping_dict: {目标字段: 源字段} 字典
        
    Returns:
        FieldMapping 字典
    """
    mappings = {}
    for target, source in mapping_dict.items():
        mappings[target] = FieldMapping(
            source_field=source,
            target_field=target
        )
    return mappings
