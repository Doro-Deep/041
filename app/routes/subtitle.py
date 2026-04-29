"""
音频转文字与字幕生成系统 - 字幕路由模块

功能：
- 生成字幕
- 编辑字幕
- 校对字幕
- 下载字幕
- 字幕样式设置

作者：AudioTranscribe System
日期：2026
"""

import os
import json
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, send_file
from flask_login import login_required, current_user
from datetime import datetime

from app import db
from app.models import Transcription, Subtitle
from app.forms import SubtitleForm, SubtitleEditForm
from app.decorators import permission_required, check_resource_owner
from app.utils.subtitle_generator import subtitle_generator


# 创建字幕蓝图
subtitle_bp = Blueprint('subtitle', __name__, url_prefix='/subtitle')


@subtitle_bp.route('/generate/<int:transcription_id>', methods=['GET', 'POST'])
@login_required
@permission_required('transcribe')
@check_resource_owner(Transcription, id_kwarg='transcription_id')
def generate(transcription_id):
    """
    生成字幕页面
    
    功能：
    - 显示字幕生成设置表单
    - 生成SRT/VTT格式字幕
    """
    transcription = Transcription.query.get_or_404(transcription_id)
    form = SubtitleForm()
    
    # 设置默认值
    form.transcription_id.data = transcription_id
    
    # 检查转录是否完成
    if transcription.status != 'completed':
        flash('请先完成转录才能生成字幕', 'warning')
        return redirect(url_for('transcribe.detail', transcription_id=transcription_id))
    
    if form.validate_on_submit():
        try:
            # 解析分段信息
            segments = []
            if transcription.segments:
                try:
                    segments = json.loads(transcription.segments)
                except:
                    segments = []
            
            if not segments:
                flash('没有可用于生成字幕的分段信息', 'danger')
                return redirect(url_for('subtitle.generate', transcription_id=transcription_id))
            
            # 准备样式设置
            styles = {
                'font_name': 'Arial',
                'font_size': 24,
                'font_color': '#FFFFFF',
                'background_color': '#000000',
                'opacity': 0.7
            }
            
            # 生成字幕内容
            subtitle_content = subtitle_generator.generate_subtitle(
                segments,
                subtitle_format=form.subtitle_format.data,
                max_length=form.max_length.data,
                styles=styles
            )
            
            # 创建字幕记录
            subtitle = Subtitle(
                subtitle_format=form.subtitle_format.data,
                content=subtitle_content,
                font_name=styles['font_name'],
                font_size=styles['font_size'],
                font_color=styles['font_color'],
                background_color=styles['background_color'],
                opacity=styles['opacity'],
                user_id=current_user.id,
                transcription_id=transcription_id
            )
            
            db.session.add(subtitle)
            db.session.commit()
            
            flash(f'字幕已成功生成！', 'success')
            return redirect(url_for('subtitle.detail', subtitle_id=subtitle.id))
            
        except Exception as e:
            db.session.rollback()
            flash(f'生成字幕失败：{str(e)}', 'danger')
            return redirect(url_for('subtitle.generate', transcription_id=transcription_id))
    
    # 预览转录信息
    return render_template(
        'subtitle/generate.html',
        title=f'生成字幕 - 转录 #{transcription_id}',
        transcription=transcription,
        form=form
    )


@subtitle_bp.route('/detail/<int:subtitle_id>')
@login_required
@check_resource_owner(Subtitle, id_kwarg='subtitle_id')
def detail(subtitle_id):
    """
    字幕详情页面
    
    功能：
    - 显示字幕内容
    - 显示字幕样式
    - 提供编辑和下载入口
    """
    subtitle = Subtitle.query.get_or_404(subtitle_id)
    transcription = subtitle.transcription
    audio_file = transcription.audio_file if transcription else None
    
    # 解析字幕内容为分段（用于显示）
    if subtitle.subtitle_format == 'srt':
        segments = subtitle_generator.parse_srt(subtitle.content)
    else:
        segments = subtitle_generator.parse_vtt(subtitle.content)
    
    return render_template(
        'subtitle/detail.html',
        title=f'字幕详情 - #{subtitle_id}',
        subtitle=subtitle,
        transcription=transcription,
        audio_file=audio_file,
        segments=segments
    )


@subtitle_bp.route('/edit/<int:subtitle_id>', methods=['GET', 'POST'])
@login_required
@permission_required('edit')
@check_resource_owner(Subtitle, id_kwarg='subtitle_id')
def edit(subtitle_id):
    """
    编辑字幕页面
    
    功能：
    - 显示字幕编辑表单
    - 保存编辑后的字幕
    - 调整字幕样式
    """
    subtitle = Subtitle.query.get_or_404(subtitle_id)
    form = SubtitleEditForm(obj=subtitle)
    
    if form.validate_on_submit():
        try:
            # 更新字幕内容
            subtitle.content = form.content.data
            subtitle.font_name = form.font_name.data
            subtitle.font_size = form.font_size.data
            subtitle.font_color = form.font_color.data
            subtitle.background_color = form.background_color.data
            subtitle.opacity = form.opacity.data
            subtitle.is_edited = True
            subtitle.edited_by = current_user.id
            subtitle.edited_at = datetime.utcnow()
            
            db.session.commit()
            
            flash('字幕已成功更新！', 'success')
            return redirect(url_for('subtitle.detail', subtitle_id=subtitle.id))
            
        except Exception as e:
            db.session.rollback()
            flash(f'更新字幕失败：{str(e)}', 'danger')
            return redirect(url_for('subtitle.edit', subtitle_id=subtitle_id))
    
    # 预填充表单
    if not form.is_submitted():
        form.content.data = subtitle.content
    
    return render_template(
        'subtitle/edit.html',
        title=f'编辑字幕 - #{subtitle_id}',
        subtitle=subtitle,
        form=form
    )


@subtitle_bp.route('/preview/<int:subtitle_id>')
@login_required
@check_resource_owner(Subtitle, id_kwarg='subtitle_id')
def preview(subtitle_id):
    """
    字幕预览页面
    
    功能：
    - 显示字幕的实时预览
    - 可配合音频播放
    """
    subtitle = Subtitle.query.get_or_404(subtitle_id)
    transcription = subtitle.transcription
    audio_file = transcription.audio_file if transcription else None
    
    # 解析字幕内容
    if subtitle.subtitle_format == 'srt':
        segments = subtitle_generator.parse_srt(subtitle.content)
    else:
        segments = subtitle_generator.parse_vtt(subtitle.content)
    
    return render_template(
        'subtitle/preview.html',
        title=f'字幕预览 - #{subtitle_id}',
        subtitle=subtitle,
        transcription=transcription,
        audio_file=audio_file,
        segments=segments
    )


@subtitle_bp.route('/download/<int:subtitle_id>')
@login_required
@check_resource_owner(Subtitle, id_kwarg='subtitle_id')
def download(subtitle_id):
    """
    下载字幕文件
    
    功能：
    - 下载字幕文件
    - 支持SRT和VTT格式
    """
    subtitle = Subtitle.query.get_or_404(subtitle_id)
    
    # 创建临时文件
    import tempfile
    
    # 生成下载文件名
    if subtitle.transcription and subtitle.transcription.audio_file:
        base_name = os.path.splitext(
            subtitle.transcription.audio_file.original_filename
        )[0]
    else:
        base_name = f'subtitle_{subtitle_id}'
    
    download_name = f'{base_name}.{subtitle.subtitle_format}'
    
    # 创建临时文件
    with tempfile.NamedTemporaryFile(
        mode='w',
        suffix=f'.{subtitle.subtitle_format}',
        delete=False,
        encoding='utf-8'
    ) as temp_file:
        temp_file.write(subtitle.content)
        temp_file_path = temp_file.name
    
    try:
        return send_file(
            temp_file_path,
            as_attachment=True,
            download_name=download_name,
            mimetype='text/plain'
        )
    finally:
        # 稍后清理临时文件（由于send_file会异步读取，我们安排在请求结束后清理
        pass


@subtitle_bp.route('/delete/<int:subtitle_id>', methods=['POST'])
@login_required
@check_resource_owner(Subtitle, id_kwarg='subtitle_id')
def delete(subtitle_id):
    """
    删除字幕
    
    功能：
    - 删除字幕记录
    """
    subtitle = Subtitle.query.get_or_404(subtitle_id)
    
    try:
        db.session.delete(subtitle)
        db.session.commit()
        
        flash(f'字幕 #{subtitle_id} 已删除', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'删除失败：{str(e)}', 'danger')
    
    # 返回到转录详情页
    if subtitle.transcription:
        return redirect(url_for('transcribe.detail', transcription_id=subtitle.transcription_id))
    else:
        return redirect(url_for('main.index'))


@subtitle_bp.route('/history')
@login_required
@permission_required('transcribe')
def history():
    """
    字幕历史页面
    
    功能：
    - 显示用户的字幕历史
    - 支持分页
    """
    page = request.args.get('page', 1, type=int)
    per_page = 10
    
    # 构建查询
    if current_user.role == 'admin':
        query = Subtitle.query
    else:
        query = Subtitle.query.filter_by(user_id=current_user.id)
    
    # 排序
    query = query.order_by(Subtitle.created_at.desc())
    
    # 分页
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    subtitles = pagination.items
    
    return render_template(
        'subtitle/history.html',
        title='字幕历史',
        subtitles=subtitles,
        pagination=pagination
    )


@subtitle_bp.route('/api/convert/<int:subtitle_id>')
@login_required
@check_resource_owner(Subtitle, id_kwarg='subtitle_id')
def api_convert(subtitle_id):
    """
    API：转换字幕格式
    
    功能：
    - 在线转换字幕格式
    - 支持SRT和VTT之间的转换
    """
    subtitle = Subtitle.query.get_or_404(subtitle_id)
    
    # 获取目标格式
    target_format = request.args.get('format', 'srt').lower()
    
    if target_format not in ['srt', 'vtt']:
        return jsonify({'error': '不支持的目标格式'}), 400
    
    # 如果已经是目标格式，直接返回
    if subtitle.subtitle_format == target_format:
        return jsonify({
            'format': target_format,
            'content': subtitle.content
        })
    
    try:
        # 转换格式
        converted_content = subtitle_generator.convert_format(
            subtitle.content,
            from_format=subtitle.subtitle_format,
            to_format=target_format
        )
        
        return jsonify({
            'format': target_format,
            'content': converted_content
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@subtitle_bp.route('/api/parse/<int:subtitle_id>')
@login_required
@check_resource_owner(Subtitle, id_kwarg='subtitle_id')
def api_parse(subtitle_id):
    """
    API：解析字幕内容
    
    功能：
    - 返回解析后的字幕分段
    - 用于前端显示和编辑
    """
    subtitle = Subtitle.query.get_or_404(subtitle_id)
    
    try:
        # 解析字幕内容
        if subtitle.subtitle_format == 'srt':
            segments = subtitle_generator.parse_srt(subtitle.content)
        else:
            segments = subtitle_generator.parse_vtt(subtitle.content)
        
        # 格式化时间显示
        for seg in segments:
            seg['start_str'] = _format_time_display(seg['start'])
            seg['end_str'] = _format_time_display(seg['end'])
            seg['duration'] = seg['end'] - seg['start']
        
        return jsonify({
            'format': subtitle.subtitle_format,
            'segments': segments,
            'total_segments': len(segments)
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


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
    milliseconds = int((seconds * 1000) % 1000
    
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    else:
        return f"{minutes:02d}:{secs:02d}"
