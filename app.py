import os, sqlite3, random
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret-key-before-deploying")
DB_PATH = os.path.join(BASE_DIR, "ecom_tycoon.db")

LESSONS = [
 ("Tổng quan thương mại điện tử","Hiểu cách hoạt động của hoạt động mua bán hàng hóa, dịch vụ trên môi trường số.",
  ["Thương mại điện tử chỉ là quảng cáo trên mạng","Là hoạt động mua bán và trao đổi thông tin qua phương tiện điện tử","Chỉ áp dụng cho doanh nghiệp lớn"],1),
 ("Các mô hình B2B, B2C, C2C","Phân biệt các mô hình giao dịch phổ biến trong thương mại điện tử.",
  ["B2B là doanh nghiệp bán cho doanh nghiệp","B2C là cá nhân bán cho doanh nghiệp","C2C là nhà nước bán cho doanh nghiệp"],0),
 ("Nghiên cứu thị trường và khách hàng","Xác định nhu cầu, chân dung khách hàng và đối thủ trước khi chọn sản phẩm.",
  ["Chỉ cần chọn sản phẩm mình thích","Tìm hiểu nhu cầu, đối thủ và khả năng chi trả","Đặt giá cao nhất thị trường"],1),
 ("Tìm kiếm và lựa chọn sản phẩm","Đánh giá nhu cầu, nguồn cung, biên lợi nhuận và mức độ cạnh tranh.",
  ["Chọn sản phẩm có nhu cầu và lợi nhuận hợp lý","Chọn sản phẩm bất kỳ","Chỉ quan tâm giá nhập"],0),
 ("Đăng sản phẩm lên sàn","Tối ưu tiêu đề, hình ảnh, mô tả, giá và tồn kho.",
  ["Tiêu đề càng ngắn càng tốt trong mọi trường hợp","Mô tả không ảnh hưởng quyết định mua","Thông tin rõ ràng, hình ảnh phù hợp và giá minh bạch"],2),
 ("Marketing và quảng cáo trực tuyến","Hiểu mục tiêu chiến dịch, ngân sách và hiệu quả chuyển đổi.",
  ["Chi quảng cáo càng nhiều chắc chắn càng lời","Theo dõi chi phí, lượt nhấp và chuyển đổi","Không cần xác định khách hàng"],1),
 ("Quản lý đơn hàng và chăm sóc khách hàng","Xử lý đơn chính xác, phản hồi nhanh và giải quyết khiếu nại.",
  ["Bỏ qua đánh giá tiêu cực","Xác nhận, đóng gói, giao hàng và hỗ trợ khách","Hủy đơn khi khách hỏi"],1),
 ("Quản lý cửa hàng và nhân sự","Theo dõi tồn kho, doanh thu, chi phí và phân công công việc.",
  ["Chỉ cần nhìn doanh thu","Không cần quản lý tồn kho","Theo dõi đồng thời doanh thu, chi phí, tồn kho và hiệu suất"],2)
]

PRODUCTS = [
 ("Bình nước giữ nhiệt","Đồ gia dụng",85000,159000,35),
 ("Tai nghe Bluetooth","Điện tử",180000,299000,24),
 ("Túi tote canvas","Thời trang",45000,99000,50),
 ("Đèn bàn LED","Đồ gia dụng",110000,189000,20),
 ("Áo thun basic","Thời trang",70000,139000,40),
 ("Giá đỡ điện thoại","Phụ kiện",30000,79000,60),
]

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(_):
    conn = g.pop("db", None)
    if conn: conn.close()

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users(
      id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
      password TEXT NOT NULL, display_name TEXT NOT NULL, exp INTEGER DEFAULT 0,
      coins INTEGER DEFAULT 500000, completed_lessons TEXT DEFAULT '',
      shop_name TEXT DEFAULT 'Cửa hàng của tôi', shop_desc TEXT DEFAULT 'Chào mừng bạn đến với cửa hàng!',
      created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS products(
      id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
      name TEXT NOT NULL, category TEXT, cost INTEGER NOT NULL, price INTEGER NOT NULL,
      stock INTEGER NOT NULL, description TEXT, status TEXT DEFAULT 'Nháp',
      views INTEGER DEFAULT 0, sales INTEGER DEFAULT 0,
      FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS orders(
      id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
      product_id INTEGER NOT NULL, quantity INTEGER NOT NULL, total INTEGER NOT NULL,
      status TEXT DEFAULT 'Chờ xác nhận', created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS staff(
      id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
      name TEXT NOT NULL, role TEXT NOT NULL, salary INTEGER NOT NULL, skill INTEGER DEFAULT 60
    );
    """)
    conn.commit()
    conn.close() 

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Bạn cần đăng nhập để tiếp tục.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def current_user():
    if session.get("user_id"):
        return db().execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()
    return None

@app.context_processor
def inject_user():
    return {"current_user": current_user()}

@app.route("/")
def home():
    if session.get("user_id"): return redirect(url_for("dashboard"))
    return render_template("home.html")

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username","").strip().lower()
        name = request.form.get("display_name","").strip()
        password = request.form.get("password","")
        if len(username) < 4 or len(password) < 8 or not name:
            flash("Tên đăng nhập cần ít nhất 4 ký tự, mật khẩu ít nhất 8 ký tự và phải có họ tên.", "danger")
        else:
            try:
                db().execute("INSERT INTO users(username,password,display_name) VALUES(?,?,?)",
                    (username, generate_password_hash(password), name))
                db().commit()
                user = db().execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
                session["user_id"] = user["id"]
                flash("Tạo tài khoản thành công. Chào mừng bạn đến ECOM TYCOON!", "success")
                return redirect(url_for("dashboard"))
            except sqlite3.IntegrityError:
                flash("Tên đăng nhập đã tồn tại.", "danger")
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        user = db().execute("SELECT * FROM users WHERE username=?", (request.form.get("username","").strip().lower(),)).fetchone()
        if user and check_password_hash(user["password"], request.form.get("password","")):
            session.clear(); session["user_id"] = user["id"]
            return redirect(url_for("dashboard"))
        flash("Tên đăng nhập hoặc mật khẩu không chính xác.", "danger")
    return render_template("auth.html", mode="login")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/dashboard")
@login_required
def dashboard():
    u = current_user()
    products = db().execute("SELECT COUNT(*) n FROM products WHERE user_id=? AND status='Đang bán'",(u["id"],)).fetchone()["n"]
    sales = db().execute("SELECT COALESCE(SUM(total),0) n FROM orders WHERE user_id=?",(u["id"],)).fetchone()["n"]
    completed = [x for x in u["completed_lessons"].split(",") if x]
    level = min(7, 1 + u["exp"]//100)
    next_exp = level*100
    recent = db().execute("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 5",(u["id"],)).fetchall()
    return render_template("dashboard.html",u=u,products=products,sales=sales,completed=len(completed),level=level,next_exp=next_exp,recent=recent)

@app.route("/academy")
@login_required
def academy():
    u=current_user()
    done=[int(x) for x in u["completed_lessons"].split(",") if x]
    return render_template("academy.html",lessons=LESSONS,done=done)

@app.route("/lesson/<int:lesson_id>", methods=["GET","POST"])
@login_required
def lesson(lesson_id):
    if lesson_id < 1 or lesson_id > len(LESSONS): return redirect(url_for("academy"))
    title,content,choices,answer=LESSONS[lesson_id-1]
    if request.method=="POST":
        u=current_user()
        done=[x for x in u["completed_lessons"].split(",") if x]
        if int(request.form.get("answer",-1)) == answer:
            if str(lesson_id) not in done:
                done.append(str(lesson_id))
                db().execute("UPDATE users SET exp=exp+50, coins=coins+20000, completed_lessons=? WHERE id=?",
                    (",".join(done),u["id"]))
                db().commit()
            flash("Chính xác! Bạn nhận 50 EXP và 20.000 Coin mô phỏng.", "success")
            return redirect(url_for("academy"))
        flash("Chưa chính xác. Hãy đọc lại nội dung và thử lại nhé.", "danger")
    return render_template("lesson.html",lesson_id=lesson_id,title=title,content=content,choices=choices)

@app.route("/market")
@login_required
def market():
    return render_template("market.html",products=PRODUCTS)

@app.route("/market/add/<int:index>", methods=["POST"])
@login_required
def add_product(index):
    if index < 0 or index >= len(PRODUCTS): return redirect(url_for("market"))
    name,cat,cost,price,stock=PRODUCTS[index]
    u=current_user()
    db().execute("INSERT INTO products(user_id,name,category,cost,price,stock,description) VALUES(?,?,?,?,?,?,?)",
        (u["id"],name,cat,cost,price,stock,"Sản phẩm mô phỏng. Hãy bổ sung nội dung hấp dẫn cho khách hàng."))
    db().commit()
    flash("Đã đưa sản phẩm vào kho cửa hàng. Hãy chỉnh sửa và đăng bán.", "success")
    return redirect(url_for("store"))

@app.route("/store", methods=["GET","POST"])
@login_required
def store():
    u=current_user()
    if request.method=="POST":
        db().execute("UPDATE users SET shop_name=?, shop_desc=? WHERE id=?",
            (request.form.get("shop_name","").strip()[:60] or "Cửa hàng của tôi",
             request.form.get("shop_desc","").strip()[:250],u["id"]))
        db().commit(); flash("Đã cập nhật thông tin cửa hàng.", "success")
        return redirect(url_for("store"))
    items=db().execute("SELECT * FROM products WHERE user_id=? ORDER BY id DESC",(u["id"],)).fetchall()
    return render_template("store.html",u=u,items=items)

@app.route("/product/<int:product_id>/edit",methods=["POST"])
@login_required
def edit_product(product_id):
    u=current_user()
    p=db().execute("SELECT * FROM products WHERE id=? AND user_id=?",(product_id,u["id"])).fetchone()
    if not p: return redirect(url_for("store"))
    name=request.form.get("name","").strip()
    desc=request.form.get("description","").strip()
    try:
        price=max(1,int(request.form.get("price",p["price"])))
        stock=max(0,int(request.form.get("stock",p["stock"])))
    except ValueError:
        flash("Giá bán và tồn kho phải là số nguyên hợp lệ.","danger"); return redirect(url_for("store"))
    db().execute("UPDATE products SET name=?,description=?,price=?,stock=?,status='Đang bán' WHERE id=?",
        (name or p["name"],desc,price,stock,product_id))
    db().commit()
    flash("Sản phẩm đã được đăng lên sàn mô phỏng.", "success")
    return redirect(url_for("store"))

@app.route("/shop")
@login_required
def public_shop():
    u=current_user()
    items=db().execute("SELECT * FROM products WHERE user_id=? AND status='Đang bán'",(u["id"],)).fetchall()
    return render_template("shop.html",u=u,items=items)

@app.route("/buy/<int:product_id>",methods=["POST"])
@login_required
def buy(product_id):
    u=current_user()
    p=db().execute("SELECT * FROM products WHERE id=? AND user_id=? AND status='Đang bán'",(product_id,u["id"])).fetchone()
    if not p or p["stock"]<1:
        flash("Sản phẩm không còn hàng hoặc không tồn tại.","danger"); return redirect(url_for("public_shop"))
    # A simulated customer order is generated; it is not a real payment.
    total=p["price"]
    db().execute("INSERT INTO orders(user_id,product_id,quantity,total) VALUES(?,?,1,?)",(u["id"],product_id,total))
    db().execute("UPDATE products SET stock=stock-1,sales=sales+1,views=views+1 WHERE id=?",(product_id,))
    db().execute("UPDATE users SET coins=coins+? WHERE id=?",(max(0,p["price"]-p["cost"]),u["id"]))
    db().commit()
    flash("Đơn hàng mô phỏng đã được tạo. Lợi nhuận gộp được cộng vào Coin.", "success")
    return redirect(url_for("orders"))

@app.route("/orders")
@login_required
def orders():
    rows=db().execute("""SELECT o.*,p.name product_name FROM orders o JOIN products p ON p.id=o.product_id
                         WHERE o.user_id=? ORDER BY o.id DESC""",(session["user_id"],)).fetchall()
    return render_template("orders.html",orders=rows)

@app.route("/orders/<int:order_id>/status",methods=["POST"])
@login_required
def order_status(order_id):
    status=request.form.get("status","")
    if status not in ["Đã xác nhận","Đang giao","Hoàn tất","Đã hủy"]: return redirect(url_for("orders"))
    db().execute("UPDATE orders SET status=? WHERE id=? AND user_id=?",(status,order_id,session["user_id"]))
    db().commit()
    flash("Đã cập nhật trạng thái đơn hàng.","success")
    return redirect(url_for("orders"))

@app.route("/hr",methods=["GET","POST"])
@login_required
def hr():
    if request.method=="POST":
        name=request.form.get("name","").strip()
        role=request.form.get("role","").strip()
        try: salary=int(request.form.get("salary",0))
        except ValueError: salary=0
        if name and role and salary>0:
            u=current_user()
            if u["coins"] >= salary:
                db().execute("UPDATE users SET coins=coins-? WHERE id=?",(salary,u["id"]))
                db().execute("INSERT INTO staff(user_id,name,role,salary) VALUES(?,?,?,?)",(u["id"],name,role,salary))
                db().commit(); flash("Đã tuyển nhân sự mô phỏng và trừ chi phí tuyển dụng.","success")
            else: flash("Không đủ Coin để tuyển nhân sự.","danger")
    team=db().execute("SELECT * FROM staff WHERE user_id=?",(session["user_id"],)).fetchall()
    return render_template("hr.html",team=team)

@app.route("/business")
@login_required
def business():
    u=current_user()
    total=db().execute("SELECT COALESCE(SUM(total),0) n FROM orders WHERE user_id=?",(u["id"],)).fetchone()["n"]
    cost=db().execute("""SELECT COALESCE(SUM(p.cost),0) n FROM orders o JOIN products p ON p.id=o.product_id
                         WHERE o.user_id=?""",(u["id"],)).fetchone()["n"]
    count=db().execute("SELECT COUNT(*) n FROM orders WHERE user_id=?",(u["id"],)).fetchone()["n"]
    return render_template("business.html",revenue=total,cost=cost,profit=total-cost,count=count,u=u)

@app.route("/robots.txt")
def robots():
    return app.response_class("User-agent: *\nAllow: /\nSitemap: /sitemap.xml\n", mimetype="text/plain")

@app.route("/sitemap.xml")
def sitemap():
    urls=["/","/login","/register"]
    body='<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
    for path in urls: body += f"<url><loc>{request.url_root.rstrip('/')}{path}</loc></url>"
    body+="</urlset>"
    return app.response_class(body,mimetype="application/xml")

@app.errorhandler(404)
def not_found(_): return render_template("404.html"),404

if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1",port=int(os.environ.get("PORT",5000)),debug=True)
