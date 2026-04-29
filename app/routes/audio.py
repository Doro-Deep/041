"""
音频转文字与字幕生成系统 - 音频路由模块

功能：
- 音频文件上传
- 音频列表管理
- 音频处理（降噪、语速调节）
- 音频播放
- 音频删除

作者：AudioTranscribe System
日期：2026
"""

import os
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, send_file
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from datetime import datetime

from app import db
from app.models import AudioFile
from app.forms import AudioUploadForm, AudioProcessForm
from app.decorators import permission_required, check_resource_owner
from app.utils.audio_processor import audio_processor


# 创建音频蓝图
audio_bp = Blueprint('audio', __name__, url_prefix='/audio')


@audio_bp.route('/list')
@login_required
@permission_required('upload')
def list():
    """
    音频文件列表页面
    
    功能：
    - 显示当前用户的所有音频文件
    - 支持分页显示
    """
    page = request.args.get('page', 1, type=int)
    per_page = 10
    
    # 查询用户的音频文件（管理员可以看到所有，普通用户只能看到自己的）
    if current_user.role == 'admin':
        query = AudioFile.query.order_by(AudioFile.created_at.desc())
    else:
        query = AudioFile.query.filter_by(user_id=current_user.id).order_by(
            AudioFile.created_at.desc()
        )
    
    # 分页查询
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    audio_files = pagination.items
    
    return render_template(
        'audio/list.html',
        title='音频列表',
        audio_files=audio_files,
        pagination=pagination
    )


@audio_bp.route('/upload', methods=['GET', 'POST'])
@login_required
@permission_required('upload')
def upload():
    """
    音频上传页面
    
    功能：
    - 显示上传表单
    - 处理音频文件上传
    - 保存音频文件信息到数据库
    """
    form = AudioUploadForm()
    
    if form.validate_on_submit():
        try:
            # 获取上传的文件
            audio_file = form.audio_file.data
            
            # 保存文件
            file_info = audio_processor.save_uploaded_file(
                audio_file,
                current_user.id,
                custom_filename=form.title.data if form.title.data else None
            )
            
            # 创建数据库记录
            audio_record = AudioFile(
                filename=file_info['save_filename'],
                original_filename=file_info['original_filename'],
                file_path=file_info['file_path'],
                file_size=file_info.get('file_size', 0),
                file_format=file_info.get('file_format', 'unknown'),
                duration=file_info.get('duration'),
                sample_rate=file_info.get('sample_rate'),
                channels=file_info.get('channels'),
                title=form.title.data,
                user_id=current_user.id
            )
            
            db.session.add(audio_record)
            db.session.commit()
            
            flash(f'音频文件 "{audio_record.original_filename}" 上传成功！', 'success')
            return redirect(url_for('audio.detail', audio_id=audio_record.id))
            
        except Exception as e:
            db.session.rollback()
            flash(f'上传失败：{str(e)}', 'danger')
            return redirect(url_for('audio.upload'))
    
    return render_template('audio/upload.html', title='上传音频', form=form)


@audio_bp.route('/detail/<int:audio_id>')
@login_required
@check_resource_owner(AudioFile, id_kwarg='audio_id')
def detail(audio_id):
    """
    音频详情页面
    
    功能：
    - 显示音频文件的详细信息
    - 提供处理操作入口
    - 显示相关的转录记录
    """
    audio_file = AudioFile.query.get_or_404(audio_id)
    
    # 获取相关的转录记录
    transcriptions = audio_file.transcriptions.order_by(
        Transcription.created_at.desc()
    ).all()
    
    # 检查文件是否存在
    file_exists = os.path.exists(audio_file.file_path)
    
    return render_template(
        'audio/detail.html',
        title=f'音频详情 - {audio_file.original_filename}',
        audio_file=audio_file,
        transcriptions=transcriptions,
        file_exists=file_exists
    )


@audio_bp.route('/process/<int:audio_id>', methods=['GET', 'POST'])
@login_required
@check_resource_owner(AudioFile, id_kwarg='audio_id')
def process(audio_id):
    """
    音频处理页面
    
    功能：
    - 显示处理选项表单
    - 应用降噪处理
    - 调节语速
    - 保存处理后的音频
    """
    audio_file = AudioFile.query.get_or_404(audio_id)
    form = AudioProcessForm()
    
    if form.validate_on_submit():
        try:
            processed = False
            current_path = audio_file.file_path
            
            # 应用降噪处理
            if form.noise_reduction.data:
                denoised_path = audio_processor.apply_noise_reduction(current_path)
                current_path = denoised_path
                audio_file.noise_reduced = True
                processed = True
                flash('降噪处理完成', 'success')
            
            # 应用语速调节
            if form.speed_adjustment.data != 1.0:
                speed_path = audio_processor.adjust_speed(
                    current_path,
                    form.speed_adjustment.data
                )
                current_path = speed_path
                audio_file.speed_adjusted = True
                processed = True
                flash(f'语速已调节为 {form.speed_adjustment.data:.1f} 倍', 'success')
            
            # 如果有处理，更新数据库记录
            if processed:
                audio_file.processed_path = current_path
                audio_file.is_processed = True
                audio_file.updated_at = datetime.utcnow()
                db.session.commit()
                
                flash('音频处理完成！', 'success')
                return redirect(url_for('audio.detail', audio_id=audio_file.id))
            else:
                flash('未进行任何处理操作', 'info')
                return redirect(url_for('audio.process', audio_id=audio_file.id))
            
        except Exception as e:
            flash(f'处理失败：{str(e)}', 'danger')
            return redirect(url_for('audio.process', audio_id=audio_file.id))
    
    return render_template(
        'audio/process.html',
        title=f'处理音频 - {audio_file.original_filename}',
        audio_file=audio_file,
        form=form
    )


@audio_bp.route('/play/<int:audio_id>')
@login_required
@check_resource_owner(AudioFile, id_kwarg='audio_id')
def play(audio_id):
    """
    播放音频文件
    
    功能：
    - 返回音频文件供浏览器播放
    - 支持处理后的音频文件
    """
    audio_file = AudioFile.query.get_or_404(audio_id)
    
    # 优先使用处理后的文件
    if audio_file.processed_path and os.path.exists(audio_file.processed_path):
        file_path = audio_file.processed_path
    else:
        file_path = audio_file.file_path
    
    if not os.path.exists(file_path):
        flash('音频文件不存在', 'danger')
        return redirect(url_for('audio.detail', audio_id=audio_file.id))
    
    # 获取文件扩展名
    ext = os.path.splitext(file_path)[1].lower()
    
    # 设置MIME类型
    mime_types = {
        '.mp3': 'audio/mpeg',
        '.wav': 'audio/wav',
        '.ogg': 'audio/ogg',
        '.flac': 'audio/flac',
        '.aac': 'audio/aac',
        '.m4a': 'audio/mp4'
    }
    
    mime_type = mime_types.get(ext, 'audio/mpeg')
    
    return send_file(
        file_path,
        mimetype=mime_type,
        as_attachment=False,
        download_name=audio_file.original_filename
    )


@audio_bp.route('/download/<int:audio_id>')
@login_required
@check_resource_owner(AudioFile, id_kwarg='audio_id')
def download(audio_id):
    """
    下载音频文件
    
    功能：
    - 下载原始或处理后的音频文件
    """
    audio_file = AudioFile.query.get_or_404(audio_id)
    
    # 优先使用处理后的文件
    if audio_file.processed_path and os.path.exists(audio_file.processed_path):
        file_path = audio_file.processed_path
        # 生成下载文件名（标记为已处理）
        name, ext = os.path.splitext(audio_file.original_filename)
        download_name = f"{name}_processed{ext}"
    else:
        file_path = audio_file.file_path
        download_name = audio_file.original_filename
    
    if not os.path.exists(file_path):
        flash('音频文件不存在', 'danger')
        return redirect(url_for('audio.detail', audio_id=audio_file.id))
    
    return send_file(
        file_path,
        as_attachment=True,
        download_name=download_name
    )


@audio_bp.route('/delete/<int:audio_id>', methods=['POST'])
@login_required
@check_resource_owner(AudioFile, id_kwarg='audio_id')
def delete(audio_id):
    """
    删除音频文件
    
    功能：
    - 删除数据库记录
    - 删除物理文件
    """
    audio_file = AudioFile.query.get_or_404(audio_id)
    filename = audio_file.original_filename
    
    try:
        # 删除物理文件
        if os.path.exists(audio_file.file_path):
            os.remove(audio_file.file_path)
        
        if audio_file.processed_path and os.path.exists(audio_file.processed_path):
            os.remove(audio_file.processed_path)
        
        # 删除数据库记录
        db.session.delete(audio_file)
        db.session.commit()
        
        flash(f'音频文件 "{filename}" 已删除', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'删除失败：{str(e)}', 'danger')
    
    return redirect(url_for('audio.list'))


@audio_bp.route('/api/get-info/<int:audio_id>')
@login_required
@check_resource_owner(AudioFile, id_kwarg='audio_id')
def api_get_info(audio_id):
    """
    API：获取音频文件信息
    
    功能：
    - 返回音频文件的详细信息（JSON格式）
    """
    audio_file = AudioFile.query.get_or_404(audio_id)
    
    info = {
        'id': audio_file.id,
        'filename': audio_file.filename,
        'original_filename': audio_file.original_filename,
        'file_size': audio_file.file_size,
        'file_format': audio_file.file_format,
        'duration': audio_file.duration,
        'duration_str': audio_file.get_duration_str(),
        'file_size_str': audio_file.get_file_size_str(),
        'sample_rate': audio_file.sample_rate,
        'channels': audio_file.channels,
        'is_processed': audio_file.is_processed,
        'noise_reduced': audio_file.noise_reduced,
        'speed_adjusted': audio_file.speed_adjusted,
        'created_at': audio_file.created_at.isoformat() if audio_file.created_at else None,
        'updated_at': audio_file.updated_at.isoformat() if audio_file.updated_at else None
    }
    
    return jsonify(info)


# 导入Transcription模型（在文件末尾导入以避免循环导入）
from app.models import Transcription
