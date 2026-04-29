"""
音频转文字与字幕生成系统 - 音频处理工具类

功能：
- 音频文件格式转换
- 音频降噪处理
- 音频语速调节
- 音频属性获取
- 音频文件保存与加载

作者：AudioTranscribe System
日期：2026
"""

import os
import numpy as np
import soundfile as sf
from pydub import AudioSegment
from pydub.utils import mediainfo
from werkzeug.utils import secure_filename
from flask import current_app

import warnings
warnings.filterwarnings('ignore')


class AudioProcessor:
    """
    音频处理工具类
    
    提供完整的音频处理功能，包括格式转换、降噪、语速调节等
    """
    
    def __init__(self):
        """
        初始化音频处理器
        """
        self.upload_folder = None
        self.output_folder = None
        self.temp_folder = None
        self.sample_rate = 16000
        self.channels = 1
        self.bit_depth = 16
    
    def init_app(self, app):
        """
        使用Flask应用配置初始化处理器
        
        参数：
            app: Flask应用实例
        """
        self.upload_folder = app.config.get('UPLOAD_FOLDER')
        self.output_folder = app.config.get('OUTPUT_FOLDER')
        self.temp_folder = app.config.get('TEMP_FOLDER')
        self.sample_rate = app.config.get('AUDIO_SAMPLE_RATE', 16000)
        self.channels = app.config.get('AUDIO_CHANNELS', 1)
        self.bit_depth = app.config.get('AUDIO_BIT_DEPTH', 16)
        
        # 确保目录存在
        self._ensure_directories()
    
    def _ensure_directories(self):
        """
        确保必要的目录存在
        """
        for folder in [self.upload_folder, self.output_folder, self.temp_folder]:
            if folder and not os.path.exists(folder):
                os.makedirs(folder, exist_ok=True)
    
    def save_uploaded_file(self, file, user_id, custom_filename=None):
        """
        保存上传的音频文件
        
        参数：
            file: Flask文件对象
            user_id: 用户ID
            custom_filename: 自定义文件名（可选）
            
        返回：
            包含文件信息的字典
        """
        if file and self._allowed_file(file.filename):
            # 获取原始文件名
            original_filename = secure_filename(file.filename)
            
            # 生成保存文件名
            if custom_filename:
                save_filename = secure_filename(custom_filename)
            else:
                # 使用时间戳和用户ID生成唯一文件名
                import time
                timestamp = int(time.time())
                name, ext = os.path.splitext(original_filename)
                save_filename = f"{user_id}_{timestamp}_{name}{ext}"
            
            # 创建用户目录
            user_upload_dir = os.path.join(self.upload_folder, str(user_id))
            os.makedirs(user_upload_dir, exist_ok=True)
            
            # 保存文件
            file_path = os.path.join(user_upload_dir, save_filename)
            file.save(file_path)
            
            # 获取文件信息
            file_info = self._get_file_info(file_path)
            file_info.update({
                'original_filename': original_filename,
                'save_filename': save_filename,
                'file_path': file_path,
                'user_id': user_id
            })
            
            return file_info
        
        raise ValueError('不支持的文件格式')
    
    def _allowed_file(self, filename):
        """
        检查文件格式是否允许
        
        参数：
            filename: 文件名
            
        返回：
            布尔值，表示是否允许
        """
        allowed_extensions = {'mp3', 'wav', 'ogg', 'flac', 'aac', 'm4a', 'wma'}
        return '.' in filename and \
               filename.rsplit('.', 1)[1].lower() in allowed_extensions
    
    def _get_file_info(self, file_path):
        """
        获取音频文件的详细信息
        
        参数：
            file_path: 文件路径
            
        返回：
            包含文件信息的字典
        """
        info = {}
        
        # 首先获取不需要ffmpeg的基本信息（这些总是可用的）
        try:
            info['file_size'] = os.path.getsize(file_path)
            info['file_format'] = os.path.splitext(file_path)[1][1:].lower()
        except Exception as e:
            print(f"获取文件基本信息时出错: {e}")
            info['file_size'] = 0
            info['file_format'] = 'unknown'
        
        # 尝试使用pydub获取音频属性（需要ffmpeg）
        try:
            # 先检查ffmpeg是否可用
            try:
                from pydub.utils import which
                ffmpeg_path = which('ffmpeg')
                if not ffmpeg_path:
                    raise RuntimeError("ffmpeg 未找到，请先安装 ffmpeg")
            except ImportError:
                # which 函数可能不可用，直接尝试
                pass
            
            # 使用pydub获取基本信息
            audio = AudioSegment.from_file(file_path)
            info['duration'] = len(audio) / 1000.0  # 秒
            info['sample_rate'] = audio.frame_rate
            info['channels'] = audio.channels
            info['sample_width'] = audio.sample_width
            
            # 使用mediainfo获取更多信息
            try:
                media_info = mediainfo(file_path)
                info['bit_rate'] = int(media_info.get('bit_rate', 0)) if media_info.get('bit_rate') else 0
                info['codec'] = media_info.get('codec_name', 'unknown')
                info['format'] = media_info.get('format_name', 'unknown')
            except Exception as e:
                print(f"获取媒体信息时出错: {e}")
                info['bit_rate'] = 0
                info['codec'] = 'unknown'
                info['format'] = 'unknown'
            
            print(f"成功获取音频信息: 时长={info.get('duration')}秒, 采样率={info.get('sample_rate')}Hz, 声道={info.get('channels')}")
            
        except Exception as e:
            error_msg = f"获取音频信息时出错（可能需要安装ffmpeg）: {e}"
            print(error_msg)
            info['error'] = error_msg
            
            # 设置默认值，确保即使ffmpeg不可用也能继续
            info['duration'] = None
            info['sample_rate'] = None
            info['channels'] = None
            info['sample_width'] = None
            info['bit_rate'] = 0
            info['codec'] = 'unknown'
            info['format'] = 'unknown'
        
        return info
    
    def convert_to_wav(self, file_path, output_path=None, target_sample_rate=None):
        """
        将音频文件转换为WAV格式（Whisper推荐格式）
        
        参数：
            file_path: 输入文件路径
            output_path: 输出文件路径（可选）
            target_sample_rate: 目标采样率（可选）
            
        返回：
            输出文件路径
        """
        if target_sample_rate is None:
            target_sample_rate = self.sample_rate
        
        if output_path is None:
            # 生成默认输出路径
            base, _ = os.path.splitext(file_path)
            output_path = f"{base}_converted.wav"
        
        try:
            # 加载音频
            audio = AudioSegment.from_file(file_path)
            
            # 转换采样率和声道
            audio = audio.set_frame_rate(target_sample_rate)
            audio = audio.set_channels(self.channels)
            audio = audio.set_sample_width(self.bit_depth // 8)
            
            # 导出为WAV
            audio.export(output_path, format='wav')
            
            return output_path
            
        except Exception as e:
            raise RuntimeError(f"音频转换失败: {str(e)}")
    
    def load_audio_for_whisper(self, file_path):
        """
        加载音频文件为Whisper所需的格式
        
        参数：
            file_path: 文件路径
            
        返回：
            (audio_np, sample_rate) 音频数据和采样率
        """
        try:
            # 先转换为WAV
            temp_wav = self.convert_to_wav(file_path)
            
            # 加载音频数据
            audio_data, sample_rate = sf.read(temp_wav)
            
            # 转换为单声道（如果不是）
            if len(audio_data.shape) > 1:
                audio_data = np.mean(audio_data, axis=1)
            
            # 转换为float32
            audio_data = audio_data.astype(np.float32)
            
            # 清理临时文件
            if temp_wav != file_path:
                try:
                    os.remove(temp_wav)
                except:
                    pass
            
            return audio_data, sample_rate
            
        except Exception as e:
            raise RuntimeError(f"加载音频失败: {str(e)}")
    
    def apply_noise_reduction(self, file_path, output_path=None, noise_threshold=0.02):
        """
        应用降噪处理
        
        参数：
            file_path: 输入文件路径
            output_path: 输出文件路径（可选）
            noise_threshold: 噪声阈值
            
        返回：
            输出文件路径
        """
        if output_path is None:
            base, ext = os.path.splitext(file_path)
            output_path = f"{base}_denoised{ext}"
        
        try:
            import noisereduce as nr
            
            # 加载音频
            audio_data, sample_rate = sf.read(file_path)
            
            # 确保是单声道
            if len(audio_data.shape) > 1:
                audio_data = audio_data[:, 0]
            
            # 应用降噪
            reduced_noise = nr.reduce_noise(
                y=audio_data,
                sr=sample_rate,
                prop_decrease=noise_threshold
            )
            
            # 保存处理后的音频
            sf.write(output_path, reduced_noise, sample_rate)
            
            return output_path
            
        except ImportError:
            raise RuntimeError("请安装noisereduce库: pip install noisereduce")
        except Exception as e:
            raise RuntimeError(f"降噪处理失败: {str(e)}")
    
    def adjust_speed(self, file_path, speed_factor, output_path=None):
        """
        调节音频语速
        
        参数：
            file_path: 输入文件路径
            speed_factor: 语速因子（0.5-2.0，1.0为正常速度）
            output_path: 输出文件路径（可选）
            
        返回：
            输出文件路径
        """
        if speed_factor <= 0:
            raise ValueError("语速因子必须大于0")
        
        if output_path is None:
            base, ext = os.path.splitext(file_path)
            output_path = f"{base}_speed_{speed_factor:.1f}{ext}"
        
        try:
            # 加载音频
            audio = AudioSegment.from_file(file_path)
            
            # 调节语速
            # 注意：pydub本身不支持直接的时间拉伸，我们使用简单的方法
            # 实际项目中可能需要使用更专业的库如librosa或pyrubberband
            
            if speed_factor != 1.0:
                # 使用librosa进行时间拉伸
                import librosa
                
                # 加载音频数据
                y, sr = librosa.load(file_path, sr=None)
                
                # 时间拉伸
                y_stretched = librosa.effects.time_stretch(y, rate=speed_factor)
                
                # 保存处理后的音频
                sf.write(output_path, y_stretched, sr)
            else:
                # 语速因子为1.0，直接复制
                audio.export(output_path, format=os.path.splitext(file_path)[1][1:])
            
            return output_path
            
        except ImportError:
            raise RuntimeError("请安装librosa库: pip install librosa")
        except Exception as e:
            raise RuntimeError(f"语速调节失败: {str(e)}")
    
    def adjust_volume(self, file_path, volume_change, output_path=None):
        """
        调节音频音量
        
        参数：
            file_path: 输入文件路径
            volume_change: 音量变化（dB，正数增加，负数减少）
            output_path: 输出文件路径（可选）
            
        返回：
            输出文件路径
        """
        if output_path is None:
            base, ext = os.path.splitext(file_path)
            output_path = f"{base}_volume_{volume_change:+d}dB{ext}"
        
        try:
            # 加载音频
            audio = AudioSegment.from_file(file_path)
            
            # 调节音量
            adjusted_audio = audio + volume_change
            
            # 保存处理后的音频
            adjusted_audio.export(output_path, format=os.path.splitext(file_path)[1][1:])
            
            return output_path
            
        except Exception as e:
            raise RuntimeError(f"音量调节失败: {str(e)}")
    
    def split_audio(self, file_path, segment_duration=30, output_dir=None):
        """
        将音频分割为多个片段
        
        参数：
            file_path: 输入文件路径
            segment_duration: 每个片段的持续时间（秒）
            output_dir: 输出目录（可选）
            
        返回：
            分割后的文件路径列表
        """
        if output_dir is None:
            base, _ = os.path.splitext(file_path)
            output_dir = f"{base}_segments"
        
        os.makedirs(output_dir, exist_ok=True)
        
        try:
            # 加载音频
            audio = AudioSegment.from_file(file_path)
            
            # 计算分割点
            segment_duration_ms = segment_duration * 1000
            total_duration_ms = len(audio)
            
            segment_files = []
            segment_index = 0
            
            for start_ms in range(0, total_duration_ms, segment_duration_ms):
                end_ms = min(start_ms + segment_duration_ms, total_duration_ms)
                segment = audio[start_ms:end_ms]
                
                # 生成输出文件名
                segment_filename = f"segment_{segment_index:04d}.wav"
                segment_path = os.path.join(output_dir, segment_filename)
                
                # 导出片段
                segment.export(segment_path, format='wav')
                segment_files.append(segment_path)
                
                segment_index += 1
            
            return segment_files
            
        except Exception as e:
            raise RuntimeError(f"音频分割失败: {str(e)}")
    
    def get_audio_duration(self, file_path):
        """
        获取音频时长
        
        参数：
            file_path: 文件路径
            
        返回：
            时长（秒）
        """
        try:
            audio = AudioSegment.from_file(file_path)
            return len(audio) / 1000.0
        except Exception as e:
            raise RuntimeError(f"获取音频时长失败: {str(e)}")
    
    def get_audio_samples(self, file_path, start_time=0, duration=None):
        """
        获取音频的指定时间段的样本数据
        
        参数：
            file_path: 文件路径
            start_time: 开始时间（秒）
            duration: 持续时间（秒，可选）
            
        返回：
            (samples, sample_rate) 样本数据和采样率
        """
        try:
            audio = AudioSegment.from_file(file_path)
            
            # 计算时间范围
            start_ms = start_time * 1000
            if duration is None:
                end_ms = len(audio)
            else:
                end_ms = start_ms + duration * 1000
            
            # 截取音频片段
            segment = audio[start_ms:end_ms]
            
            # 转换为numpy数组
            samples = np.array(segment.get_array_of_samples())
            
            # 归一化到[-1, 1]
            sample_width = segment.sample_width
            max_value = 2 ** (8 * sample_width - 1)
            samples = samples.astype(np.float32) / max_value
            
            return samples, segment.frame_rate
            
        except Exception as e:
            raise RuntimeError(f"获取音频样本失败: {str(e)}")


# 创建全局音频处理器实例
audio_processor = AudioProcessor()


def init_audio_processor(app):
    """
    初始化音频处理器
    
    参数：
        app: Flask应用实例
    """
    audio_processor.init_app(app)
