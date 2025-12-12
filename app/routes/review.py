"""评审路由"""
import os
import uuid
from flask import Blueprint, render_template, redirect, url_for, flash, request, send_file, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from app import db
from app.models import (
    Requirement, ReviewOpinion, Version,
    ReviewStatus, OpinionLevel, AdoptStatus,
    OPINION_LEVEL_INFO, ADOPT_STATUS_NAMES, REVIEW_STATUS_NAMES
)

bp = Blueprint('review', __name__, url_prefix='/review')

ALLOWED_EXTENSIONS = {'xlsx', 'xls', 'csv', 'doc', 'docx', 'pdf'}


def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@bp.route('/requirements/create', methods=['GET', 'POST'])
@login_required
def create_requirement():
    """创建需求"""
    if not current_user.can_create_requirement():
        flash('没有权限创建需求', 'error')
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        version_id = request.form.get('version_id', type=int)
        
        if not name or not version_id:
            flash('请填写所有必填字段', 'error')
            versions = Version.query.order_by(Version.created_at.desc()).all()
            return render_template('review/create_requirement.html', versions=versions)
        
        version = Version.query.get(version_id)
        if not version:
            flash('版本不存在', 'error')
            versions = Version.query.order_by(Version.created_at.desc()).all()
            return render_template('review/create_requirement.html', versions=versions)
        
        requirement = Requirement(
            name=name,
            version_id=version_id,
            created_by_id=current_user.id
        )
        
        db.session.add(requirement)
        db.session.commit()
        
        flash(f'需求 "{name}" 创建成功', 'success')
        return redirect(url_for('main.index'))
    
    versions = Version.query.order_by(Version.created_at.desc()).all()
    return render_template('review/create_requirement.html', versions=versions)


@bp.route('/requirements/<int:req_id>')
@login_required
def requirement_detail(req_id):
    """需求详情 - 评审页面"""
    requirement = Requirement.query.get_or_404(req_id)
    opinions = requirement.opinions.order_by(ReviewOpinion.created_at.desc()).all()
    
    return render_template('review/requirement_detail.html',
                           requirement=requirement,
                           opinions=opinions,
                           opinion_levels=OpinionLevel,
                           adopt_statuses=AdoptStatus,
                           level_info=OPINION_LEVEL_INFO,
                           adopt_names=ADOPT_STATUS_NAMES,
                           status_names=REVIEW_STATUS_NAMES)


@bp.route('/requirements/<int:req_id>/upload', methods=['POST'])
@login_required
def upload_case(req_id):
    """上传用例文件"""
    if not current_user.can_upload_case():
        flash('没有权限上传用例', 'error')
        return redirect(url_for('review.requirement_detail', req_id=req_id))
    
    requirement = Requirement.query.get_or_404(req_id)
    
    if 'file' not in request.files:
        flash('没有选择文件', 'error')
        return redirect(url_for('review.requirement_detail', req_id=req_id))
    
    file = request.files['file']
    
    if file.filename == '':
        flash('没有选择文件', 'error')
        return redirect(url_for('review.requirement_detail', req_id=req_id))
    
    if file and allowed_file(file.filename):
        # 删除旧文件
        if requirement.case_file:
            old_path = os.path.join(current_app.config['UPLOAD_FOLDER'], requirement.case_file)
            if os.path.exists(old_path):
                os.remove(old_path)
        
        # 保存新文件
        original_filename = secure_filename(file.filename)
        ext = original_filename.rsplit('.', 1)[1].lower()
        new_filename = f"{uuid.uuid4().hex}.{ext}"
        
        file.save(os.path.join(current_app.config['UPLOAD_FOLDER'], new_filename))
        
        requirement.case_file = new_filename
        requirement.case_filename = file.filename  # 保存原始文件名
        db.session.commit()
        
        flash('用例上传成功', 'success')
    else:
        flash('不支持的文件格式', 'error')
    
    return redirect(url_for('review.requirement_detail', req_id=req_id))


@bp.route('/requirements/<int:req_id>/download')
@login_required
def download_case(req_id):
    """下载用例文件"""
    requirement = Requirement.query.get_or_404(req_id)
    
    if not requirement.case_file:
        flash('没有用例文件', 'error')
        return redirect(url_for('review.requirement_detail', req_id=req_id))
    
    file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], requirement.case_file)
    
    if not os.path.exists(file_path):
        flash('文件不存在', 'error')
        return redirect(url_for('review.requirement_detail', req_id=req_id))
    
    return send_file(
        file_path,
        download_name=requirement.case_filename or requirement.case_file,
        as_attachment=True
    )


@bp.route('/requirements/<int:req_id>/status', methods=['POST'])
@login_required
def update_status(req_id):
    """更新评审状态"""
    if not current_user.can_edit_review_status():
        flash('没有权限修改评审状态', 'error')
        return redirect(url_for('review.requirement_detail', req_id=req_id))
    
    requirement = Requirement.query.get_or_404(req_id)
    status_value = request.form.get('status')
    
    try:
        requirement.status = ReviewStatus(status_value)
        db.session.commit()
        flash('状态更新成功', 'success')
    except ValueError:
        flash('无效的状态', 'error')
    
    return redirect(url_for('review.requirement_detail', req_id=req_id))


@bp.route('/requirements/<int:req_id>/opinions/create', methods=['POST'])
@login_required
def create_opinion(req_id):
    """创建评审意见"""
    requirement = Requirement.query.get_or_404(req_id)
    
    if not requirement.is_reviewing:
        flash('评审已结束，无法添加意见', 'error')
        return redirect(url_for('review.requirement_detail', req_id=req_id))
    
    description = request.form.get('description', '').strip()
    level_value = request.form.get('level')
    
    if not description:
        flash('请输入意见描述', 'error')
        return redirect(url_for('review.requirement_detail', req_id=req_id))
    
    try:
        level = OpinionLevel(level_value)
    except ValueError:
        flash('无效的意见等级', 'error')
        return redirect(url_for('review.requirement_detail', req_id=req_id))
    
    opinion = ReviewOpinion(
        requirement_id=req_id,
        description=description,
        level=level,
        author_id=current_user.id
    )
    
    db.session.add(opinion)
    db.session.commit()
    
    flash('评审意见已添加', 'success')
    return redirect(url_for('review.requirement_detail', req_id=req_id))


@bp.route('/opinions/<int:opinion_id>/adopt', methods=['POST'])
@login_required
def update_adopt_status(opinion_id):
    """更新采纳状态"""
    if not current_user.can_edit_adopt_status():
        flash('没有权限修改采纳状态', 'error')
        return redirect(url_for('main.index'))
    
    opinion = ReviewOpinion.query.get_or_404(opinion_id)
    
    status_value = request.form.get('adopt_status')
    remark = request.form.get('adopt_remark', '').strip()
    
    try:
        opinion.adopt_status = AdoptStatus(status_value)
        opinion.adopt_remark = remark
        db.session.commit()
        flash('采纳状态已更新', 'success')
    except ValueError:
        flash('无效的采纳状态', 'error')
    
    return redirect(url_for('review.requirement_detail', req_id=opinion.requirement_id))


@bp.route('/requirements/<int:req_id>/delete', methods=['POST'])
@login_required
def delete_requirement(req_id):
    """删除需求"""
    if not current_user.can_create_requirement():
        flash('没有权限删除需求', 'error')
        return redirect(url_for('main.index'))
    
    requirement = Requirement.query.get_or_404(req_id)
    
    # 删除关联的文件
    if requirement.case_file:
        file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], requirement.case_file)
        if os.path.exists(file_path):
            os.remove(file_path)
    
    db.session.delete(requirement)
    db.session.commit()
    
    flash('需求已删除', 'success')
    return redirect(url_for('main.index'))

