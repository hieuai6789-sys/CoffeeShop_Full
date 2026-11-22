"""Biểu mẫu đăng ký / đăng nhập (Flask-WTF, có CSRF tự động)."""
import re

from flask_wtf import FlaskForm
from wtforms import (BooleanField, IntegerField, PasswordField, SelectField,
                     StringField, TextAreaField)
from wtforms.validators import (DataRequired, EqualTo, InputRequired, Length,
                                NumberRange, Optional, Regexp)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
EMAIL_CHECK = Regexp(EMAIL_RE, message="Email không hợp lệ.")


class RegisterForm(FlaskForm):
    full_name = StringField("Họ và tên", validators=[
        DataRequired("Vui lòng nhập họ tên."),
        Length(max=100, message="Họ tên tối đa 100 ký tự."),
    ])
    email = StringField("Email", validators=[
        DataRequired("Vui lòng nhập email."),
        Length(max=254, message="Email quá dài."),
        EMAIL_CHECK,
    ])
    password = PasswordField("Mật khẩu", validators=[
        DataRequired("Vui lòng nhập mật khẩu."),
        Length(min=8, max=128, message="Mật khẩu phải có từ 8 đến 128 ký tự."),
    ])
    confirm = PasswordField("Nhập lại mật khẩu", validators=[
        DataRequired("Vui lòng nhập lại mật khẩu."),
        EqualTo("password", message="Mật khẩu nhập lại không khớp."),
    ])


class CheckoutForm(FlaskForm):
    customer_name = StringField("Người nhận", validators=[
        DataRequired("Vui lòng nhập tên người nhận."),
        Length(max=100, message="Tên tối đa 100 ký tự."),
    ])
    phone = StringField("Số điện thoại", validators=[
        DataRequired("Vui lòng nhập số điện thoại."),
        Regexp(r"^0\d{9}$", message="Số điện thoại phải gồm 10 chữ số và bắt đầu bằng 0."),
    ])
    address = StringField("Địa chỉ giao hàng", validators=[
        DataRequired("Vui lòng nhập địa chỉ."),
        Length(max=255, message="Địa chỉ tối đa 255 ký tự."),
    ])
    note = TextAreaField("Ghi chú", validators=[
        Optional(), Length(max=500, message="Ghi chú tối đa 500 ký tự."),
    ])


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired("Vui lòng nhập email.")])
    password = PasswordField("Mật khẩu", validators=[DataRequired("Vui lòng nhập mật khẩu.")])


class ProductForm(FlaskForm):
    name = StringField("Tên sản phẩm", validators=[
        DataRequired("Vui lòng nhập tên sản phẩm."),
        Length(max=150, message="Tên sản phẩm tối đa 150 ký tự."),
    ])
    category_id = SelectField("Danh mục", coerce=int, validators=[
        InputRequired("Vui lòng chọn danh mục."),
    ])
    price = IntegerField("Giá bán (đồng)", validators=[
        InputRequired("Vui lòng nhập giá là số nguyên."),
        NumberRange(min=0, max=100_000_000, message="Giá phải từ 0 đến 100.000.000 đồng."),
    ])
    image = StringField("Đường dẫn ảnh (trong thư mục static/)", validators=[
        Optional(), Length(max=255, message="Đường dẫn ảnh tối đa 255 ký tự."),
    ])
    description = TextAreaField("Mô tả", validators=[
        Optional(), Length(max=2000, message="Mô tả tối đa 2000 ký tự."),
    ])
    is_active = BooleanField("Đang bán (hiển thị trên thực đơn)", default=True)
