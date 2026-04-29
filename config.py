"""
音频转文字与字幕生成系统 - 配置文件

功能：
- 定义应用配置类
- 配置数据库连接
- 配置上传目录
- 配置安全设置
- 配置功能参数

作者：AudioTranscribe System
日期：2026
"""

import os
from datetime import timedelta


class Config:
    """
    基础配置类
    
    包含所有环境通用的配置项
    """
    
    # 应用基本配置
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'audio-transcribe-secret-key-2026'
    APP_NAME = '音频转文字与字幕生成系统'
    
    # 数据库配置
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(os.path.abspath(os.path.dirname(__file__)), 'instance', 'app.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # 上传文件配置
    UPLOAD_FOLDER = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'uploads')
    MAX_CONTENT_LENGTH = 500 * 1024 * 1024  # 最大500MB
    ALLOWED_AUDIO_EXTENSIONS = {'mp3', 'wav', 'ogg', 'flac', 'aac', 'm4a', 'wma'}
    
    # 输出文件配置
    OUTPUT_FOLDER = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'outputs')
    
    # 临时文件配置
    TEMP_FOLDER = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'temp')
    
    # CSRF保护
    WTF_CSRF_ENABLED = True
    WTF_CSRF_SECRET_KEY = 'csrf-secret-key-2026'
    
    # Session配置
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)
    
    # 音频处理配置
    AUDIO_SAMPLE_RATE = 16000  # Whisper推荐的采样率
    AUDIO_CHANNELS = 1  # 单声道
    AUDIO_BIT_DEPTH = 16  # 16位深度
    
    # 语音识别配置
    WHISPER_MODEL = 'base'  # 可选: tiny, base, small, medium, large
    LANGUAGES = {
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
    
    # 字幕生成配置
    DEFAULT_SUBTITLE_FORMAT = 'srt'  # 默认字幕格式
    MAX_SUBTITLE_LENGTH = 40  # 每行字幕最大字符数
    SUBTITLE_TIME_FORMAT = '%H:%M:%S'  # 时间显示格式
    
    # 批量处理配置
    MAX_BATCH_FILES = 10  # 最大批量处理文件数
    BATCH_PROCESS_INTERVAL = 1  # 批量处理间隔（秒）
    
    # 权限配置
    ROLES = {
        'admin': {
            'name': '管理员',
            'permissions': ['upload', 'transcribe', 'edit', 'delete', 'batch', 'export', 'manage_users']
        },
        'editor': {
            'name': '编辑员',
            'permissions': ['upload', 'transcribe', 'edit', 'export']
        },
        'user': {
            'name': '普通用户',
            'permissions': ['upload', 'transcribe', 'export']
        },
        'guest': {
            'name': '访客',
            'permissions': []
        }
    }
    
    # 邮件配置（可选）
    MAIL_SERVER = 'smtp.example.com'
    MAIL_PORT = 587
    MAIL_USE_TLS = True
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    
    # 日志配置
    LOG_LEVEL = 'INFO'
    LOG_FILE = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'logs', 'app.log')


class DevelopmentConfig(Config):
    """
    开发环境配置
    """
    
    DEBUG = True
    SQLALCHEMY_ECHO = True  # 显示SQL语句
    
    # 开发环境下可以放宽一些限制
    MAX_CONTENT_LENGTH = 1024 * 1024 * 1024  # 最大1GB
    
    # 开发环境使用更小的模型以加快测试
    WHISPER_MODEL = 'tiny'


class TestingConfig(Config):
    """
    测试环境配置
    """
    
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'  # 内存数据库
    WTF_CSRF_ENABLED = False  # 测试时禁用CSRF保护


class ProductionConfig(Config):
    """
    生产环境配置
    """
    
    # 生产环境强制使用环境变量中的密钥
    SECRET_KEY = os.environ.get('SECRET_KEY')
    if not SECRET_KEY:
        raise ValueError("生产环境必须设置SECRET_KEY环境变量")
    
    # 生产环境使用更大的模型以获得更好的效果
    WHISPER_MODEL = 'medium'
    
    # 生产环境启用更严格的安全设置
    SESSION_COOKIE_SECURE = True  # 仅通过HTTPS传输Cookie
    SESSION_COOKIE_HTTPONLY = True  # 防止JavaScript访问Cookie
    PERMANENT_SESSION_LIFETIME = timedelta(hours=1)  # 缩短会话时间


# 配置字典，方便根据环境选择
config = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
