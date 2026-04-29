"""
音频转文字与字幕生成系统 - 装饰器模块

功能：
- 权限验证装饰器
- 角色检查装饰器
- 资源访问控制装饰器

作者：AudioTranscribe System
日期：2026
"""

from functools import wraps
from flask import abort, flash, redirect, url_for
from flask_login import current_user


def permission_required(permission):
    """
    权限验证装饰器
    
    用于检查当前用户是否拥有指定的权限
    
    参数：
        permission: 权限名称字符串
        
    返回：
        装饰器函数
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # 检查用户是否登录
            if not current_user.is_authenticated:
                flash('请先登录以访问此页面', 'warning')
                return redirect(url_for('auth.login'))
            
            # 管理员拥有所有权限
            if current_user.role == 'admin':
                return f(*args, **kwargs)
            
            # 检查用户是否拥有指定权限
            if not current_user.has_permission(permission):
                flash(f'您没有权限执行此操作（需要 {permission} 权限）', 'danger')
                abort(403)
            
            return f(*args, **kwargs)
        
        return decorated_function
    
    return decorator


def role_required(role):
    """
    角色检查装饰器
    
    用于检查当前用户是否拥有指定的角色
    
    参数：
        role: 角色名称字符串
        
    返回：
        装饰器函数
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # 检查用户是否登录
            if not current_user.is_authenticated:
                flash('请先登录以访问此页面', 'warning')
                return redirect(url_for('auth.login'))
            
            # 检查用户角色
            if current_user.role != role:
                flash(f'此功能需要 {role} 角色权限', 'danger')
                abort(403)
            
            return f(*args, **kwargs)
        
        return decorated_function
    
    return decorator


def admin_required(f):
    """
    管理员权限装饰器
    
    便捷装饰器，用于检查用户是否为管理员
    
    参数：
        f: 被装饰的函数
        
    返回：
        装饰后的函数
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # 检查用户是否登录
        if not current_user.is_authenticated:
            flash('请先登录以访问此页面', 'warning')
            return redirect(url_for('auth.login'))
        
        # 检查用户是否为管理员
        if current_user.role != 'admin':
            flash('此功能需要管理员权限', 'danger')
            abort(403)
        
        return f(*args, **kwargs)
    
    return decorated_function


def editor_required(f):
    """
    编辑员权限装饰器
    
    便捷装饰器，用于检查用户是否至少拥有编辑员权限
    
    参数：
        f: 被装饰的函数
        
    返回：
        装饰后的函数
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # 检查用户是否登录
        if not current_user.is_authenticated:
            flash('请先登录以访问此页面', 'warning')
            return redirect(url_for('auth.login'))
        
        # 检查用户角色是否为编辑员或管理员
        if current_user.role not in ['admin', 'editor']:
            flash('此功能需要编辑员或管理员权限', 'danger')
            abort(403)
        
        return f(*args, **kwargs)
    
    return decorated_function


def user_required(f):
    """
    普通用户权限装饰器
    
    便捷装饰器，用于检查用户是否至少拥有普通用户权限
    
    参数：
        f: 被装饰的函数
        
    返回：
        装饰后的函数
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # 检查用户是否登录
        if not current_user.is_authenticated:
            flash('请先登录以访问此页面', 'warning')
            return redirect(url_for('auth.login'))
        
        # 检查用户角色是否为普通用户、编辑员或管理员
        if current_user.role not in ['admin', 'editor', 'user']:
            flash('此功能需要登录用户权限', 'danger')
            abort(403)
        
        return f(*args, **kwargs)
    
    return decorated_function


def check_resource_owner(model, id_kwarg='id', owner_field='user_id'):
    """
    资源所有者检查装饰器工厂
    
    用于检查当前用户是否是指定资源的所有者或管理员
    
    参数：
        model: SQLAlchemy模型类
        id_kwarg: URL参数中资源ID的名称
        owner_field: 模型中表示所有者的字段名
        
    返回：
        装饰器函数
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # 检查用户是否登录
            if not current_user.is_authenticated:
                flash('请先登录以访问此页面', 'warning')
                return redirect(url_for('auth.login'))
            
            # 获取资源ID
            resource_id = kwargs.get(id_kwarg)
            
            # 查询资源
            resource = model.query.get(resource_id)
            
            if resource is None:
                flash(f'资源不存在 (ID: {resource_id})', 'danger')
                abort(404)
            
            # 管理员可以访问所有资源
            if current_user.role == 'admin':
                return f(*args, **kwargs)
            
            # 普通用户只能访问自己的资源
            owner_id = getattr(resource, owner_field)
            
            # 检查 owner_id 是否为 None
            if owner_id is None:
                flash('此资源没有所有者信息', 'danger')
                abort(403)
            
            # 检查是否是所有者
            if owner_id != current_user.id:
                flash('您没有权限访问此资源', 'danger')
                abort(403)
            
            return f(*args, **kwargs)
        
        return decorated_function
    
    return decorator
