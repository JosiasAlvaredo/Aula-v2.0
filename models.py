import uuid
import os
from werkzeug.utils import secure_filename
from config import get_db, Config


def allowed_file(filename):
    ext = filename.rsplit(".", 1)[-1].lower()
    return ext in ["png", "jpg", "jpeg", "gif", "webp", "svg", "pdf", "mp4", "mov"]


class UserModel:

    @staticmethod
    def verify_user(email, password):
        conn = get_db()
        cur = conn.cursor(dictionary=True)
        cur.execute("""
            SELECT * FROM usuarios 
            WHERE email = %s AND contrasena = %s
        """, (email, password))
        user = cur.fetchone()
        cur.close()
        conn.close()
        return user

    @staticmethod
    def create_user(data, file=None):
        conn = get_db()
        cur = conn.cursor()

        foto_nombre = None
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            foto_nombre = f"{uuid.uuid4().hex}_{filename}"
            file.save(os.path.join(Config.UPLOAD_FOLDER, foto_nombre))

        cur.execute("""
            INSERT INTO usuarios (nombre, apellido, posicion, email, contrasena, foto_perfil)
            VALUES (%s,%s,%s,%s,%s,%s)
        """, (
            data["nombre"],
            data["apellido"],
            data["posicion"],
            data["email"],
            data["password"],
            foto_nombre
        ))

        conn.commit()
        cur.close()
        conn.close()
        return True

class ClassModel:

    @staticmethod
    def create_class(data, banner_file=None, profesor_id=None):
        conn = get_db()
        cur = conn.cursor()

        banner_name = None
        if banner_file and banner_file.filename and allowed_file(banner_file.filename):
            filename = secure_filename(banner_file.filename)
            banner_name = f"{uuid.uuid4().hex}_{filename}"
            banner_file.save(os.path.join(Config.UPLOAD_FOLDER, banner_name))

        codigo = data.get("codigo_ingreso") or uuid.uuid4().hex[:8]

        cur.execute("""
            INSERT INTO clases (nombre_clase, codigo_ingreso, banner, descripcion)
            VALUES (%s,%s,%s,%s)
        """, (data["nombre"], codigo, banner_name, data["descripcion"]))

        id_clase = cur.lastrowid

        if profesor_id:
            cur.execute("""
                INSERT INTO ingresos (id_clase, id_usuario)
                VALUES (%s,%s)
            """, (id_clase, profesor_id))

        conn.commit()
        cur.close()
        conn.close()
        return id_clase, codigo

    @staticmethod
    def get_class(course_id):
        conn = get_db()
        cur = conn.cursor(dictionary=True)

        cur.execute("SELECT * FROM clases WHERE id_clase = %s", (course_id,))
        data = cur.fetchone()

        cur.close()
        conn.close()
        return data

    @staticmethod
    def list_user_courses(user_id):
        conn = get_db()
        cur = conn.cursor(dictionary=True)

        cur.execute("""
            SELECT c.* 
            FROM clases c
            JOIN ingresos i ON i.id_clase = c.id_clase
            WHERE i.id_usuario = %s
            ORDER BY fecha_creacion DESC
        """, (user_id,))

        rows = cur.fetchall()
        cur.close()
        conn.close()
        return rows
    
    @staticmethod
    def list_all_courses():
        conn= get_db()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM clases")
        cursos = cursor.fetchall()
        cursor.close()
        conn.close()
        return cursos

    @staticmethod
    def list_professor_courses(professor_id):
        return ClassModel.list_all_courses()

    @staticmethod
    def list_user_courses(user_id):
        conn= get_db()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT c.* 
            FROM clases c
            JOIN ingresos i ON c.id_clase = i.id_clase
            WHERE i.id_usuario = %s
        """, (user_id,))
        cursos = cursor.fetchall()
        cursor.close()
        conn.close()
        return cursos


class PublicacionModel:

    @staticmethod
    def list(course_id):
        conn = get_db()
        cur = conn.cursor(dictionary=True)

        cur.execute("""
            SELECT * FROM publicaciones
            WHERE id_clase = %s
            ORDER BY fecha_publicacion DESC
        """, (course_id,))

        rows = cur.fetchall()
        cur.close()
        conn.close()
        return rows

    @staticmethod
    def create(data, file=None):
        conn = get_db()
        cur = conn.cursor()

        multimedia = None
        if file and file.filename and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            multimedia = f"{uuid.uuid4().hex}_{filename}"
            file.save(os.path.join(Config.UPLOAD_FOLDER, multimedia))

        cur.execute("""
            INSERT INTO publicaciones (id_clase, id_creador, entregable, fecha_entrega, bloquear_entrega, mensaje, multimedia)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        """, (
            data["id_clase"],
            data["id_creador"],
            data.get("entregable", 0),
            data.get("fecha_entrega"),
            data.get("bloquear_entrega", 0),
            data["mensaje"],
            multimedia
        ))

        conn.commit()
        cur.close()
        conn.close()
        return True 