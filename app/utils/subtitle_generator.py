"""
音频转文字与字幕生成系统 - 字幕生成工具类

功能：
- 生成SRT格式字幕
- 生成VTT格式字幕
- 字幕格式化和优化
- 字幕样式设置
- 字幕文件导出

作者：AudioTranscribe System
日期：2026
"""

import os
import json
import re
from datetime import timedelta
from typing import List, Dict, Optional


class SubtitleGenerator:
    """
    字幕生成工具类
    
    提供从转写结果生成字幕文件的功能，支持SRT和VTT格式
    """
    
    def __init__(self):
        """
        初始化字幕生成器
        """
        self.default_max_length = 40
        self.default_format = 'srt'
        
        # 字幕样式默认值
        self.default_styles = {
            'font_name': 'Arial',
            'font_size': 24,
            'font_color': '#FFFFFF',
            'background_color': '#000000',
            'opacity': 0.7
        }
    
    def generate_srt(self, segments: List[Dict], max_length: int = None) -> str:
        """
        生成SRT格式字幕
        
        参数：
            segments: 转写分段列表
            max_length: 每行字幕的最大字符数
            
        返回：
            SRT格式的字幕内容字符串
        """
        if max_length is None:
            max_length = self.default_max_length
        
        srt_lines = []
        
        for idx, segment in enumerate(segments, 1):
            # 获取时间戳
            start_time = segment.get('start', 0.0)
            end_time = segment.get('end', 0.0)
            text = segment.get('text', '').strip()
            
            if not text:
                continue
            
            # 分割长文本
            text_lines = self._split_text(text, max_length)
            
            # 计算每个子行的时间
            total_duration = end_time - start_time
            chars_per_second = len(text) / total_duration if total_duration > 0 else 0
            
            current_start = start_time
            
            for line_idx, line in enumerate(text_lines):
                # 计算当前行的持续时间
                line_duration = len(line) / chars_per_second if chars_per_second > 0 else total_duration / len(text_lines)
                current_end = current_start + line_duration
                
                # 确保最后一行结束时间正确
                if line_idx == len(text_lines) - 1:
                    current_end = end_time
                
                # 格式化时间戳
                start_str = self._format_srt_time(current_start)
                end_str = self._format_srt_time(current_end)
                
                # 添加字幕条目
                srt_lines.append(str(idx))
                srt_lines.append(f"{start_str} --> {end_str}")
                srt_lines.append(line)
                srt_lines.append('')  # 空行分隔
                
                current_start = current_end
                idx += 1
        
        # 移除最后一个空行（如果有）
        if srt_lines and srt_lines[-1] == '':
            srt_lines = srt_lines[:-1]
        
        return '\n'.join(srt_lines)
    
    def generate_vtt(self, segments: List[Dict], max_length: int = None, styles: Dict = None) -> str:
        """
        生成VTT格式字幕（WebVTT）
        
        参数：
            segments: 转写分段列表
            max_length: 每行字幕的最大字符数
            styles: 字幕样式设置
            
        返回：
            VTT格式的字幕内容字符串
        """
        if max_length is None:
            max_length = self.default_max_length
        
        if styles is None:
            styles = self.default_styles.copy()
        
        vtt_lines = []
        
        # VTT文件头
        vtt_lines.append('WEBVTT')
        vtt_lines.append('')  # 空行
        
        # 添加样式块（可选）
        style_block = self._generate_vtt_style_block(styles)
        if style_block:
            vtt_lines.append(style_block)
            vtt_lines.append('')  # 空行
        
        for idx, segment in enumerate(segments, 1):
            # 获取时间戳
            start_time = segment.get('start', 0.0)
            end_time = segment.get('end', 0.0)
            text = segment.get('text', '').strip()
            
            if not text:
                continue
            
            # 分割长文本
            text_lines = self._split_text(text, max_length)
            
            # 计算每个子行的时间
            total_duration = end_time - start_time
            chars_per_second = len(text) / total_duration if total_duration > 0 else 0
            
            current_start = start_time
            
            for line_idx, line in enumerate(text_lines):
                # 计算当前行的持续时间
                line_duration = len(line) / chars_per_second if chars_per_second > 0 else total_duration / len(text_lines)
                current_end = current_start + line_duration
                
                # 确保最后一行结束时间正确
                if line_idx == len(text_lines) - 1:
                    current_end = end_time
                
                # 格式化时间戳（VTT格式）
                start_str = self._format_vtt_time(current_start)
                end_str = self._format_vtt_time(current_end)
                
                # 添加字幕条目
                vtt_lines.append(f"{start_str} --> {end_str}")
                vtt_lines.append(line)
                vtt_lines.append('')  # 空行分隔
                
                current_start = current_end
        
        # 移除最后一个空行（如果有）
        if vtt_lines and vtt_lines[-1] == '':
            vtt_lines = vtt_lines[:-1]
        
        return '\n'.join(vtt_lines)
    
    def _split_text(self, text: str, max_length: int) -> List[str]:
        """
        将长文本分割为多行
        
        参数：
            text: 原始文本
            max_length: 每行最大字符数
            
        返回：
            分割后的文本行列表
        """
        if len(text) <= max_length:
            return [text]
        
        lines = []
        current_line = ""
        
        # 按标点符号和空格分割
        words = re.split(r'([，。！？、；：""''（）\s])', text)
        
        for word in words:
            if not word:
                continue
            
            # 检查添加当前词是否会超过长度
            if len(current_line) + len(word) <= max_length:
                current_line += word
            else:
                # 当前行已满，添加到结果
                if current_line.strip():
                    lines.append(current_line.strip())
                current_line = word
        
        # 添加最后一行
        if current_line.strip():
            lines.append(current_line.strip())
        
        return lines
    
    def _format_srt_time(self, seconds: float) -> str:
        """
        将秒数格式化为SRT时间字符串
        
        参数：
            seconds: 秒数
            
        返回：
            SRT格式的时间字符串，如 "00:01:23,456"
        """
        # 计算小时、分钟、秒、毫秒
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        milliseconds = int((seconds * 1000) % 1000)
        
        # 格式化
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{milliseconds:03d}"
    
    def _format_vtt_time(self, seconds: float) -> str:
        """
        将秒数格式化为VTT时间字符串
        
        参数：
            seconds: 秒数
            
        返回：
            VTT格式的时间字符串，如 "00:01:23.456"
        """
        # 计算小时、分钟、秒、毫秒
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        milliseconds = int((seconds * 1000) % 1000)
        
        # 格式化（VTT使用小数点，SRT使用逗号）
        return f"{hours:02d}:{minutes:02d}:{secs:02d}.{milliseconds:03d}"
    
    def _generate_vtt_style_block(self, styles: Dict) -> str:
        """
        生成VTT样式块
        
        参数：
            styles: 样式设置字典
            
        返回：
            VTT样式块字符串
        """
        if not styles:
            return ""
        
        style_lines = []
        style_lines.append('STYLE')
        style_lines.append('::cue {')
        
        # 添加字体样式
        if styles.get('font_name'):
            style_lines.append(f'  font-family: {styles["font_name"]};')
        
        if styles.get('font_size'):
            style_lines.append(f'  font-size: {styles["font_size"]}px;')
        
        if styles.get('font_color'):
            style_lines.append(f'  color: {styles["font_color"]};')
        
        # 背景样式
        if styles.get('background_color') and styles.get('opacity'):
            # 转换透明度为RGBA
            bg_color = styles['background_color']
            opacity = styles['opacity']
            
            # 处理十六进制颜色
            if bg_color.startswith('#'):
                bg_color = self._hex_to_rgba(bg_color, opacity)
            
            style_lines.append(f'  background-color: {bg_color};')
        
        style_lines.append('}')
        
        return '\n'.join(style_lines)
    
    def _hex_to_rgba(self, hex_color: str, opacity: float) -> str:
        """
        将十六进制颜色转换为RGBA格式
        
        参数：
            hex_color: 十六进制颜色（如 #FFFFFF）
            opacity: 透明度（0.0-1.0）
            
        返回：
            RGBA格式的颜色字符串
        """
        # 移除#号
        hex_color = hex_color.lstrip('#')
        
        # 处理短格式（如 #FFF）
        if len(hex_color) == 3:
            hex_color = ''.join(c * 2 for c in hex_color)
        
        # 转换为RGB
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        
        return f'rgba({r}, {g}, {b}, {opacity})'
    
    def generate_subtitle(self, segments: List[Dict], subtitle_format: str = 'srt',
                           max_length: int = None, styles: Dict = None) -> str:
        """
        根据指定格式生成字幕
        
        参数：
            segments: 转写分段列表
            subtitle_format: 字幕格式（'srt' 或 'vtt'）
            max_length: 每行最大字符数
            styles: 字幕样式（仅VTT格式支持）
            
        返回：
            字幕内容字符串
        """
        if subtitle_format.lower() == 'srt':
            return self.generate_srt(segments, max_length)
        elif subtitle_format.lower() == 'vtt':
            return self.generate_vtt(segments, max_length, styles)
        else:
            raise ValueError(f"不支持的字幕格式: {subtitle_format}。支持的格式: srt, vtt")
    
    def parse_srt(self, srt_content: str) -> List[Dict]:
        """
        解析SRT字幕内容
        
        参数：
            srt_content: SRT格式的字幕内容字符串
            
        返回：
            分段列表
        """
        segments = []
        
        # 按空行分割
        blocks = re.split(r'\n\n+', srt_content.strip())
        
        for block in blocks:
            lines = block.strip().split('\n')
            
            if len(lines) < 3:
                continue
            
            # 第一行是序号（忽略）
            # 第二行是时间戳
            time_line = lines[1]
            
            # 解析时间戳
            time_match = re.match(r'(\d{2}):(\d{2}):(\d{2}),(\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2}),(\d{3})', time_line)
            
            if time_match:
                start_seconds = (
                    int(time_match.group(1)) * 3600 +
                    int(time_match.group(2)) * 60 +
                    int(time_match.group(3)) +
                    int(time_match.group(4)) / 1000
                )
                end_seconds = (
                    int(time_match.group(5)) * 3600 +
                    int(time_match.group(6)) * 60 +
                    int(time_match.group(7)) +
                    int(time_match.group(8)) / 1000
                )
            else:
                continue
            
            # 剩余行是字幕文本
            text = '\n'.join(lines[2:])
            
            segment = {
                'start': start_seconds,
                'end': end_seconds,
                'text': text.strip()
            }
            
            segments.append(segment)
        
        return segments
    
    def parse_vtt(self, vtt_content: str) -> List[Dict]:
        """
        解析VTT字幕内容
        
        参数：
            vtt_content: VTT格式的字幕内容字符串
            
        返回：
            分段列表
        """
        segments = []
        
        # 按空行分割
        blocks = re.split(r'\n\n+', vtt_content.strip())
        
        for block in blocks:
            lines = block.strip().split('\n')
            
            if len(lines) < 1:
                continue
            
            # 跳过文件头和样式块
            first_line = lines[0].strip()
            if first_line == 'WEBVTT' or first_line == 'STYLE':
                continue
            
            # 查找时间戳行
            time_line_idx = None
            for i, line in enumerate(lines):
                if ' --> ' in line:
                    time_line_idx = i
                    break
            
            if time_line_idx is None:
                continue
            
            time_line = lines[time_line_idx]
            
            # 解析时间戳（VTT格式，使用小数点）
            time_match = re.match(r'(\d{2}):(\d{2}):(\d{2})\.(\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})\.(\d{3})', time_line)
            
            # 也可能没有小时部分
            if not time_match:
                time_match = re.match(r'(\d{2}):(\d{2})\.(\d{3})\s*-->\s*(\d{2}):(\d{2})\.(\d{3})', time_line)
                if time_match:
                    start_seconds = (
                        int(time_match.group(1)) * 60 +
                        int(time_match.group(2)) +
                        int(time_match.group(3)) / 1000
                    )
                    end_seconds = (
                        int(time_match.group(4)) * 60 +
                        int(time_match.group(5)) +
                        int(time_match.group(6)) / 1000
                    )
                else:
                    continue
            else:
                start_seconds = (
                    int(time_match.group(1)) * 3600 +
                    int(time_match.group(2)) * 60 +
                    int(time_match.group(3)) +
                    int(time_match.group(4)) / 1000
                )
                end_seconds = (
                    int(time_match.group(5)) * 3600 +
                    int(time_match.group(6)) * 60 +
                    int(time_match.group(7)) +
                    int(time_match.group(8)) / 1000
                )
            
            # 剩余行是字幕文本
            text = '\n'.join(lines[time_line_idx + 1:])
            
            segment = {
                'start': start_seconds,
                'end': end_seconds,
                'text': text.strip()
            }
            
            segments.append(segment)
        
        return segments
    
    def convert_format(self, content: str, from_format: str, to_format: str,
                       max_length: int = None, styles: Dict = None) -> str:
        """
        转换字幕格式
        
        参数：
            content: 原始字幕内容
            from_format: 源格式（'srt' 或 'vtt'）
            to_format: 目标格式（'srt' 或 'vtt'）
            max_length: 每行最大字符数
            styles: 字幕样式（仅VTT格式支持）
            
        返回：
            转换后的字幕内容
        """
        # 解析原始内容
        if from_format.lower() == 'srt':
            segments = self.parse_srt(content)
        elif from_format.lower() == 'vtt':
            segments = self.parse_vtt(content)
        else:
            raise ValueError(f"不支持的源格式: {from_format}")
        
        # 生成目标格式
        return self.generate_subtitle(segments, to_format, max_length, styles)
    
    def save_to_file(self, content: str, file_path: str) -> str:
        """
        保存字幕到文件
        
        参数：
            content: 字幕内容
            file_path: 文件路径
            
        返回：
            文件路径
        """
        # 确保目录存在
        directory = os.path.dirname(file_path)
        if directory and not os.path.exists(directory):
            os.makedirs(directory, exist_ok=True)
        
        # 写入文件
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        return file_path


# 创建全局字幕生成器实例
subtitle_generator = SubtitleGenerator()


def init_subtitle_generator(app):
    """
    初始化字幕生成器
    
    参数：
        app: Flask应用实例
    """
    # 可以在这里进行额外的初始化配置
    pass
