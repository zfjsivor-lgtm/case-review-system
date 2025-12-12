"""Flask 应用工厂"""
import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from config import Config

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message = '请先登录'


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    # 确保上传目录存在
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    
    db.init_app(app)
    login_manager.init_app(app)
    
    # 注册蓝图
    from app.routes import auth, main, admin, review
    app.register_blueprint(auth.bp)
    app.register_blueprint(main.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(review.bp)
    
    # 创建数据库表
    with app.app_context():
        db.create_all()
        # 初始化管理员账号
        from app.models import User, Role
        if not User.query.filter_by(username='admin').first():
            admin_user = User(
                username='admin',
                role=Role.ADMIN,
                name='系统管理员'
            )
            admin_user.set_password('admin123')
            db.session.add(admin_user)
            db.session.commit()
    
    return app

