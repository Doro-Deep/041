"""
音频转文字与字幕生成系统 - 语音识别工具类

功能：
- 使用Whisper模型进行语音识别
- 支持多语种转写
- 支持不同精度的模型选择
- 实时语音转写
- 转写结果处理

作者：AudioTranscribe System
日期：2026
"""

import os
import json
import time
import numpy as np
import torch
from datetime import datetime

import warnings
warnings.filterwarnings('ignore')


class SpeechRecognizer:
    """
    语音识别工具类
    
    使用OpenAI Whisper模型进行语音识别，支持多语种转写
    """
    
    def __init__(self):
        """
        初始化语音识别器
        """
        self.model = None
        self.model_name = None
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self.language = None
        self.available_models = ['tiny', 'base', 'small', 'medium', 'large']
        
        # 语言代码到显示名称的映射
        self.language_names = {
            'zh': '中文',
            'en': '英语',
            'ja': '日语',
            'ko': '韩语',
            'fr': '法语',
            'de': '德语',
            'es': '西班牙语',
            'ru': '俄语',
            'pt': '葡萄牙语',
            'it': '意大利语',
            'ar': '阿拉伯语',
            'hi': '印地语',
            'auto': '自动检测'
        }
    
    def load_model(self, model_name='base'):
        """
        加载Whisper模型
        
        参数：
            model_name: 模型名称（tiny, base, small, medium, large）
            
        返回：
            加载的模型对象
        """
        if model_name not in self.available_models:
            raise ValueError(f"不支持的模型: {model_name}。支持的模型: {self.available_models}")
        
        # 如果模型已经加载且相同，直接返回
        if self.model is not None and self.model_name == model_name:
            return self.model
        
        try:
            import whisper
            
            print(f"正在加载Whisper {model_name} 模型到 {self.device}...")
            start_time = time.time()
            
            # 加载模型
            self.model = whisper.load_model(model_name, device=self.device)
            self.model_name = model_name
            
            load_time = time.time() - start_time
            print(f"模型加载完成，耗时: {load_time:.2f} 秒")
            
            return self.model
            
        except ImportError:
            raise RuntimeError("请安装openai-whisper库: pip install openai-whisper")
        except Exception as e:
            raise RuntimeError(f"模型加载失败: {str(e)}")
    
    def transcribe(self, audio_data, sample_rate=None, language='auto', model_name='base'):
        """
        转写音频为文字
        
        参数：
            audio_data: 音频数据（numpy数组或文件路径）
            sample_rate: 采样率（如果是numpy数组）
            language: 语言代码（'auto'为自动检测）
            model_name: 模型名称
            
        返回：
            包含转写结果的字典
        """
        # 确保模型已加载
        self.load_model(model_name)
        
        # 准备转写参数
        transcribe_kwargs = {}
        
        if language != 'auto':
            transcribe_kwargs['language'] = language
        
        try:
            start_time = time.time()
            
            # 根据输入类型进行处理
            if isinstance(audio_data, str):
                # 输入是文件路径
                result = self.model.transcribe(audio_data, **transcribe_kwargs)
            else:
                # 输入是numpy数组
                # Whisper期望的是16kHz采样率的单声道音频
                result = self.model.transcribe(audio_data, **transcribe_kwargs)
            
            processing_time = time.time() - start_time
            
            # 处理转写结果
            transcription = self._process_transcription_result(result, processing_time)
            
            return transcription
            
        except Exception as e:
            raise RuntimeError(f"转写失败: {str(e)}")
    
    def _process_transcription_result(self, result, processing_time):
        """
        处理Whisper的转写结果
        
        参数：
            result: Whisper返回的原始结果
            processing_time: 处理时间（秒）
            
        返回：
            标准化的转写结果字典
        """
        # 提取完整文本
        full_text = result.get('text', '').strip()
        
        # 提取检测到的语言
        detected_language = result.get('language', None)
        
        # 处理分段信息
        segments = []
        total_confidence = 0.0
        segment_count = 0
        
        raw_segments = result.get('segments', [])
        
        for seg in raw_segments:
            segment = {
                'id': seg.get('id'),
                'start': seg.get('start', 0.0),
                'end': seg.get('end', 0.0),
                'text': seg.get('text', '').strip(),
                'tokens': seg.get('tokens', []),
                'temperature': seg.get('temperature'),
                'avg_logprob': seg.get('avg_logprob'),
                'compression_ratio': seg.get('compression_ratio'),
                'no_speech_prob': seg.get('no_speech_prob')
            }
            
            # 计算置信度（基于avg_logprob）
            if segment['avg_logprob'] is not None:
                confidence = np.exp(segment['avg_logprob'])
                segment['confidence'] = float(confidence)
                total_confidence += confidence
                segment_count += 1
            
            segments.append(segment)
        
        # 计算平均置信度
        avg_confidence = total_confidence / segment_count if segment_count > 0 else None
        
        # 构建最终结果
        transcription = {
            'text': full_text,
            'language_detected': detected_language,
            'segments': segments,
            'segments_json': json.dumps(segments, ensure_ascii=False),
            'confidence': avg_confidence,
            'processing_time': processing_time,
            'segment_count': len(segments),
            'word_count': len(full_text.split()) if full_text else 0
        }
        
        return transcription
    
    def transcribe_file(self, file_path, language='auto', model_name='base',
                        noise_reduction=False, speed_adjustment=1.0):
        """
        转写音频文件（完整流程）
        
        参数：
            file_path: 音频文件路径
            language: 语言代码
            model_name: 模型名称
            noise_reduction: 是否应用降噪
            speed_adjustment: 语速调节因子
            
        返回：
            转写结果字典
        """
        processed_path = file_path
        
        try:
            # 应用预处理（如果需要）
            if noise_reduction or speed_adjustment != 1.0:
                from app.utils.audio_processor import audio_processor
                
                if noise_reduction:
                    processed_path = audio_processor.apply_noise_reduction(processed_path)
                
                if speed_adjustment != 1.0:
                    processed_path = audio_processor.adjust_speed(processed_path, speed_adjustment)
            
            # 执行转写
            result = self.transcribe(processed_path, language=language, model_name=model_name)
            
            # 清理临时文件
            if processed_path != file_path:
                try:
                    os.remove(processed_path)
                except:
                    pass
            
            return result
            
        except Exception as e:
            # 确保清理临时文件
            if processed_path != file_path and os.path.exists(processed_path):
                try:
                    os.remove(processed_path)
                except:
                    pass
            raise e
    
    def transcribe_realtime(self, audio_stream, language='auto', model_name='base',
                             chunk_duration=3.0):
        """
        实时语音转写（生成器）
        
        参数：
            audio_stream: 音频流（生成器，每次返回音频数据块）
            language: 语言代码
            model_name: 模型名称
            chunk_duration: 每个数据块的持续时间（秒）
            
        产量：
            每个数据块的转写结果
        """
        # 确保模型已加载
        self.load_model(model_name)
        
        # 准备转写参数
        transcribe_kwargs = {}
        if language != 'auto':
            transcribe_kwargs['language'] = language
        
        buffer = None
        buffer_duration = 0.0
        
        try:
            for audio_chunk, sample_rate in audio_stream:
                # 将音频块添加到缓冲区
                if buffer is None:
                    buffer = audio_chunk
                else:
                    buffer = np.concatenate([buffer, audio_chunk])
                
                buffer_duration += len(audio_chunk) / sample_rate
                
                # 当缓冲区达到指定持续时间时进行转写
                if buffer_duration >= chunk_duration:
                    # 执行转写
                    result = self.model.transcribe(buffer, **transcribe_kwargs)
                    
                    # 处理结果
                    transcription = self._process_transcription_result(result, 0)
                    transcription['buffer_duration'] = buffer_duration
                    
                    # 产出结果
                    yield transcription
                    
                    # 重置缓冲区（保留部分重叠以提高连贯性）
                    overlap_samples = int(0.5 * sample_rate)  # 0.5秒重叠
                    if len(buffer) > overlap_samples:
                        buffer = buffer[-overlap_samples:]
                        buffer_duration = overlap_samples / sample_rate
                    else:
                        buffer = None
                        buffer_duration = 0.0
            
            # 处理剩余的缓冲区
            if buffer is not None and len(buffer) > 0:
                result = self.model.transcribe(buffer, **transcribe_kwargs)
                transcription = self._process_transcription_result(result, 0)
                transcription['buffer_duration'] = buffer_duration
                transcription['is_final'] = True
                yield transcription
                
        except Exception as e:
            raise RuntimeError(f"实时转写失败: {str(e)}")
    
    def get_supported_languages(self):
        """
        获取支持的语言列表
        
        返回：
            语言代码到名称的映射字典
        """
        return self.language_names.copy()
    
    def get_available_models(self):
        """
        获取可用的模型列表
        
        返回：
            模型名称列表
        """
        return self.available_models.copy()
    
    def get_model_info(self, model_name):
        """
        获取模型信息
        
        参数：
            model_name: 模型名称
            
        返回：
            包含模型信息的字典
        """
        model_info = {
            'tiny': {
                'name': 'Tiny',
                'parameters': '39M',
                'required_vram': '~1GB',
                'speed': '最快',
                'accuracy': '较低',
                'description': '适合快速测试或资源受限环境'
            },
            'base': {
                'name': 'Base',
                'parameters': '74M',
                'required_vram': '~1GB',
                'speed': '快',
                'accuracy': '一般',
                'description': '平衡速度和精度的良好选择'
            },
            'small': {
                'name': 'Small',
                'parameters': '244M',
                'required_vram': '~2GB',
                'speed': '中等',
                'accuracy': '较好',
                'description': '适合大多数实际应用场景'
            },
            'medium': {
                'name': 'Medium',
                'parameters': '769M',
                'required_vram': '~5GB',
                'speed': '较慢',
                'accuracy': '高',
                'description': '适合需要高精度的应用'
            },
            'large': {
                'name': 'Large',
                'parameters': '1550M',
                'required_vram': '~10GB',
                'speed': '最慢',
                'accuracy': '最高',
                'description': '最高精度，适合专业应用'
            }
        }
        
        return model_info.get(model_name, {})
    
    def unload_model(self):
        """
        卸载模型，释放内存
        """
        if self.model is not None:
            del self.model
            self.model = None
            self.model_name = None
            
            # 尝试清理GPU内存
            if self.device == 'cuda' and torch.cuda.is_available():
                torch.cuda.empty_cache()
            
            print("模型已卸载，内存已释放")


# 创建全局语音识别器实例
speech_recognizer = SpeechRecognizer()


def init_speech_recognizer(app):
    """
    初始化语音识别器
    
    参数：
        app: Flask应用实例
    """
    # 可以在这里进行额外的初始化配置
    pass
