"""管理路由"""
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app import db
from app.models import User, Version, Role, ROLE_NAMES

bp = Blueprint('admin', __name__, url_prefix='/admin')


@bp.route('/users')
@login_required
def users():
    """用户管理"""
    if not current_user.can_create_user():
        flash('没有权限访问此页面', 'error')
        return redirect(url_for('main.index'))
    
    page = request.args.get('page', 1, type=int)
    users = User.query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    return render_template('admin/users.html', users=users)


@bp.route('/users/create', methods=['GET', 'POST'])
@login_required
def create_user():
    """创建用户"""
    if not current_user.can_create_user():
        flash('没有权限创建用户', 'error')
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        name = request.form.get('name', '').strip()
        role_value = request.form.get('role')
        
        # 验证
        if not username or not password or not name:
            flash('请填写所有必填字段', 'error')
            return render_template('admin/create_user.html',
                                   roles=current_user.get_creatable_roles(),
                                   role_names=ROLE_NAMES)
        
        if User.query.filter_by(username=username).first():
            flash('用户名已存在', 'error')
            return render_template('admin/create_user.html',
                                   roles=current_user.get_creatable_roles(),
                                   role_names=ROLE_NAMES)
        
        try:
            role = Role(role_value)
        except ValueError:
            flash('无效的角色', 'error')
            return render_template('admin/create_user.html',
                                   roles=current_user.get_creatable_roles(),
                                   role_names=ROLE_NAMES)
        
        # 检查是否有权限创建该角色
        if role not in current_user.get_creatable_roles():
            flash('没有权限创建该角色的用户', 'error')
            return render_template('admin/create_user.html',
                                   roles=current_user.get_creatable_roles(),
                                   role_names=ROLE_NAMES)
        
        user = User(
            username=username,
            name=name,
            role=role,
            created_by_id=current_user.id
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        flash(f'用户 {name} 创建成功', 'success')
        return redirect(url_for('admin.users'))
    
    return render_template('admin/create_user.html',
                           roles=current_user.get_creatable_roles(),
                           role_names=ROLE_NAMES)


@bp.route('/users/<int:user_id>/delete', methods=['POST'])
@login_required
def delete_user(user_id):
    """删除用户"""
    if current_user.role != Role.ADMIN:
        flash('只有管理员可以删除用户', 'error')
        return redirect(url_for('admin.users'))
    
    user = User.query.get_or_404(user_id)
    
    if user.id == current_user.id:
        flash('不能删除自己', 'error')
        return redirect(url_for('admin.users'))
    
    db.session.delete(user)
    db.session.commit()
    
    flash(f'用户 {user.name} 已删除', 'success')
    return redirect(url_for('admin.users'))


@bp.route('/versions')
@login_required
def versions():
    """版本管理"""
    if not current_user.can_manage_version():
        flash('没有权限访问此页面', 'error')
        return redirect(url_for('main.index'))
    
    versions = Version.query.order_by(Version.created_at.desc()).all()
    return render_template('admin/versions.html', versions=versions)


@bp.route('/versions/create', methods=['GET', 'POST'])
@login_required
def create_version():
    """创建版本"""
    if not current_user.can_manage_version():
        flash('没有权限创建版本', 'error')
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        description = request.form.get('description', '').strip()
        
        if not name:
            flash('请输入版本号', 'error')
            return render_template('admin/create_version.html')
        
        if Version.query.filter_by(name=name).first():
            flash('版本号已存在', 'error')
            return render_template('admin/create_version.html')
        
        version = Version(
            name=name,
            description=description,
            created_by_id=current_user.id
        )
        
        db.session.add(version)
        db.session.commit()
        
        flash(f'版本 {name} 创建成功', 'success')
        return redirect(url_for('admin.versions'))
    
    return render_template('admin/create_version.html')


@bp.route('/versions/<int:version_id>/delete', methods=['POST'])
@login_required
def delete_version(version_id):
    """删除版本"""
    if not current_user.can_manage_version():
        flash('没有权限删除版本', 'error')
        return redirect(url_for('main.index'))
    
    version = Version.query.get_or_404(version_id)
    
    if version.requirements.count() > 0:
        flash('该版本下存在需求，无法删除', 'error')
        return redirect(url_for('admin.versions'))
    
    db.session.delete(version)
    db.session.commit()
    
    flash(f'版本 {version.name} 已删除', 'success')
    return redirect(url_for('admin.versions'))

