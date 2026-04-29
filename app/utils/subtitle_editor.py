"""
音频转文字与字幕生成系统 - 字幕编辑与校对工具类

功能：
- 字幕分段编辑
- 时间轴精调
- 字幕校对标记
- 字幕样式管理
- 字幕合并与拆分
- 字幕版本控制

作者：AudioTranscribe System
日期：2026
"""

import json
import re
from typing import List, Dict, Optional, Tuple
from datetime import datetime


class SubtitleEditor:
    """
    字幕编辑与校对工具类
    
    提供专业的字幕编辑和校对功能，包括时间轴调整、分段编辑、样式管理等
    """
    
    def __init__(self):
        """
        初始化字幕编辑器
        """
        self.segments = []
        self.format = 'srt'
        self.edit_history = []
        self.current_version = 0
    
    def load_from_content(self, content: str, subtitle_format: str = 'srt'):
        """
        从字幕内容加载
        
        参数：
            content: 字幕内容字符串
            subtitle_format: 字幕格式（'srt' 或 'vtt'）
        """
        from app.utils.subtitle_generator import subtitle_generator
        
        if subtitle_format == 'srt':
            self.segments = subtitle_generator.parse_srt(content)
        else:
            self.segments = subtitle_generator.parse_vtt(content)
        
        self.format = subtitle_format
        self.edit_history = []
        self.current_version = 0
        
        # 保存初始状态
        self._save_state('初始加载')
    
    def load_from_segments(self, segments: List[Dict], subtitle_format: str = 'srt'):
        """
        从分段数据加载
        
        参数：
            segments: 分段列表
            subtitle_format: 字幕格式
        """
        self.segments = segments.copy()
        self.format = subtitle_format
        self.edit_history = []
        self.current_version = 0
        
        # 保存初始状态
        self._save_state('初始加载')
    
    def _save_state(self, description: str):
        """
        保存当前状态到历史记录
        
        参数：
            description: 操作描述
        """
        state = {
            'version': self.current_version,
            'timestamp': datetime.now().isoformat(),
            'description': description,
            'segments': json.loads(json.dumps(self.segments))  # 深拷贝
        }
        self.edit_history.append(state)
        self.current_version += 1
    
    def undo(self) -> bool:
        """
        撤销上一步操作
        
        返回：
            是否成功撤销
        """
        if self.current_version <= 1:
            return False
        
        self.current_version -= 1
        
        # 恢复到上一个版本
        prev_state = self.edit_history[self.current_version - 1]
        self.segments = json.loads(json.dumps(prev_state['segments']))
        
        return True
    
    def redo(self) -> bool:
        """
        重做操作
        
        返回：
            是否成功重做
        """
        if self.current_version >= len(self.edit_history):
            return False
        
        # 恢复到下一个版本
        next_state = self.edit_history[self.current_version]
        self.segments = json.loads(json.dumps(next_state['segments']))
        self.current_version += 1
        
        return True
    
    def get_history(self) -> List[Dict]:
        """
        获取编辑历史
        
        返回：
            历史记录列表
        """
        return [
            {
                'version': h['version'],
                'timestamp': h['timestamp'],
                'description': h['description'],
                'is_current': h['version'] == self.current_version - 1
            }
            for h in self.edit_history
        ]
    
    # ============================================
    # 分段编辑操作
    # ============================================
    
    def update_segment_text(self, index: int, new_text: str) -> bool:
        """
        更新指定分段的文本
        
        参数：
            index: 分段索引
            new_text: 新文本
            
        返回：
            是否成功
        """
        if index < 0 or index >= len(self.segments):
            return False
        
        old_text = self.segments[index].get('text', '')
        if old_text == new_text:
            return False  # 没有变化
        
        self.segments[index]['text'] = new_text
        self._save_state(f'更新文本: 分段 {index + 1}')
        
        return True
    
    def update_segment_time(self, index: int, start_time: float = None, 
                             end_time: float = None) -> bool:
        """
        更新指定分段的时间戳
        
        参数：
            index: 分段索引
            start_time: 新的开始时间（可选）
            end_time: 新的结束时间（可选）
            
        返回：
            是否成功
        """
        if index < 0 or index >= len(self.segments):
            return False
        
        updated = False
        
        if start_time is not None:
            self.segments[index]['start'] = start_time
            updated = True
        
        if end_time is not None:
            self.segments[index]['end'] = end_time
            updated = True
        
        if updated:
            self._save_state(f'更新时间: 分段 {index + 1}')
        
        return updated
    
    def add_segment(self, index: int, text: str, start_time: float, 
                    end_time: float) -> bool:
        """
        在指定位置插入新分段
        
        参数：
            index: 插入位置索引
            text: 分段文本
            start_time: 开始时间
            end_time: 结束时间
            
        返回：
            是否成功
        """
        if index < 0 or index > len(self.segments):
            return False
        
        new_segment = {
            'start': start_time,
            'end': end_time,
            'text': text,
            'id': len(self.segments)
        }
        
        self.segments.insert(index, new_segment)
        
        # 重新分配ID
        for i, seg in enumerate(self.segments):
            seg['id'] = i
        
        self._save_state(f'插入分段: 位置 {index + 1}')
        
        return True
    
    def delete_segment(self, index: int) -> bool:
        """
        删除指定分段
        
        参数：
            index: 分段索引
            
        返回：
            是否成功
        """
        if index < 0 or index >= len(self.segments):
            return False
        
        deleted_segment = self.segments.pop(index)
        
        # 重新分配ID
        for i, seg in enumerate(self.segments):
            seg['id'] = i
        
        self._save_state(f'删除分段: 位置 {index + 1}')
        
        return True
    
    def split_segment(self, index: int, split_time: float, 
                       first_text: str = None, second_text: str = None) -> bool:
        """
        拆分指定分段为两个
        
        参数：
            index: 分段索引
            split_time: 拆分时间点
            first_text: 第一个分段的文本（可选）
            second_text: 第二个分段的文本（可选）
            
        返回：
            是否成功
        """
        if index < 0 or index >= len(self.segments):
            return False
        
        segment = self.segments[index]
        start_time = segment['start']
        end_time = segment['end']
        original_text = segment['text']
        
        if split_time <= start_time or split_time >= end_time:
            return False  # 拆分时间点不在范围内
        
        # 确定文本分割方式
        if first_text is None or second_text is None:
            # 按字符数比例分割
            total_duration = end_time - start_time
            first_duration = split_time - start_time
            ratio = first_duration / total_duration
            
            split_char = int(len(original_text) * ratio)
            
            # 尝试在最近的标点或空格处分割
            first_text, second_text = self._smart_split_text(
                original_text, split_char
            )
        
        # 创建两个新分段
        first_segment = {
            'id': index,
            'start': start_time,
            'end': split_time,
            'text': first_text.strip()
        }
        
        second_segment = {
            'id': index + 1,
            'start': split_time,
            'end': end_time,
            'text': second_text.strip()
        }
        
        # 替换原分段
        self.segments[index] = first_segment
        self.segments.insert(index + 1, second_segment)
        
        # 重新分配ID
        for i, seg in enumerate(self.segments):
            seg['id'] = i
        
        self._save_state(f'拆分分段: 位置 {index + 1}')
        
        return True
    
    def merge_segments(self, start_index: int, end_index: int) -> bool:
        """
        合并多个连续分段
        
        参数：
            start_index: 起始索引
            end_index: 结束索引（包含）
            
        返回：
            是否成功
        """
        if start_index < 0 or end_index >= len(self.segments) or start_index >= end_index:
            return False
        
        # 获取要合并的分段
        segments_to_merge = self.segments[start_index:end_index + 1]
        
        # 计算新的时间范围
        new_start = min(seg['start'] for seg in segments_to_merge)
        new_end = max(seg['end'] for seg in segments_to_merge)
        
        # 合并文本
        new_text = ' '.join(seg['text'] for seg in segments_to_merge)
        
        # 创建新分段
        merged_segment = {
            'id': start_index,
            'start': new_start,
            'end': new_end,
            'text': new_text
        }
        
        # 替换原分段
        self.segments[start_index:end_index + 1] = [merged_segment]
        
        # 重新分配ID
        for i, seg in enumerate(self.segments):
            seg['id'] = i
        
        self._save_state(f'合并分段: {start_index + 1} - {end_index + 1}')
        
        return True
    
    def _smart_split_text(self, text: str, target_pos: int) -> Tuple[str, str]:
        """
        智能分割文本（在标点或空格处）
        
        参数：
            text: 原始文本
            target_pos: 目标分割位置
            
        返回：
            (第一部分, 第二部分)
        """
        if target_pos <= 0:
            return ('', text)
        
        if target_pos >= len(text):
            return (text, '')
        
        # 向前查找最近的标点或空格
        for i in range(target_pos, max(0, target_pos - 20), -1):
            if text[i] in '，。！？、；：,!?;: ':
                return (text[:i + 1], text[i + 1:])
        
        # 向后查找
        for i in range(target_pos, min(len(text), target_pos + 20)):
            if text[i] in '，。！？、；：,!?;: ':
                return (text[:i + 1], text[i + 1:])
        
        # 找不到合适的位置，直接分割
        return (text[:target_pos], text[target_pos:])
    
    # ============================================
    # 时间轴调整操作
    # ============================================
    
    def shift_time(self, start_index: int = 0, end_index: int = None, 
                   delta_seconds: float = 0) -> bool:
        """
        平移指定范围的分段时间
        
        参数：
            start_index: 起始索引
            end_index: 结束索引（可选，None表示到最后）
            delta_seconds: 时间偏移量（正数延后，负数提前）
            
        返回：
            是否成功
        """
        if end_index is None:
            end_index = len(self.segments) - 1
        
        if start_index < 0 or end_index >= len(self.segments) or start_index > end_index:
            return False
        
        for i in range(start_index, end_index + 1):
            self.segments[i]['start'] += delta_seconds
            self.segments[i]['end'] += delta_seconds
            
            # 确保时间不为负
            self.segments[i]['start'] = max(0, self.segments[i]['start'])
            self.segments[i]['end'] = max(0, self.segments[i]['end'])
        
        self._save_state(f'平移时间: {start_index + 1} - {end_index + 1}, 偏移: {delta_seconds}s')
        
        return True
    
    def stretch_time(self, start_index: int = 0, end_index: int = None,
                     factor: float = 1.0, reference_time: float = None) -> bool:
        """
        拉伸或压缩时间轴
        
        参数：
            start_index: 起始索引
            end_index: 结束索引
            factor: 拉伸因子（>1拉伸，<1压缩）
            reference_time: 参考时间点（可选）
            
        返回：
            是否成功
        """
        if factor <= 0:
            return False
        
        if factor == 1.0:
            return False  # 没有变化
        
        if end_index is None:
            end_index = len(self.segments) - 1
        
        if start_index < 0 or end_index >= len(self.segments) or start_index > end_index:
            return False
        
        # 获取参考时间
        if reference_time is None:
            reference_time = self.segments[start_index]['start']
        
        for i in range(start_index, end_index + 1):
            # 相对于参考时间的偏移
            start_offset = self.segments[i]['start'] - reference_time
            end_offset = self.segments[i]['end'] - reference_time
            
            # 应用拉伸因子
            self.segments[i]['start'] = reference_time + start_offset * factor
            self.segments[i]['end'] = reference_time + end_offset * factor
            
            # 确保时间不为负
            self.segments[i]['start'] = max(0, self.segments[i]['start'])
            self.segments[i]['end'] = max(0, self.segments[i]['end'])
        
        self._save_state(f'拉伸时间: {start_index + 1} - {end_index + 1}, 因子: {factor}x')
        
        return True
    
    def auto_adjust_gaps(self, min_gap: float = 0.1, max_gap: float = 2.0) -> bool:
        """
        自动调整分段之间的间隙
        
        参数：
            min_gap: 最小间隙（秒）
            max_gap: 最大间隙（秒）
            
        返回：
            是否有调整
        """
        if len(self.segments) < 2:
            return False
        
        adjusted = False
        
        for i in range(1, len(self.segments)):
            prev_end = self.segments[i - 1]['end']
            curr_start = self.segments[i]['start']
            
            gap = curr_start - prev_end
            
            if gap < min_gap:
                # 间隙太小，增加间隙
                adjustment = (min_gap - gap) / 2
                self.segments[i - 1]['end'] -= adjustment
                self.segments[i]['start'] += adjustment
                adjusted = True
            elif gap > max_gap:
                # 间隙太大，减小间隙
                adjustment = (gap - max_gap) / 2
                self.segments[i - 1]['end'] += adjustment
                self.segments[i]['start'] -= adjustment
                adjusted = True
        
        if adjusted:
            self._save_state('自动调整间隙')
        
        return adjusted
    
    def fix_overlaps(self) -> bool:
        """
        修复时间重叠问题
        
        返回：
            是否有修复
        """
        if len(self.segments) < 2:
            return False
        
        fixed = False
        
        for i in range(1, len(self.segments)):
            prev_end = self.segments[i - 1]['end']
            curr_start = self.segments[i]['start']
            
            if curr_start < prev_end:
                # 存在重叠，平均分配时间
                mid_time = (prev_end + curr_start) / 2
                self.segments[i - 1]['end'] = mid_time
                self.segments[i]['start'] = mid_time
                fixed = True
        
        if fixed:
            self._save_state('修复时间重叠')
        
        return fixed
    
    # ============================================
    # 校对标记功能
    # ============================================
    
    def add_proofread_mark(self, index: int, mark_type: str, comment: str = ''):
        """
        添加校对标记
        
        参数：
            index: 分段索引
            mark_type: 标记类型（'error', 'suggestion', 'question', 'note'）
            comment: 备注
        """
        if index < 0 or index >= len(self.segments):
            return
        
        if 'proofread_marks' not in self.segments[index]:
            self.segments[index]['proofread_marks'] = []
        
        mark = {
            'type': mark_type,
            'comment': comment,
            'timestamp': datetime.now().isoformat(),
            'resolved': False
        }
        
        self.segments[index]['proofread_marks'].append(mark)
        self._save_state(f'添加校对标记: 分段 {index + 1}')
    
    def resolve_proofread_mark(self, segment_index: int, mark_index: int, 
                                resolution: str = ''):
        """
        标记校对问题为已解决
        
        参数：
            segment_index: 分段索引
            mark_index: 标记索引
            resolution: 解决说明
        """
        if segment_index < 0 or segment_index >= len(self.segments):
            return
        
        marks = self.segments[segment_index].get('proofread_marks', [])
        if mark_index < 0 or mark_index >= len(marks):
            return
        
        marks[mark_index]['resolved'] = True
        marks[mark_index]['resolution'] = resolution
        marks[mark_index]['resolved_at'] = datetime.now().isoformat()
        
        self._save_state(f'解决校对标记: 分段 {segment_index + 1}, 标记 {mark_index + 1}')
    
    def get_all_proofread_marks(self) -> List[Dict]:
        """
        获取所有校对标记
        
        返回：
            所有校对标记的列表
        """
        all_marks = []
        
        for seg_index, segment in enumerate(self.segments):
            marks = segment.get('proofread_marks', [])
            for mark_index, mark in enumerate(marks):
                all_marks.append({
                    'segment_index': seg_index,
                    'segment_text': segment.get('text', ''),
                    'mark_index': mark_index,
                    'type': mark.get('type'),
                    'comment': mark.get('comment'),
                    'timestamp': mark.get('timestamp'),
                    'resolved': mark.get('resolved', False),
                    'resolution': mark.get('resolution', '')
                })
        
        return all_marks
    
    # ============================================
    # 导出功能
    # ============================================
    
    def export_to_format(self, subtitle_format: str = None) -> str:
        """
        导出为指定格式的字幕内容
        
        参数：
            subtitle_format: 目标格式（可选，默认使用当前格式）
            
        返回：
            字幕内容字符串
        """
        from app.utils.subtitle_generator import subtitle_generator
        
        if subtitle_format is None:
            subtitle_format = self.format
        
        return subtitle_generator.generate_subtitle(
            self.segments,
            subtitle_format=subtitle_format
        )
    
    def export_to_json(self) -> str:
        """
        导出为JSON格式
        
        返回：
            JSON字符串
        """
        export_data = {
            'format': self.format,
            'version': self.current_version,
            'edit_history': [
                {
                    'version': h['version'],
                    'timestamp': h['timestamp'],
                    'description': h['description']
                }
                for h in self.edit_history
            ],
            'segments': self.segments
        }
        
        return json.dumps(export_data, ensure_ascii=False, indent=2)
    
    def get_segment_stats(self) -> Dict:
        """
        获取分段统计信息
        
        返回：
            统计信息字典
        """
        if not self.segments:
            return {
                'total_segments': 0,
                'total_duration': 0,
                'average_duration': 0,
                'total_characters': 0,
                'proofread_marks': 0,
                'unresolved_marks': 0
            }
        
        total_duration = sum(seg['end'] - seg['start'] for seg in self.segments)
        total_characters = sum(len(seg.get('text', '')) for seg in self.segments)
        
        all_marks = self.get_all_proofread_marks()
        unresolved_marks = sum(1 for m in all_marks if not m['resolved'])
        
        return {
            'total_segments': len(self.segments),
            'total_duration': total_duration,
            'total_duration_str': self._format_duration(total_duration),
            'average_duration': total_duration / len(self.segments),
            'total_characters': total_characters,
            'proofread_marks': len(all_marks),
            'unresolved_marks': unresolved_marks
        }
    
    def _format_duration(self, seconds: float) -> str:
        """
        格式化时长显示
        
        参数：
            seconds: 秒数
            
        返回：
            格式化的时长字符串
        """
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{secs:02d}"
        else:
            return f"{minutes:02d}:{secs:02d}"


# 创建全局字幕编辑器实例
subtitle_editor = SubtitleEditor()
