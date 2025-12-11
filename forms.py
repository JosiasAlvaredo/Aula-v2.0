from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, TextAreaField, BooleanField, FileField
from wtforms.validators import DataRequired, Email, Length

class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Contraseña", validators=[DataRequired()])


class RegisterForm(FlaskForm):
    nombre = StringField("Nombre", validators=[DataRequired(), Length(max=30)])
    apellido = StringField("Apellido", validators=[DataRequired(), Length(max=30)])
    email = StringField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Contraseña", validators=[DataRequired()])
    posicion = StringField("Posición", validators=[DataRequired()])


class ClassForm(FlaskForm):
    nombre_clase = StringField("Nombre de la clase", validators=[DataRequired()])
    descripcion = TextAreaField("Descripción")
    codigo_ingreso = StringField("Código (opcional)")
    banner = FileField("Banner")


class PublicacionForm(FlaskForm):
    mensaje = TextAreaField("Mensaje", validators=[DataRequired()])
    entregable = BooleanField("Es entregable?")
    fecha_entrega = StringField("Fecha de entrega")
    bloquear_entrega = BooleanField("Bloquear entregas")
    multimedia = FileField("Archivo adjunto")
