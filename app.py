import os
import uuid
from functools import wraps

from flask import Flask, render_template, redirect, session, url_for, request, flash
from werkzeug.utils import secure_filename

from config import Config, db_pool

app = Flask(__name__)
app.config.from_object(Config)

# Helpers
def get_conn():
    """Obtener una conexión desde el pool."""
    return db_pool.get_connection()

def login_required(role=None):
    """Decorator para proteger rutas. role puede ser 'A'|'P'|'E' o None (solo requiere login)"""
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))
            if role:
                if session.get("posicion") != role and session.get("posicion") != "A":
                    flash("No tienes permisos para acceder a esta sección.", "danger")
                    return redirect(url_for("index"))
            return f(*args, **kwargs)
        return wrapped
    return decorator

# MODELOS (mínimos)

class UserModel:
    def __init__(self, conn):
        self.conn = conn

    def get_by_email(self, email):
        cur = self.conn.cursor(dictionary=True)
        try:
            cur.execute("SELECT * FROM usuarios WHERE email = %s", (email,))
            return cur.fetchone()
        finally:
            cur.close()

    def update_password(self, user_id, new_hashed):
        cur = self.conn.cursor()
        try:
            cur.execute("UPDATE usuarios SET contrasena = %s WHERE id_usuario = %s", (new_hashed, user_id))
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        finally:
            cur.close()

    def verify_user(self, email, password_plain):
        cur = self.conn.cursor(dictionary=True)
        try:
            cur.execute("""
                SELECT * FROM usuarios
                WHERE email = %s AND contrasena = %s
                LIMIT 1
            """, (email, password_plain))
            user = cur.fetchone()
        finally:
            cur.close()

        if user:
            user.pop("contrasena", None)  # no meter pass en sesión
            return user

        return None



class CourseModel:
    def __init__(self, conn):
        self.conn = conn

    def list_courses(self):
        cur = self.conn.cursor(dictionary=True)
        try:
            cur.execute("SELECT * FROM clases ORDER BY fecha_creacion DESC")
            return cur.fetchall()
        finally:
            cur.close()

# RUTAS

# Al entrar a la app, lo primero: mostrar login
@app.route("/")
def root():
    if "user_id" in session:
        return redirect(url_for("index"))
    return redirect(url_for("login"))

# Dashboard (index) — requiere login
@app.route("/index")
@login_required()
def index():
    conn = get_conn()
    try:
        courses = CourseModel(conn).list_courses()
        return render_template("index.html", courses=courses)
    finally:
        conn.close()

# Login
@app.route("/login", methods=["GET", "POST"])
def login():
    # Si ya está autenticado, ir al dashboard
    if "user_id" in session:
        return redirect(url_for("index"))

    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()
        if not email or not password:
            flash("Email y contraseña son requeridos", "warning")
            return redirect(url_for("login"))

        conn = get_conn()
        try:
            user = UserModel(conn).verify_user(email, password)
            if user:
                # Guardar datos esenciales en sesión
                session.clear()
                session["user_id"] = user["id_usuario"]
                session["username"] = f"{user.get('nombre','')} {user.get('apellido','')}".strip()
                session["posicion"] = user.get("posicion", "E")
                flash("Inicio de sesión correcto", "success")
                return redirect(url_for("index"))
            else:
                flash("Usuario o contraseña incorrectos", "danger")
                return redirect(url_for("login"))
        finally:
            conn.close()

    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("index"))

    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        apellido = request.form.get("apellido", "").strip()
        posicion = request.form.get("posicion", "E").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()

        if not (nombre and apellido and email and password):
            flash("Todos los campos son requeridos", "warning")
            return redirect(url_for("register"))

        conn = get_conn()
        cur = conn.cursor()
        try:
            hashed = password
            cur.execute("""
                INSERT INTO usuarios (nombre, apellido, posicion, email, contrasena)
                VALUES (%s, %s, %s, %s, %s)
            """, (nombre, apellido, posicion, email, hashed))
            conn.commit()
            flash("Registro exitoso. Ya puedes iniciar sesión.", "success")
            return redirect(url_for("login"))
        except Exception as e:
            conn.rollback()
            flash(f"Error en registro: {e}", "danger")
            return redirect(url_for("register"))
        finally:
            cur.close()
            conn.close()

    return render_template("register.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("Sesión cerrada", "info")
    return redirect(url_for("login"))

@app.route("/courses/join", methods=["POST"])
@login_required()
def join_course():
    codigo = request.form.get("codigo_ingreso", "").strip()
    if not codigo:
        flash("Debe proporcionar un código de ingreso.", "warning")
        return redirect(url_for("index"))

    conn = None
    try:
        if "get_conn" in globals() and callable(globals()["get_conn"]):
            conn = get_conn()
        else:
            from config import db_pool
            conn = db_pool.get_connection()

        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id_clase FROM clases WHERE codigo_ingreso = %s", (codigo,))
        row = cursor.fetchone()
        cursor.close()

        if not row:
            flash("Código inválido.", "danger")
            return redirect(url_for("index"))

        id_clase = row["id_clase"]

        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id_ingreso FROM ingresos WHERE id_clase = %s AND id_usuario = %s", (id_clase, session["user_id"]))
        exists = cursor.fetchone()
        cursor.close()
        if exists:
            flash("Ya estás inscrito en este curso.", "info")
            return redirect(url_for("course_detail", course_id=id_clase))

        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO ingresos (id_clase, id_usuario, fecha_ingreso) VALUES (%s, %s, NOW())", (id_clase, session["user_id"]))
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cursor.close()

        flash("Te has unido al curso correctamente.", "success")
        return redirect(url_for("course_detail", course_id=id_clase))

    except Exception as e:
        flash(f"Error al unirse al curso: {e}", "danger")
        return redirect(url_for("index"))
    finally:
        try:
            if conn:
                conn.close()
        except Exception:
            pass

@app.route("/admin/formUser", methods=["GET", "POST"])
@login_required(role="A")
def formUser():
    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        apellido = request.form.get("apellido", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()
        posicion = request.form.get("posicion", "E").strip()
        foto = request.files.get("foto")
        foto_filename = None

        if not (nombre and apellido and email and password):
            flash("Todos los campos obligatorios deben completarse.", "warning")
            return redirect(url_for("formUser"))

        if foto and foto.filename and allowed_file(foto.filename):
            filename = secure_filename(foto.filename)
            unique = f"{uuid.uuid4().hex}_{filename}"
            foto.save(os.path.join(app.config["UPLOAD_FOLDER"], unique))
            foto_filename = unique

        conn = get_conn()
        cursor = conn.cursor()
        try:
            hashed = password

            cursor.execute("""
                INSERT INTO usuarios (nombre, apellido, posicion, email, contrasena, foto_perfil)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (nombre, apellido, posicion, email, hashed, foto_filename))
            conn.commit()
            flash("Usuario creado correctamente.", "success")
            return redirect(url_for("index"))
        except Exception as e:
            conn.rollback()
            flash(f"Error creando usuario: {e}", "danger")
            return redirect(url_for("formUser"))
        finally:
            cursor.close()
            conn.close()

    # GET
    return render_template("formUser.html")


@app.route("/admin/formClass", methods=["GET", "POST"])
@login_required()
def formClass():
    # SOLO admin o profesor
    if session.get("posicion") not in ["A", "P"]:
        flash("No tienes permisos para crear clases.", "danger")
        return redirect(url_for("index"))

    if request.method == "POST":
        nombre_clase = request.form.get("nombre_clase", "").strip()
        descripcion = request.form.get("descripcion", "").strip()
        banner = request.files.get("banner")
        banner_filename = None

        if not nombre_clase:
            flash("El nombre de la clase es requerido.", "warning")
            return redirect(url_for("formClass"))

        if banner and banner.filename and allowed_file(banner.filename):
            filename = secure_filename(banner.filename)
            unique = f"{uuid.uuid4().hex}_{filename}"
            banner.save(os.path.join(app.config["UPLOAD_FOLDER"], unique))
            banner_filename = unique

        # Si no es admin, genera el código normal
        codigo = uuid.uuid4().hex[:8]

        conn = get_conn()
        cursor = conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO clases (nombre_clase, codigo_ingreso, banner, descripcion)
                VALUES (%s, %s, %s, %s)
            """, (nombre_clase, codigo, banner_filename, descripcion))
            conn.commit()

            class_id = cursor.lastrowid

            # ✨ IMPORTANTE: agregar automáticamente al profesor como miembro de su clase
            if session["posicion"] == "P":
                cursor.execute("""
                    INSERT INTO ingresos (id_clase, id_usuario)
                    VALUES (%s, %s)
                """, (class_id, session["user_id"]))
                conn.commit()

            flash(f"Clase creada correctamente. Código: {codigo}", "success")
            return redirect(url_for("course_detail", course_id=class_id))
        except Exception as e:
            conn.rollback()
            flash(f"Error creando clase: {e}", "danger")
            return redirect(url_for("formClass"))
        finally:
            cursor.close()
            conn.close()

    return render_template("formClass.html")



@app.route("/admin/course/<int:course_id>/edit", methods=["GET", "POST"])
@login_required(role="A")
def create_course(course_id):
    conn = get_conn()
    try:
        cur = conn.cursor(dictionary=True)

        # Traer datos de la clase
        cur.execute("SELECT * FROM clases WHERE id_clase = %s", (course_id,))
        course = cur.fetchone()

        if not course:
            flash("La clase no existe.", "danger")
            return redirect(url_for("index"))

        if request.method == "POST":
            nombre = request.form.get("nombre_clase", "").strip()
            descripcion = request.form.get("descripcion", "").strip()
            banner = request.files.get("banner")

            if not nombre:
                flash("El nombre es obligatorio.", "warning")
                return redirect(url_for("create_course", course_id=course_id))

            banner_filename = course["banner"]

            if banner and banner.filename:
                filename = secure_filename(banner.filename)
                unique = f"{uuid.uuid4().hex}_{filename}"
                banner.save(os.path.join(app.config["UPLOAD_FOLDER"], unique))
                banner_filename = unique

            # Guardar cambios
            cur2 = conn.cursor()
            cur2.execute("""
                UPDATE clases
                SET nombre_clase = %s,
                    descripcion = %s,
                    banner = %s
                WHERE id_clase = %s
            """, (nombre, descripcion, banner_filename, course_id))
            conn.commit()

            flash("Clase actualizada", "success")
            return redirect(url_for("course_detail", course_id=course_id))

        # GET -> cargar formulario con los datos existentes
        return render_template("formClass.html", course=course, editing=True)

    finally:
        conn.close()


@app.route("/course/<int:course_id>")
@login_required()
def course_detail(course_id):
    conn = get_conn()
    try:
        cur = conn.cursor(dictionary=True)

        # 1) Obtener curso
        cur.execute("SELECT * FROM clases WHERE id_clase = %s", (course_id,))
        course = cur.fetchone()
        if not course:
            flash("La clase no existe.", "danger")
            return redirect(url_for("index"))

        # 2) Obtener publicaciones
        cur.execute("""
            SELECT * FROM publicaciones
            WHERE id_clase = %s
            ORDER BY fecha_publicacion DESC
        """, (course_id,))
        publications = cur.fetchall()

        # 3) Obtener de la sidebar (todas las clases)
        courses = CourseModel(conn).list_courses()

        # 4) Obtener nombre del profesor
        cur.execute("""
            SELECT u.nombre, u.apellido
            FROM usuarios u
            JOIN ingresos i ON i.id_usuario = u.id_usuario
            WHERE i.id_clase = %s AND u.posicion = 'P'
            LIMIT 1
        """, (course_id,))
        prof = cur.fetchone()
        instructor_name = f"{prof['nombre']} {prof['apellido']}" if prof else "Profesor no asignado"

        return render_template(
            "classroom.html",
            course=course,
            courses=courses,
            publications=publications,
            instructor_name=instructor_name
        )
    finally:
        conn.close()


if __name__ == "__main__":
    # Usamos index como endpoint principal protegido; ruta raíz redirige al login.
    app.run(debug=True)