"""
音频转文字与字幕生成系统 - 数据库模型

功能：
- 定义用户模型
- 定义音频文件模型
- 定义转录结果模型
- 定义字幕模型
- 定义处理任务模型

作者：AudioTranscribe System
日期：2026
"""

from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db


class User(UserMixin, db.Model):
    """
    用户模型
    
    存储系统用户的基本信息，包括认证信息、角色和状态
    """
    
    __tablename__ = 'users'
    
    # 基本信息
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(128), nullable=False)
    
    # 角色和权限
    role = db.Column(db.String(20), nullable=False, default='user')
    
    # 状态信息
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    # 关系
    audio_files = db.relationship('AudioFile', backref='owner', lazy='dynamic', 
                                    cascade='all, delete-orphan')
    transcriptions = db.relationship('Transcription', backref='owner', lazy='dynamic',
                                       cascade='all, delete-orphan')
    subtitles = db.relationship('Subtitle', backref='owner', lazy='dynamic',
                                 cascade='all, delete-orphan')
    batch_tasks = db.relationship('BatchTask', backref='owner', lazy='dynamic',
                                    cascade='all, delete-orphan')
    
    def set_password(self, password):
        """
        设置密码（加密存储）
        
        参数：
            password: 明文密码
        """
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        """
        验证密码
        
        参数：
            password: 明文密码
            
        返回：
            布尔值，表示密码是否匹配
        """
        return check_password_hash(self.password_hash, password)
    
    def has_permission(self, permission):
        """
        检查用户是否拥有特定权限
        
        参数：
            permission: 权限名称
            
        返回：
            布尔值，表示是否拥有该权限
        """
        from config import Config
        role_config = Config.ROLES.get(self.role, {})
        permissions = role_config.get('permissions', [])
        return permission in permissions
    
    def get_role_name(self):
        """
        获取角色的显示名称
        
        返回：
            角色的显示名称
        """
        from config import Config
        role_config = Config.ROLES.get(self.role, {})
        return role_config.get('name', self.role)
    
    def __repr__(self):
        """
        用户对象的字符串表示
        """
        return f'<User {self.username}>'


class AudioFile(db.Model):
    """
    音频文件模型
    
    存储上传的音频文件信息，包括原始文件和处理后的文件
    """
    
    __tablename__ = 'audio_files'
    
    # 基本信息
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.String(512), nullable=False)
    file_size = db.Column(db.Integer, nullable=False)  # 字节
    file_format = db.Column(db.String(10), nullable=False)
    
    # 音频属性
    duration = db.Column(db.Float)  # 秒
    sample_rate = db.Column(db.Integer)
    channels = db.Column(db.Integer)
    bit_depth = db.Column(db.Integer)
    
    # 处理状态
    is_processed = db.Column(db.Boolean, default=False)
    processed_path = db.Column(db.String(512))
    noise_reduced = db.Column(db.Boolean, default=False)
    speed_adjusted = db.Column(db.Boolean, default=False)
    
    # 元数据
    title = db.Column(db.String(255))
    artist = db.Column(db.String(255))
    album = db.Column(db.String(255))
    genre = db.Column(db.String(100))
    
    # 时间信息
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 外键
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # 关系
    transcriptions = db.relationship('Transcription', backref='audio_file', lazy='dynamic',
                                       cascade='all, delete-orphan')
    
    def __repr__(self):
        """
        音频文件对象的字符串表示
        """
        return f'<AudioFile {self.original_filename}>'
    
    def get_duration_str(self):
        """
        获取格式化的时长字符串
        
        返回：
            格式化的时长字符串，如 "00:05:30"
        """
        if not self.duration:
            return "00:00:00"
        
        hours = int(self.duration // 3600)
        minutes = int((self.duration % 3600) // 60)
        seconds = int(self.duration % 60)
        
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    
    def get_file_size_str(self):
        """
        获取格式化的文件大小字符串
        
        返回：
            格式化的文件大小字符串，如 "10.5 MB"
        """
        if not self.file_size:
            return "0 B"
        
        units = ['B', 'KB', 'MB', 'GB']
        size = self.file_size
        unit_index = 0
        
        while size >= 1024 and unit_index < len(units) - 1:
            size /= 1024
            unit_index += 1
        
        return f"{size:.1f} {units[unit_index]}"


class Transcription(db.Model):
    """
    转录结果模型
    
    存储音频转文字的结果，包括文本、时间戳和置信度
    """
    
    __tablename__ = 'transcriptions'
    
    # 基本信息
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.Text, nullable=False)
    language = db.Column(db.String(10), default='auto')
    language_detected = db.Column(db.String(10))
    
    # 分段信息
    segments = db.Column(db.Text)  # JSON格式存储分段信息
    
    # 质量信息
    confidence = db.Column(db.Float)  # 平均置信度
    processing_time = db.Column(db.Float)  # 处理时间（秒）
    
    # 状态信息
    status = db.Column(db.String(20), default='pending')  # pending, processing, completed, failed
    error_message = db.Column(db.Text)
    
    # 时间信息
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    
    # 外键
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    audio_file_id = db.Column(db.Integer, db.ForeignKey('audio_files.id'), nullable=False)
    batch_task_id = db.Column(db.Integer, db.ForeignKey('batch_tasks.id'))
    
    # 关系
    subtitles = db.relationship('Subtitle', backref='transcription', lazy='dynamic',
                                 cascade='all, delete-orphan')
    
    def __repr__(self):
        """
        转录结果对象的字符串表示
        """
        return f'<Transcription {self.id}>'
    
    def get_preview(self, max_length=100):
        """
        获取文本预览
        
        参数：
            max_length: 最大长度
            
        返回：
            截断后的文本预览
        """
        if not self.text:
            return ""
        
        if len(self.text) <= max_length:
            return self.text
        
        return self.text[:max_length] + "..."


class Subtitle(db.Model):
    """
    字幕模型
    
    存储生成的字幕信息，包括格式、内容和编辑状态
    """
    
    __tablename__ = 'subtitles'
    
    # 基本信息
    id = db.Column(db.Integer, primary_key=True)
    subtitle_format = db.Column(db.String(10), default='srt')  # srt, vtt
    content = db.Column(db.Text, nullable=False)
    
    # 字幕样式设置
    font_name = db.Column(db.String(50), default='Arial')
    font_size = db.Column(db.Integer, default=24)
    font_color = db.Column(db.String(20), default='#FFFFFF')
    background_color = db.Column(db.String(20), default='#000000')
    opacity = db.Column(db.Float, default=0.7)
    
    # 编辑信息
    is_edited = db.Column(db.Boolean, default=False)
    edited_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    edited_at = db.Column(db.DateTime)
    
    # 导出信息
    export_path = db.Column(db.String(512))
    
    # 时间信息
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 外键
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    transcription_id = db.Column(db.Integer, db.ForeignKey('transcriptions.id'), nullable=False)
    
    def __repr__(self):
        """
        字幕对象的字符串表示
        """
        return f'<Subtitle {self.id} ({self.subtitle_format})>'
    
    def get_download_filename(self):
        """
        获取下载文件名
        
        返回：
            下载文件名，如 "subtitle_1.srt"
        """
        return f"subtitle_{self.id}.{self.subtitle_format}"


class BatchTask(db.Model):
    """
    批量处理任务模型
    
    存储批量处理任务的信息，包括任务状态、进度和结果
    """
    
    __tablename__ = 'batch_tasks'
    
    # 基本信息
    id = db.Column(db.Integer, primary_key=True)
    task_name = db.Column(db.String(255))
    
    # 任务配置
    language = db.Column(db.String(10), default='auto')
    subtitle_format = db.Column(db.String(10), default='srt')
    noise_reduction = db.Column(db.Boolean, default=False)
    speed_adjustment = db.Column(db.Float, default=1.0)
    
    # 进度信息
    total_files = db.Column(db.Integer, default=0)
    processed_files = db.Column(db.Integer, default=0)
    failed_files = db.Column(db.Integer, default=0)
    
    # 状态信息
    status = db.Column(db.String(20), default='pending')  # pending, processing, completed, failed
    error_message = db.Column(db.Text)
    
    # 时间信息
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    started_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    
    # 外键
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # 关系
    transcriptions = db.relationship('Transcription', backref='batch_task', lazy='dynamic')
    
    def __repr__(self):
        """
        批量处理任务对象的字符串表示
        """
        return f'<BatchTask {self.id}>'
    
    def get_progress_percent(self):
        """
        获取任务进度百分比
        
        返回：
            进度百分比（0-100）
        """
        if self.total_files == 0:
            return 0
        
        return int((self.processed_files + self.failed_files) / self.total_files * 100)
    
    def get_status_display(self):
        """
        获取状态的显示名称
        
        返回：
            状态的显示名称
        """
        status_map = {
            'pending': '等待中',
            'processing': '处理中',
            'completed': '已完成',
            'failed': '失败'
        }
        return status_map.get(self.status, self.status)
