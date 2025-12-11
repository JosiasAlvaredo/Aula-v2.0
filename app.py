from flask import Flask, render_template, redirect, url_for, request, session, flash
from forms import LoginForm, RegisterForm, ClassForm, PublicacionForm
from models import UserModel, ClassModel, PublicacionModel

app = Flask(__name__)
app.config.from_object("config.Config")

def login_required(role=None):
    def decorator(f):
        def wrapper(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))

            if role:
                user_role = session.get("posicion")
                if user_role != role and user_role != "A":
                    flash("No tenés permisos.", "danger")
                    return redirect(url_for("index"))

            return f(*args, **kwargs)
        wrapper.__name__ = f.__name__
        return wrapper
    return decorator


@app.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()

    if form.validate_on_submit():
        email = form.email.data.strip()
        password = form.password.data.strip()

        user = UserModel.verify_user(email, password)

        if not user:
            flash("Usuario o contraseña incorrectos", "danger")
            return redirect(url_for("login"))

        session["user_id"] = user["id_usuario"]
        session["username"] = f"{user['nombre']} {user['apellido']}"
        session["posicion"] = user["posicion"]

        return redirect(url_for("index"))

    return render_template("login.html", form=form)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/register", endpoint="formUser", methods=["GET", "POST"])
def register():
    form = RegisterForm()

    if form.validate_on_submit():
        data = {
            "nombre": form.nombre.data,
            "apellido": form.apellido.data,
            "email": form.email.data,
            "password": form.password.data,
            "posicion": form.posicion.data,
        }

        UserModel.create_user(data)
        flash("Cuenta creada. Ya podés iniciar sesión.", "success")
        return redirect(url_for("login"))

    return render_template("formUser.html", form=form)


@app.route("/")
@login_required()
def index():
    user_role = session.get("posicion")
    
    if user_role == "A":
        cursos = ClassModel.list_all_courses() 
    elif user_role == "P":
        cursos = ClassModel.list_professor_courses(session["user_id"])  
    else:
        cursos = ClassModel.list_user_courses(session["user_id"])
    
    return render_template("index.html", courses=cursos)



@app.route("/class/create", endpoint="formClass", methods=["GET", "POST"])
@login_required(role="P")
def create_class():
    form = ClassForm()

    if form.validate_on_submit():
        data = {
            "nombre": form.nombre_clase.data,
            "descripcion": form.descripcion.data,
            "codigo_ingreso": form.codigo_ingreso.data,
        }

        class_id, codigo = ClassModel.create_class(
            data,
            banner_file=form.banner.data,
            profesor_id=session["user_id"]
        )

        flash(f"Clase creada. Código: {codigo}", "success")
        return redirect(url_for("classroom", course_id=class_id))

    return render_template("formClass.html", form=form)


@app.route("/course/<int:course_id>")
@login_required()
def classroom(course_id):
    clase = ClassModel.get_class(course_id)
    traer_todo = ClassModel.list_all_courses()
    if not clase:
        flash("La clase no existe", "danger")
        return redirect(url_for("index"))

    publicaciones = PublicacionModel.list(course_id)

    return render_template("classroom.html", course=clase, publicaciones=publicaciones, courses=traer_todo)


@app.route("/course/<int:course_id>/publish", methods=["GET", "POST"])
@login_required()
def publish(course_id):
    form = PublicacionForm()

    if form.validate_on_submit():
        data = {
            "id_clase": course_id,
            "id_creador": session["user_id"],
            "mensaje": form.mensaje.data,
            "entregable": int(form.entregable.data),
            "fecha_entrega": form.fecha_entrega.data or None,
            "bloquear_entrega": int(form.bloquear_entrega.data),
        }

        PublicacionModel.create(data, file=form.multimedia.data)
        flash("Publicación subida.", "success")
        return redirect(url_for("classroom", course_id=course_id))

    return render_template("formPublic.html", form=form)


@app.route("/join_course", methods=["POST"])
@login_required()
def join_course():
    course_code = request.form.get("course_code")
    user_id = session.get("user_id")

    if not course_code:
        flash("Debes proporcionar un código de curso", "danger")
        return redirect(url_for("index"))

    curso = ClassModel.get_by_code(course_code)
    if not curso:
        flash("Código de curso inválido", "danger")
        return redirect(url_for("index"))

    if ClassModel.is_user_in_course(user_id, curso["id_clase"]):
        flash("Ya estás inscrito en este curso", "warning")
        return redirect(url_for("index"))

    ClassModel.add_user_to_course(user_id, curso["id_clase"])
    flash(f"Te uniste al curso {curso['nombre']}", "success")
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)