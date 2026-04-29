"""
音频转文字与字幕生成系统 - 批量处理路由模块

功能：
- 批量上传音频文件
- 批量转写
- 批量生成字幕
- 批量导出
- 任务进度跟踪
- 任务管理

作者：AudioTranscribe System
日期：2026
"""

import os
import json
import threading
import zipfile
import tempfile
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, send_file
from flask_login import login_required, current_user
from datetime import datetime
from werkzeug.utils import secure_filename

from app import db
from app.models import AudioFile, Transcription, Subtitle, BatchTask
from app.forms import BatchUploadForm, ExportForm
from app.decorators import permission_required, check_resource_owner
from app.utils.audio_processor import audio_processor
from app.utils.speech_recognizer import speech_recognizer
from app.utils.subtitle_generator import subtitle_generator


# 创建批量处理蓝图
batch_bp = Blueprint('batch', __name__, url_prefix='/batch')

# 存储正在运行的批量任务
running_batch_tasks = {}


@batch_bp.route('/list')
@login_required
@permission_required('batch')
def list():
    """
    批量任务列表页面
    
    功能：
    - 显示用户的批量任务列表
    - 支持分页
    """
    page = request.args.get('page', 1, type=int)
    per_page = 10
    status = request.args.get('status', None)
    
    # 构建查询
    if current_user.role == 'admin':
        query = BatchTask.query
    else:
        query = BatchTask.query.filter_by(user_id=current_user.id)
    
    # 应用状态筛选
    if status:
        query = query.filter_by(status=status)
    
    # 排序
    query = query.order_by(BatchTask.created_at.desc())
    
    # 分页
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    tasks = pagination.items
    
    return render_template(
        'batch/list.html',
        title='批量任务',
        tasks=tasks,
        pagination=pagination,
        current_status=status
    )


@batch_bp.route('/upload', methods=['GET', 'POST'])
@login_required
@permission_required('batch')
def upload():
    """
    批量上传页面
    
    功能：
    - 显示批量上传表单
    - 处理多个文件上传
    - 启动批量处理任务
    """
    form = BatchUploadForm()
    
    if form.validate_on_submit():
        try:
            # 检查文件数量限制
            audio_files = request.files.getlist('audio_files')
            
            if len(audio_files) > 10:
                flash('最多只能同时处理10个文件', 'warning')
                return redirect(url_for('batch.upload'))
            
            # 创建批量任务记录
            task = BatchTask(
                task_name=form.task_name.data or f'批量任务_{datetime.now().strftime("%Y%m%d_%H%M%S")}',
                language=form.language.data,
                subtitle_format=form.subtitle_format.data,
                noise_reduction=form.noise_reduction.data,
                speed_adjustment=form.speed_adjustment.data,
                total_files=len(audio_files),
                processed_files=0,
                failed_files=0,
                status='pending',
                user_id=current_user.id
            )
            
            db.session.add(task)
            db.session.commit()
            
            # 启动后台批量处理任务
            task_thread = threading.Thread(
                target=_run_batch_task,
                args=(task.id, audio_files, current_user.id),
                daemon=True
            )
            task_thread.start()
            
            # 记录运行中的任务
            running_batch_tasks[task.id] = {
                'status': 'processing',
                'progress': 0,
                'start_time': datetime.utcnow().isoformat()
            }
            
            flash(f'批量任务 "{task.task_name}" 已开始，请稍候...', 'info')
            return redirect(url_for('batch.detail', task_id=task.id))
            
        except Exception as e:
            db.session.rollback()
            flash(f'启动批量任务失败：{str(e)}', 'danger')
            return redirect(url_for('batch.upload'))
    
    return render_template(
        'batch/upload.html',
        title='批量上传',
        form=form
    )


@batch_bp.route('/detail/<int:task_id>')
@login_required
@check_resource_owner(BatchTask, id_kwarg='task_id')
def detail(task_id):
    """
    批量任务详情页面
    
    功能：
    - 显示任务详情
    - 显示处理进度
    - 显示处理结果
    """
    task = BatchTask.query.get_or_404(task_id)
    
    # 获取相关的转录记录
    transcriptions = task.transcriptions.order_by(Transcription.created_at.desc()).all()
    
    # 检查是否在运行中
    is_running = task_id in running_batch_tasks
    task_info = running_batch_tasks.get(task_id, {})
    
    return render_template(
        'batch/detail.html',
        title=f'批量任务 - {task.task_name}',
        task=task,
        transcriptions=transcriptions,
        is_running=is_running,
        task_info=task_info
    )


@batch_bp.route('/progress/<int:task_id>')
@login_required
def progress(task_id):
    """
    API：获取批量任务进度
    
    功能：
    - 返回任务的当前进度
    - 用于前端轮询更新
    """
    # 检查权限
    task = BatchTask.query.get_or_404(task_id)
    
    if current_user.role != 'admin' and task.user_id != current_user.id:
        return jsonify({'error': '无权访问此任务'}), 403
    
    # 检查是否在运行中
    if task_id in running_batch_tasks:
        task_info = running_batch_tasks[task_id]
        return jsonify({
            'status': task_info.get('status', 'processing'),
            'progress': task_info.get('progress', 0),
            'processed_files': task_info.get('processed_files', 0),
            'total_files': task.total_files,
            'message': '批量处理进行中...'
        })
    else:
        # 任务已完成或失败，从数据库获取状态
        return jsonify({
            'status': task.status,
            'progress': task.get_progress_percent(),
            'processed_files': task.processed_files,
            'failed_files': task.failed_files,
            'total_files': task.total_files,
            'message': _get_batch_status_message(task.status)
        })


@batch_bp.route('/export/<int:task_id>', methods=['GET', 'POST'])
@login_required
@check_resource_owner(BatchTask, id_kwarg='task_id')
def export(task_id):
    """
    批量导出页面
    
    功能：
    - 显示导出选项
    - 批量导出所有结果
    """
    task = BatchTask.query.get_or_404(task_id)
    form = ExportForm()
    
    # 检查任务是否完成
    if task.status != 'completed':
        flash('请等待批量任务完成后再导出', 'warning')
        return redirect(url_for('batch.detail', task_id=task_id))
    
    if form.validate_on_submit():
        try:
            # 获取所有转录记录
            transcriptions = task.transcriptions.filter_by(status='completed').all()
            
            if not transcriptions:
                flash('没有可导出的完成的转录记录', 'warning')
                return redirect(url_for('batch.export', task_id=task_id))
            
            # 创建ZIP文件
            with tempfile.NamedTemporaryFile(
                suffix='.zip',
                delete=False
            ) as temp_zip:
                zip_path = temp_zip.name
            
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                for transcription in transcriptions:
                    audio_file = transcription.audio_file
                    base_name = os.path.splitext(audio_file.original_filename)[0] if audio_file else f'transcription_{transcription.id}'
                    
                    # 导出文本
                    if form.format.data in ['txt', 'docx', 'json']:
                        text_content = _export_transcription_text(
                            transcription,
                            form.format.data,
                            form.include_timestamps.data
                        )
                        zf.writestr(f'{base_name}.{form.format.data}', text_content)
                    
                    # 导出字幕
                    if form.format.data in ['srt', 'vtt']:
                        # 查找对应的字幕
                        subtitle = Subtitle.query.filter_by(
                            transcription_id=transcription.id
                        ).first()
                        
                        if subtitle:
                            zf.writestr(f'{base_name}.{subtitle.subtitle_format}', subtitle.content)
                        else:
                            # 从转录结果生成字幕
                            segments = []
                            if transcription.segments:
                                try:
                                    segments = json.loads(transcription.segments)
                                except:
                                    segments = []
                            
                            if segments:
                                subtitle_content = subtitle_generator.generate_subtitle(
                                    segments,
                                    subtitle_format=form.format.data
                                )
                                zf.writestr(f'{base_name}.{form.format.data}', subtitle_content)
            
            # 发送ZIP文件
            return send_file(
                zip_path,
                as_attachment=True,
                download_name=f'{task.task_name}_export.zip',
                mimetype='application/zip'
            )
            
        except Exception as e:
            flash(f'导出失败：{str(e)}', 'danger')
            return redirect(url_for('batch.export', task_id=task_id))
    
    return render_template(
        'batch/export.html',
        title=f'批量导出 - {task.task_name}',
        task=task,
        form=form
    )


@batch_bp.route('/delete/<int:task_id>', methods=['POST'])
@login_required
@check_resource_owner(BatchTask, id_kwarg='task_id')
def delete(task_id):
    """
    删除批量任务
    
    功能：
    - 删除任务记录
    - 停止运行中的任务
    """
    task = BatchTask.query.get_or_404(task_id)
    task_name = task.task_name
    
    try:
        # 停止运行中的任务（如果有）
        if task_id in running_batch_tasks:
            del running_batch_tasks[task_id]
        
        # 删除数据库记录
        db.session.delete(task)
        db.session.commit()
        
        flash(f'批量任务 "{task_name}" 已删除', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'删除失败：{str(e)}', 'danger')
    
    return redirect(url_for('batch.list'))


def _run_batch_task(task_id, audio_files, user_id):
    """
    后台执行批量处理任务
    
    参数：
        task_id: 批量任务ID
        audio_files: 音频文件列表
        user_id: 用户ID
    """
    from app import create_app
    from config import config
    
    # 创建应用上下文
    app = create_app(config['default'])
    
    with app.app_context():
        from app import db
        from app.models import BatchTask, AudioFile, Transcription, Subtitle
        
        try:
            # 获取任务
            task = BatchTask.query.get(task_id)
            task.status = 'processing'
            task.started_at = datetime.utcnow()
            db.session.commit()
            
            # 更新任务信息
            running_batch_tasks[task_id]['status'] = 'processing'
            running_batch_tasks[task_id]['progress'] = 0
            running_batch_tasks[task_id]['processed_files'] = 0
            
            processed_count = 0
            failed_count = 0
            
            # 处理每个文件
            for index, audio_file in enumerate(audio_files):
                try:
                    # 保存音频文件
                    file_info = audio_processor.save_uploaded_file(
                        audio_file,
                        user_id
                    )
                    
                    # 创建音频文件记录
                    audio_record = AudioFile(
                        filename=file_info['save_filename'],
                        original_filename=file_info['original_filename'],
                        file_path=file_info['file_path'],
                        file_size=file_info.get('file_size', 0),
                        file_format=file_info.get('file_format', 'unknown'),
                        duration=file_info.get('duration'),
                        sample_rate=file_info.get('sample_rate'),
                        channels=file_info.get('channels'),
                        user_id=user_id
                    )
                    
                    db.session.add(audio_record)
                    db.session.flush()  # 获取ID
                    
                    # 应用预处理
                    file_path = audio_record.file_path
                    
                    if task.noise_reduction:
                        try:
                            file_path = audio_processor.apply_noise_reduction(file_path)
                            audio_record.noise_reduced = True
                        except:
                            pass
                    
                    if task.speed_adjustment != 1.0:
                        try:
                            file_path = audio_processor.adjust_speed(file_path, task.speed_adjustment)
                            audio_record.speed_adjusted = True
                        except:
                            pass
                    
                    audio_record.is_processed = True
                    audio_record.processed_path = file_path
                    
                    # 执行转写
                    transcription = Transcription(
                        language=task.language,
                        status='processing',
                        user_id=user_id,
                        audio_file_id=audio_record.id,
                        batch_task_id=task_id
                    )
                    
                    db.session.add(transcription)
                    db.session.flush()
                    
                    # 执行转写
                    result = speech_recognizer.transcribe_file(
                        file_path,
                        language=task.language,
                        model_name='base'  # 批量处理使用base模型以提高速度
                    )
                    
                    # 更新转录记录
                    transcription.text = result['text']
                    transcription.language_detected = result.get('language_detected')
                    transcription.segments = result.get('segments_json')
                    transcription.confidence = result.get('confidence')
                    transcription.processing_time = result.get('processing_time')
                    transcription.status = 'completed'
                    transcription.completed_at = datetime.utcnow()
                    
                    # 生成字幕
                    segments = []
                    if transcription.segments:
                        try:
                            segments = json.loads(transcription.segments)
                        except:
                            segments = []
                    
                    if segments:
                        subtitle_content = subtitle_generator.generate_subtitle(
                            segments,
                            subtitle_format=task.subtitle_format
                        )
                        
                        subtitle = Subtitle(
                            subtitle_format=task.subtitle_format,
                            content=subtitle_content,
                            user_id=user_id,
                            transcription_id=transcription.id
                        )
                        
                        db.session.add(subtitle)
                    
                    # 提交更改
                    db.session.commit()
                    
                    processed_count += 1
                    task.processed_files = processed_count
                    
                except Exception as e:
                    db.session.rollback()
                    failed_count += 1
                    task.failed_files = failed_count
                    print(f"处理文件失败: {str(e)}")
                
                # 更新进度
                progress = int((index + 1) / len(audio_files) * 100)
                running_batch_tasks[task_id]['progress'] = progress
                running_batch_tasks[task_id]['processed_files'] = processed_count
            
            # 完成任务
            task.status = 'completed'
            task.completed_at = datetime.utcnow()
            db.session.commit()
            
            # 更新任务信息
            running_batch_tasks[task_id]['status'] = 'completed'
            running_batch_tasks[task_id]['progress'] = 100
            
            print(f"批量任务 #{task_id} 完成")
            
        except Exception as e:
            # 处理错误
            with app.app_context():
                from app import db
                from app.models import BatchTask
                
                task = BatchTask.query.get(task_id)
                task.status = 'failed'
                task.error_message = str(e)
                task.completed_at = datetime.utcnow()
                db.session.commit()
                
                # 更新任务信息
                if task_id in running_batch_tasks:
                    running_batch_tasks[task_id]['status'] = 'failed'
                    running_batch_tasks[task_id]['error'] = str(e)
            
            print(f"批量任务 #{task_id} 失败: {str(e)}")


def _get_batch_status_message(status):
    """
    获取批量任务状态的显示消息
    
    参数：
        status: 状态代码
        
    返回：
        状态消息
    """
    status_messages = {
        'pending': '等待中...',
        'processing': '批量处理进行中...',
        'completed': '批量处理已完成',
        'failed': '批量处理失败'
    }
    return status_messages.get(status, '未知状态')


def _export_transcription_text(transcription, format_type, include_timestamps):
    """
    导出转录文本
    
    参数：
        transcription: 转录记录
        format_type: 导出格式
        include_timestamps: 是否包含时间戳
        
    返回：
        导出的文本内容
    """
    segments = []
    if transcription.segments:
        try:
            segments = json.loads(transcription.segments)
        except:
            segments = []
    
    if format_type == 'txt':
        lines = []
        for seg in segments:
            text = seg.get('text', '').strip()
            if text:
                if include_timestamps:
                    start = seg.get('start', 0)
                    end = seg.get('end', 0)
                    start_str = _format_time_display(start)
                    end_str = _format_time_display(end)
                    lines.append(f'[{start_str} - {end_str}] {text}')
                else:
                    lines.append(text)
        
        return '\n'.join(lines)
    
    elif format_type == 'json':
        export_data = {
            'transcription_id': transcription.id,
            'text': transcription.text,
            'language': transcription.language,
            'language_detected': transcription.language_detected,
            'confidence': transcription.confidence,
            'processing_time': transcription.processing_time,
            'segments': segments
        }
        return json.dumps(export_data, ensure_ascii=False, indent=2)
    
    elif format_type == 'docx':
        # 简单的纯文本格式（实际的docx格式需要python-docx库）
        lines = []
        for seg in segments:
            text = seg.get('text', '').strip()
            if text:
                if include_timestamps:
                    start = seg.get('start', 0)
                    end = seg.get('end', 0)
                    start_str = _format_time_display(start)
                    end_str = _format_time_display(end)
                    lines.append(f'[{start_str} - {end_str}] {text}')
                else:
                    lines.append(text)
        
        return '\n'.join(lines)
    
    return transcription.text


def _format_time_display(seconds):
    """
    格式化时间显示
    
    参数：
        seconds: 秒数
        
    返回：
        格式化的时间字符串
    """
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    else:
        return f"{minutes:02d}:{secs:02d}"
