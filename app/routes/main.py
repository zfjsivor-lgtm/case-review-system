"""主页路由"""
from flask import Blueprint, render_template, request
from flask_login import login_required, current_user
from sqlalchemy import func, extract
from datetime import datetime
from app import db
from app.models import (
    Requirement, ReviewOpinion, User, Version,
    ReviewStatus, AdoptStatus, OpinionLevel, OPINION_LEVEL_INFO
)

bp = Blueprint('main', __name__)


@bp.route('/')
@login_required
def index():
    """首页 - 需求列表"""
    page = request.args.get('page', 1, type=int)
    version_id = request.args.get('version_id', type=int)
    status = request.args.get('status')
    
    query = Requirement.query
    
    if version_id:
        query = query.filter_by(version_id=version_id)
    if status:
        try:
            query = query.filter_by(status=ReviewStatus(status))
        except ValueError:
            pass
    
    requirements = query.order_by(Requirement.created_at.desc()).paginate(
        page=page, per_page=10, error_out=False
    )
    
    versions = Version.query.order_by(Version.created_at.desc()).all()
    
    return render_template('main/index.html',
                           requirements=requirements,
                           versions=versions,
                           current_version_id=version_id,
                           current_status=status)


@bp.route('/statistics')
@login_required
def statistics():
    """评审积分统计页面"""
    # 获取查询参数
    year = request.args.get('year', datetime.now().year, type=int)
    month = request.args.get('month', datetime.now().month, type=int)
    
    # 查询该月份所有被采纳的评审意见
    adopted_opinions = db.session.query(
        ReviewOpinion.author_id,
        ReviewOpinion.level,
        func.count(ReviewOpinion.id).label('count')
    ).filter(
        ReviewOpinion.adopt_status == AdoptStatus.ADOPTED,
        extract('year', ReviewOpinion.created_at) == year,
        extract('month', ReviewOpinion.created_at) == month
    ).group_by(
        ReviewOpinion.author_id,
        ReviewOpinion.level
    ).all()
    
    # 计算每个用户的得分
    user_scores = {}
    for author_id, level, count in adopted_opinions:
        if author_id not in user_scores:
            user_scores[author_id] = {
                'critical': 0,
                'normal': 0,
                'optimize': 0,
                'total': 0
            }
        
        score = OPINION_LEVEL_INFO[level]['score']
        level_key = level.value
        user_scores[author_id][level_key] = count
        user_scores[author_id]['total'] += count * score
    
    # 获取用户信息并排序
    stats = []
    for user_id, scores in user_scores.items():
        user = User.query.get(user_id)
        if user:
            stats.append({
                'user': user,
                'critical': scores['critical'],
                'normal': scores['normal'],
                'optimize': scores['optimize'],
                'total_score': scores['total']
            })
    
    # 按总分排序
    stats.sort(key=lambda x: x['total_score'], reverse=True)
    
    # 添加排名
    for i, stat in enumerate(stats, 1):
        stat['rank'] = i
    
    # 生成年月选项
    years = list(range(2024, datetime.now().year + 1))
    months = list(range(1, 13))
    
    return render_template('main/statistics.html',
                           stats=stats,
                           year=year,
                           month=month,
                           years=years,
                           months=months)

