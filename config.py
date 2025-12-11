import os
from mysql.connector import pooling

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "un_secret_key_random")
    MAX_CONTENT_LENGTH = 20 * 1024 * 1024  # 20MB upload limit
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", "uploads")
    ALLOWED_EXTENSIONS = set(os.environ.get("ALLOWED_EXTENSIONS", "png,jpg,jpeg,gif,webp,svg,pdf,mp4,mov").split(","))
    DB_HOST = os.environ.get("DB_HOST", "localhost")
    DB_PORT = int(os.environ.get("DB_PORT", 3304))
    DB_USER = os.environ.get("DB_USER", "root")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "root")
    DB_NAME = os.environ.get("DB_NAME", "aula_virtual")
    DB_POOL_NAME = os.environ.get("DB_POOL_NAME", "aula_pool")
    DB_POOL_SIZE = int(os.environ.get("DB_POOL_SIZE", 5))

# Pool de conexiones
db_pool = pooling.MySQLConnectionPool(
    pool_name=Config.DB_POOL_NAME,
    pool_size=Config.DB_POOL_SIZE,
    host=Config.DB_HOST,
    port=Config.DB_PORT,
    user=Config.DB_USER,
    password=Config.DB_PASSWORD,
    database=Config.DB_NAME,
    autocommit=False
)