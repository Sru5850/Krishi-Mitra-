from flask import Flask, render_template, request, redirect, url_for, flash, session
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from pathlib import Path
import sqlite3, os
from uuid import uuid4

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
UPLOAD_DIR = BASE_DIR / "static" / "uploads"
INSTANCE_DIR.mkdir(exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "development-only-change-before-deployment")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
DB_PATH = INSTANCE_DIR / "krishi_mitra.db"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
PRODUCTS = [
 {"name":"Quality seeds","category":"Seeds","description":"Ask a local outlet about seed varieties suitable for your crop and season."},
 {"name":"Organic compost","category":"Fertilizers","description":"Ask about compost and soil-improvement products for your field."},
 {"name":"Soil testing service","category":"Soil care","description":"Find out whether a nearby outlet or agriculture office offers soil testing."},
 {"name":"Drip irrigation supplies","category":"Irrigation","description":"Enquire about water-saving irrigation equipment and installation."}
]
def get_db():
 con=sqlite3.connect(DB_PATH); con.row_factory=sqlite3.Row; return con
def init_db():
 with get_db() as con:
  con.execute("""CREATE TABLE IF NOT EXISTS outlets(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,address TEXT NOT NULL,city TEXT NOT NULL,phone TEXT NOT NULL,products TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
  con.execute("""CREATE TABLE IF NOT EXISTS enquiries(id INTEGER PRIMARY KEY AUTOINCREMENT,farmer_name TEXT NOT NULL,phone TEXT NOT NULL,message TEXT NOT NULL,outlet_id INTEGER,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(outlet_id) REFERENCES outlets(id))""")
  con.execute("""CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,email TEXT NOT NULL UNIQUE,password_hash TEXT NOT NULL,role TEXT NOT NULL CHECK(role IN ('farmer','outlet_owner','admin')),created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
  user_cols=[r["name"] for r in con.execute("PRAGMA table_info(users)")]
  if "phone" not in user_cols:
   con.execute("ALTER TABLE users ADD COLUMN phone TEXT")
  # Unique mobile numbers; blank values on older accounts are allowed until updated.
  con.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_phone_unique ON users(phone) WHERE phone IS NOT NULL AND phone != ''")
  cols=[r["name"] for r in con.execute("PRAGMA table_info(outlets)")]
  if "owner_id" not in cols: con.execute("ALTER TABLE outlets ADD COLUMN owner_id INTEGER")
  if "status" not in cols: con.execute("ALTER TABLE outlets ADD COLUMN status TEXT NOT NULL DEFAULT 'approved'")
  # Admin creation is controlled by environment variables; there is no public admin signup.
  ae=os.environ.get("ADMIN_EMAIL","").strip().lower(); ap=os.environ.get("ADMIN_PASSWORD","")
  if ae and ap and not con.execute("SELECT id FROM users WHERE email=?",(ae,)).fetchone():
   con.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,'admin')",("Administrator",ae,generate_password_hash(ap)))
def current_user():
 uid=session.get("user_id")
 if not uid: return None
 with get_db() as con: return con.execute("SELECT id,name,email,role FROM users WHERE id=?",(uid,)).fetchone()
def role_required(role=None):
 def deco(fn):
  @wraps(fn)
  def wrapped(*a,**kw):
   u=current_user()
   if not u:
    flash("Please log in to continue."); return redirect(url_for("login"))
   if role and u["role"]!=role:
    flash("You do not have permission to view that page."); return redirect(url_for("dashboard"))
   return fn(*a,**kw)
  return wrapped
 return deco
def allowed_file(filename): return "." in filename and filename.rsplit(".",1)[1].lower() in ALLOWED_EXTENSIONS

@app.route("/")
def home(): return render_template("index.html")

@app.route("/register",methods=["GET","POST"])
def register():
 if request.method=="POST":
  name=request.form.get("name"," ").strip()
  phone="".join(ch for ch in request.form.get("phone","") if ch.isdigit())
  email=request.form.get("email","").strip().lower()
  password=request.form.get("password","")
  role=request.form.get("role","farmer")
  if not name or not (10 <= len(phone) <= 15) or len(password)<8 or role not in ("farmer","outlet_owner"):
   flash("Enter your name, a valid mobile number (10–15 digits), and a password with at least 8 characters.")
   return redirect(url_for("register"))
  # Email remains an optional contact field for compatibility with the existing database schema.
  if not email:
   email=f"{phone}@mobile.krishimitra.local"
  od=None
  if role=="outlet_owner":
   od=[request.form.get(k,"").strip() for k in ("outlet_name","address","city","outlet_phone","products")]
   if not all(od): flash("Please complete all outlet details."); return redirect(url_for("register"))
  try:
   with get_db() as con:
    cur=con.execute("INSERT INTO users(name,email,password_hash,role,phone) VALUES(?,?,?,?,?)",(name,email,generate_password_hash(password),role,phone))
    if od: con.execute("INSERT INTO outlets(name,address,city,phone,products,owner_id,status) VALUES(?,?,?,?,?,?,'pending')",(*od,cur.lastrowid))
  except sqlite3.IntegrityError:
   flash("That mobile number or email is already registered. Please log in or use another number.")
   return redirect(url_for("register"))
  flash("Registration successful. Please log in." + (" Your outlet listing is waiting for admin approval." if od else ""))
  return redirect(url_for("login"))
 return render_template("register.html")

@app.route("/login",methods=["GET","POST"])
def login():
 if request.method=="POST":
  phone="".join(ch for ch in request.form.get("phone","") if ch.isdigit())
  password=request.form.get("password","")
  with get_db() as con: u=con.execute("SELECT * FROM users WHERE phone=?",(phone,)).fetchone()
  if u and check_password_hash(u["password_hash"],password):
   session.clear(); session["user_id"]=u["id"]; flash("Login successful."); return redirect(url_for("dashboard"))
  flash("Mobile number or password is incorrect.")
 return render_template("login.html")
@app.route("/logout")
def logout(): session.clear(); flash("You have been logged out."); return redirect(url_for("home"))

@app.route("/dashboard")
@role_required()
def dashboard():
 u=current_user()
 if u["role"]=="admin": return redirect(url_for("admin_dashboard"))
 if u["role"]=="farmer":
  with get_db() as con: enquiries=con.execute("SELECT * FROM enquiries WHERE farmer_name=? ORDER BY created_at DESC",(u["name"],)).fetchall()
  return render_template("farmer_dashboard.html",user=u,enquiries=enquiries)
 with get_db() as con: outlet=con.execute("SELECT * FROM outlets WHERE owner_id=?",(u["id"],)).fetchone()
 return render_template("outlet_dashboard.html",user=u,outlet=outlet)

@app.route("/dashboard/admin")
@role_required("admin")
def admin_dashboard():
 with get_db() as con:
  pending=con.execute("SELECT outlets.*,users.name owner_name,users.email owner_email FROM outlets LEFT JOIN users ON outlets.owner_id=users.id WHERE outlets.status='pending' ORDER BY outlets.created_at DESC").fetchall()
  users=con.execute("SELECT id,name,email,role,created_at FROM users ORDER BY created_at DESC").fetchall()
 return render_template("admin_dashboard.html",user=current_user(),pending=pending,users=users)

@app.route("/admin/outlets/<int:outlet_id>/<action>",methods=["POST"])
@role_required("admin")
def review_outlet(outlet_id,action):
 if action not in ("approve","reject"): flash("Invalid action."); return redirect(url_for("admin_dashboard"))
 with get_db() as con: con.execute("UPDATE outlets SET status=? WHERE id=? AND status='pending'",("approved" if action=="approve" else "rejected",outlet_id))
 flash("Outlet listing "+("approved" if action=="approve" else "rejected")+"."); return redirect(url_for("admin_dashboard"))

@app.route("/detect",methods=["GET","POST"])
def detect():
 if request.method=="POST":
  f=request.files.get("leaf_image")
  if not f or not f.filename: flash("Please choose a leaf image."); return redirect(url_for("detect"))
  if not allowed_file(f.filename): flash("Please use a JPG, JPEG, PNG, or WEBP image."); return redirect(url_for("detect"))
  ext=f.filename.rsplit(".",1)[1].lower(); filename=secure_filename(f"{uuid4().hex}.{ext}")
  saved_path = UPLOAD_DIR / filename
  f.save(saved_path)
  # Check the actual file contents, not just the filename extension.
  try:
   from PIL import Image, UnidentifiedImageError
   with Image.open(saved_path) as check_image:
    check_image.verify()
  except Exception:
   saved_path.unlink(missing_ok=True)
   flash("The selected file is not a valid image. Please choose a JPG, PNG, or WEBP photo.")
   return redirect(url_for("detect"))
  try:
   from ai_detector import predict_leaf
   predictions = predict_leaf(saved_path, top_k=3)
   return render_template("result.html", image_url=url_for("static",filename=f"uploads/{filename}"), predictions=predictions, analysis_error=None)
  except Exception as exc:
   # Keep the photo upload usable, but never present a fake prediction.
   app.logger.exception("Plant disease model could not analyse the uploaded image")
   if isinstance(exc, (ImportError, ModuleNotFoundError)):
    friendly_error = "AI packages are missing. In your project terminal, run: py -m pip install -r requirements.txt, then restart Flask."
   elif "401" in str(exc) or "403" in str(exc):
    friendly_error = "The model repository could not be accessed. Check its Hugging Face access settings."
   elif "404" in str(exc) or "EntryNotFound" in type(exc).__name__:
    friendly_error = "The configured model checkpoint was not found. Check PLANT_DISEASE_MODEL_FILE."
   else:
    friendly_error = "The model could not be downloaded or loaded. Check internet access, installed PyTorch/torchvision versions, and the terminal error."
   return render_template("result.html", image_url=url_for("static",filename=f"uploads/{filename}"), predictions=None, analysis_error=friendly_error)
 return render_template("detect.html")
@app.route("/guidance")
def guidance(): return render_template("guidance.html")
@app.route("/products")
def products(): return render_template("products.html",products=PRODUCTS)
@app.route("/outlets")
def outlets():
 q=request.args.get("q","").strip()
 with get_db() as con:
  if q: rows=con.execute("SELECT * FROM outlets WHERE status='approved' AND (name LIKE ? OR city LIKE ? OR products LIKE ?) ORDER BY name",(f"%{q}%",f"%{q}%",f"%{q}%")).fetchall()
  else: rows=con.execute("SELECT * FROM outlets WHERE status='approved' ORDER BY city,name").fetchall()
 return render_template("outlets.html",outlets=rows,q=q)
@app.route("/outlets/register",methods=["GET","POST"])
@role_required("outlet_owner")
def register_outlet():
 flash("Outlet details are submitted during outlet-owner registration. Contact the administrator to request a change.")
 return redirect(url_for("dashboard"))
@app.route("/enquiry",methods=["GET","POST"])
def enquiry():
 if request.method=="POST":
  name=request.form.get("farmer_name","").strip(); phone=request.form.get("phone","").strip(); msg=request.form.get("message","").strip(); oid=request.form.get("outlet_id") or None
  if not name or not phone or not msg: flash("Please fill in your name, phone number, and enquiry."); return redirect(url_for("enquiry"))
  with get_db() as con: con.execute("INSERT INTO enquiries(farmer_name,phone,message,outlet_id) VALUES(?,?,?,?)",(name,phone,msg,oid))
  flash("Your enquiry has been saved on this demo website."); return redirect(url_for("home"))
 with get_db() as con: outlet_rows=con.execute("SELECT id,name,city FROM outlets WHERE status='approved' ORDER BY name").fetchall()
 return render_template("enquiry.html",outlets=outlet_rows)
@app.route("/about")
def about(): return render_template("about.html")
@app.errorhandler(413)
def too_large(_e): flash("Image is too large. Please upload an image under 5 MB."); return redirect(url_for("detect"))
@app.route("/health")
def health(): return {"status":"ok","app":"Krishi Mitra"}
init_db()
if __name__=="__main__":
 port=int(os.environ.get("PORT","5000")); app.run(host="0.0.0.0",port=port,debug=os.environ.get("FLASK_DEBUG")=="1")
