"""
音频转文字与字幕生成系统 - 应用初始化模块

功能：
- 创建Flask应用实例
- 配置应用设置
- 初始化扩展
- 注册蓝图
- 配置错误处理

作者：AudioTranscribe System
日期：2026
"""

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from config import Config

# 初始化扩展
db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()

# 登录管理器配置
login_manager.login_view = 'auth.login'
login_manager.login_message = '请先登录以访问此页面。'
login_manager.login_message_category = 'warning'


def init_utils(app):
    """
    初始化工具类
    
    参数：
        app: Flask应用实例
    """
    from app.utils.audio_processor import audio_processor
    from app.utils.speech_recognizer import init_speech_recognizer
    from app.utils.subtitle_generator import init_subtitle_generator
    
    # 初始化音频处理器
    audio_processor.init_app(app)
    
    # 初始化其他工具
    init_speech_recognizer(app)
    init_subtitle_generator(app)


def create_app(config_class=Config):
    """
    创建并配置Flask应用实例
    
    参数：
        config_class: 配置类，默认为Config
        
    返回：
        配置好的Flask应用实例
    """
    # 创建Flask应用
    app = Flask(__name__)
    
    # 加载配置
    app.config.from_object(config_class)
    
    # 初始化扩展
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    
    # 初始化工具类
    init_utils(app)
    
    # 注册蓝图
    from app.routes.auth import auth_bp
    from app.routes.main import main_bp
    from app.routes.audio import audio_bp
    from app.routes.subtitle import subtitle_bp
    from app.routes.batch import batch_bp
    
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(audio_bp)
    app.register_blueprint(subtitle_bp)
    app.register_blueprint(batch_bp)
    
    # 配置错误处理
    @app.errorhandler(404)
    def not_found_error(error):
        """
        404错误处理
        """
        from flask import render_template
        return render_template('errors/404.html'), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        """
        500错误处理
        """
        from flask import render_template
        db.session.rollback()
        return render_template('errors/500.html'), 500
    
    # 创建数据库表（如果不存在）
    with app.app_context():
        from app.models import User, AudioFile, Transcription, Subtitle
        db.create_all()
        
        # 创建管理员账户（如果不存在）
        admin = User.query.filter_by(username='admin').first()
        if not admin:
            from werkzeug.security import generate_password_hash
            admin = User(
                username='admin',
                email='admin@example.com',
                password_hash=generate_password_hash('admin123'),
                role='admin',
                is_active=True
            )
            db.session.add(admin)
            db.session.commit()
            print("管理员账户已创建: admin / admin123")
        
        # 创建普通用户账户（如果不存在）
        user = User.query.filter_by(username='user').first()
        if not user:
            from werkzeug.security import generate_password_hash
            user = User(
                username='user',
                email='user@example.com',
                password_hash=generate_password_hash('user123'),
                role='user',
                is_active=True
            )
            db.session.add(user)
            db.session.commit()
            print("普通用户账户已创建: user / user123")
    
    return app


@login_manager.user_loader
def load_user(user_id):
    """
    加载用户回调函数
    
    参数：
        user_id: 用户ID字符串
        
    返回：
        用户对象或None
    """
    from app.models import User
    return User.query.get(int(user_id))
