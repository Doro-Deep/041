"""
音频转文字与字幕生成系统 - 主路由模块

功能：
- 首页
- 仪表盘
- 关于页面
- 帮助页面
- API文档

作者：AudioTranscribe System
日期：2026
"""

from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime, timedelta

from app import db
from app.models import User, AudioFile, Transcription, Subtitle, BatchTask


# 创建主蓝图
main_bp = Blueprint('main', __name__)


@main_bp.route('/')
def index():
    """
    首页
    
    功能：
    - 显示系统介绍
    - 提供登录入口
    - 显示系统功能概览
    """
    # 如果用户已登录，重定向到仪表盘
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    
    return render_template(
        'main/index.html',
        title='音频转文字与字幕生成系统'
    )


@main_bp.route('/dashboard')
@login_required
def dashboard():
    """
    用户仪表盘
    
    功能：
    - 显示用户统计信息
    - 显示最近活动
    - 提供快捷操作入口
    """
    # 获取统计信息
    if current_user.role == 'admin':
        # 管理员可以看到所有统计
        total_audio_files = AudioFile.query.count()
        total_transcriptions = Transcription.query.count()
        total_subtitles = Subtitle.query.count()
        total_batch_tasks = BatchTask.query.count()
        total_users = User.query.count()
        
        # 最近活动（所有用户的）
        recent_transcriptions = Transcription.query.order_by(
            Transcription.created_at.desc()
        ).limit(10).all()
        
        recent_subtitles = Subtitle.query.order_by(
            Subtitle.created_at.desc()
        ).limit(5).all()
        
    else:
        # 普通用户只能看到自己的统计
        total_audio_files = AudioFile.query.filter_by(user_id=current_user.id).count()
        total_transcriptions = Transcription.query.filter_by(user_id=current_user.id).count()
        total_subtitles = Subtitle.query.filter_by(user_id=current_user.id).count()
        total_batch_tasks = BatchTask.query.filter_by(user_id=current_user.id).count()
        total_users = None
        
        # 最近活动
        recent_transcriptions = Transcription.query.filter_by(
            user_id=current_user.id
        ).order_by(
            Transcription.created_at.desc()
        ).limit(10).all()
        
        recent_subtitles = Subtitle.query.filter_by(
            user_id=current_user.id
        ).order_by(
            Subtitle.created_at.desc()
        ).limit(5).all()
    
    # 获取今日统计
    today = datetime.utcnow().date()
    today_start = datetime.combine(today, datetime.min.time())
    
    if current_user.role == 'admin':
        today_transcriptions = Transcription.query.filter(
            Transcription.created_at >= today_start
        ).count()
    else:
        today_transcriptions = Transcription.query.filter(
            Transcription.user_id == current_user.id,
            Transcription.created_at >= today_start
        ).count()
    
    # 获取正在处理的任务
    if current_user.role == 'admin':
        processing_transcriptions = Transcription.query.filter_by(
            status='processing'
        ).count()
    else:
        processing_transcriptions = Transcription.query.filter_by(
            user_id=current_user.id,
            status='processing'
        ).count()
    
    # 构建统计数据
    stats = {
        'total_audio_files': total_audio_files,
        'total_transcriptions': total_transcriptions,
        'total_subtitles': total_subtitles,
        'total_batch_tasks': total_batch_tasks,
        'total_users': total_users,
        'today_transcriptions': today_transcriptions,
        'processing_transcriptions': processing_transcriptions
    }
    
    return render_template(
        'main/dashboard.html',
        title='仪表盘',
        stats=stats,
        recent_transcriptions=recent_transcriptions,
        recent_subtitles=recent_subtitles
    )


@main_bp.route('/about')
def about():
    """
    关于页面
    
    功能：
    - 显示系统介绍
    - 显示功能说明
    - 显示技术栈
    """
    return render_template(
        'main/about.html',
        title='关于系统'
    )


@main_bp.route('/help')
def help():
    """
    帮助页面
    
    功能：
    - 显示使用说明
    - 显示常见问题
    - 显示联系方式
    """
    return render_template(
        'main/help.html',
        title='帮助中心'
    )


@main_bp.route('/api/status')
def api_status():
    """
    API：系统状态
    
    功能：
    - 返回系统运行状态
    - 用于健康检查
    """
    return jsonify({
        'status': 'ok',
        'version': '1.0.0',
        'timestamp': datetime.utcnow().isoformat()
    })


@main_bp.route('/api/stats')
@login_required
def api_stats():
    """
    API：获取统计数据
    
    功能：
    - 返回用户的统计数据
    - 用于前端图表展示
    """
    # 获取最近7天的转录数据
    days = 7
    stats_data = []
    
    for i in range(days):
        date = datetime.utcnow() - timedelta(days=days - i - 1)
        date_start = datetime.combine(date.date(), datetime.min.time())
        date_end = date_start + timedelta(days=1)
        
        if current_user.role == 'admin':
            count = Transcription.query.filter(
                Transcription.created_at >= date_start,
                Transcription.created_at < date_end,
                Transcription.status == 'completed'
            ).count()
        else:
            count = Transcription.query.filter(
                Transcription.user_id == current_user.id,
                Transcription.created_at >= date_start,
                Transcription.created_at < date_end,
                Transcription.status == 'completed'
            ).count()
        
        stats_data.append({
            'date': date.strftime('%Y-%m-%d'),
            'count': count
        })
    
    return jsonify({
        'daily_stats': stats_data
    })


@main_bp.route('/search')
@login_required
def search():
    """
    搜索页面
    
    功能：
    - 搜索音频文件
    - 搜索转录记录
    - 搜索字幕
    """
    query = request.args.get('q', '').strip()
    page = request.args.get('page', 1, type=int)
    per_page = 10
    
    results = {
        'audio_files': [],
        'transcriptions': [],
        'subtitles': []
    }
    
    if query:
        # 搜索音频文件
        if current_user.role == 'admin':
            audio_query = AudioFile.query.filter(
                AudioFile.original_filename.contains(query) |
                AudioFile.filename.contains(query)
            )
        else:
            audio_query = AudioFile.query.filter(
                AudioFile.user_id == current_user.id,
                (AudioFile.original_filename.contains(query) |
                 AudioFile.filename.contains(query))
            )
        
        audio_pagination = audio_query.order_by(
            AudioFile.created_at.desc()
        ).paginate(page=page, per_page=per_page, error_out=False)
        
        results['audio_files'] = audio_pagination.items
        
        # 搜索转录记录
        if current_user.role == 'admin':
            trans_query = Transcription.query.filter(
                Transcription.text.contains(query)
            )
        else:
            trans_query = Transcription.query.filter(
                Transcription.user_id == current_user.id,
                Transcription.text.contains(query)
            )
        
        trans_pagination = trans_query.order_by(
            Transcription.created_at.desc()
        ).paginate(page=page, per_page=per_page, error_out=False)
        
        results['transcriptions'] = trans_pagination.items
    
    return render_template(
        'main/search.html',
        title='搜索',
        query=query,
        results=results
    )
