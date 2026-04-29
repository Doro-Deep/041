"""
音频转文字与字幕生成系统 - 认证路由模块

功能：
- 用户登录
- 用户注册
- 用户登出
- 个人资料管理
- 权限验证

作者：AudioTranscribe System
日期：2026
"""

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.urls import url_parse
from datetime import datetime

from app import db
from app.models import User
from app.forms import LoginForm, RegistrationForm, ProfileForm, ChangePasswordForm
from app.decorators import permission_required


# 创建认证蓝图
auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """
    用户登录页面
    
    功能：
    - 显示登录表单
    - 验证用户凭据
    - 处理登录请求
    """
    # 如果用户已登录，重定向到主页
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    
    form = LoginForm()
    
    if form.validate_on_submit():
        # 根据用户名或邮箱查找用户
        user = User.query.filter(
            (User.username == form.username.data) | (User.email == form.username.data)
        ).first()
        
        # 验证用户和密码
        if user is None or not user.check_password(form.password.data):
            flash('用户名或密码错误', 'danger')
            return redirect(url_for('auth.login'))
        
        # 检查用户是否被激活
        if not user.is_active:
            flash('您的账户已被禁用，请联系管理员', 'warning')
            return redirect(url_for('auth.login'))
        
        # 登录用户
        login_user(user, remember=form.remember.data)
        user.last_login = datetime.utcnow()
        db.session.commit()
        
        flash(f'欢迎回来，{user.username}！', 'success')
        
        # 处理登录后的重定向
        next_page = request.args.get('next')
        if not next_page or url_parse(next_page).netloc != '':
            next_page = url_for('main.index')
        
        return redirect(next_page)
    
    return render_template('auth/login.html', title='登录', form=form)


@auth_bp.route('/logout')
@login_required
def logout():
    """
    用户登出
    
    功能：
    - 清除用户会话
    - 重定向到登录页面
    """
    logout_user()
    flash('您已成功登出', 'info')
    return redirect(url_for('auth.login'))


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """
    用户注册页面
    
    功能：
    - 显示注册表单
    - 验证注册信息
    - 创建新用户账户
    """
    # 如果用户已登录，重定向到主页
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    
    form = RegistrationForm()
    
    if form.validate_on_submit():
        # 创建新用户
        user = User(
            username=form.username.data,
            email=form.email.data,
            role='user'  # 默认角色为普通用户
        )
        user.set_password(form.password.data)
        
        # 保存到数据库
        db.session.add(user)
        db.session.commit()
        
        flash('注册成功！您现在可以登录了', 'success')
        return redirect(url_for('auth.login'))
    
    return render_template('auth/register.html', title='注册', form=form)


@auth_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    """
    用户个人资料页面
    
    功能：
    - 显示用户信息
    - 允许用户修改个人资料
    """
    form = ProfileForm(obj=current_user)
    
    if form.validate_on_submit():
        # 检查用户名是否已被其他用户使用
        if form.username.data != current_user.username:
            existing_user = User.query.filter_by(username=form.username.data).first()
            if existing_user:
                flash('用户名已被使用', 'danger')
                return redirect(url_for('auth.profile'))
        
        # 检查邮箱是否已被其他用户使用
        if form.email.data != current_user.email:
            existing_user = User.query.filter_by(email=form.email.data).first()
            if existing_user:
                flash('邮箱已被使用', 'danger')
                return redirect(url_for('auth.profile'))
        
        # 更新用户信息
        current_user.username = form.username.data
        current_user.email = form.email.data
        db.session.commit()
        
        flash('个人资料已更新', 'success')
        return redirect(url_for('auth.profile'))
    
    return render_template('auth/profile.html', title='个人资料', form=form)


@auth_bp.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    """
    修改密码页面
    
    功能：
    - 显示修改密码表单
    - 验证旧密码
    - 设置新密码
    """
    form = ChangePasswordForm()
    
    if form.validate_on_submit():
        # 验证旧密码
        if not current_user.check_password(form.old_password.data):
            flash('旧密码错误', 'danger')
            return redirect(url_for('auth.change_password'))
        
        # 设置新密码
        current_user.set_password(form.new_password.data)
        db.session.commit()
        
        flash('密码已成功修改', 'success')
        return redirect(url_for('auth.profile'))
    
    return render_template('auth/change_password.html', title='修改密码', form=form)


@auth_bp.route('/admin/users')
@login_required
@permission_required('manage_users')
def admin_users():
    """
    用户管理页面（仅管理员可访问）
    
    功能：
    - 显示所有用户列表
    - 允许管理员管理用户
    """
    # 获取所有用户
    users = User.query.order_by(User.created_at.desc()).all()
    
    # 获取角色配置
    from config import Config
    roles = Config.ROLES
    
    return render_template('admin/users.html', title='用户管理', users=users, roles=roles)


@auth_bp.route('/admin/users/<int:user_id>/toggle-active', methods=['POST'])
@login_required
@permission_required('manage_users')
def admin_toggle_user_active(user_id):
    """
    切换用户激活状态（仅管理员可访问）
    
    功能：
    - 启用或禁用用户账户
    """
    user = User.query.get_or_404(user_id)
    
    # 不能禁用自己的账户
    if user.id == current_user.id:
        flash('不能禁用自己的账户', 'warning')
        return redirect(url_for('auth.admin_users'))
    
    # 切换激活状态
    user.is_active = not user.is_active
    db.session.commit()
    
    status = '启用' if user.is_active else '禁用'
    flash(f'用户 {user.username} 已被{status}', 'success')
    
    return redirect(url_for('auth.admin_users'))


@auth_bp.route('/admin/users/<int:user_id>/change-role', methods=['POST'])
@login_required
@permission_required('manage_users')
def admin_change_user_role(user_id):
    """
    修改用户角色（仅管理员可访问）
    
    功能：
    - 修改用户的角色
    """
    user = User.query.get_or_404(user_id)
    new_role = request.form.get('role')
    
    # 验证角色是否有效
    from config import Config
    valid_roles = list(Config.ROLES.keys())
    
    if new_role not in valid_roles:
        flash('无效的角色', 'danger')
        return redirect(url_for('auth.admin_users'))
    
    # 不能把自己改成非管理员
    if user.id == current_user.id and new_role != 'admin':
        flash('不能修改自己的角色', 'warning')
        return redirect(url_for('auth.admin_users'))
    
    # 修改角色
    old_role = user.role
    user.role = new_role
    db.session.commit()
    
    flash(f'用户 {user.username} 的角色已从 {old_role} 改为 {new_role}', 'success')
    
    return redirect(url_for('auth.admin_users'))


@auth_bp.route('/admin/users/<int:user_id>/delete', methods=['POST'])
@login_required
@permission_required('manage_users')
def admin_delete_user(user_id):
    """
    删除用户（仅管理员可访问）
    
    功能：
    - 删除用户账户及其所有相关数据
    """
    user = User.query.get_or_404(user_id)
    
    # 不能删除自己的账户
    if user.id == current_user.id:
        flash('不能删除自己的账户', 'warning')
        return redirect(url_for('auth.admin_users'))
    
    # 删除用户
    username = user.username
    db.session.delete(user)
    db.session.commit()
    
    flash(f'用户 {username} 已被删除', 'success')
    
    return redirect(url_for('auth.admin_users'))
