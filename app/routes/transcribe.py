"""
音频转文字与字幕生成系统 - 转录路由模块

功能：
- 开始转写任务
- 查看转写结果
- 转写进度跟踪
- 转写历史记录
- 实时转写

作者：AudioTranscribe System
日期：2026
"""

import os
import json
import threading
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime

from app import db
from app.models import AudioFile, Transcription
from app.forms import TranscriptionForm
from app.decorators import permission_required, check_resource_owner
from app.utils.speech_recognizer import speech_recognizer


# 创建转录蓝图
transcribe_bp = Blueprint('transcribe', __name__, url_prefix='/transcribe')

# 存储正在运行的转写任务
running_tasks = {}


@transcribe_bp.route('/start/<int:audio_id>', methods=['GET', 'POST'])
@login_required
@permission_required('transcribe')
@check_resource_owner(AudioFile, id_kwarg='audio_id')
def start(audio_id):
    """
    开始转写页面
    
    功能：
    - 显示转写设置表单
    - 提交转写任务
    """
    audio_file = AudioFile.query.get_or_404(audio_id)
    form = TranscriptionForm()
    
    # 设置默认值
    form.audio_file_id.data = audio_id
    
    if form.validate_on_submit():
        try:
            # 检查文件是否存在
            file_path = audio_file.processed_path if audio_file.processed_path else audio_file.file_path
            
            if not os.path.exists(file_path):
                flash('音频文件不存在', 'danger')
                return redirect(url_for('transcribe.start', audio_id=audio_id))
            
            # 创建转录记录
            transcription = Transcription(
                language=form.language.data,
                status='pending',
                user_id=current_user.id,
                audio_file_id=audio_id
            )
            
            db.session.add(transcription)
            db.session.commit()
            
            # 启动后台转写任务
            task_thread = threading.Thread(
                target=_run_transcription_task,
                args=(transcription.id, file_path, form.language.data, form.model.data),
                daemon=True
            )
            task_thread.start()
            
            # 记录运行中的任务
            running_tasks[transcription.id] = {
                'status': 'processing',
                'progress': 0,
                'start_time': datetime.utcnow().isoformat()
            }
            
            flash('转写任务已开始，请稍候...', 'info')
            return redirect(url_for('transcribe.detail', transcription_id=transcription.id))
            
        except Exception as e:
            db.session.rollback()
            flash(f'启动转写任务失败：{str(e)}', 'danger')
            return redirect(url_for('transcribe.start', audio_id=audio_id))
    
    return render_template(
        'transcribe/start.html',
        title=f'开始转写 - {audio_file.original_filename}',
        audio_file=audio_file,
        form=form
    )


@transcribe_bp.route('/detail/<int:transcription_id>')
@login_required
@check_resource_owner(Transcription, id_kwarg='transcription_id')
def detail(transcription_id):
    """
    转录详情页面
    
    功能：
    - 显示转写结果
    - 显示转写进度
    - 提供后续操作入口
    """
    transcription = Transcription.query.get_or_404(transcription_id)
    audio_file = transcription.audio_file
    
    # 解析分段信息
    segments = []
    if transcription.segments:
        try:
            segments = json.loads(transcription.segments)
        except:
            segments = []
    
    # 检查是否为正在运行的任务
    is_running = transcription_id in running_tasks
    task_info = running_tasks.get(transcription_id, {})
    
    return render_template(
        'transcribe/detail.html',
        title=f'转写结果 - {transcription.id}',
        transcription=transcription,
        audio_file=audio_file,
        segments=segments,
        is_running=is_running,
        task_info=task_info
    )


@transcribe_bp.route('/history')
@login_required
@permission_required('transcribe')
def history():
    """
    转写历史页面
    
    功能：
    - 显示用户的转写历史
    - 支持分页
    - 支持筛选
    """
    page = request.args.get('page', 1, type=int)
    per_page = 10
    status = request.args.get('status', None)
    
    # 构建查询
    if current_user.role == 'admin':
        query = Transcription.query
    else:
        query = Transcription.query.filter_by(user_id=current_user.id)
    
    # 应用状态筛选
    if status:
        query = query.filter_by(status=status)
    
    # 排序
    query = query.order_by(Transcription.created_at.desc())
    
    # 分页
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    transcriptions = pagination.items
    
    return render_template(
        'transcribe/history.html',
        title='转写历史',
        transcriptions=transcriptions,
        pagination=pagination,
        current_status=status
    )


@transcribe_bp.route('/progress/<int:transcription_id>')
@login_required
def progress(transcription_id):
    """
    API：获取转写进度
    
    功能：
    - 返回转写任务的当前进度
    - 用于前端轮询更新
    """
    # 检查权限
    transcription = Transcription.query.get_or_404(transcription_id)
    
    if current_user.role != 'admin' and transcription.user_id != current_user.id:
        return jsonify({'error': '无权访问此任务'}), 403
    
    # 检查是否在运行中
    if transcription_id in running_tasks:
        task_info = running_tasks[transcription_id]
        return jsonify({
            'status': task_info.get('status', 'processing'),
            'progress': task_info.get('progress', 0),
            'message': '转写进行中...'
        })
    else:
        # 任务已完成或失败，从数据库获取状态
        return jsonify({
            'status': transcription.status,
            'progress': 100 if transcription.status == 'completed' else 0,
            'message': _get_status_message(transcription.status),
            'error_message': transcription.error_message
        })


@transcribe_bp.route('/delete/<int:transcription_id>', methods=['POST'])
@login_required
@check_resource_owner(Transcription, id_kwarg='transcription_id')
def delete(transcription_id):
    """
    删除转录记录
    
    功能：
    - 删除转录记录及其相关数据
    """
    transcription = Transcription.query.get_or_404(transcription_id)
    
    try:
        # 停止运行中的任务（如果有）
        if transcription_id in running_tasks:
            del running_tasks[transcription_id]
        
        # 删除数据库记录
        db.session.delete(transcription)
        db.session.commit()
        
        flash(f'转录记录 #{transcription_id} 已删除', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'删除失败：{str(e)}', 'danger')
    
    return redirect(url_for('transcribe.history'))


@transcribe_bp.route('/api/result/<int:transcription_id>')
@login_required
@check_resource_owner(Transcription, id_kwarg='transcription_id')
def api_result(transcription_id):
    """
    API：获取转写结果（JSON格式）
    
    功能：
    - 返回完整的转写结果
    - 用于API调用
    """
    transcription = Transcription.query.get_or_404(transcription_id)
    
    # 解析分段信息
    segments = []
    if transcription.segments:
        try:
            segments = json.loads(transcription.segments)
        except:
            segments = []
    
    result = {
        'id': transcription.id,
        'text': transcription.text,
        'language': transcription.language,
        'language_detected': transcription.language_detected,
        'status': transcription.status,
        'confidence': transcription.confidence,
        'processing_time': transcription.processing_time,
        'segments': segments,
        'created_at': transcription.created_at.isoformat() if transcription.created_at else None,
        'completed_at': transcription.completed_at.isoformat() if transcription.completed_at else None,
        'audio_file': {
            'id': transcription.audio_file.id,
            'filename': transcription.audio_file.original_filename,
            'duration': transcription.audio_file.duration
        } if transcription.audio_file else None
    }
    
    return jsonify(result)


def _run_transcription_task(transcription_id, file_path, language, model_name):
    """
    后台执行转写任务
    
    参数：
        transcription_id: 转录记录ID
        file_path: 音频文件路径
        language: 语言代码
        model_name: 模型名称
    """
    from app import create_app
    from config import config
    
    # 创建应用上下文
    app = create_app(config['default'])
    
    with app.app_context():
        from app import db
        from app.models import Transcription
        
        try:
            # 更新状态为处理中
            transcription = Transcription.query.get(transcription_id)
            transcription.status = 'processing'
            db.session.commit()
            
            # 更新任务信息
            running_tasks[transcription_id]['status'] = 'processing'
            running_tasks[transcription_id]['progress'] = 10
            
            # 执行转写
            result = speech_recognizer.transcribe_file(
                file_path,
                language=language,
                model_name=model_name
            )
            
            # 更新进度
            running_tasks[transcription_id]['progress'] = 80
            
            # 更新转录记录
            transcription.text = result['text']
            transcription.language_detected = result.get('language_detected')
            transcription.segments = result.get('segments_json')
            transcription.confidence = result.get('confidence')
            transcription.processing_time = result.get('processing_time')
            transcription.status = 'completed'
            transcription.completed_at = datetime.utcnow()
            
            db.session.commit()
            
            # 更新任务信息
            running_tasks[transcription_id]['status'] = 'completed'
            running_tasks[transcription_id]['progress'] = 100
            
            print(f"转写任务 #{transcription_id} 完成")
            
        except Exception as e:
            # 处理错误
            with app.app_context():
                from app import db
                from app.models import Transcription
                
                transcription = Transcription.query.get(transcription_id)
                transcription.status = 'failed'
                transcription.error_message = str(e)
                transcription.completed_at = datetime.utcnow()
                db.session.commit()
                
                # 更新任务信息
                if transcription_id in running_tasks:
                    running_tasks[transcription_id]['status'] = 'failed'
                    running_tasks[transcription_id]['error'] = str(e)
            
            print(f"转写任务 #{transcription_id} 失败: {str(e)}")


def _get_status_message(status):
    """
    获取状态的显示消息
    
    参数：
        status: 状态代码
        
    返回：
        状态消息
    """
    status_messages = {
        'pending': '等待中...',
        'processing': '转写进行中...',
        'completed': '转写已完成',
        'failed': '转写失败'
    }
    return status_messages.get(status, '未知状态')
