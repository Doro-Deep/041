"""
音频转文字与字幕生成系统 - 表单定义模块

功能：
- 登录表单
- 注册表单
- 个人资料表单
- 修改密码表单
- 音频上传表单
- 转录设置表单
- 字幕生成表单
- 批量处理表单

作者：AudioTranscribe System
日期：2026
"""

from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed, FileRequired
from wtforms import StringField, PasswordField, BooleanField, SubmitField, TextAreaField, \
                    SelectField, FloatField, IntegerField, HiddenField, MultipleFileField
from wtforms.validators import DataRequired, Length, Email, EqualTo, ValidationError, \
                               Optional, NumberRange, Regexp

from app.models import User
from flask_login import current_user


# ============================================
# 用户认证相关表单
# ============================================

class LoginForm(FlaskForm):
    """
    用户登录表单
    
    字段：
    - username: 用户名或邮箱
    - password: 密码
    - remember: 记住我
    """
    
    username = StringField('用户名/邮箱', validators=[
        DataRequired(message='请输入用户名或邮箱'),
        Length(min=2, max=80, message='用户名长度应在2-80个字符之间')
    ])
    
    password = PasswordField('密码', validators=[
        DataRequired(message='请输入密码'),
        Length(min=6, max=128, message='密码长度应在6-128个字符之间')
    ])
    
    remember = BooleanField('记住我')
    
    submit = SubmitField('登录')


class RegistrationForm(FlaskForm):
    """
    用户注册表单
    
    字段：
    - username: 用户名
    - email: 邮箱
    - password: 密码
    - password2: 确认密码
    """
    
    username = StringField('用户名', validators=[
        DataRequired(message='请输入用户名'),
        Length(min=2, max=80, message='用户名长度应在2-80个字符之间'),
        Regexp('^[a-zA-Z0-9_]+$', message='用户名只能包含字母、数字和下划线')
    ])
    
    email = StringField('邮箱', validators=[
        DataRequired(message='请输入邮箱'),
        Email(message='请输入有效的邮箱地址'),
        Length(max=120, message='邮箱长度不能超过120个字符')
    ])
    
    password = PasswordField('密码', validators=[
        DataRequired(message='请输入密码'),
        Length(min=6, max=128, message='密码长度应在6-128个字符之间')
    ])
    
    password2 = PasswordField('确认密码', validators=[
        DataRequired(message='请确认密码'),
        EqualTo('password', message='两次输入的密码不一致')
    ])
    
    submit = SubmitField('注册')
    
    def validate_username(self, username):
        """
        验证用户名是否已存在
        """
        user = User.query.filter_by(username=username.data).first()
        if user:
            raise ValidationError('该用户名已被注册，请选择其他用户名')
    
    def validate_email(self, email):
        """
        验证邮箱是否已存在
        """
        user = User.query.filter_by(email=email.data).first()
        if user:
            raise ValidationError('该邮箱已被注册，请使用其他邮箱')


class ProfileForm(FlaskForm):
    """
    个人资料表单
    
    字段：
    - username: 用户名
    - email: 邮箱
    """
    
    username = StringField('用户名', validators=[
        DataRequired(message='请输入用户名'),
        Length(min=2, max=80, message='用户名长度应在2-80个字符之间'),
        Regexp('^[a-zA-Z0-9_]+$', message='用户名只能包含字母、数字和下划线')
    ])
    
    email = StringField('邮箱', validators=[
        DataRequired(message='请输入邮箱'),
        Email(message='请输入有效的邮箱地址'),
        Length(max=120, message='邮箱长度不能超过120个字符')
    ])
    
    submit = SubmitField('保存修改')


class ChangePasswordForm(FlaskForm):
    """
    修改密码表单
    
    字段：
    - old_password: 旧密码
    - new_password: 新密码
    - new_password2: 确认新密码
    """
    
    old_password = PasswordField('旧密码', validators=[
        DataRequired(message='请输入旧密码')
    ])
    
    new_password = PasswordField('新密码', validators=[
        DataRequired(message='请输入新密码'),
        Length(min=6, max=128, message='密码长度应在6-128个字符之间')
    ])
    
    new_password2 = PasswordField('确认新密码', validators=[
        DataRequired(message='请确认新密码'),
        EqualTo('new_password', message='两次输入的密码不一致')
    ])
    
    submit = SubmitField('修改密码')


# ============================================
# 音频处理相关表单
# ============================================

class AudioUploadForm(FlaskForm):
    """
    音频上传表单
    
    字段：
    - audio_file: 音频文件
    - title: 标题（可选）
    - artist: 艺术家（可选）
    """
    
    audio_file = FileField('音频文件', validators=[
        FileRequired(message='请选择音频文件'),
        FileAllowed(
            ['mp3', 'wav', 'ogg', 'flac', 'aac', 'm4a', 'wma'],
            message='只支持以下音频格式：MP3, WAV, OGG, FLAC, AAC, M4A, WMA'
        )
    ])
    
    title = StringField('标题', validators=[
        Optional(),
        Length(max=255, message='标题长度不能超过255个字符')
    ])
    
    artist = StringField('艺术家', validators=[
        Optional(),
        Length(max=255, message='艺术家名称长度不能超过255个字符')
    ])
    
    submit = SubmitField('上传音频')


class AudioProcessForm(FlaskForm):
    """
    音频处理表单
    
    字段：
    - noise_reduction: 是否降噪
    - speed_adjustment: 语速调节（0.5-2.0）
    """
    
    noise_reduction = BooleanField('启用降噪处理')
    
    speed_adjustment = FloatField('语速调节', validators=[
        Optional(),
        NumberRange(min=0.5, max=2.0, message='语速调节范围应为0.5-2.0倍')
    ], default=1.0)
    
    submit = SubmitField('处理音频')


# ============================================
# 语音识别相关表单
# ============================================

class TranscriptionForm(FlaskForm):
    """
    转录设置表单
    
    字段：
    - language: 语言选择
    - model: Whisper模型选择
    - audio_file_id: 关联的音频文件ID
    """
    
    def __init__(self, *args, **kwargs):
        super(TranscriptionForm, self).__init__(*args, **kwargs)
        
        # 动态设置语言选项
        from config import Config
        language_choices = [(code, name) for code, name in Config.LANGUAGES.items()]
        self.language.choices = language_choices
    
    language = SelectField('语言', choices=[], validators=[
        DataRequired(message='请选择语言')
    ])
    
    model = SelectField('识别模型', choices=[
        ('tiny', 'Tiny (最快，精度较低)'),
        ('base', 'Base (快，精度一般)'),
        ('small', 'Small (中等，精度较好)'),
        ('medium', 'Medium (较慢，精度高)'),
        ('large', 'Large (最慢，精度最高)')
    ], validators=[
        DataRequired(message='请选择识别模型')
    ])
    
    audio_file_id = HiddenField('音频文件ID', validators=[
        DataRequired(message='音频文件ID不能为空')
    ])
    
    submit = SubmitField('开始转写')


# ============================================
# 字幕生成相关表单
# ============================================

class SubtitleForm(FlaskForm):
    """
    字幕生成表单
    
    字段：
    - subtitle_format: 字幕格式
    - max_length: 每行最大字符数
    - transcription_id: 关联的转录ID
    """
    
    subtitle_format = SelectField('字幕格式', choices=[
        ('srt', 'SRT (最常用，兼容性好)'),
        ('vtt', 'VTT (WebVTT，HTML5视频支持)')
    ], validators=[
        DataRequired(message='请选择字幕格式')
    ])
    
    max_length = IntegerField('每行最大字符数', validators=[
        NumberRange(min=10, max=100, message='字符数范围应为10-100')
    ], default=40)
    
    transcription_id = HiddenField('转录ID', validators=[
        DataRequired(message='转录ID不能为空')
    ])
    
    submit = SubmitField('生成字幕')


class SubtitleEditForm(FlaskForm):
    """
    字幕编辑表单
    
    字段：
    - content: 字幕内容
    - font_name: 字体
    - font_size: 字体大小
    - font_color: 字体颜色
    - background_color: 背景颜色
    - opacity: 透明度
    """
    
    content = TextAreaField('字幕内容', validators=[
        DataRequired(message='字幕内容不能为空')
    ])
    
    font_name = StringField('字体', validators=[
        Optional(),
        Length(max=50, message='字体名称长度不能超过50个字符')
    ], default='Arial')
    
    font_size = IntegerField('字体大小', validators=[
        NumberRange(min=8, max=72, message='字体大小范围应为8-72')
    ], default=24)
    
    font_color = StringField('字体颜色', validators=[
        Optional(),
        Length(max=20, message='颜色值长度不能超过20个字符')
    ], default='#FFFFFF')
    
    background_color = StringField('背景颜色', validators=[
        Optional(),
        Length(max=20, message='颜色值长度不能超过20个字符')
    ], default='#000000')
    
    opacity = FloatField('透明度', validators=[
        NumberRange(min=0.0, max=1.0, message='透明度范围应为0.0-1.0')
    ], default=0.7)
    
    submit = SubmitField('保存修改')


# ============================================
# 批量处理相关表单
# ============================================

class BatchUploadForm(FlaskForm):
    """
    批量上传表单
    
    字段：
    - audio_files: 多个音频文件
    - task_name: 任务名称
    - language: 语言
    - subtitle_format: 字幕格式
    - noise_reduction: 是否降噪
    - speed_adjustment: 语速调节
    """
    
    def __init__(self, *args, **kwargs):
        super(BatchUploadForm, self).__init__(*args, **kwargs)
        
        # 动态设置语言选项
        from config import Config
        language_choices = [(code, name) for code, name in Config.LANGUAGES.items()]
        self.language.choices = language_choices
    
    audio_files = MultipleFileField('音频文件', validators=[
        FileRequired(message='请选择至少一个音频文件'),
        FileAllowed(
            ['mp3', 'wav', 'ogg', 'flac', 'aac', 'm4a', 'wma'],
            message='只支持以下音频格式：MP3, WAV, OGG, FLAC, AAC, M4A, WMA'
        )
    ])
    
    task_name = StringField('任务名称', validators=[
        Optional(),
        Length(max=255, message='任务名称长度不能超过255个字符')
    ])
    
    language = SelectField('语言', choices=[], validators=[
        DataRequired(message='请选择语言')
    ])
    
    subtitle_format = SelectField('字幕格式', choices=[
        ('srt', 'SRT'),
        ('vtt', 'VTT')
    ], validators=[
        DataRequired(message='请选择字幕格式')
    ])
    
    noise_reduction = BooleanField('启用降噪处理')
    
    speed_adjustment = FloatField('语速调节', validators=[
        Optional(),
        NumberRange(min=0.5, max=2.0, message='语速调节范围应为0.5-2.0倍')
    ], default=1.0)
    
    submit = SubmitField('开始批量处理')


# ============================================
# 导出相关表单
# ============================================

class ExportForm(FlaskForm):
    """
    导出表单
    
    字段：
    - format: 导出格式
    - include_timestamps: 是否包含时间戳
    - transcription_id: 转录ID
    """
    
    format = SelectField('导出格式', choices=[
        ('txt', '纯文本 (.txt)'),
        ('docx', 'Word文档 (.docx)'),
        ('srt', 'SRT字幕 (.srt)'),
        ('vtt', 'VTT字幕 (.vtt)'),
        ('json', 'JSON格式 (.json)')
    ], validators=[
        DataRequired(message='请选择导出格式')
    ])
    
    include_timestamps = BooleanField('包含时间戳', default=True)
    
    transcription_id = HiddenField('转录ID', validators=[
        DataRequired(message='转录ID不能为空')
    ])
    
    submit = SubmitField('导出')
