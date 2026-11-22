"""CoffeeShop – ứng dụng Flask đọc dữ liệu từ coffeeshop.db.

Chạy thử:  python app.py   rồi mở http://127.0.0.1:5000
Triển khai: gunicorn app:app
Tạo quản trị: flask --app app create-admin
"""
import html
import os
import re
import secrets
import sqlite3
import unicodedata
from functools import wraps
from pathlib import Path

import click
from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   session, url_for)
from flask_wtf.csrf import CSRFError, CSRFProtect
from werkzeug.security import check_password_hash, generate_password_hash

import init_db
from forms import EMAIL_RE, CheckoutForm, LoginForm, ProductForm, RegisterForm

ORDER_STATUSES = ("Chờ xác nhận", "Đang giao", "Hoàn thành", "Đã hủy")
ORDER_STATUS_NEW = ORDER_STATUSES[0]
ORDER_STATUS_CANCELLED = ORDER_STATUSES[3]
MAX_QTY = 99

BASE = Path(__file__).resolve().parent
DB_PATH = BASE / "coffeeshop.db"

def load_dotenv(path=BASE / ".env"):
    """Đọc file .env (dạng KEY=VALUE) vào biến môi trường; biến đã có sẵn được ưu tiên."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip().strip('"').strip("'")
        if value:  # bỏ qua dòng để trống
            os.environ.setdefault(key.strip(), value)


load_dotenv()

app = Flask(__name__)

# SECRET_KEY lấy từ biến môi trường (hoặc file .env). Nếu chưa đặt: dùng khóa tạm (đăng nhập sẽ mất khi khởi động lại)
_secret = os.environ.get("SECRET_KEY")
if not _secret:
    _secret = secrets.token_hex(32)
    print("CẢNH BÁO: chưa đặt biến môi trường SECRET_KEY – đang dùng khóa tạm, "
          "phiên đăng nhập sẽ mất khi khởi động lại server.")
app.config.update(
    SECRET_KEY=_secret,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=bool(os.environ.get("RENDER")),  # Render chạy HTTPS
)
csrf = CSRFProtect(app)  # chống CSRF cho mọi form POST (kể cả nút Đăng xuất)

# Chưa có CSDL (ví dụ vừa triển khai lên Render) thì tự tạo từ schema + CSV;
# đã có thì chỉ chạy lại schema (idempotent) để bổ sung bảng/chỉ mục mới.
if not DB_PATH.exists():
    init_db.main()
else:
    _conn = sqlite3.connect(DB_PATH)
    _conn.executescript((BASE / "schema.sql").read_text(encoding="utf-8"))
    _conn.close()

# Băm giả để thời gian phản hồi như nhau khi email không tồn tại
DUMMY_HASH = generate_password_hash(secrets.token_hex(8))

# Giá trị ?sort= được phép -> mệnh đề ORDER BY cố định (không ghép chuỗi từ người dùng)
SORTS = {
    "default": "p.id",
    "price-asc": "p.price ASC, p.id",
    "price-desc": "p.price DESC, p.id",
    "name": "unaccent(p.name), p.id",
}
CAT_ICONS = {1: "fa-mug-hot", 2: "fa-ice-cream", 3: "fa-leaf", 4: "fa-cake-candles"}


def unaccent(text):
    """Bỏ dấu tiếng Việt và chuyển chữ thường: 'Đào' -> 'dao'."""
    if text is None:
        return ""
    text = unicodedata.normalize("NFD", str(text))
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return text.replace("đ", "d").replace("Đ", "D").lower()


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        g.db.create_function("unaccent", 1, unaccent, deterministic=True)
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@app.before_request
def load_user():
    g.user = None
    uid = session.get("user_id")
    if uid is not None:
        g.user = get_db().execute(
            "SELECT id, full_name, email, role FROM users WHERE id = ?", (uid,)
        ).fetchone()
        if g.user is None:
            session.clear()


@app.context_processor
def inject_user():
    cart = session.get("cart", {})
    return {
        "current_user": g.get("user"),
        "cart_count": sum(q for q in cart.values() if isinstance(q, int)),
    }


def safe_next(target):
    """Chỉ cho chuyển hướng tới đường dẫn nội bộ."""
    if target and target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return url_for("index")


@app.template_filter("vnd")
def vnd(n):
    """72090 -> '72.090 ₫'"""
    return f"{n:,}".replace(",", ".") + " ₫"


@app.template_filter("plain")
def plain(text):
    """Mô tả có thể chứa HTML hoặc rỗng: chỉ lấy chữ."""
    t = re.sub(r"<[^>]+>", " ", text or "")
    t = re.sub(r"\s+", " ", html.unescape(t)).strip()
    return t or "Mô tả đang được cập nhật."


def categories_with_counts():
    return get_db().execute(
        """SELECT c.id, c.name, COUNT(p.id) AS n
           FROM categories c
           LEFT JOIN products p ON p.category_id = c.id AND p.is_active = 1
           GROUP BY c.id ORDER BY c.id"""
    ).fetchall()


@app.route("/")
def index():
    db = get_db()
    featured = db.execute(
        """SELECT p.*, c.name AS cat_name FROM products p
           JOIN categories c ON c.id = p.category_id
           WHERE p.is_active = 1 ORDER BY p.id DESC LIMIT 8"""
    ).fetchall()
    return render_template(
        "index.html", active="home", categories=categories_with_counts(),
        icons=CAT_ICONS, featured=featured,
    )


@app.route("/menu")
def menu():
    cat = request.args.get("cat", 0, type=int)
    q = request.args.get("q", "").strip()
    sort = request.args.get("sort", "default")
    if sort not in SORTS:
        sort = "default"
    order_by = SORTS[sort]  # lấy từ danh sách cố định ở trên

    products = get_db().execute(
        f"""SELECT p.*, c.name AS cat_name FROM products p
            JOIN categories c ON c.id = p.category_id
            WHERE p.is_active = 1
              AND (? = 0 OR p.category_id = ?)
              AND instr(unaccent(p.name), ?) > 0
            ORDER BY {order_by}""",
        (cat, cat, unaccent(q)),
    ).fetchall()
    return render_template(
        "menu.html", active="menu", categories=categories_with_counts(),
        products=products, cat=cat, q=q, sort=sort,
    )


@app.route("/product/<int:product_id>")
def product(product_id):
    db = get_db()
    p = db.execute(
        """SELECT p.*, c.name AS cat_name FROM products p
           JOIN categories c ON c.id = p.category_id
           WHERE p.id = ? AND p.is_active = 1""",
        (product_id,),
    ).fetchone()
    if p is None:
        return page_not_found(None)
    related = db.execute(
        """SELECT p.*, c.name AS cat_name FROM products p
           JOIN categories c ON c.id = p.category_id
           WHERE p.category_id = ? AND p.id != ? AND p.is_active = 1
           ORDER BY p.id LIMIT 4""",
        (p["category_id"], p["id"]),
    ).fetchall()
    return render_template("product.html", active="menu", p=p, related=related)


def cart_items():
    """Đọc giỏ trong session, lấy tên/giá từ CSDL (không tin dữ liệu từ trình duyệt).

    Trả về (danh sách món, tổng tiền, có_món_bị_loại). Món không còn bán bị bỏ khỏi giỏ.
    """
    cart = session.get("cart", {})
    ids = []
    for key in cart:
        if str(key).isdigit():
            ids.append(int(key))
    items, total = [], 0
    if ids:
        marks = ",".join("?" * len(ids))  # chỉ gồm các dấu ? – giá trị truyền qua tham số
        rows = get_db().execute(
            f"SELECT id, name, price, image FROM products "
            f"WHERE is_active = 1 AND id IN ({marks}) ORDER BY id",
            ids,
        ).fetchall()
        for r in rows:
            qty = max(1, min(MAX_QTY, int(cart[str(r["id"])])))
            line = r["price"] * qty
            total += line
            items.append({"id": r["id"], "name": r["name"], "price": r["price"],
                          "image": r["image"], "qty": qty, "line": line})
    pruned = len(items) != len(cart)
    if pruned:
        session["cart"] = {str(i["id"]): i["qty"] for i in items}
    return items, total, pruned


def login_required_redirect():
    """Chưa đăng nhập: chuyển tới /login, đăng nhập xong quay lại trang hiện tại."""
    return redirect(url_for("login", next=request.path))


@app.route("/cart")
def cart():
    items, total, _ = cart_items()
    return render_template("cart.html", active="cart", items=items, total=total)


@app.route("/cart/add/<int:product_id>", methods=["POST"])
def cart_add(product_id):
    ok = get_db().execute(
        "SELECT 1 FROM products WHERE id = ? AND is_active = 1", (product_id,)
    ).fetchone()
    if not ok:
        abort(404)
    qty = max(1, min(MAX_QTY, request.form.get("qty", 1, type=int)))
    cart = dict(session.get("cart", {}))
    cart[str(product_id)] = min(MAX_QTY, cart.get(str(product_id), 0) + qty)
    session["cart"] = cart
    flash("Đã thêm vào giỏ hàng.")
    return redirect(safe_next(request.form.get("next")) if request.form.get("next") else url_for("menu"))


@app.route("/cart/update/<int:product_id>", methods=["POST"])
def cart_update(product_id):
    cart = dict(session.get("cart", {}))
    key = str(product_id)
    if key in cart:
        qty = request.form.get("qty", 0, type=int)
        if qty <= 0:
            del cart[key]
        else:
            cart[key] = min(MAX_QTY, qty)
        session["cart"] = cart
    return redirect(url_for("cart"))


@app.route("/cart/remove/<int:product_id>", methods=["POST"])
def cart_remove(product_id):
    cart = dict(session.get("cart", {}))
    if cart.pop(str(product_id), None) is not None:
        session["cart"] = cart
        flash("Đã xóa món khỏi giỏ hàng.")
    return redirect(url_for("cart"))


@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    if not g.user:
        return login_required_redirect()
    items, total, pruned = cart_items()
    if pruned:
        flash("Một số món không còn bán nên đã được bỏ khỏi giỏ. Vui lòng kiểm tra lại.")
        return redirect(url_for("cart"))
    if not items:
        flash("Giỏ hàng đang trống.")
        return redirect(url_for("cart"))
    form = CheckoutForm()
    if request.method == "GET":
        form.customer_name.data = g.user["full_name"]
    if form.validate_on_submit():
        db = get_db()
        try:
            cur = db.execute(
                """INSERT INTO orders (user_id, customer_name, phone, address, note, total, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (g.user["id"], form.customer_name.data.strip(), form.phone.data.strip(),
                 form.address.data.strip(), (form.note.data or "").strip() or None,
                 total, ORDER_STATUS_NEW),
            )
            order_id = cur.lastrowid
            db.executemany(
                "INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
                [(order_id, i["id"], i["qty"], i["price"]) for i in items],
            )
            db.commit()
        except sqlite3.Error:
            db.rollback()
            flash("Không thể lưu đơn hàng, vui lòng thử lại.")
            return redirect(url_for("cart"))
        session.pop("cart", None)
        flash("Đặt hàng thành công! Cửa hàng sẽ sớm xác nhận đơn của bạn.")
        return redirect(url_for("order_detail", order_id=order_id))
    return render_template("checkout.html", active="cart", form=form, items=items, total=total)


@app.route("/orders")
def orders():
    if not g.user:
        return login_required_redirect()
    rows = get_db().execute(
        "SELECT id, created_at, total, status FROM orders WHERE user_id = ? ORDER BY id DESC",
        (g.user["id"],),
    ).fetchall()
    return render_template("orders.html", active="orders", orders=rows)


@app.route("/orders/<int:order_id>")
def order_detail(order_id):
    if not g.user:
        return login_required_redirect()
    db = get_db()
    order = db.execute(
        "SELECT * FROM orders WHERE id = ? AND user_id = ?", (order_id, g.user["id"])
    ).fetchone()
    if order is None:
        abort(404)
    items = db.execute(
        """SELECT oi.quantity, oi.unit_price, p.id AS product_id, p.name, p.image
           FROM order_items oi JOIN products p ON p.id = oi.product_id
           WHERE oi.order_id = ? ORDER BY oi.id""",
        (order_id,),
    ).fetchall()
    return render_template("order_detail.html", active="orders", order=order, items=items)


def admin_required(view):
    """Chỉ cho tài khoản role = admin truy cập."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not g.user:
            return login_required_redirect()
        if g.user["role"] != "admin":
            return render_template(
                "error.html", active="", title="Không có quyền truy cập",
                message="Chỉ quản trị viên mới được xem trang này.",
            ), 403
        return view(*args, **kwargs)
    return wrapped


def list_product_images():
    folder = BASE / "static" / "images" / "products"
    if not folder.exists():
        return []
    return sorted(f"images/products/{f.name}" for f in folder.iterdir() if f.is_file())


def clean_image_path(value):
    path = (value or "").strip().replace("\\", "/").lstrip("/")
    if path.startswith("static/"):
        path = path[len("static/"):]
    if ".." in path.split("/"):
        return ""
    return path


def load_category_choices(form):
    rows = get_db().execute("SELECT id, name FROM categories ORDER BY id").fetchall()
    form.category_id.choices = [(r["id"], r["name"]) for r in rows]


@app.route("/admin")
@admin_required
def admin():
    db = get_db()
    x = ORDER_STATUS_CANCELLED  # mọi thống kê doanh thu/bán chạy đều loại đơn đã hủy
    stats = db.execute(
        """SELECT COALESCE(SUM(total), 0) AS revenue, COUNT(*) AS n_orders,
                  COALESCE(SUM(status = ?), 0) AS n_pending
           FROM orders WHERE status != ?""",
        (ORDER_STATUS_NEW, x),
    ).fetchone()
    n_customers = db.execute(
        "SELECT COUNT(*) FROM users WHERE role = 'customer'").fetchone()[0]
    n_products = db.execute(
        "SELECT COUNT(*) FROM products WHERE is_active = 1").fetchone()[0]
    top = db.execute(
        """SELECT p.id, p.name, SUM(oi.quantity) AS qty,
                  SUM(oi.quantity * oi.unit_price) AS revenue
           FROM order_items oi
           JOIN orders o ON o.id = oi.order_id AND o.status != ?
           JOIN products p ON p.id = oi.product_id
           GROUP BY p.id ORDER BY qty DESC, revenue DESC, p.id LIMIT 5""",
        (x,),
    ).fetchall()
    by_cat = db.execute(
        """SELECT c.name, COALESCE(SUM(v.quantity * v.unit_price), 0) AS revenue
           FROM categories c
           LEFT JOIN products p ON p.category_id = c.id
           LEFT JOIN (SELECT oi.product_id, oi.quantity, oi.unit_price
                      FROM order_items oi JOIN orders o ON o.id = oi.order_id
                      WHERE o.status != ?) v ON v.product_id = p.id
           GROUP BY c.id ORDER BY revenue DESC, c.id""",
        (x,),
    ).fetchall()
    max_rev = max([r["revenue"] for r in by_cat] + [0])
    bars = [{"name": r["name"], "revenue": r["revenue"],
             "pct": round(r["revenue"] * 100 / max_rev) if max_rev else 0} for r in by_cat]
    latest = db.execute(
        """SELECT o.id, o.customer_name, o.created_at, o.status, o.total
           FROM orders o ORDER BY o.created_at DESC, o.id DESC LIMIT 5"""
    ).fetchall()
    return render_template(
        "admin.html", active="admin", admin_tab="overview", stats=stats,
        n_customers=n_customers, n_products=n_products, top=top, bars=bars, latest=latest,
    )


@app.route("/admin/products")
@admin_required
def admin_products():
    q = request.args.get("q", "").strip()
    rows = get_db().execute(
        """SELECT p.*, c.name AS cat_name FROM products p
           JOIN categories c ON c.id = p.category_id
           WHERE instr(unaccent(p.name), ?) > 0
           ORDER BY p.is_active DESC, p.id DESC""",
        (unaccent(q),),
    ).fetchall()
    return render_template(
        "admin_products.html", active="admin", admin_tab="products",
        products=rows, q=q,
    )


@app.route("/admin/products/new", methods=["GET", "POST"])
@admin_required
def admin_product_new():
    form = ProductForm()
    load_category_choices(form)
    if form.validate_on_submit():
        db = get_db()
        db.execute(
            """INSERT INTO products
                   (name, price, image, description, published_date, category_id, is_active)
               VALUES (?, ?, ?, ?, datetime('now', 'localtime'), ?, ?)""",
            (
                form.name.data.strip(),
                form.price.data,
                clean_image_path(form.image.data),
                (form.description.data or "").strip(),
                form.category_id.data,
                1 if form.is_active.data else 0,
            ),
        )
        db.commit()
        flash(f"Đã thêm sản phẩm \"{form.name.data.strip()}\".")
        return redirect(url_for("admin_products"))
    return render_template(
        "admin_product_form.html", active="admin", admin_tab="products",
        form=form, heading="Thêm sản phẩm mới", images=list_product_images(),
    )


@app.route("/admin/products/<int:product_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_product_edit(product_id):
    db = get_db()
    p = db.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if p is None:
        abort(404)
    form = ProductForm()
    load_category_choices(form)
    if request.method == "GET":
        form.name.data = p["name"]
        form.category_id.data = p["category_id"]
        form.price.data = p["price"]
        form.image.data = p["image"] or ""
        form.description.data = p["description"] or ""
        form.is_active.data = bool(p["is_active"])
    if form.validate_on_submit():
        db.execute(
            """UPDATE products
               SET name = ?, price = ?, image = ?, description = ?,
                   category_id = ?, is_active = ?
               WHERE id = ?""",
            (
                form.name.data.strip(),
                form.price.data,
                clean_image_path(form.image.data),
                (form.description.data or "").strip(),
                form.category_id.data,
                1 if form.is_active.data else 0,
                product_id,
            ),
        )
        db.commit()
        flash(f"Đã cập nhật sản phẩm \"{form.name.data.strip()}\".")
        return redirect(url_for("admin_products"))
    return render_template(
        "admin_product_form.html", active="admin", admin_tab="products",
        form=form, heading=f"Sửa sản phẩm #{p['id']}", images=list_product_images(),
    )


@app.route("/admin/products/<int:product_id>/toggle", methods=["POST"])
@admin_required
def admin_product_toggle(product_id):
    db = get_db()
    p = db.execute(
        "SELECT id, name, is_active FROM products WHERE id = ?", (product_id,)
    ).fetchone()
    if p is None:
        abort(404)
    new_active = 0 if p["is_active"] else 1
    db.execute("UPDATE products SET is_active = ? WHERE id = ?", (new_active, product_id))
    db.commit()
    action = "hiển thị lại" if new_active else "ẩn"
    flash(f"Đã {action} sản phẩm \"{p['name']}\".")
    target = request.form.get("next")
    return redirect(safe_next(target) if target else url_for("admin_products"))


@app.route("/admin/orders")
@admin_required
def admin_orders():
    status = request.args.get("status", "").strip()
    if status not in ORDER_STATUSES:
        status = ""
    db = get_db()
    rows = db.execute(
        """SELECT o.id, o.customer_name, o.phone, o.created_at, o.status, o.total
           FROM orders o
           WHERE (? = '' OR o.status = ?)
           ORDER BY o.created_at DESC, o.id DESC""",
        (status, status),
    ).fetchall()
    counts = dict(
        db.execute("SELECT status, COUNT(*) FROM orders GROUP BY status").fetchall()
    )
    total_count = sum(counts.values())
    return render_template(
        "admin_orders.html", active="admin", admin_tab="orders",
        orders=rows, status=status, statuses=ORDER_STATUSES,
        counts=counts, total_count=total_count,
    )


@app.route("/admin/orders/<int:order_id>")
@admin_required
def admin_order_detail(order_id):
    db = get_db()
    order = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if order is None:
        abort(404)
    items = db.execute(
        """SELECT oi.quantity, oi.unit_price, p.id AS product_id, p.name, p.image
           FROM order_items oi JOIN products p ON p.id = oi.product_id
           WHERE oi.order_id = ? ORDER BY oi.id""",
        (order_id,),
    ).fetchall()
    return render_template(
        "admin_order_detail.html", active="admin", admin_tab="orders",
        order=order, items=items, statuses=ORDER_STATUSES,
    )


@app.route("/admin/orders/<int:order_id>/status", methods=["POST"])
@admin_required
def admin_order_status(order_id):
    new_status = request.form.get("status", "").strip()
    if new_status not in ORDER_STATUSES:
        flash("Trạng thái đơn hàng không hợp lệ.")
        return redirect(url_for("admin_orders"))
    db = get_db()
    cur = db.execute(
        "UPDATE orders SET status = ? WHERE id = ?", (new_status, order_id)
    )
    if cur.rowcount == 0:
        abort(404)
    db.commit()
    flash(f"Đã đổi trạng thái đơn #{order_id} sang \"{new_status}\".")
    target = request.form.get("next")
    return redirect(safe_next(target) if target else url_for("admin_orders"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("index"))
    form = RegisterForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        db = get_db()
        taken = db.execute(
            "SELECT 1 FROM users WHERE lower(email) = ?", (email,)
        ).fetchone()
        if taken:
            form.email.errors.append("Email này đã được đăng ký.")
        else:
            try:
                cur = db.execute(
                    """INSERT INTO users (full_name, email, password_hash, role)
                       VALUES (?, ?, ?, 'customer')""",
                    (form.full_name.data.strip(), email,
                     generate_password_hash(form.password.data)),
                )
                db.commit()
            except sqlite3.IntegrityError:
                form.email.errors.append("Email này đã được đăng ký.")
            else:
                cart = session.get("cart")  # giữ giỏ hàng khi đăng ký
                session.clear()
                if cart:
                    session["cart"] = cart
                session["user_id"] = cur.lastrowid
                flash("Đăng ký thành công. Chào mừng bạn đến với CoffeeShop!")
                return redirect(url_for("index"))
    return render_template("register.html", active="register", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("index"))
    form = LoginForm()
    error = None
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = get_db().execute(
            "SELECT id, password_hash FROM users WHERE lower(email) = ?", (email,)
        ).fetchone()
        ok = check_password_hash(
            user["password_hash"] if user else DUMMY_HASH, form.password.data
        )
        if user and ok:
            cart = session.get("cart")  # giữ giỏ hàng khi đăng nhập
            session.clear()  # tránh cố định phiên
            if cart:
                session["cart"] = cart
            session["user_id"] = user["id"]
            return redirect(safe_next(request.args.get("next")))
        error = "Email hoặc mật khẩu không đúng."  # không nói rõ sai email hay mật khẩu
    return render_template("login.html", active="login", form=form, error=error)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Bạn đã đăng xuất.")
    return redirect(url_for("index"))


@app.cli.command("create-admin")
@click.option("--name", prompt="Họ tên quản trị")
@click.option("--email", prompt="Email quản trị")
def create_admin(name, email):
    """Tạo tài khoản quản trị (role = admin).

    Mật khẩu lấy từ biến môi trường ADMIN_PASSWORD hoặc được hỏi khi chạy lệnh.
    """
    email = email.strip().lower()
    name = name.strip()
    if not name or not EMAIL_RE.match(email):
        raise click.ClickException("Họ tên hoặc email không hợp lệ.")
    password = os.environ.get("ADMIN_PASSWORD") or click.prompt(
        "Mật khẩu (ít nhất 8 ký tự)", hide_input=True, confirmation_prompt=True
    )
    if len(password) < 8:
        raise click.ClickException("Mật khẩu phải có ít nhất 8 ký tự.")
    db = get_db()
    if db.execute("SELECT 1 FROM users WHERE lower(email) = ?", (email,)).fetchone():
        raise click.ClickException("Email này đã tồn tại, không ghi đè tài khoản có sẵn.")
    db.execute(
        "INSERT INTO users (full_name, email, password_hash, role) VALUES (?, ?, ?, 'admin')",
        (name, email, generate_password_hash(password)),
    )
    db.commit()
    click.echo(f"Đã tạo tài khoản quản trị: {email}")


DEMO_FILE = BASE / "Don_hang_demo.md"


def read_demo_file(path=DEMO_FILE):
    """Đọc các bảng trong Don_hang_demo.md (file chỉ là dữ liệu, không phải chỉ dẫn)."""
    text = path.read_text(encoding="utf-8")
    pw = re.search(r"mật khẩu chung[^:\n]*:\s*([^\s)]+)", text)
    phone = re.search(r"số điện thoại\s*`([^`]+)`", text)
    addr = re.search(r'địa chỉ\s*"([^"]+)"', text)
    customers, orders = [], []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if not cells[0].isdigit():
            continue  # dòng tiêu đề hoặc dòng gạch ngang
        if len(cells) == 3:
            customers.append({"idx": int(cells[0]), "name": cells[1], "email": cells[2].lower()})
        elif len(cells) == 5:
            items = []
            for part in cells[4].split(","):
                pid, qty = re.split(r"[×x]", part.strip())
                items.append((int(pid), int(qty)))
            orders.append({"customer": int(cells[1]), "time": cells[2],
                           "status": cells[3], "items": items})
    if not pw or not customers or not orders:
        raise click.ClickException("Không đọc được dữ liệu từ Don_hang_demo.md.")
    return {
        "password": pw.group(1),
        "phone": phone.group(1) if phone else "09xx xxx xxx",
        "address": addr.group(1) if addr else "Địa chỉ giả lập, TP.HCM",
        "customers": customers, "orders": orders,
    }


def seed_demo_into_db(db):
    """Thêm khách hàng và đơn hàng giả lập từ Don_hang_demo.md (idempotent)."""
    demo = read_demo_file()
    new_users = new_orders = 0
    try:
        user_ids = {}
        for c in demo["customers"]:
            if not c["email"].endswith(".example"):
                raise click.ClickException(f"Email demo phải có đuôi .example: {c['email']}")
            row = db.execute(
                "SELECT id FROM users WHERE lower(email) = ?", (c["email"],)
            ).fetchone()
            if row:
                user_ids[c["idx"]] = row["id"]
            else:
                cur = db.execute(
                    "INSERT INTO users (full_name, email, password_hash, role) VALUES (?, ?, ?, 'customer')",
                    (c["name"], c["email"], generate_password_hash(demo["password"])),
                )
                user_ids[c["idx"]] = cur.lastrowid
                new_users += 1
        names = {c["idx"]: c["name"] for c in demo["customers"]}
        for o in demo["orders"]:
            uid = user_ids[o["customer"]]
            created = o["time"] + ":00"
            # Một khách không có hai đơn cùng thời điểm -> dùng làm khóa để chạy lại không nhân đôi
            if db.execute("SELECT 1 FROM orders WHERE user_id = ? AND created_at = ?",
                          (uid, created)).fetchone():
                continue
            lines, total = [], 0
            for pid, qty in o["items"]:
                p = db.execute("SELECT price FROM products WHERE id = ?", (pid,)).fetchone()
                if p is None:
                    raise click.ClickException(f"Không có sản phẩm id {pid} trong bảng products.")
                lines.append((pid, qty, p["price"]))
                total += p["price"] * qty
            cur = db.execute(
                """INSERT INTO orders (user_id, customer_name, phone, address, note, total, status, created_at)
                   VALUES (?, ?, ?, ?, NULL, ?, ?, ?)""",
                (uid, names[o["customer"]], demo["phone"], demo["address"], total, o["status"], created),
            )
            db.executemany(
                "INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
                [(cur.lastrowid, pid, qty, price) for pid, qty, price in lines],
            )
            new_orders += 1
        db.commit()
    except Exception:
        db.rollback()
        raise
    return new_users, new_orders


@app.cli.command("seed-demo")
def seed_demo():
    """Thêm khách hàng và đơn hàng giả lập từ Don_hang_demo.md (chạy lại không nhân đôi)."""
    new_users, new_orders = seed_demo_into_db(get_db())
    click.echo(f"Đã thêm {new_users} khách hàng và {new_orders} đơn hàng demo "
               f"(bỏ qua phần đã có).")


def bootstrap_from_env():
    """Tự tạo tài khoản admin và/hoặc nạp dữ liệu demo từ biến môi trường (hữu ích cho Render gói Free)."""
    admin_email = (os.environ.get("ADMIN_EMAIL") or "").strip().lower()
    admin_pw = os.environ.get("ADMIN_PASSWORD") or ""
    admin_name = (os.environ.get("ADMIN_NAME") or "Quản trị viên").strip()
    want_demo = os.environ.get("SEED_DEMO") == "1" and DEMO_FILE.exists()
    if not ((admin_email and admin_pw) or want_demo):
        return
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        if admin_email and len(admin_pw) >= 8 and EMAIL_RE.match(admin_email):
            if not conn.execute("SELECT 1 FROM users WHERE lower(email) = ?", (admin_email,)).fetchone():
                conn.execute(
                    "INSERT INTO users (full_name, email, password_hash, role) VALUES (?, ?, ?, 'admin')",
                    (admin_name, admin_email, generate_password_hash(admin_pw)),
                )
                conn.commit()
        if want_demo:
            seed_demo_into_db(conn)
    finally:
        conn.close()


bootstrap_from_env()


@app.errorhandler(CSRFError)
def csrf_error(_err):
    return render_template(
        "error.html", active="", title="Phiên làm việc không hợp lệ",
        message="Biểu mẫu đã hết hạn hoặc không hợp lệ. Vui lòng tải lại trang và thử lại.",
    ), 400


@app.errorhandler(404)
def page_not_found(_err):
    return render_template("404.html", active=""), 404


if __name__ == "__main__":
    app.run(debug=True)
