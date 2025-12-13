"""应用配置"""
import os

basedir = os.path.abspath(os.path.dirname(__file__))


def get_database_url():
    """获取数据库 URL"""
    database_url = os.environ.get('DATABASE_URL')
    if database_url:
        # Railway PostgreSQL 的 URL 格式需要修正为 psycopg3 格式
        if database_url.startswith('postgres://'):
            database_url = database_url.replace('postgres://', 'postgresql+psycopg://', 1)
        elif database_url.startswith('postgresql://'):
            database_url = database_url.replace('postgresql://', 'postgresql+psycopg://', 1)
        return database_url
    else:
        # 本地开发使用 SQLite
        return 'sqlite:///' + os.path.join(basedir, 'app.db')


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    SQLALCHEMY_DATABASE_URI = get_database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.path.join(basedir, 'uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size
