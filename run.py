"""
音频转文字与字幕生成系统 - 主运行文件

功能：
- 启动Flask应用
- 配置运行参数
- 提供命令行接口

作者：AudioTranscribe System
日期：2026
"""

import os
import sys
from dotenv import load_dotenv


# 加载环境变量
load_dotenv()


def create_app():
    """
    创建并配置Flask应用
    
    返回：
        配置好的Flask应用实例
    """
    from app import create_app
    from config import config
    
    # 获取环境配置
    config_name = os.environ.get('FLASK_ENV', 'development')
    
    # 创建应用
    app = create_app(config[config_name])
    
    return app


def setup_logging(app):
    """
    设置日志配置
    
    参数：
        app: Flask应用实例
    """
    import logging
    from logging.handlers import RotatingFileHandler
    
    # 确保日志目录存在
    log_dir = os.path.join(os.path.dirname(__file__), 'logs')
    os.makedirs(log_dir, exist_ok=True)
    
    # 配置文件日志处理器
    file_handler = RotatingFileHandler(
        os.path.join(log_dir, 'app.log'),
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=5,
        encoding='utf-8'
    )
    
    # 设置日志格式
    file_handler.setFormatter(logging.Formatter(
        '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
    ))
    
    # 设置日志级别
    file_handler.setLevel(logging.INFO)
    app.logger.addHandler(file_handler)
    
    # 控制台日志（仅在开发环境）
    if app.debug:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(logging.Formatter(
            '%(levelname)s: %(message)s'
        ))
        console_handler.setLevel(logging.DEBUG)
        app.logger.addHandler(console_handler)


def init_directories():
    """
    初始化必要的目录
    """
    directories = [
        'uploads',
        'outputs',
        'temp',
        'instance',
        'logs'
    ]
    
    for directory in directories:
        dir_path = os.path.join(os.path.dirname(__file__), directory)
        os.makedirs(dir_path, exist_ok=True)


if __name__ == '__main__':
    # 初始化目录
    init_directories()
    
    # 创建应用
    app = create_app()
    
    # 设置日志
    setup_logging(app)
    
    # 打印启动信息
    print('=' * 60)
    print('音频转文字与字幕生成系统')
    print('=' * 60)
    print(f'版本: 1.0.0')
    print(f'环境: {os.environ.get("FLASK_ENV", "development")}')
    print(f'调试模式: {app.debug}')
    print('=' * 60)
    print('默认账户:')
    print('  - 管理员: admin / admin123')
    print('  - 普通用户: user / user123')
    print('=' * 60)
    print('功能列表:')
    print('  - 音频文件上传与管理')
    print('  - 实时音频转写 (Whisper模型)')
    print('  - 字幕自动生成 (SRT/VTT格式)')
    print('  - 字幕编辑与校对')
    print('  - 多语种转写支持')
    print('  - 批量处理功能')
    print('  - 转写结果导出')
    print('  - 语速调节与降噪处理')
    print('  - 权限分级管理')
    print('=' * 60)
    
    # 获取运行参数
    host = os.environ.get('FLASK_HOST', '127.0.0.1')
    port = int(os.environ.get('FLASK_PORT', 5000))
    
    # 启动应用
    app.run(
        host=host,
        port=port,
        debug=app.debug,
        use_reloader=True,
        threaded=True
    )
