"""数据库模型"""
from datetime import datetime
from enum import Enum
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db, login_manager


class Role(Enum):
    """用户角色"""
    ADMIN = 'admin'              # 管理员
    TESTER = 'tester'            # 测试
    DEV_LEADER = 'dev_leader'    # 开发leader
    PM_LEADER = 'pm_leader'      # 产品leader
    DEVELOPER = 'developer'      # 普通开发
    PM = 'pm'                    # 普通产品


class ReviewStatus(Enum):
    """评审状态"""
    REVIEWING = 'reviewing'      # 评审中
    FINISHED = 'finished'        # 评审结束


class OpinionLevel(Enum):
    """意见等级"""
    CRITICAL = 'critical'        # 严重 - 3分
    NORMAL = 'normal'            # 一般 - 2分
    OPTIMIZE = 'optimize'        # 优化 - 1分


class AdoptStatus(Enum):
    """是否采纳"""
    PENDING = 'pending'          # 待定
    ADOPTED = 'adopted'          # 采纳
    REJECTED = 'rejected'        # 不采纳
    DUPLICATE = 'duplicate'      # 重复


# 角色显示名称映射
ROLE_NAMES = {
    Role.ADMIN: '管理员',
    Role.TESTER: '测试',
    Role.DEV_LEADER: '开发Leader',
    Role.PM_LEADER: '产品Leader',
    Role.DEVELOPER: '普通开发',
    Role.PM: '普通产品'
}

# 意见等级显示名称和分数
OPINION_LEVEL_INFO = {
    OpinionLevel.CRITICAL: {'name': '严重', 'score': 3},
    OpinionLevel.NORMAL: {'name': '一般', 'score': 2},
    OpinionLevel.OPTIMIZE: {'name': '优化', 'score': 1}
}

# 采纳状态显示名称
ADOPT_STATUS_NAMES = {
    AdoptStatus.PENDING: '待定',
    AdoptStatus.ADOPTED: '采纳',
    AdoptStatus.REJECTED: '不采纳',
    AdoptStatus.DUPLICATE: '重复'
}

# 评审状态显示名称
REVIEW_STATUS_NAMES = {
    ReviewStatus.REVIEWING: '评审中',
    ReviewStatus.FINISHED: '评审结束'
}


class User(UserMixin, db.Model):
    """用户模型"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    name = db.Column(db.String(64), nullable=False)
    role = db.Column(db.Enum(Role), nullable=False, default=Role.DEVELOPER)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    
    # 关系
    created_by = db.relationship('User', remote_side=[id], backref='created_users')
    requirements = db.relationship('Requirement', backref='creator', lazy='dynamic',
                                   foreign_keys='Requirement.created_by_id')
    opinions = db.relationship('ReviewOpinion', backref='author', lazy='dynamic',
                               foreign_keys='ReviewOpinion.author_id')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password, method='pbkdf2:sha256')
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    @property
    def role_name(self):
        return ROLE_NAMES.get(self.role, self.role.value)
    
    def can_create_user(self):
        """是否有权限创建用户"""
        return self.role in [Role.ADMIN, Role.DEV_LEADER, Role.PM_LEADER]
    
    def can_upload_case(self):
        """是否有权限上传用例"""
        return self.role in [Role.ADMIN, Role.TESTER]
    
    def can_manage_version(self):
        """是否有权限管理版本号"""
        return self.role == Role.ADMIN
    
    def can_create_requirement(self):
        """是否有权限创建需求"""
        return self.role in [Role.ADMIN, Role.TESTER]
    
    def can_edit_adopt_status(self):
        """是否有权限编辑采纳状态"""
        return self.role == Role.TESTER
    
    def can_edit_review_status(self):
        """是否有权限修改评审状态"""
        return self.role == Role.TESTER
    
    def get_creatable_roles(self):
        """获取可以创建的角色列表"""
        if self.role == Role.ADMIN:
            return list(Role)
        elif self.role == Role.DEV_LEADER:
            return [Role.DEVELOPER]
        elif self.role == Role.PM_LEADER:
            return [Role.PM]
        return []


@login_manager.user_loader
def load_user(id):
    return User.query.get(int(id))


class Version(db.Model):
    """版本号模型"""
    __tablename__ = 'versions'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), unique=True, nullable=False)
    description = db.Column(db.String(256))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    # 关系
    created_by = db.relationship('User', backref='versions')
    requirements = db.relationship('Requirement', backref='version', lazy='dynamic')


class Requirement(db.Model):
    """需求模型"""
    __tablename__ = 'requirements'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    version_id = db.Column(db.Integer, db.ForeignKey('versions.id'), nullable=False)
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    status = db.Column(db.Enum(ReviewStatus), default=ReviewStatus.REVIEWING)
    case_file = db.Column(db.String(256))  # 用例文件路径
    case_filename = db.Column(db.String(128))  # 原始文件名
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    opinions = db.relationship('ReviewOpinion', backref='requirement', lazy='dynamic',
                               cascade='all, delete-orphan')
    
    @property
    def status_name(self):
        return REVIEW_STATUS_NAMES.get(self.status, self.status.value)
    
    @property
    def is_reviewing(self):
        return self.status == ReviewStatus.REVIEWING


class ReviewOpinion(db.Model):
    """评审意见模型"""
    __tablename__ = 'review_opinions'
    
    id = db.Column(db.Integer, primary_key=True)
    requirement_id = db.Column(db.Integer, db.ForeignKey('requirements.id'), nullable=False)
    description = db.Column(db.Text, nullable=False)
    level = db.Column(db.Enum(OpinionLevel), nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    adopt_status = db.Column(db.Enum(AdoptStatus), default=AdoptStatus.PENDING)
    adopt_remark = db.Column(db.String(256))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    @property
    def level_name(self):
        return OPINION_LEVEL_INFO.get(self.level, {}).get('name', self.level.value)
    
    @property
    def level_score(self):
        return OPINION_LEVEL_INFO.get(self.level, {}).get('score', 0)
    
    @property
    def adopt_status_name(self):
        return ADOPT_STATUS_NAMES.get(self.adopt_status, self.adopt_status.value)
    
    @property
    def is_adopted(self):
        return self.adopt_status == AdoptStatus.ADOPTED

