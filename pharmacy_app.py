# -*- coding: utf-8 -*-
"""Ahmed El-Omda Pharmacy management system (PyQt5 + SQLite, offline)."""
import csv
import difflib
import hashlib
import hmac
import html
import json
import logging
import os
import re
import shutil
import sqlite3
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

from PyQt5.QtCore import QDate, QEvent, QRectF, Qt, QThread, QTimer, QUrl, pyqtSignal
from PyQt5.QtGui import (QColor, QDesktopServices, QFont, QIcon, QKeySequence, QPainter,
                         QPainterPath, QPixmap, QTextDocument, QTextOption, QTransform)
from PyQt5.QtPrintSupport import QPrinter, QPrintPreviewDialog
from PyQt5.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox,
    QCompleter, QDateEdit, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
    QFormLayout, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QInputDialog,
    QLabel, QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton,
    QScrollArea, QShortcut, QSpinBox, QSplashScreen, QSplitter, QStackedWidget, QTableWidget,
    QTableWidgetItem, QTextBrowser, QVBoxLayout, QWidget)

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------
APP_NAME = "صيدلية الدكتور أحمد العمدة"
DATA_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "AhmedElOmdaPharmacy"
DB_PATH = DATA_DIR / "pharmacy.db"
RX_DIR = DATA_DIR / "prescriptions"
BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))  # where bundled assets live
CLOUD_FILE = DATA_DIR / "cloud.json"  # holds the server key; kept out of the database and its backups
SYNC_INTERVAL_MS = 180_000
WEB_RETENTION_DAYS = 30
MAX_UPLOAD = 6_000_000
EXPIRY_WARNING_DAYS = 90
KIOSK_IDLE_MS = 90_000

FORMS = ["أقراص", "كبسولات", "شراب", "حقن", "كريم", "نقط", "بخاخ", "أخرى", "غسول", "لوشن", "شامبو"]
COSMETICS = "كوزمتكس وعناية"
# Disease / drug-family sections added to every database (existing ones are kept as they are).
EXTRA_CATEGORIES = [
    "مضادات الفطريات", "مضادات الفيروسات", "مضادات الطفيليات والديدان", "أدوية الكوليسترول والدهون",
    "أدوية القلب والذبحة", "مدرّات البول", "مضادات التجلط والسيولة", "أدوية الغدة الدرقية",
    "أدوية القولون والإسهال والإمساك", "أدوية الكبد", "أدوية الربو والصدر", "أدوية السعال والكحة",
    "أدوية الأعصاب والصرع", "أدوية الصداع النصفي", "أدوية النوم والقلق والاكتئاب",
    "أدوية المسالك البولية والبروستاتا", "أدوية النساء والتوليد", "هرمونات ومنع الحمل", "أدوية الأطفال",
    "أدوية العظام والمفاصل والروماتيزم", "مرخيات العضلات", "أدوية الأنيميا", "أدوية العيون",
    "أدوية الأنف والأذن والحنجرة", "أدوية الفم والأسنان", "أدوية الحروق والجروح", "أدوية البواسير",
    "أدوية الدوخة والغثيان", "مكملات وألبان الأطفال", "أدوية الكلى", "أدوية النقرس", "أدوية الحساسية الجلدية",
    "العناية بالشعر", "العناية بالبشرة", "العناية بالفم والأسنان", "مستلزمات طبية وأجهزة قياس"]
DEFAULT_PHONE = "01017847176"
DEFAULT_WELCOME = "أهلاً بك يا {name} في صيدلية الدكتور أحمد العمدة، شكراً لتواصلك معنا."
INQUIRY_KINDS = {"medicine": "سؤال عن دواء", "cosmetic": "كوزمتكس / عناية",
                 "condition": "مرض أو أعراض (أريد دواء)", "other": "أخرى"}
INQUIRY_STATUS = {"new": "جديد", "answered": "تم الرد", "closed": "مغلق"}
SAFETY_NOTE = ("هذه الخدمة للاستفسار العام ولا تغني عن الطبيب. في الحالات الطارئة اتصل بالإسعاف 123. "
               "لا تكتب بيانات شخصية أو طبية حساسة.")
REPLY_NOTE = "هذا الرد استرشادي ولا يغني عن استشارة الطبيب."
STATUS = {"ok": ("متوفر", "#059669"), "low": ("مخزون منخفض", "#D97706"),
          "out": ("غير متوفر", "#DC2626"), "expired": ("منتهي الصلاحية", "#7F1D1D")}
RX_STATUS = {"new": "جديدة", "reviewed": "تمت المراجعة",
             "partially_dispensed": "صُرفت جزئياً", "dispensed": "صُرفت",
             "cancelled": "ملغاة"}
CONSULT_NOTE = "يرجى استشارة الصيدلي قبل استبدال أي دواء"

STYLE = """
* { font-family: 'Segoe UI', Tahoma; font-size: 14px; color: #1F2937; }
QMainWindow, QDialog, #page, #kiosk { background: #F5F7FA; }
#sidebar { background: #1F3C77; }
#sidebar QLabel { color: white; }
#sidebar QPushButton { background: transparent; color: white; border: none;
    border-radius: 8px; padding: 11px 14px; text-align: right; }
#sidebar QPushButton:hover { background: #162C5A; }
#sidebar QPushButton:checked { background: #D62839; font-weight: bold; }
QPushButton { background: #1F3C77; color: white; border: none; border-radius: 8px; padding: 9px 18px; }
QPushButton:hover { background: #162C5A; }
QPushButton:disabled { background: #9CA3AF; }
QPushButton[kind="light"] { background: white; color: #1F3C77; border: 1px solid #1F3C77; }
QPushButton[kind="light"]:hover { background: #EEF2FB; }
QPushButton[kind="danger"] { background: #DC2626; }
QLineEdit, QPlainTextEdit {
    background: white; border: 1px solid #D1D5DB; border-radius: 7px; padding: 6px; }
QLineEdit:focus, QPlainTextEdit:focus { border: 2px solid #2F5BB7; }
QComboBox QLineEdit, QAbstractSpinBox QLineEdit { border: none; padding: 0; }
QTableWidget { background: white; border: 1px solid #E5E7EB; border-radius: 8px;
    gridline-color: #F3F4F6; alternate-background-color: #F9FAFB;
    selection-background-color: #DBE4F5; selection-color: #111827; }
QHeaderView::section { background: #E8EDF7; border: none; padding: 8px; font-weight: bold; }
#card { background: white; border: 1px solid #E5E7EB; border-radius: 12px; }
#title { font-size: 22px; font-weight: bold; color: #1F3C77; }
#cardValue { font-size: 24px; font-weight: bold; }
#total { font-size: 24px; font-weight: bold; color: #1F3C77; }
#note { color: #92400E; background: #FEF3C7; border-radius: 7px; padding: 8px; }
"""

# --------------------------------------------------------------------------
# Utilities
# --------------------------------------------------------------------------
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def normalize(text):
    """Normalize Arabic/English text for searching."""
    text = (text or "").translate(DIGITS).lower()
    text = re.sub(r"[ً-ٰٟـ]", "", text)
    text = text.translate(str.maketrans("أإآىة", "اااي" + "ه"))
    return " ".join(text.split())


def money(piasters):
    return f"{piasters / 100:,.2f} ج.م"


def medicine_status(med):
    if med["expiry_date"] < date.today().isoformat():
        return "expired"
    if med["quantity"] <= 0:
        return "out"
    if med["quantity"] <= med["reorder_level"]:
        return "low"
    return "ok"


def hash_pin(pin, salt):
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, 200_000).hex()


def whatsapp_url(phone, text):
    """Build a wa.me link; Egyptian local numbers (01...) get the 20 country code."""
    digits = re.sub(r"\D", "", phone.translate(DIGITS))
    if digits.startswith("00"):
        digits = digits[2:]
    elif digits.startswith("0"):
        digits = "20" + digits[1:]
    return f"https://wa.me/{digits}?text={quote(text)}"


# --------------------------------------------------------------------------
# Prescription parser (typed text only; images are read by a person)
# --------------------------------------------------------------------------
UNIT = r"(?:mcg|mg|ml|gm|g(?![a-z])|%|مجم|ملجم|ملغ|مل|جم)"
STRENGTH_RE = re.compile(rf"(\d+(?:\.\d+)?)(?:\s*/\s*\d+(?:\.\d+)?)?\s*({UNIT})")
FREQ_RE = re.compile(
    r"\b(?:od|bid|bd|tid|tds|qid|prn)\b|كل\s*\d+\s*ساع\w*|(?:مره|مرتين|\d+\s*مرات)(?:\s*يوميا)?"
    r"|ثلاث مرات(?:\s*يوميا)?|يوميا|(?:once|twice)(?:\s*daily)?|every\s*\d+\s*hours?|daily")
DURATION_RE = re.compile(r"(?:(?:لمده|for)\s*)?(?:\d+\s*(?:days?|weeks?|ايام|يوم|اسابيع|اسبوع)|اسبوعين|اسبوع)")
QTY_RE = re.compile(r"(?:\bqty\b|عدد|\bx(?=\s*\d))\s*[:=]?\s*(\d+)")
DOSE_RE = re.compile(r"(?:\d+|نصف)?\s*(?:قرص|كبسوله|ملعقه|نقطه|بخه|امبول)(?:ين)?(?!\w)")
NOISE_RE = re.compile(r"\b(?:tab(?:let)?s?|cap(?:sule)?s?|syrup|syp|amp|inj|cream|drops?|rx)\b"
                      r"|(?<!\w)(?:اقراص|شراب|حقن|كريم|نقط|بخاخ|كبسولات|دواء|علبه)(?!\w)")


def strength_key(text):
    """Return a comparable (value, unit) tuple for the first strength in text."""
    found = STRENGTH_RE.search(normalize(text))
    if not found:
        return None
    value, unit = float(found.group(1)), found.group(2)
    unit = {"مجم": "mg", "ملجم": "mg", "ملغ": "mg", "مل": "ml", "جم": "g", "gm": "g"}.get(unit, unit)
    if unit == "g":
        value, unit = value * 1000, "mg"
    return value, unit


def base_name(name):
    name = NOISE_RE.sub(" ", STRENGTH_RE.sub(" ", normalize(name)))
    return " ".join(re.sub(r"[^\w\s]", " ", name).split())


def match_medicines(line, medicines):
    """Rank inventory medicines against one line. Returns [(score, medicine)]."""
    clean = normalize(line)
    wanted = strength_key(clean)
    for pattern in (STRENGTH_RE, QTY_RE, DURATION_RE, FREQ_RE, DOSE_RE, NOISE_RE):
        clean = pattern.sub(" ", clean)
    words = re.sub(r"^\s*\d+\s*[-.)]", " ", clean)
    words = [w for w in re.findall(r"\w+", words) if not w.isdigit()]
    ranked = []
    for med in medicines:
        score = 0.0
        for field, weight in (("trade_name_ar", 1.0), ("trade_name_en", 1.0), ("active_ingredient", 0.9)):
            target = base_name(med[field])
            if not target:
                continue
            size = len(target.split())
            for i in range(max(1, len(words) - size + 1)):
                chunk = " ".join(words[i:i + size])
                score = max(score, weight * difflib.SequenceMatcher(None, chunk, target).ratio())
        if med["barcode"] and med["barcode"] in line:
            score = 1.0
        if wanted and strength_key(med["strength"]) != wanted:
            score *= 0.75
        if score >= 0.55:
            ranked.append((score, med))
    ranked.sort(key=lambda pair: -pair[0])
    return ranked[:5]


def parse_prescription(text, medicines):
    """Parse each non-empty line. Missing values stay blank."""
    items = []
    for raw in (text or "").splitlines():
        raw = raw.strip()
        if not raw:
            continue
        clean = normalize(raw)

        def grab(pattern):
            found = pattern.search(clean)
            return found.group(0).strip() if found else ""

        ranked = match_medicines(raw, medicines)
        chosen, confidence = None, ranked[0][0] if ranked else 0.0
        # Auto-select only a strong and unambiguous match.
        if confidence >= 0.85 and (len(ranked) == 1 or confidence - ranked[1][0] > 0.05):
            chosen = ranked[0][1]["id"]
        qty = QTY_RE.search(clean)
        items.append({"raw_line": raw, "medicine_id": chosen, "dose": grab(DOSE_RE),
                      "frequency": grab(FREQ_RE), "duration": grab(DURATION_RE),
                      "quantity": max(1, min(int(qty.group(1)), 999)) if qty else None,
                      "match_confidence": round(confidence, 2),
                      "pharmacist_confirmed": 0, "dispensed_quantity": 0})
    return items


# --------------------------------------------------------------------------
# Database and business logic (all SQL lives here)
# --------------------------------------------------------------------------
SCHEMA = """
CREATE TABLE IF NOT EXISTS categories(id INTEGER PRIMARY KEY, name_ar TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS medicines(
  id INTEGER PRIMARY KEY, trade_name_ar TEXT NOT NULL, trade_name_en TEXT NOT NULL,
  active_ingredient TEXT NOT NULL, strength TEXT NOT NULL DEFAULT '', dosage_form TEXT NOT NULL,
  category_id INTEGER NOT NULL REFERENCES categories(id), barcode TEXT UNIQUE,
  purchase_price INTEGER NOT NULL CHECK(purchase_price>=0),
  selling_price INTEGER NOT NULL CHECK(selling_price>=0),
  quantity INTEGER NOT NULL CHECK(quantity>=0), reorder_level INTEGER NOT NULL CHECK(reorder_level>=0),
  expiry_date TEXT NOT NULL, shelf_location TEXT NOT NULL DEFAULT '',
  requires_prescription INTEGER NOT NULL DEFAULT 0, is_active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS medicine_alternatives(
  medicine_id INTEGER NOT NULL REFERENCES medicines(id) ON DELETE CASCADE,
  alternative_id INTEGER NOT NULL REFERENCES medicines(id) ON DELETE CASCADE,
  PRIMARY KEY(medicine_id, alternative_id), CHECK(medicine_id < alternative_id));
CREATE TABLE IF NOT EXISTS prescriptions(
  id INTEGER PRIMARY KEY, reference_code TEXT NOT NULL UNIQUE, patient_name TEXT NOT NULL DEFAULT '',
  doctor_name TEXT NOT NULL DEFAULT '', file_path TEXT, raw_text TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'new', source TEXT NOT NULL CHECK(source IN ('staff','kiosk')),
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS prescription_items(
  id INTEGER PRIMARY KEY, prescription_id INTEGER NOT NULL REFERENCES prescriptions(id) ON DELETE CASCADE,
  raw_line TEXT NOT NULL, medicine_id INTEGER REFERENCES medicines(id), dose TEXT, frequency TEXT,
  duration TEXT, quantity INTEGER, match_confidence REAL NOT NULL DEFAULT 0,
  dispensed_quantity INTEGER NOT NULL DEFAULT 0, pharmacist_confirmed INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS sales(
  id INTEGER PRIMARY KEY, invoice_number TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL,
  customer_name TEXT NOT NULL DEFAULT '', subtotal INTEGER NOT NULL, discount INTEGER NOT NULL DEFAULT 0,
  total INTEGER NOT NULL CHECK(total>=0), prescription_id INTEGER REFERENCES prescriptions(id));
CREATE TABLE IF NOT EXISTS sale_items(
  id INTEGER PRIMARY KEY, sale_id INTEGER NOT NULL REFERENCES sales(id) ON DELETE CASCADE,
  medicine_id INTEGER NOT NULL REFERENCES medicines(id), quantity INTEGER NOT NULL CHECK(quantity>0),
  unit_price INTEGER NOT NULL, unit_cost INTEGER NOT NULL, line_total INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS stock_movements(
  id INTEGER PRIMARY KEY, medicine_id INTEGER NOT NULL REFERENCES medicines(id) ON DELETE CASCADE,
  change INTEGER NOT NULL, reason TEXT NOT NULL, reference_id INTEGER, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS inquiries(
  id INTEGER PRIMARY KEY, reference_code TEXT NOT NULL UNIQUE,
  kind TEXT NOT NULL CHECK(kind IN ('medicine','cosmetic','condition','other')),
  question TEXT NOT NULL, customer_name TEXT NOT NULL DEFAULT '', phone TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'new' CHECK(status IN ('new','answered','closed')),
  answer TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, answered_at TEXT);
CREATE TABLE IF NOT EXISTS offers(
  id INTEGER PRIMARY KEY, title TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
  medicine_id INTEGER REFERENCES medicines(id) ON DELETE SET NULL,
  old_price INTEGER, offer_price INTEGER, starts_on TEXT NOT NULL, ends_on TEXT NOT NULL,
  is_active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_med_active ON medicines(active_ingredient);
CREATE INDEX IF NOT EXISTS idx_sales_date ON sales(created_at);
"""

CATEGORIES = ["مسكنات وخافض حرارة", "مضادات حيوية", "أدوية الجهاز الهضمي", "أدوية الحساسية والبرد",
              "أدوية الضغط والقلب", "أدوية السكر", "فيتامينات ومكملات", "أدوية الجهاز التنفسي",
              "مستحضرات جلدية", COSMETICS]

# ar, en, active, strength, form index, category index, sell (EGP), qty, reorder, expiry days, rx
DEMO = [
    ("بانادول", "Panadol", "Paracetamol", "500mg", 0, 0, 35, 80, 15, 500, 0),
    ("أبيمول", "Abimol", "Paracetamol", "500mg", 0, 0, 24, 45, 10, 400, 0),
    ("سيتال شراب", "Cetal", "Paracetamol", "250mg", 2, 0, 22, 6, 10, 300, 0),
    ("بروفين", "Brufen", "Ibuprofen", "400mg", 0, 0, 48, 33, 10, 420, 0),
    ("كتافلام", "Cataflam", "Diclofenac potassium", "50mg", 0, 0, 52, 0, 10, 380, 0),
    ("فولتارين", "Voltaren", "Diclofenac sodium", "75mg", 3, 0, 60, 25, 8, 600, 1),
    ("أوجمنتين", "Augmentin", "Amoxicillin/Clavulanate", "1g", 0, 1, 120, 20, 8, 250, 1),
    ("هاي بيوتك", "Hibiotic", "Amoxicillin/Clavulanate", "1g", 0, 1, 98, 4, 8, 200, 1),
    ("أموكسيسيلين", "Amoxicillin", "Amoxicillin", "500mg", 1, 1, 40, 50, 10, 330, 1),
    ("إيموكس", "E-Mox", "Amoxicillin", "500mg", 1, 1, 36, 30, 10, 60, 1),
    ("زيثرومكس", "Zithromax", "Azithromycin", "500mg", 0, 1, 95, 12, 5, 450, 1),
    ("سيبروفار", "Ciprofar", "Ciprofloxacin", "500mg", 0, 1, 55, 18, 8, -20, 1),
    ("أنتينال", "Antinal", "Nifuroxazide", "200mg", 1, 2, 38, 40, 10, 500, 0),
    ("كونترولوك", "Controloc", "Pantoprazole", "40mg", 0, 2, 110, 22, 8, 520, 0),
    ("أوميز", "Omez", "Omeprazole", "20mg", 1, 2, 65, 3, 10, 340, 0),
    ("موتيليوم", "Motilium", "Domperidone", "10mg", 0, 2, 45, 28, 8, 280, 0),
    ("زيرتك", "Zyrtec", "Cetirizine", "10mg", 0, 3, 58, 26, 8, 410, 0),
    ("كلاريتين", "Claritine", "Loratadine", "10mg", 0, 3, 54, 0, 8, 360, 0),
    ("كونجستال", "Congestal", "Paracetamol/Chlorpheniramine", "650mg", 0, 3, 30, 90, 20, 480, 0),
    ("أوتريفين", "Otrivin", "Xylometazoline", "0.1%", 5, 3, 32, 14, 6, 75, 0),
    ("كونكور", "Concor", "Bisoprolol", "5mg", 0, 4, 70, 35, 10, 600, 1),
    ("نورفاسك", "Norvasc", "Amlodipine", "5mg", 0, 4, 85, 8, 10, 550, 1),
    ("كابوتين", "Capoten", "Captopril", "25mg", 0, 4, 42, 24, 8, 300, 1),
    ("أسبوسيد", "Aspocid", "Acetylsalicylic acid", "75mg", 0, 4, 18, 100, 20, 700, 0),
    ("جلوكوفاج", "Glucophage", "Metformin", "500mg", 0, 5, 40, 60, 15, 620, 1),
    ("سيدوفاج", "Cidophage", "Metformin", "500mg", 0, 5, 28, 42, 15, 500, 1),
    ("أماريل", "Amaryl", "Glimepiride", "2mg", 0, 5, 66, 2, 8, 420, 1),
    ("فيتامين سي", "Vitamin C", "Ascorbic acid", "1000mg", 0, 6, 45, 55, 10, 390, 0),
    ("نيوروبيون", "Neurobion", "Vitamin B complex", "", 0, 6, 62, 38, 10, 440, 0),
    ("فيدروب", "Vidrop", "Cholecalciferol", "", 5, 6, 35, 16, 6, 45, 0),
    ("أوسوفورتين", "Osofortin", "Calcium/Vitamin D", "", 0, 6, 90, 11, 6, 520, 0),
    ("فنتولين", "Ventolin", "Salbutamol", "100mcg", 6, 7, 55, 17, 6, 460, 1),
    ("ميوكوسولفان", "Mucosolvan", "Ambroxol", "15mg", 2, 7, 34, 29, 8, 350, 0),
    ("فيوسيدين", "Fucidin", "Fusidic acid", "2%", 4, 8, 48, 21, 6, 370, 0),
    ("بانثينول", "Panthenol", "Dexpanthenol", "2%", 4, 8, 27, 5, 8, 290, 0),
    ("إيفاكلار غسول", "Effaclar Gel", "Facial cleanser", "", 8, 9, 420, 12, 5, 600, 0),
    ("نيفيا كريم مرطب", "Nivea Soft", "Moisturizer", "", 4, 9, 95, 30, 8, 700, 0),
    ("واقي شمس SPF50", "Sun Block SPF50", "Sunscreen", "SPF50", 9, 9, 310, 3, 5, 500, 0),
    ("هيد آند شولدرز", "Head and Shoulders", "Anti-dandruff shampoo", "", 10, 9, 150, 20, 6, 650, 0),
]


class SaleError(Exception):
    pass


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(str(path), isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.create_function("norm", 1, normalize)
        self.db.executescript(SCHEMA)
        self._add_columns()
        if not self.setting("seeded"):
            self.seed()
        self._migrate()

    def _add_columns(self):
        """'origin' tells apart records typed here from those sent by the customer web page."""
        wanted = {"inquiries": {"origin": "TEXT NOT NULL DEFAULT 'local'", "auto_reply": "TEXT NOT NULL DEFAULT ''"},
                  "prescriptions": {"origin": "TEXT NOT NULL DEFAULT 'local'",
                                    "auto_reply": "TEXT NOT NULL DEFAULT ''"},
                  "medicines": {"is_imported": "INTEGER NOT NULL DEFAULT 0",
                                "order_status": "TEXT NOT NULL DEFAULT ''",
                                "ordered_at": "TEXT NOT NULL DEFAULT ''"}}
        for table, extra in wanted.items():
            columns = {r[1] for r in self.db.execute(f"PRAGMA table_info({table})")}
            for name, ddl in extra.items():
                if name not in columns:
                    self.db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")

    def _migrate(self):
        """Bring databases created by older versions up to date."""
        self.db.executescript(SCHEMA)
        self._add_columns()
        self.db.execute("INSERT OR IGNORE INTO categories(name_ar) VALUES(?)", (COSMETICS,))
        for extra in EXTRA_CATEGORIES:
            self.db.execute("INSERT OR IGNORE INTO categories(name_ar) VALUES(?)", (extra,))
        # Default contact number; the pharmacist can change it in Settings.
        for key in ("info_phone", "info_whatsapp"):
            self.db.execute("INSERT OR IGNORE INTO settings VALUES(?,?)", (key, DEFAULT_PHONE))
        self.db.execute("INSERT OR IGNORE INTO settings VALUES('info_hours', 'مفتوحة 24 ساعة')")
        self.db.execute("INSERT OR IGNORE INTO settings VALUES('welcome_message', ?)", (DEFAULT_WELCOME,))
        self.db.execute("PRAGMA user_version=2")

    def rows(self, sql, args=()):
        return [dict(r) for r in self.db.execute(sql, args)]

    def transaction(self, work):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            result = work()
            self.db.execute("COMMIT")
            return result
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    def setting(self, key):
        row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row[0] if row else None

    def set_setting(self, key, value):
        self.db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (key, value))

    def set_pin(self, pin):
        salt = os.urandom(16)
        self.set_setting("pin", salt.hex() + ":" + hash_pin(pin, salt))

    def check_pin(self, pin):
        salt, digest = self.setting("pin").split(":")
        return hmac.compare_digest(hash_pin(pin, bytes.fromhex(salt)), digest)

    # ---- demo data -------------------------------------------------------
    def seed(self):
        def work():
            for name in CATEGORIES:
                self.db.execute("INSERT OR IGNORE INTO categories(name_ar) VALUES(?)", (name,))
            cats = [r["id"] for r in self.rows("SELECT id FROM categories ORDER BY id")]
            ids = []
            for n, (ar, en, active, strength, form, cat, sell, qty, low, days, rx) in enumerate(DEMO):
                ids.append(self._insert_medicine({
                    "trade_name_ar": ar, "trade_name_en": en, "active_ingredient": active,
                    "strength": strength, "dosage_form": FORMS[form], "category_id": cats[cat],
                    "barcode": str(6220000000000 + n), "purchase_price": sell * 75,
                    "selling_price": sell * 100, "quantity": qty, "reorder_level": low,
                    "expiry_date": (date.today() + timedelta(days=days)).isoformat(),
                    "shelf_location": f"{chr(65 + cat)}-{n % 5 + 1}", "requires_prescription": rx}))
            for back in range(6, -1, -1):
                when = (datetime.now() - timedelta(days=back)).replace(microsecond=0)
                for k in range(2 + back % 3):
                    med = self.medicine(ids[(back * 5 + k * 3) % 5])
                    qty = 1 + (back + k) % 3
                    total = med["selling_price"] * qty
                    sale_id = self.db.execute(
                        "INSERT INTO sales(invoice_number,created_at,customer_name,subtotal,total) "
                        "VALUES(?,?,?,?,?)", (f"DEMO-{back}-{k}", when.isoformat(" "), "عميل تجريبي",
                                              total, total)).lastrowid
                    self.db.execute(
                        "INSERT INTO sale_items(sale_id,medicine_id,quantity,unit_price,unit_cost,line_total)"
                        " VALUES(?,?,?,?,?,?)", (sale_id, med["id"], qty, med["selling_price"],
                                                 med["purchase_price"], total))
                    # Initial stock includes the demo sales, so movements stay consistent.
                    self._move(med["id"], qty, "initial", sale_id)
                    self._move(med["id"], -qty, "sale", sale_id)
            for text in ("Augmentin 1g qty 1 BID لمدة 7 أيام\nبانادول 500 مجم قرص كل ٨ ساعات",
                         "Concor 5mg OD\nGlucophage 500mg BID qty 2",
                         "زيرتك 10 مجم مرة يومياً\nOtrivin drops"):
                self._insert_prescription("مريض تجريبي", "طبيب تجريبي", text, None, "staff")
            for english in ("Effaclar Gel", "Sun Block SPF50", "Ventolin", "Zithromax"):   # demo "imported" items
                self.db.execute("UPDATE medicines SET is_imported=1 WHERE trade_name_en=?", (english,))
            start, end = date.today(), date.today() + timedelta(days=14)
            for title, text, med_id, old, new in (
                    ("عرض فيتامين سي", "خصم على فيتامين سي 1000 مجم لمدة أسبوعين", ids[27], 4500, 3800),
                    ("عرض الصيف", "واقي الشمس SPF50 بسعر خاص", ids[-2], 31000, 26000)):
                self.db.execute(
                    "INSERT INTO offers(title,description,medicine_id,old_price,offer_price,starts_on,ends_on)"
                    " VALUES(?,?,?,?,?,?,?)", (title, text, med_id, old, new, start.isoformat(), end.isoformat()))
            self.set_setting("seeded", "1")
        self.transaction(work)

    def clear_demo(self):
        def work():
            for table in ("offers", "inquiries", "sale_items", "sales", "prescription_items",
                          "prescriptions", "stock_movements", "medicine_alternatives", "medicines"):
                self.db.execute(f"DELETE FROM {table}")
        self.transaction(work)

    # ---- medicines -------------------------------------------------------
    def categories(self):
        return self.rows("SELECT * FROM categories ORDER BY name_ar")

    def add_category(self, name):
        self.db.execute("INSERT INTO categories(name_ar) VALUES(?)", (name,))

    def shortages(self, source=None):
        """Medicines at or below their reorder level, with a suggested order quantity."""
        found = [m for m in self.medicines() if m["quantity"] <= m["reorder_level"]]
        if source == "imported":
            found = [m for m in found if m["is_imported"]]
        elif source == "local":
            found = [m for m in found if not m["is_imported"]]
        elif source == "out":
            found = [m for m in found if m["quantity"] == 0]
        for m in found:
            m["suggested"] = max(m["reorder_level"] * 2 - m["quantity"], 1)
        return found

    def set_order(self, med_id, ordered):
        self.db.execute("UPDATE medicines SET order_status=?, ordered_at=? WHERE id=?",
                        ("ordered" if ordered else "", datetime.now().isoformat(" ", "minutes") if ordered else "",
                         med_id))

    def medicines(self, search="", category=None, form=None, status=None, source=None):
        sql = ("SELECT m.*, c.name_ar AS category FROM medicines m "
               "JOIN categories c ON c.id=m.category_id WHERE m.is_active=1")
        args = []
        if source in ("local", "imported"):
            sql += " AND m.is_imported=?"
            args.append(1 if source == "imported" else 0)
        term = normalize(search)
        if term:
            fields = ("m.trade_name_ar", "m.trade_name_en", "m.active_ingredient",
                      "IFNULL(m.barcode,'')", "c.name_ar", "m.dosage_form")
            sql += " AND (" + " OR ".join(f"instr(norm({f}), ?)>0" for f in fields) + ")"
            args += [term] * len(fields)
        if category:
            sql += " AND m.category_id=?"
            args.append(category)
        if form:
            sql += " AND m.dosage_form=?"
            args.append(form)
        found = self.rows(sql + " ORDER BY m.trade_name_ar", args)
        return [m for m in found if not status or medicine_status(m) == status]

    def medicine(self, med_id):
        found = self.rows("SELECT * FROM medicines WHERE id=?", (med_id,))
        return found[0] if found else None

    def _insert_medicine(self, data):
        keys = list(data)
        med_id = self.db.execute(
            f"INSERT INTO medicines({','.join(keys)}) VALUES({','.join('?' * len(keys))})",
            [data[k] for k in keys]).lastrowid
        self._move(med_id, data["quantity"], "initial", None)
        return med_id

    def _move(self, med_id, change, reason, ref):
        self.db.execute(
            "INSERT INTO stock_movements(medicine_id,change,reason,reference_id,created_at) "
            "VALUES(?,?,?,?,?)", (med_id, change, reason, ref, datetime.now().isoformat(" ", "seconds")))

    def save_medicine(self, data, med_id=None):
        def work():
            if med_id is None:
                return self._insert_medicine(data)
            old = self.medicine(med_id)["quantity"]
            keys = list(data)
            self.db.execute(f"UPDATE medicines SET {','.join(k + '=?' for k in keys)} WHERE id=?",
                            [data[k] for k in keys] + [med_id])
            if data["quantity"] != old:
                self._move(med_id, data["quantity"] - old, "adjustment", None)
            return med_id
        return self.transaction(work)

    def restock(self, med_id, amount):
        def work():
            self.db.execute("UPDATE medicines SET quantity=quantity+?, order_status='', ordered_at='' WHERE id=?",
                            (amount, med_id))
            self._move(med_id, amount, "purchase", None)
        self.transaction(work)

    def deactivate(self, med_id):
        # The barcode is released so it can be reused.
        self.db.execute("UPDATE medicines SET is_active=0, barcode=NULL WHERE id=?", (med_id,))

    def link_alternative(self, first, second):
        if first != second:
            self.db.execute("INSERT OR IGNORE INTO medicine_alternatives VALUES(?,?)",
                            tuple(sorted((first, second))))

    def alternatives(self, med_id):
        """Return (same-composition, manually linked) lists of sellable medicines."""
        med = self.medicine(med_id)
        stock = [m for m in self.medicines() if m["id"] != med_id
                 and medicine_status(m) in ("ok", "low")]
        same = [m for m in stock
                if normalize(m["active_ingredient"]) == normalize(med["active_ingredient"])
                and normalize(m["strength"]) == normalize(med["strength"])
                and m["dosage_form"] == med["dosage_form"]]
        linked = {r["other"] for r in self.rows(
            "SELECT CASE WHEN medicine_id=? THEN alternative_id ELSE medicine_id END AS other "
            "FROM medicine_alternatives WHERE ? IN (medicine_id, alternative_id)", (med_id, med_id))}
        same_ids = {m["id"] for m in same}
        return same, [m for m in stock if m["id"] in linked - same_ids]

    # ---- sales -----------------------------------------------------------
    def complete_sale(self, cart, customer, discount, prescription_id=None):
        """cart is {medicine_id: quantity}. The whole sale is atomic."""
        def work():
            if not cart:
                raise SaleError("السلة فارغة")
            lines = []
            for med_id, qty in cart.items():
                med = self.medicine(med_id)
                if not med or not med["is_active"]:
                    raise SaleError("أحد الأدوية لم يعد متاحاً")
                if medicine_status(med) == "expired":
                    raise SaleError(f"لا يمكن بيع دواء منتهي الصلاحية: {med['trade_name_ar']}")
                if qty <= 0 or qty > med["quantity"]:
                    raise SaleError(f"الكمية غير متاحة: {med['trade_name_ar']}")
                lines.append((med, qty))
            subtotal = sum(m["selling_price"] * q for m, q in lines)
            if not 0 <= discount <= subtotal:
                raise SaleError("قيمة الخصم غير صحيحة")
            linked = None
            if prescription_id:
                if self.prescription(prescription_id)["status"] in ("cancelled", "dispensed"):
                    raise SaleError("الروشتة المرتبطة ملغاة أو صُرفت بالفعل؛ أفرغ السلة وأعد المحاولة")
            if prescription_id and self.rows(
                    "SELECT 1 FROM prescription_items WHERE prescription_id=? "
                    "AND pharmacist_confirmed=1 AND medicine_id IN (%s)"
                    % ",".join("?" * len(cart)), [prescription_id, *cart]):
                linked = prescription_id
            number = f"INV-{datetime.now():%Y%m%d}-{uuid.uuid4().hex[:6].upper()}"
            sale_id = self.db.execute(
                "INSERT INTO sales(invoice_number,created_at,customer_name,subtotal,discount,total,"
                "prescription_id) VALUES(?,?,?,?,?,?,?)",
                (number, datetime.now().isoformat(" ", "seconds"), customer, subtotal, discount,
                 subtotal - discount, linked)).lastrowid
            for med, qty in lines:
                self.db.execute(
                    "INSERT INTO sale_items(sale_id,medicine_id,quantity,unit_price,unit_cost,line_total)"
                    " VALUES(?,?,?,?,?,?)", (sale_id, med["id"], qty, med["selling_price"],
                                             med["purchase_price"], med["selling_price"] * qty))
                self.db.execute("UPDATE medicines SET quantity=quantity-? WHERE id=?", (qty, med["id"]))
                self._move(med["id"], -qty, "sale", sale_id)
                if linked:
                    self._dispense(linked, med["id"], qty)
            if linked:
                items = self.prescription_items(linked)
                done = all(i["medicine_id"] and i["dispensed_quantity"] >= (i["quantity"] or 1)
                           for i in items)
                self.set_rx_status(linked, "dispensed" if done else "partially_dispensed")
            return sale_id
        return self.transaction(work)

    def _dispense(self, rx_id, med_id, qty):
        for item in self.prescription_items(rx_id):
            if item["medicine_id"] == med_id and item["pharmacist_confirmed"] and qty > 0:
                take = min(qty, max(0, (item["quantity"] or 1) - item["dispensed_quantity"]))
                self.db.execute("UPDATE prescription_items SET dispensed_quantity=dispensed_quantity+? "
                                "WHERE id=?", (take, item["id"]))
                qty -= take

    def sales(self, start, end):
        return self.rows("SELECT * FROM sales WHERE date(created_at) BETWEEN ? AND ? "
                         "ORDER BY created_at DESC", (start, end))

    def sale(self, sale_id):
        head = self.rows("SELECT * FROM sales WHERE id=?", (sale_id,))[0]
        head["items"] = self.rows("SELECT s.*, m.trade_name_ar, m.strength FROM sale_items s "
                                  "JOIN medicines m ON m.id=s.medicine_id WHERE sale_id=?", (sale_id,))
        return head

    # ---- prescriptions ---------------------------------------------------
    def _insert_prescription(self, patient, doctor, text, file_path, source, code=None, origin="local"):
        code = code or "RX-" + uuid.uuid4().hex[:6].upper()
        rx_id = self.db.execute(
            "INSERT INTO prescriptions(reference_code,patient_name,doctor_name,file_path,raw_text,"
            "source,created_at,origin) VALUES(?,?,?,?,?,?,?,?)",
            (code, patient, doctor, file_path, text, source,
             datetime.now().isoformat(" ", "seconds"), origin)).lastrowid
        items = parse_prescription(text, self.medicines())
        self._write_items(rx_id, items)
        self.db.execute("UPDATE prescriptions SET auto_reply=? WHERE id=?",
                        (self.prescription_reply(items, False, bool(file_path), patient), rx_id))
        return rx_id

    @staticmethod
    def dose_schedule(frequency):
        """Suggested clock times worked out ONLY from the frequency written in the prescription."""
        text = normalize(frequency or "")
        if not text:
            return ""

        def clock(hour):
            hour %= 24
            return f"{hour % 12 or 12} {'ص' if hour < 12 else 'م'}"

        every = re.search(r"كل\s*(\d+)\s*ساع|every\s*(\d+)\s*hour", text)
        if every:
            n = int(every.group(1) or every.group(2))
            if 1 <= n <= 24:
                times = [clock(8 + n * i) for i in range(max(1, 24 // n))]
                return f"كل {n} ساعات ({len(times)} مرات يومياً، مثلاً {'، '.join(times)})"
            return ""
        patterns = ((r"\bprn\b", "عند الحاجة فقط"),
                    (r"\bqid\b|اربع مرات|4 مرات", "4 مرات يومياً (مثلاً 8 ص، 12 م، 4 م، 8 م)"),
                    (r"\btid\b|\btds\b|ثلاث مرات|3 مرات", "3 مرات يومياً (مثلاً 8 ص، 2 م، 8 م)"),
                    (r"\bbid\b|\bbd\b|مرتين|twice", "مرتين يومياً (مثلاً 8 ص و 8 م)"),
                    (r"\bod\b|مره|once|daily|يوميا", "مرة يومياً (مثلاً 8 ص)"))
        for pattern, schedule in patterns:
            if re.search(pattern, text):
                return schedule
        return ""

    def prescription_reply(self, items, reviewed, has_image=False, name=""):
        """Automatic answer for a prescription: availability, price, and the dosing written on it."""
        if self.setting("auto_reply") == "0":
            return ""
        phone, hours = self.setting("info_phone"), self.setting("info_hours")

        def build(with_schedule):
            lines, total, any_dose = [], 0, False
            for item in items:
                med = self.medicine(item["medicine_id"]) if item.get("medicine_id") else None
                need = item.get("quantity") or 1
                if med and medicine_status(med) in ("ok", "low"):
                    if med["quantity"] >= need:
                        cost = med["selling_price"] * need
                        total += cost
                        state = (f"متاح الآن، {need} × {money(med['selling_price'])} = {money(cost)}" if need > 1
                                 else f"متاح الآن بسعر {money(cost)}")
                    else:
                        state = "متاح لكن الكمية المطلوبة غير كافية حالياً"
                elif med:
                    state = "غير متاح حالياً (سيقترح الصيدلي البديل المناسب)"
                else:
                    state = "لم نتعرف عليه تلقائياً وسيراجعه الصيدلي"
                name_text = f"{med['trade_name_ar']} {med['strength']}".strip() if med else str(item["raw_line"])[:60]
                line = f"• {name_text}: {state}"
                dose = " - ".join(x for x in (item.get("dose"), item.get("frequency"), item.get("duration")) if x)
                for plain, nice in (("لمده", "لمدة"), ("ايام", "أيام"), ("يوميا", "يومياً"), ("مره", "مرة"),
                                    ("اسابيع", "أسابيع"), ("اسبوع", "أسبوع")):
                    dose = dose.replace(plain, nice)   # the parser stores normalized spelling
                if dose:
                    any_dose = True
                    line += f"\n   الجرعة (كما كُتبت في الروشتة): {dose}"
                    schedule = self.dose_schedule(item.get("frequency")) if with_schedule else ""
                    if schedule:
                        line += f"\n   مواعيد الأخذ: {schedule}"
                elif med:
                    line += "\n   لم تُذكر الجرعة؛ اسأل الصيدلي"
                lines.append(line)
            if not lines:
                what = "صورة روشتتك" if has_image else "روشتتك"
                body = f"استلمنا {what} وسيقرؤها الصيدلي ويرد عليك بالمتاح والسعر."
            else:
                head = "راجع الصيدلي روشتتك. التفاصيل:" if reviewed else "استلمنا روشتتك. التوافر والسعر المبدئي (تلقائي):"
                body = head + "\n" + "\n".join(lines)
                if total:
                    body += f"\nالإجمالي التقريبي للأدوية المتاحة: {money(total)}"
                if has_image and not reviewed:
                    body += "\nوسيراجع الصيدلي الصورة أيضاً."
                if any_dose and with_schedule:
                    body += "\nالمواعيد مقترحة من التكرار المكتوب في الروشتة؛ اتبع تعليمات الطبيب والصيدلي."
                if not reviewed:
                    body += "\nالنتيجة مبدئية وتحتاج تأكيد الصيدلي."
            tail = " ".join(x for x in ((hours + ".") if hours else "", f"للتأكد اتصل على {phone}." if phone else "") if x)
            welcome = self.welcome_text(name)
            return (welcome + "\n" if welcome else "") + body + ("\n" + tail if tail else "")

        text = build(True)
        if len(text) > 1500:          # the online table accepts at most 1500 characters
            text = build(False)
        return text[:1500]

    def add_prescription(self, patient, doctor, text, source_file, source):
        stored = None
        if source_file:
            RX_DIR.mkdir(parents=True, exist_ok=True)
            stored = uuid.uuid4().hex + Path(source_file).suffix.lower()
            shutil.copy2(source_file, RX_DIR / stored)
        return self.transaction(
            lambda: self._insert_prescription(patient, doctor, text, stored, source))

    def _write_items(self, rx_id, items):
        keys = ("raw_line", "medicine_id", "dose", "frequency", "duration", "quantity",
                "match_confidence", "dispensed_quantity", "pharmacist_confirmed")
        self.db.execute("DELETE FROM prescription_items WHERE prescription_id=?", (rx_id,))
        for item in items:
            self.db.execute(
                f"INSERT INTO prescription_items(prescription_id,{','.join(keys)}) "
                f"VALUES({','.join('?' * (len(keys) + 1))})", [rx_id] + [item[k] for k in keys])

    def save_items(self, rx_id, items):
        def work():
            self._write_items(rx_id, items)
            reviewed = items and all(i["pharmacist_confirmed"] for i in items)
            rx = self.prescription(rx_id)
            self.db.execute("UPDATE prescriptions SET auto_reply=? WHERE id=?", (
                self.prescription_reply(items, bool(reviewed), bool(rx["file_path"]), rx["patient_name"]), rx_id))
            if any(i["dispensed_quantity"] for i in items):
                self.set_rx_status(rx_id, "partially_dispensed")
            else:
                self.set_rx_status(rx_id, "reviewed" if reviewed else "new")
        self.transaction(work)

    def prescriptions(self):
        return self.rows("SELECT * FROM prescriptions ORDER BY id DESC")

    def prescription(self, rx_id):
        return self.rows("SELECT * FROM prescriptions WHERE id=?", (rx_id,))[0]

    def prescription_items(self, rx_id):
        return self.rows("SELECT * FROM prescription_items WHERE prescription_id=? ORDER BY id", (rx_id,))

    def set_rx_status(self, rx_id, status):
        self.db.execute("UPDATE prescriptions SET status=? WHERE id=?", (status, rx_id))

    # ---- customer inquiries and offers -------------------------------------
    def add_inquiry(self, kind, question, name="", phone=""):
        code = "Q-" + uuid.uuid4().hex[:6].upper()
        self.db.execute(
            "INSERT INTO inquiries(reference_code,kind,question,customer_name,phone,created_at,auto_reply) "
            "VALUES(?,?,?,?,?,?,?)",
            (code, kind, question, name, phone, datetime.now().isoformat(" ", "seconds"),
             self.auto_reply_text(kind, question, name)))
        return code

    def welcome_text(self, name=""):
        """Greeting that opens every automatic reply; {name} becomes the customer's name."""
        text = (self.setting("welcome_message") or "").strip()
        return text.replace("{name}", (name or "").strip() or "عزيزي العميل") if text else ""

    def auto_reply_text(self, kind, question, name=""):
        """First automatic answer: facts only (hours, availability, price, delivery). Never medical advice."""
        if self.setting("auto_reply") == "0":
            return ""
        text = normalize(question)
        parts = [self.welcome_text(name), "وصل سؤالك للصيدلية وسيرد عليك الصيدلي في أقرب وقت."]
        if self.setting("info_hours"):
            parts.append(self.setting("info_hours") + ".")
        seen = set()
        for score, med in match_medicines(question, self.medicines()):
            if score < 0.8 or med["id"] in seen or len(seen) >= 3:
                continue
            seen.add(med["id"])
            name = f"{med['trade_name_ar']} {med['strength']}".strip()
            if medicine_status(med) in ("ok", "low"):
                parts.append(f"«{name}»: متاح الآن بسعر {money(med['selling_price'])}.")
            else:
                parts.append(f"«{name}»: غير متاح حالياً، وسيقترح عليك الصيدلي البديل المناسب.")
            if med["requires_prescription"]:
                parts.append("ويُصرف بروشتة طبية فقط.")
        topics = ((("توصيل", "دليفري", "ديليفري", "delivery", "يوصل", "بيوصل"),
                   "نوفر خدمة التوصيل للمنازل؛ اتصل أو ابعت واتساب لتأكيد طلبك."),
                  (("ضغط", "سكر", "وزن", "قياس"), "نوفر متابعة الضغط والسكر والوزن في الصيدلية."),
                  (("استشار",), "نقدم استشارات طبية ودوائية مجانية."),
                  (("عنوان", "فين", "موقع"),
                   f"عنواننا: {self.setting('info_address')}." if self.setting("info_address") else ""))
        for words, reply in topics:
            if reply and any(normalize(w) in text for w in words):
                parts.append(reply)
        if kind == "condition":
            parts.append("لا نقترح دواءً قبل مراجعة الصيدلي؛ لا تتناول أي دواء دون استشارة الصيدلي أو الطبيب.")
        phone = self.setting("info_phone")
        parts.append((f"للأمور العاجلة اتصل على {phone}. " if phone else "") + "وللطوارئ الطبية اتصل بالإسعاف 123.")
        return " ".join(p for p in parts if p)[:1400]

    def inquiries(self):
        return self.rows("SELECT * FROM inquiries ORDER BY CASE status WHEN 'new' THEN 0 "
                         "WHEN 'answered' THEN 1 ELSE 2 END, id DESC")

    def inquiry(self, inquiry_id):
        return self.rows("SELECT * FROM inquiries WHERE id=?", (inquiry_id,))[0]

    def inquiry_by_code(self, code):
        found = self.rows("SELECT * FROM inquiries WHERE reference_code=?", (code.strip().upper(),))
        return found[0] if found else None

    def prescription_by_code(self, code):
        found = self.rows("SELECT * FROM prescriptions WHERE reference_code=?", (code.strip().upper(),))
        return found[0] if found else None

    def answer_inquiry(self, inquiry_id, answer):
        self.db.execute("UPDATE inquiries SET answer=?, status='answered', answered_at=? WHERE id=?",
                        (answer, datetime.now().isoformat(" ", "seconds"), inquiry_id))

    def close_inquiry(self, inquiry_id):
        self.db.execute("UPDATE inquiries SET status='closed' WHERE id=?", (inquiry_id,))

    def new_inquiries(self):
        return self.db.execute("SELECT COUNT(*) FROM inquiries WHERE status='new'").fetchone()[0]

    def incoming_count(self):
        """New customer questions plus unreviewed prescriptions sent from the kiosk."""
        kiosk_rx = self.db.execute("SELECT COUNT(*) FROM prescriptions WHERE source='kiosk' "
                                   "AND status='new'").fetchone()[0]
        return self.new_inquiries() + kiosk_rx

    def offers(self, active_only=False):
        sql = ("SELECT o.*, m.trade_name_ar AS med_name, m.quantity AS med_qty, "
               "m.expiry_date AS med_expiry FROM offers o LEFT JOIN medicines m ON m.id=o.medicine_id")
        args = ()
        if active_only:
            sql += " WHERE o.is_active=1 AND ? BETWEEN o.starts_on AND o.ends_on"
            args = (date.today().isoformat(),)
        return self.rows(sql + " ORDER BY o.ends_on, o.id", args)

    def save_offer(self, data, offer_id=None):
        keys = list(data)
        if offer_id is None:
            self.db.execute(f"INSERT INTO offers({','.join(keys)}) VALUES({','.join('?' * len(keys))})",
                            [data[k] for k in keys])
        else:
            self.db.execute(f"UPDATE offers SET {','.join(k + '=?' for k in keys)} WHERE id=?",
                            [data[k] for k in keys] + [offer_id])

    def delete_offer(self, offer_id):
        self.db.execute("DELETE FROM offers WHERE id=?", (offer_id,))

    # ---- customer web page sync ----------------------------------------------
    def catalog_rows(self):
        """What customers may see online: availability and price, never stock counts or costs."""
        rows = []
        for m in self.medicines():
            rows.append({
                "id": m["id"], "name_ar": m["trade_name_ar"], "name_en": m["trade_name_en"],
                "active_ingredient": m["active_ingredient"], "strength": m["strength"],
                "form": m["dosage_form"], "category": m["category"],
                "available": medicine_status(m) in ("ok", "low"), "price": m["selling_price"],
                "requires_rx": bool(m["requires_prescription"]), "imported": bool(m["is_imported"]),
                "search_text": normalize(" ".join((m["trade_name_ar"], m["trade_name_en"],
                                                   m["active_ingredient"], m["category"], m["dosage_form"])))})
        return rows

    def offer_rows(self):
        today = date.today().isoformat()
        rows = []
        for o in self.offers(active_only=True):
            ready = o["med_name"] is None or (o["med_qty"] > 0 and o["med_expiry"] >= today)
            rows.append({"id": o["id"], "title": o["title"], "description": o["description"],
                         "product": o["med_name"] or "", "old_price": o["old_price"],
                         "offer_price": o["offer_price"], "ends_on": o["ends_on"], "available": ready})
        return rows

    def import_web_inquiry(self, row):
        """Store a question sent from the web page. Returns True if it was new."""
        code = str(row.get("code", ""))
        question = str(row.get("question", "")).strip()[:1000]
        if not re.fullmatch(r"Q-[0-9A-F]{8}", code) or len(question) < 3:
            return False
        kind = row.get("kind") if row.get("kind") in INQUIRY_KINDS else "other"
        phone = re.sub(r"\D", "", str(row.get("phone", "")))[:15]
        cursor = self.db.execute(
            "INSERT OR IGNORE INTO inquiries(reference_code,kind,question,customer_name,phone,created_at,origin,"
            "auto_reply) VALUES(?,?,?,?,?,?,'web',?)",
            (code, kind, question, str(row.get("customer_name", "")).strip()[:80], phone,
             datetime.now().isoformat(" ", "seconds"),
             self.auto_reply_text(kind, question, str(row.get("customer_name", "")))))
        return cursor.rowcount > 0

    def import_web_prescription(self, row, data):
        """Store a prescription sent from the web page; only real JPEG/PNG images are kept."""
        code = str(row.get("code", ""))
        text = str(row.get("note_text", "")).strip()[:3000]
        if not re.fullmatch(r"RX-[0-9A-F]{8}", code) or self.prescription_by_code(code):
            return False
        stored = None
        if data and len(data) <= MAX_UPLOAD:
            ext = (".jpg" if data.startswith(b"\xff\xd8\xff")
                   else ".png" if data.startswith(b"\x89PNG\r\n\x1a\n") else None)
            if ext:
                RX_DIR.mkdir(parents=True, exist_ok=True)
                stored = uuid.uuid4().hex + ext
                (RX_DIR / stored).write_bytes(data)
        if not stored and not text:
            return False
        self.transaction(lambda: self._insert_prescription(
            str(row.get("patient_name", "")).strip()[:80], "", text, stored, "kiosk", code, "web"))
        return True

    def web_updates(self):
        """Replies and statuses to publish so customers can follow their requests."""
        since = (date.today() - timedelta(days=WEB_RETENTION_DAYS)).isoformat()
        inquiries = self.rows(
            "SELECT reference_code AS code, status, answer, answered_at, auto_reply FROM inquiries "
            "WHERE origin='web' AND date(created_at)>=?", (since,))
        prescriptions = self.rows(
            "SELECT reference_code AS code, status, auto_reply FROM prescriptions "
            "WHERE origin='web' AND date(created_at)>=?", (since,))
        return inquiries, prescriptions

    # ---- dashboard -------------------------------------------------------
    def alerts(self):
        soon = (date.today() + timedelta(days=EXPIRY_WARNING_DAYS)).isoformat()
        found = []
        for med in self.medicines():
            state = medicine_status(med)
            if state != "ok":
                found.append((med, STATUS[state][0], STATUS[state][1]))
            if state != "expired" and med["expiry_date"] <= soon:
                found.append((med, "قرب انتهاء الصلاحية", "#D97706"))
        return found

    def week_sales(self):
        days = [date.today() - timedelta(days=n) for n in range(6, -1, -1)]
        totals = {r["d"]: r["t"] for r in self.rows(
            "SELECT date(created_at) d, SUM(total) t FROM sales WHERE date(created_at)>=? GROUP BY d",
            (days[0].isoformat(),))}
        return [(d, totals.get(d.isoformat(), 0)) for d in days]

    def backup(self, target):
        copy = sqlite3.connect(str(target))
        try:
            self.db.backup(copy)
        finally:
            copy.close()

    def restore(self, source):
        other = sqlite3.connect(Path(source).resolve().as_uri() + "?mode=ro", uri=True)
        try:
            names = {r[0] for r in other.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            # Backups from older versions have no inquiries/offers tables; _migrate adds them.
            needed = set(re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", SCHEMA)) - {"inquiries", "offers"}
            if not needed <= names or other.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("ملف النسخة الاحتياطية غير صالح")
            self.backup(DATA_DIR / f"before-restore-{datetime.now():%Y%m%d%H%M%S}.db")
            other.backup(self.db)
        finally:
            other.close()
        self._migrate()


# --------------------------------------------------------------------------
# Customer web page sync (Supabase REST). Customers talk to the cloud; this app pulls
# their questions/prescriptions and publishes availability and replies.
# --------------------------------------------------------------------------
CODE_Q = re.compile(r"Q-[0-9A-F]{8}")
CODE_RX = re.compile(r"RX-[0-9A-F]{8}")


class CloudError(Exception):
    pass


def load_cloud_config():
    try:
        return json.loads(CLOUD_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_cloud_config(config):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CLOUD_FILE.write_text(json.dumps(config), encoding="utf-8")


class Cloud:
    def __init__(self, url, key, transport=None):
        url = (url or "").strip().rstrip("/")
        local = re.match(r"http://(localhost|127\.0\.0\.1)(:\d+)?(/|$)", url)
        if not (url.startswith("https://") or local) or not (key or "").strip():
            raise CloudError("رابط الخادم يجب أن يبدأ بـ https:// ويلزم إدخال المفتاح")
        self.url, self.key = url, key.strip()
        self.transport = transport or self._http

    def _http(self, method, path, body=None, headers=None):
        request = urllib.request.Request(self.url + path, data=body, method=method, headers=headers or {})
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()
        except (urllib.error.URLError, OSError):
            raise CloudError("تعذر الاتصال بالإنترنت أو بالخادم")

    def headers(self, extra=None):
        merged = {"apikey": self.key, "Authorization": "Bearer " + self.key}
        merged.update(extra or {})
        return merged

    def call(self, method, path, payload=None, prefer=None):
        body, extra = None, {}
        if payload is not None:
            body, extra["Content-Type"] = json.dumps(payload).encode("utf-8"), "application/json"
        if prefer:
            extra["Prefer"] = prefer
        status, data = self.transport(method, path, body, self.headers(extra))
        if status not in (200, 201, 204):
            raise CloudError(f"رفض الخادم الطلب (رمز {status}). تأكد من الرابط والمفتاح ومن تنفيذ ملف SQL")
        return json.loads(data) if data else None

    def test(self):
        self.call("GET", "/rest/v1/catalog?select=id&limit=1")

    def remote_ids(self, table):
        ids, offset = set(), 0
        while True:  # the server returns at most 1000 rows per request
            page = self.call("GET", f"/rest/v1/{table}?select=id&order=id&limit=1000&offset={offset}") or []
            ids |= {row["id"] for row in page}
            if len(page) < 1000:
                return ids
            offset += 1000

    def sync_table(self, table, rows):
        for i in range(0, len(rows), 200):
            self.call("POST", f"/rest/v1/{table}?on_conflict=id", rows[i:i + 200],
                      "resolution=merge-duplicates,return=minimal")
        stale = sorted(self.remote_ids(table) - {row["id"] for row in rows})
        for i in range(0, len(stale), 100):
            ids = ",".join(str(int(x)) for x in stale[i:i + 100])
            self.call("DELETE", f"/rest/v1/{table}?id=in.({ids})", prefer="return=minimal")

    def fetch_new(self):
        """Network only (runs in a worker thread): new questions, prescriptions and their images."""
        inquiries = self.call("GET", "/rest/v1/inquiries?imported=eq.false&order=created_at.asc&limit=50") or []
        uploads = self.call("GET", "/rest/v1/prescription_uploads?imported=eq.false&order=created_at.asc&limit=20") or []
        files = {}
        for row in uploads:
            code, path = str(row.get("code", "")), str(row.get("file_path") or "")
            if CODE_RX.fullmatch(code) and path == code + ".jpg":
                status, data = self.transport("GET", "/storage/v1/object/rx/" + path, None, self.headers())
                if status == 200 and len(data) <= MAX_UPLOAD:
                    files[code] = data
        return {"inquiries": inquiries, "uploads": uploads, "files": files}

    def push(self, payload, imported_q, imported_rx):
        """Network only: publish catalog/offers, mark imports, publish replies, purge old data."""
        try:
            self.sync_table("catalog", payload["catalog"])
        except CloudError:
            # An older online table has no "imported" column yet: publish without it.
            self.sync_table("catalog", [{k: v for k, v in r.items() if k != "imported"} for r in payload["catalog"]])
        self.sync_table("offers", payload["offers"])
        if imported_q:
            self.call("PATCH", "/rest/v1/inquiries?code=in.(" + ",".join(imported_q) + ")",
                      {"imported": True}, "return=minimal")
        if imported_rx:
            self.call("PATCH", "/rest/v1/prescription_uploads?code=in.(" + ",".join(imported_rx) + ")",
                      {"imported": True}, "return=minimal")
            # The image now lives on the pharmacy computer; remove the online copy.
            self.call("DELETE", "/storage/v1/object/rx", {"prefixes": [c + ".jpg" for c in imported_rx]})
        for item in payload["inquiries"]:
            self.call("PATCH", f"/rest/v1/inquiries?code=eq.{item['code']}",
                      {"status": item["status"], "answer": item["answer"], "answered_at": item["answered_at"],
                       "auto_reply": item["auto_reply"]}, "return=minimal")
        for item in payload["prescriptions"]:
            self.call("PATCH", f"/rest/v1/prescription_uploads?code=eq.{item['code']}",
                      {"status": item["status"], "auto_reply": item["auto_reply"]}, "return=minimal")
        cutoff = quote((datetime.now() - timedelta(days=WEB_RETENTION_DAYS)).strftime("%Y-%m-%dT%H:%M:%S"))
        for table in ("inquiries", "prescription_uploads"):
            self.call("DELETE", f"/rest/v1/{table}?imported=eq.true&created_at=lt.{cutoff}", prefer="return=minimal")


def apply_fetched(store, fetched):
    """Main thread: save what customers sent. Returns (inquiry codes, prescription codes, new count)."""
    done_q, done_rx, new = [], [], 0
    for row in fetched["inquiries"]:
        code = str(row.get("code", ""))
        if CODE_Q.fullmatch(code):
            new += store.import_web_inquiry(row)
            done_q.append(code)
    for row in fetched["uploads"]:
        code = str(row.get("code", ""))
        if not CODE_RX.fullmatch(code):
            continue
        if row.get("file_path") and code not in fetched["files"]:
            continue  # image download failed: try again on the next sync instead of losing it
        new += store.import_web_prescription(row, fetched["files"].get(code))
        done_rx.append(code)
    return done_q, done_rx, new


def build_payload(store):
    inquiries, prescriptions = store.web_updates()
    return {"catalog": store.catalog_rows(), "offers": store.offer_rows(),
            "inquiries": inquiries, "prescriptions": prescriptions}


class Worker(QThread):
    """Runs network calls off the UI thread."""
    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, task):
        super().__init__()
        self.task = task

    def run(self):
        try:
            self.succeeded.emit(self.task())
        except CloudError as error:
            self.failed.emit(str(error))
        except Exception:
            logging.exception("Sync failed")
            self.failed.emit("حدث خطأ غير متوقع أثناء المزامنة")


# --------------------------------------------------------------------------
# Reusable widgets
# --------------------------------------------------------------------------
def button(text, slot, kind=None):
    btn = QPushButton(text)
    if kind:
        btn.setProperty("kind", kind)
    btn.setCursor(Qt.PointingHandCursor)
    btn.setAutoDefault(False)
    btn.clicked.connect(lambda _=False: slot())
    return btn


def label(text, name=None):
    widget = QLabel(text)
    widget.setWordWrap(True)
    if name:
        widget.setObjectName(name)
    return widget


def row(*widgets):
    layout = QHBoxLayout()
    for widget in widgets:
        if widget is None:
            layout.addStretch()
        else:
            layout.addWidget(widget)
    return layout


def info(parent, text):
    box = QMessageBox(QMessageBox.Information, APP_NAME, text, parent=parent)
    box.addButton("حسناً", QMessageBox.AcceptRole)
    box.exec_()


def confirm(parent, text):
    box = QMessageBox(QMessageBox.Question, APP_NAME, text, parent=parent)
    yes = box.addButton("نعم", QMessageBox.YesRole)
    box.setDefaultButton(box.addButton("لا", QMessageBox.NoRole))
    box.exec_()
    return box.clickedButton() == yes


def ask_text(parent, text, password=False):
    dialog = QInputDialog(parent)
    dialog.setWindowTitle(APP_NAME)
    dialog.setLabelText(text)
    dialog.setOkButtonText("موافق")
    dialog.setCancelButtonText("إلغاء")
    if password:
        dialog.setTextEchoMode(QLineEdit.Password)
    return (dialog.textValue().strip(), True) if dialog.exec_() else ("", False)


def dialog_buttons(dialog, accept, ok_text="حفظ"):
    box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    box.button(QDialogButtonBox.Ok).setText(ok_text)
    box.button(QDialogButtonBox.Cancel).setText("إلغاء")
    box.accepted.connect(accept)
    box.rejected.connect(dialog.reject)
    return box


class SortItem(QTableWidgetItem):
    def __init__(self, text, key):
        super().__init__(text)
        self.key = key

    def __lt__(self, other):
        return self.key < getattr(other, "key", other.text())


def make_table(headers):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    # Keep the query order until the user clicks a header.
    table.horizontalHeader().setSortIndicator(-1, Qt.AscendingOrder)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(40)
    table.setAlternatingRowColors(True)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setSelectionMode(QAbstractItemView.SingleSelection)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    return table


def fill_table(table, rows):
    """rows: [(row_id, [cell, ...])]; a cell is a value or (text, sort_key, color)."""
    keep = selected_id(table)
    table.setSortingEnabled(False)
    table.setRowCount(0)
    table.setRowCount(len(rows))
    for r, (row_id, cells) in enumerate(rows):
        for c, cell in enumerate(cells):
            color = None
            if isinstance(cell, tuple):
                text, key, color = cell
            else:
                text, key = str(cell), cell if isinstance(cell, (int, float)) else str(cell)
            item = SortItem(text, key)
            item.setTextAlignment(Qt.AlignCenter)
            item.setData(Qt.UserRole, row_id)
            if color:
                item.setForeground(QColor(color))
            table.setItem(r, c, item)
    table.setSortingEnabled(True)
    for r in range(table.rowCount()):
        if keep is not None and table.item(r, 0).data(Qt.UserRole) == keep:
            # selectRow() can silently do nothing in right-to-left tables.
            table.setCurrentCell(r, 0)


def selected_id(table):
    chosen = table.selectionModel().selectedRows()
    if not chosen or table.item(chosen[0].row(), 0) is None:
        return None
    return table.item(chosen[0].row(), 0).data(Qt.UserRole)


def price_cell(value):
    return money(value), value, None


def status_cell(med):
    text, color = STATUS[medicine_status(med)]
    return text, text, color


def logo(size):
    """The pharmacy logo cut to a circle (a drawn cross is used if the image file is missing)."""
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    source = QPixmap(str(BASE_DIR / "assets" / "logo.jpg"))
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    if not source.isNull():
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        side = min(source.width(), source.height()) * 0.965  # trims the pale corners around the ring
        clip = QPainterPath()
        clip.addEllipse(0, 0, size, size)
        p.setClipPath(clip)
        p.drawPixmap(QRectF(0, 0, size, size), source,
                     QRectF((source.width() - side) / 2, (source.height() - side) / 2, side, side))
        p.end()
        return pix
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("white"))
    p.drawEllipse(0, 0, size, size)
    p.setBrush(QColor("#D62839"))
    for rect in (QRectF(.39, .18, .22, .64), QRectF(.18, .39, .64, .22)):
        p.drawRoundedRect(QRectF(rect.x() * size, rect.y() * size, rect.width() * size,
                                 rect.height() * size), size * .05, size * .05)
    p.end()
    return pix


class Banner(QWidget):
    """The shop-front photo cropped to the sign band, with rounded corners."""

    def __init__(self, height, offset=16):
        super().__init__()
        self.photo = QPixmap(str(BASE_DIR / "assets" / "storefront.jpg"))
        self.offset = offset
        self.setFixedHeight(height)
        self.setVisible(not self.photo.isNull())

    def paintEvent(self, _):
        if self.photo.isNull() or self.width() < 10:
            return
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 14, 14)
        p.setClipPath(clip)
        # Show the whole sign band (logo + name) at the widget's height, centred; the sides take the
        # sign's own navy so it reads as one banner on any window width.
        band_top, band_h = 8, 192
        shown_w = self.photo.width() * self.height() / band_h
        p.fillRect(self.rect(), self.photo.toImage().pixelColor(24, 100))
        target = QRectF((self.width() - shown_w) / 2, 0, shown_w, self.height())
        p.drawPixmap(target, self.photo, QRectF(0, band_top, self.photo.width(), band_h))


def make_splash():
    pix = QPixmap(560, 380)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("white"))
    p.drawRoundedRect(0, 0, 560, 380, 24, 24)
    p.drawPixmap(180, 20, logo(200))
    p.setPen(QColor("#1F3C77"))
    p.setFont(QFont("Segoe UI", 16, QFont.Bold))
    p.drawText(QRectF(0, 235, 560, 50), Qt.AlignCenter, APP_NAME)
    p.setPen(QColor("#6B7280"))
    p.setFont(QFont("Segoe UI", 11))
    p.drawText(QRectF(0, 290, 560, 40), Qt.AlignCenter, "جارٍ التحميل...")
    p.end()
    return QSplashScreen(pix)


class BarChart(QWidget):
    def __init__(self):
        super().__init__()
        self.data = []
        self.setMinimumHeight(130)

    def set_data(self, data):
        self.data = data
        self.update()

    def paintEvent(self, _):
        if not self.data:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        top = max(1, max(v for _, v in self.data))
        slot, height = self.width() / len(self.data), self.height() - 50
        for i, (day, value) in enumerate(self.data):
            x = self.width() - (i + 1) * slot  # oldest day on the right (RTL)
            bar = height * value / top
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#D62839" if day == date.today() else "#1F3C77"))
            p.drawRoundedRect(QRectF(x + slot * .2, 25 + height - bar, slot * .6, bar), 5, 5)
            p.setPen(QColor("#374151"))
            p.drawText(QRectF(x, height - bar, slot, 22), Qt.AlignCenter, f"{value / 100:,.0f}")
            p.drawText(QRectF(x, height + 27, slot, 22), Qt.AlignCenter, f"{day:%d/%m}")


# --------------------------------------------------------------------------
# Dialogs
# --------------------------------------------------------------------------
class MedicineDialog(QDialog):
    def __init__(self, store, med=None, parent=None):
        super().__init__(parent)
        self.store, self.med = store, med
        self.setWindowTitle("تعديل دواء" if med else "إضافة دواء")
        self.setMinimumWidth(480)
        form = QFormLayout(self)
        self.name_ar, self.name_en, self.active = QLineEdit(), QLineEdit(), QLineEdit()
        self.strength, self.barcode, self.shelf = QLineEdit(), QLineEdit(), QLineEdit()
        for field in (self.name_en, self.active, self.strength, self.barcode):
            field.setLayoutDirection(Qt.LeftToRight)
        self.form_box, self.category = QComboBox(), QComboBox()
        self.form_box.addItems(FORMS)
        for cat in store.categories():
            self.category.addItem(cat["name_ar"], cat["id"])
        self.buy, self.sell = QDoubleSpinBox(), QDoubleSpinBox()
        for spin in (self.buy, self.sell):
            spin.setRange(0, 1_000_000)
            spin.setSuffix(" ج.م")
        self.qty, self.low = QSpinBox(), QSpinBox()
        for spin in (self.qty, self.low):
            spin.setRange(0, 1_000_000)
        self.low.setValue(10)
        self.expiry = QDateEdit(QDate.currentDate().addYears(1))
        self.expiry.setCalendarPopup(True)
        self.expiry.setDisplayFormat("yyyy-MM-dd")
        self.rx = QCheckBox("يصرف بروشتة فقط")
        self.imported = QCheckBox("دواء مستورد")
        for title, widget in (
                ("الاسم بالعربية *", self.name_ar), ("الاسم بالإنجليزية *", self.name_en),
                ("المادة الفعالة *", self.active), ("التركيز", self.strength),
                ("الشكل الدوائي", self.form_box), ("التصنيف", self.category),
                ("الباركود", self.barcode), ("سعر الشراء", self.buy), ("سعر البيع", self.sell),
                ("الكمية", self.qty), ("حد إعادة الطلب", self.low), ("تاريخ الانتهاء", self.expiry),
                ("مكان الرف", self.shelf), ("", self.rx), ("", self.imported)):
            form.addRow(title, widget)
        if med:
            self.name_ar.setText(med["trade_name_ar"])
            self.name_en.setText(med["trade_name_en"])
            self.active.setText(med["active_ingredient"])
            self.strength.setText(med["strength"])
            self.barcode.setText(med["barcode"] or "")
            self.shelf.setText(med["shelf_location"])
            self.form_box.setCurrentText(med["dosage_form"])
            self.category.setCurrentIndex(self.category.findData(med["category_id"]))
            self.buy.setValue(med["purchase_price"] / 100)
            self.sell.setValue(med["selling_price"] / 100)
            self.qty.setValue(med["quantity"])
            self.low.setValue(med["reorder_level"])
            self.expiry.setDate(QDate.fromString(med["expiry_date"], "yyyy-MM-dd"))
            self.rx.setChecked(bool(med["requires_prescription"]))
            self.imported.setChecked(bool(med["is_imported"]))
        form.addRow(dialog_buttons(self, self.save))

    def save(self):
        data = {
            "trade_name_ar": self.name_ar.text().strip(), "trade_name_en": self.name_en.text().strip(),
            "active_ingredient": self.active.text().strip(), "strength": self.strength.text().strip(),
            "dosage_form": self.form_box.currentText(), "category_id": self.category.currentData(),
            "barcode": self.barcode.text().strip() or None,
            "purchase_price": round(self.buy.value() * 100),
            "selling_price": round(self.sell.value() * 100), "quantity": self.qty.value(),
            "reorder_level": self.low.value(),
            "expiry_date": self.expiry.date().toString("yyyy-MM-dd"),
            "shelf_location": self.shelf.text().strip(),
            "requires_prescription": int(self.rx.isChecked()), "is_imported": int(self.imported.isChecked())}
        if not (data["trade_name_ar"] and data["trade_name_en"] and data["active_ingredient"]):
            return info(self, "يرجى إدخال جميع الحقول المطلوبة (*)")
        if data["selling_price"] <= 0:
            return info(self, "يرجى إدخال سعر بيع أكبر من صفر")
        if data["selling_price"] < data["purchase_price"] and not confirm(
                self, "سعر البيع أقل من سعر الشراء. هل تريد المتابعة؟"):
            return
        try:
            self.store.save_medicine(data, self.med["id"] if self.med else None)
        except sqlite3.IntegrityError:
            return info(self, "تعذر الحفظ: الباركود مستخدم لدواء آخر")
        self.accept()


def alternatives_text(store, med_id):
    same, linked = store.alternatives(med_id)

    def lines(items):
        return "\n".join(f"• {m['trade_name_ar']} {m['strength']} - {money(m['selling_price'])}"
                         for m in items) or "لا يوجد"

    return (f"نفس المادة الفعالة والتركيز والشكل:\n{lines(same)}\n\n"
            f"بدائل أضافها الصيدلي:\n{lines(linked)}\n\n{CONSULT_NOTE}")


def show_receipt(parent, sale):
    # Qt rich text lays table columns left to right, so cells are listed in reverse.
    rows = "".join(
        f"<tr><td>{money(i['line_total'])}</td><td>{money(i['unit_price'])}</td><td>{i['quantity']}</td>"
        f"<td>{html.escape(i['trade_name_ar'] + ' ' + i['strength'])}</td></tr>" for i in sale["items"])
    body = (f"<div dir='rtl' align='center'><img src='logo.png' width='84' height='84'><br>"
            f"<h2>{APP_NAME}</h2><p>فاتورة: {sale['invoice_number']}<br>"
            f"{sale['created_at']}<br>العميل: {html.escape(sale['customer_name'] or '-')}</p>"
            "<table width='100%' border='1' cellspacing='0' cellpadding='5'><tr><th>الإجمالي</th>"
            f"<th>السعر</th><th>الكمية</th><th>الصنف</th></tr>{rows}</table>"
            f"<p>المجموع: {money(sale['subtotal'])}<br>الخصم: {money(sale['discount'])}</p>"
            f"<h3>الصافي: {money(sale['total'])}</h3><p>مع تمنياتنا بالشفاء العاجل</p></div>")

    def document():
        doc = QTextDocument()
        option = QTextOption()
        option.setTextDirection(Qt.RightToLeft)
        doc.setDefaultTextOption(option)
        doc.addResource(QTextDocument.ImageResource, QUrl("logo.png"), logo(168).toImage())
        doc.setHtml(body)
        return doc

    def preview():
        printer = QPrinter(QPrinter.HighResolution)
        window = QPrintPreviewDialog(printer, dialog)
        window.paintRequested.connect(lambda p: document().print_(p))
        window.exec_()

    def pdf():
        path, _ = QFileDialog.getSaveFileName(dialog, "حفظ PDF", sale["invoice_number"] + ".pdf", "PDF (*.pdf)")
        if path:
            printer = QPrinter(QPrinter.HighResolution)
            printer.setOutputFormat(QPrinter.PdfFormat)
            printer.setOutputFileName(path)
            document().print_(printer)

    dialog = QDialog(parent)
    dialog.setWindowTitle("الفاتورة")
    dialog.resize(560, 620)
    layout = QVBoxLayout(dialog)
    view = QTextBrowser()
    shown = document()
    shown.setParent(view)
    view.setDocument(shown)
    layout.addWidget(view)
    layout.addLayout(row(button("معاينة وطباعة", preview), button("حفظ PDF", pdf, "light"), None,
                         button("إغلاق", dialog.accept, "light")))
    dialog.exec_()


class PrescriptionInput(QDialog):
    """Used by both staff and kiosk."""

    def __init__(self, store, source, parent=None):
        super().__init__(parent)
        self.store, self.source, self.file, self.rx_id = store, source, None, None
        self.setWindowTitle("روشتة جديدة")
        self.resize(560, 520)
        layout = QVBoxLayout(self)
        self.patient, self.doctor = QLineEdit(), QLineEdit()
        form = QFormLayout()
        form.addRow("اسم المريض", self.patient)
        form.addRow("اسم الطبيب", self.doctor)
        layout.addLayout(form)
        layout.addWidget(label("اكتب كل دواء في سطر، أو ارفع صورة/ملف نصي:"))
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("مثال: Augmentin 1g BID لمدة 7 أيام")
        layout.addWidget(self.text)
        self.file_label = label("")
        layout.addWidget(button("رفع ملف", self.upload, "light"))
        layout.addWidget(self.file_label)
        layout.addWidget(label("الصور لا تُقرأ آلياً؛ يقوم الصيدلي بإدخال الأصناف منها.", "note"))
        layout.addWidget(dialog_buttons(self, self.save, "إرسال"))

    def upload(self):
        path, _ = QFileDialog.getOpenFileName(self, "اختر الروشتة", "", "روشتة (*.png *.jpg *.jpeg *.txt)")
        if not path:
            return
        if path.lower().endswith(".txt"):
            data = Path(path).read_bytes()[:100_000]
            for encoding in ("utf-8-sig", "cp1256"):
                try:
                    self.text.setPlainText(data.decode(encoding))
                    break
                except UnicodeDecodeError:
                    continue
            else:
                return info(self, "تعذر قراءة الملف النصي")
            self.file = None
        else:
            if QPixmap(path).isNull():
                return info(self, "ملف الصورة غير صالح")
            self.file = path
        self.file_label.setText("تم اختيار: " + Path(path).name)

    def save(self):
        text = self.text.toPlainText().strip()
        if not text and not self.file:
            return info(self, "أدخل نص الروشتة أو ارفع ملفاً")
        self.rx_id = self.store.add_prescription(
            self.patient.text().strip(), self.doctor.text().strip(), text, self.file, self.source)
        self.accept()


# --------------------------------------------------------------------------
# Pages
# --------------------------------------------------------------------------
class Page(QWidget):
    def __init__(self, app, title):
        super().__init__()
        self.app, self.store = app, app.store
        self.setObjectName("page")
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(20, 16, 20, 16)
        self.box.setSpacing(12)
        self.box.addWidget(label(title, "title"))

    def refresh(self):
        pass


class DashboardPage(Page):
    def __init__(self, app):
        super().__init__(app, "لوحة التحكم")
        self.box.addWidget(Banner(120))
        grid = QGridLayout()
        self.values = []
        titles = ["مبيعات اليوم", "فواتير اليوم", "الأدوية المسجلة", "مخزون منخفض", "غير متوفر",
                  "منتهي أو قارب الانتهاء", "روشتات قيد الانتظار"]
        accents = ["#1F3C77", "#1F3C77", "#1F3C77", "#D97706", "#DC2626", "#D97706", "#2F5BB7"]
        for i, title in enumerate(titles):
            card = QFrame()
            card.setObjectName("card")
            card.setStyleSheet(f"#card {{ border-right: 6px solid {accents[i]}; }}")
            card.setMinimumHeight(74)
            inner = QVBoxLayout(card)
            value = label("0", "cardValue")
            inner.addWidget(label(title))
            inner.addWidget(value)
            self.values.append(value)
            grid.addWidget(card, i // 4, i % 4)
        quick = QWidget()
        actions = QVBoxLayout(quick)
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(4)
        for text, slot, kind in (("بيع جديد", lambda: app.go(1), None), ("إضافة دواء", app.new_medicine, "light"),
                                 ("روشتة جديدة", app.new_prescription, "light")):
            quick_btn = button(text, slot, kind)
            quick_btn.setMinimumHeight(26)
            quick_btn.setStyleSheet("padding: 3px 10px; font-size: 13px;")
            actions.addWidget(quick_btn)
        grid.addWidget(quick, 1, 3)
        self.box.addLayout(grid)
        self.box.addWidget(label("مبيعات آخر 7 أيام (ج.م)"))
        self.chart = BarChart()
        self.box.addWidget(self.chart)
        self.alerts = make_table(["الدواء", "التنبيه", "الكمية"])
        self.recent = make_table(["الفاتورة", "التاريخ", "الإجمالي"])
        splitter = QSplitter()
        splitter.addWidget(self.alerts)
        splitter.addWidget(self.recent)
        self.box.addWidget(splitter, 1)

    def refresh(self):
        meds, alerts = self.store.medicines(), self.store.alerts()
        today = self.store.sales(date.today().isoformat(), date.today().isoformat())
        states = [medicine_status(m) for m in meds]
        expiring = {m["id"] for m, text, _ in alerts if "صلاحية" in text}
        pending = sum(p["status"] in ("new", "reviewed") for p in self.store.prescriptions())
        numbers = [money(sum(s["total"] for s in today)), len(today), len(meds), states.count("low"),
                   states.count("out"), len(expiring), pending]
        for widget, number in zip(self.values, numbers):
            widget.setText(str(number))
        self.chart.set_data(self.store.week_sales())
        fill_table(self.alerts, [(m["id"], [m["trade_name_ar"], (t, t, c), m["quantity"]])
                                 for m, t, c in alerts])
        history = self.store.sales("0000-01-01", "9999-12-31")[:10]
        fill_table(self.recent, [(s["id"], [s["invoice_number"], s["created_at"], price_cell(s["total"])])
                                 for s in history])


class MedicinesPage(Page):
    def __init__(self, app):
        super().__init__(app, "الأدوية")
        self.search = QLineEdit()
        self.search.setPlaceholderText("بحث بالاسم أو المادة الفعالة أو الباركود")
        self.category, self.form, self.status = QComboBox(), QComboBox(), QComboBox()
        self.form.addItem("كل الأشكال", None)
        for name in FORMS:
            self.form.addItem(name, name)
        self.source = QComboBox()
        for text, key in (("كل المصادر", None), ("محلي", "local"), ("مستورد", "imported")):
            self.source.addItem(text, key)
        self.status.addItem("كل الحالات", None)
        for key, (text, _) in STATUS.items():
            self.status.addItem(text, key)
        self.load_categories()
        self.search.textChanged.connect(lambda _: self.refresh())
        for combo in (self.category, self.form, self.source, self.status):
            combo.currentIndexChanged.connect(lambda _: self.refresh())
        filters = row(self.search, self.category, self.form, self.source, self.status)
        filters.setStretch(0, 1)
        self.box.addLayout(filters)
        self.table = make_table(["الاسم", "English", "المادة الفعالة", "التركيز", "الشكل", "التصنيف",
                                 "السعر", "الكمية", "الانتهاء", "المصدر", "الحالة"])
        self.table.doubleClicked.connect(lambda _: self.edit())
        self.box.addWidget(self.table, 1)
        self.box.addLayout(row(
            button("إضافة دواء", app.new_medicine), button("تعديل", self.edit, "light"),
            button("توريد كمية", self.restock, "light"), button("البدائل", self.show_alternatives, "light"),
            button("ربط بديل", self.link, "light"), button("تصنيف جديد", self.new_category, "light"),
            button("تصدير CSV", self.export, "light"), None, button("إيقاف الدواء", self.remove, "danger")))

    def load_categories(self):
        self.category.blockSignals(True)
        self.category.clear()
        self.category.addItem("كل التصنيفات", None)
        for cat in self.store.categories():
            self.category.addItem(cat["name_ar"], cat["id"])
        self.category.blockSignals(False)

    def refresh(self):
        self.shown = self.store.medicines(self.search.text(), self.category.currentData(),
                                          self.form.currentData(), self.status.currentData(),
                                          self.source.currentData())
        fill_table(self.table, [(m["id"], [
            m["trade_name_ar"], m["trade_name_en"], m["active_ingredient"], m["strength"],
            m["dosage_form"], m["category"], price_cell(m["selling_price"]), m["quantity"],
            m["expiry_date"], ("مستورد", "مستورد", "#1F3C77") if m["is_imported"] else "محلي",
            status_cell(m)]) for m in self.shown])

    def chosen(self):
        med_id = selected_id(self.table)
        if med_id is None:
            info(self, "اختر دواءً من الجدول أولاً")
        return med_id

    def edit(self):
        med_id = self.chosen()
        if med_id and MedicineDialog(self.store, self.store.medicine(med_id), self).exec_():
            self.app.refresh_all()

    def restock(self):
        med_id = self.chosen()
        if med_id:
            self.app.restock(med_id)

    def show_alternatives(self):
        med_id = self.chosen()
        if med_id:
            info(self, alternatives_text(self.store, med_id))

    def link(self):
        med_id = self.chosen()
        if not med_id:
            return
        others = {f"{m['trade_name_ar']} - {m['trade_name_en']} {m['strength']} (#{m['id']})": m["id"]
                  for m in self.store.medicines() if m["id"] != med_id}
        if not others:
            return
        choice, ok = QInputDialog.getItem(self, APP_NAME, "اختر الدواء البديل", list(others), 0, False)
        if ok:
            self.store.link_alternative(med_id, others[choice])
            info(self, "تم ربط البديل")

    def new_category(self):
        name, ok = ask_text(self, "اسم التصنيف الجديد")
        if ok and name:
            try:
                self.store.add_category(name)
            except sqlite3.IntegrityError:
                return info(self, "التصنيف موجود بالفعل")
            self.load_categories()
            self.refresh()

    def export(self):
        path, _ = QFileDialog.getSaveFileName(self, "تصدير", "medicines.csv", "CSV (*.csv)")
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(["الاسم", "English", "المادة الفعالة", "التركيز", "السعر", "الكمية",
                             "حد الطلب", "الانتهاء"])
            for m in self.shown:
                writer.writerow([m["trade_name_ar"], m["trade_name_en"], m["active_ingredient"],
                                 m["strength"], m["selling_price"] / 100, m["quantity"],
                                 m["reorder_level"], m["expiry_date"]])
        info(self, "تم التصدير")

    def remove(self):
        med_id = self.chosen()
        if med_id and confirm(self, "هل تريد إيقاف هذا الدواء؟ ستبقى سجلات البيع محفوظة."):
            self.store.deactivate(med_id)
            self.app.refresh_all()


class SalePage(Page):
    def __init__(self, app):
        super().__init__(app, "نقطة البيع")
        self.cart, self.rx_id = {}, None
        self.search = QLineEdit()
        self.search.setPlaceholderText("امسح الباركود أو ابحث ثم اضغط Enter")
        self.search.textChanged.connect(lambda _: self.refresh_results())
        self.search.returnPressed.connect(self.enter)
        self.box.addWidget(self.search)
        self.results = make_table(["الدواء", "التركيز", "السعر", "المتاح", "الحالة"])
        self.results.doubleClicked.connect(lambda _: self.add_selected())
        self.cart_table = make_table(["الدواء", "السعر", "الكمية", "الإجمالي"])
        splitter = QSplitter()
        splitter.addWidget(self.results)
        splitter.addWidget(self.cart_table)
        self.box.addWidget(splitter, 1)
        self.box.addLayout(row(
            button("إضافة للسلة", self.add_selected), button("البدائل", self.show_alternatives, "light"),
            None, button("حذف من السلة", self.remove, "light"), button("تفريغ السلة", self.clear, "danger")))
        self.rx_label = label("")
        self.customer = QLineEdit()
        self.customer.setPlaceholderText("اسم العميل (اختياري)")
        self.discount = QDoubleSpinBox()
        self.discount.setRange(0, 1_000_000)
        self.discount.setPrefix("خصم ")
        self.discount.valueChanged.connect(lambda _: self.update_total())
        self.total = label("", "total")
        self.total.setWordWrap(False)
        self.pay = button("إتمام البيع (F9)", self.checkout)
        self.box.addWidget(self.rx_label)
        self.box.addLayout(row(self.customer, self.discount, None, self.total, self.pay))

    def refresh(self):
        self.refresh_results()
        # Drop or clamp cart lines whose stock changed elsewhere.
        for med_id in list(self.cart):
            med = self.store.medicine(med_id)
            if not med or not med["is_active"] or medicine_status(med) in ("out", "expired"):
                del self.cart[med_id]
            else:
                self.cart[med_id] = min(self.cart[med_id], med["quantity"])
        self.draw_cart()

    def refresh_results(self):
        fill_table(self.results, [(m["id"], [
            m["trade_name_ar"], m["strength"], price_cell(m["selling_price"]), m["quantity"],
            status_cell(m)]) for m in self.store.medicines(self.search.text())])

    def enter(self):
        term = normalize(self.search.text())
        if not term:
            return
        found = self.store.medicines(term)
        exact = [m for m in found if m["barcode"] == term]
        if exact or len(found) == 1:
            if self.add((exact or found)[0]["id"]):
                self.search.clear()
        elif found:
            info(self, "يوجد أكثر من نتيجة؛ اختر الدواء من القائمة")
        else:
            info(self, "لا توجد نتائج")

    def add_selected(self):
        med_id = selected_id(self.results)
        if med_id:
            self.add(med_id)

    def add(self, med_id, qty=1):
        med = self.store.medicine(med_id)
        if not med["is_active"]:
            info(self, f"{med['trade_name_ar']}: تم إيقاف هذا الدواء")
            return False
        state = medicine_status(med)
        if state in ("out", "expired"):
            info(self, f"{med['trade_name_ar']}: {STATUS[state][0]}\n\n" +
                 alternatives_text(self.store, med_id))
            return False
        wanted = self.cart.get(med_id, 0) + qty
        if wanted > med["quantity"]:
            info(self, f"المتاح من {med['trade_name_ar']} هو {med['quantity']} فقط")
            return False
        self.cart[med_id] = wanted
        self.draw_cart()
        return True

    def draw_cart(self):
        self.cart_table.setRowCount(0)
        for r, (med_id, qty) in enumerate(self.cart.items()):
            med = self.store.medicine(med_id)
            self.cart_table.insertRow(r)
            for c, text in ((0, med["trade_name_ar"] + " " + med["strength"]),
                            (1, money(med["selling_price"])), (3, money(med["selling_price"] * qty))):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignCenter)
                item.setData(Qt.UserRole, med_id)
                self.cart_table.setItem(r, c, item)
            spin = QSpinBox()
            spin.setRange(1, max(1, med["quantity"]))
            spin.setValue(qty)
            spin.valueChanged.connect(
                lambda value, m=med_id, line=r, price=med["selling_price"]: self.set_qty(m, value, line, price))
            self.cart_table.setCellWidget(r, 2, spin)
        self.rx_label.setText(
            "مرتبطة بالروشتة: " + self.store.prescription(self.rx_id)["reference_code"] if self.rx_id else "")
        self.update_total()

    def set_qty(self, med_id, value, line, price):
        self.cart[med_id] = value
        self.cart_table.item(line, 3).setText(money(price * value))
        self.update_total()

    def subtotal(self):
        return sum(self.store.medicine(m)["selling_price"] * q for m, q in self.cart.items())

    def update_total(self):
        net = max(0, self.subtotal() - round(self.discount.value() * 100))
        self.total.setText("الإجمالي: " + money(net))
        self.pay.setEnabled(bool(self.cart))

    def remove(self):
        med_id = selected_id(self.cart_table)
        if med_id:
            self.cart.pop(med_id, None)
            self.draw_cart()

    def clear(self):
        self.cart, self.rx_id = {}, None
        self.discount.setValue(0)
        self.customer.clear()
        self.draw_cart()

    def show_alternatives(self):
        med_id = selected_id(self.results)
        if med_id:
            info(self, alternatives_text(self.store, med_id))

    def checkout(self):
        if not self.cart or not self.pay.isEnabled():
            return
        covered = {i["medicine_id"] for i in self.store.prescription_items(self.rx_id)
                   if i["pharmacist_confirmed"]} if self.rx_id else set()
        needs = [self.store.medicine(m)["trade_name_ar"] for m in self.cart
                 if m not in covered and self.store.medicine(m)["requires_prescription"]]
        if needs and not confirm(self, "أدوية تتطلب روشتة:\n" + "، ".join(needs) +
                                 "\n\nهل تحقق الصيدلي من الروشتة؟"):
            return
        self.pay.setEnabled(False)
        try:
            sale_id = self.store.complete_sale(
                dict(self.cart), self.customer.text().strip(),
                round(self.discount.value() * 100), self.rx_id)
        except SaleError as error:
            self.pay.setEnabled(True)
            return info(self, str(error))
        except Exception:
            self.pay.setEnabled(True)
            raise
        sold = list(self.cart)
        self.clear()
        self.app.refresh_all()
        low = [m["trade_name_ar"] for m in map(self.store.medicine, sold)
               if medicine_status(m) in ("low", "out")]
        if low:
            self.app.statusBar().showMessage("تنبيه مخزون: " + "، ".join(low), 10000)
        show_receipt(self, self.store.sale(sale_id))


class PrescriptionsPage(Page):
    def __init__(self, app):
        super().__init__(app, "الروشتات")
        self.rx_id, self.pixmap, self.zoom, self.angle, self.dirty = None, None, 1.0, 0, False
        self.list = make_table(["الكود", "المريض", "المصدر", "الحالة"])
        self.list.itemSelectionChanged.connect(self.load_selected)
        self.image = QLabel("لا توجد صورة")
        self.image.setAlignment(Qt.AlignCenter)
        scroll = QScrollArea()
        scroll.setWidget(self.image)
        scroll.setWidgetResizable(True)
        viewer = QWidget()
        view_box = QVBoxLayout(viewer)
        view_box.setContentsMargins(0, 0, 0, 0)
        view_box.addWidget(scroll)
        view_box.addLayout(row(
            button("تكبير", lambda: self.scale(1.25), "light"), button("تصغير", lambda: self.scale(0.8), "light"),
            button("تدوير", self.rotate, "light"), button("ملاءمة", lambda: self.scale(0), "light")))
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        top = QSplitter()
        for widget in (self.list, self.text, viewer):
            top.addWidget(widget)
        top.setSizes([450, 250, 300])
        self.items = make_table(["سطر الروشتة", "الدواء المطابق", "الكمية", "الجرعة / المدة", "الثقة",
                                 "التوفر", "تأكيد"])
        self.items.setSortingEnabled(False)
        for column in range(2, 7):
            self.items.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeToContents)
        vertical = QSplitter(Qt.Vertical)
        vertical.addWidget(top)
        vertical.addWidget(self.items)
        self.box.addWidget(vertical, 1)
        self.box.addWidget(label("راجع كل صنف وأكّده قبل الصرف. القراءة الآلية للنص المكتوب فقط.", "note"))
        self.box.addLayout(row(
            button("روشتة جديدة", app.new_prescription), button("إضافة صنف", self.add_line, "light"),
            button("حذف صنف", self.delete_line, "light"), button("البدائل", self.show_alternatives, "light"),
            button("حفظ المراجعة", self.save, "light"), button("إرسال للبيع", self.send), None,
            button("إلغاء الروشتة", self.cancel, "danger")))
        self.rows = []

    def refresh(self):
        self.list.blockSignals(True)
        fill_table(self.list, [(p["id"], [
            p["reference_code"], p["patient_name"], "العملاء" if p["source"] == "kiosk" else "الصيدلية",
            RX_STATUS[p["status"]]]) for p in self.store.prescriptions()])
        self.list.blockSignals(False)
        if self.rx_id and not self.dirty:
            self.load(self.rx_id)

    def load_selected(self):
        rx_id = selected_id(self.list)
        if rx_id and rx_id != self.rx_id:
            if self.dirty and confirm(self, "حفظ تعديلات الروشتة الحالية؟"):
                self.save()
            self.dirty = False
            self.load(rx_id)

    def open(self, rx_id):
        self.refresh()
        for r in range(self.list.rowCount()):
            if self.list.item(r, 0).data(Qt.UserRole) == rx_id:
                self.list.setCurrentCell(r, 0)

    def load(self, rx_id):
        exists = [p for p in self.store.prescriptions() if p["id"] == rx_id]
        self.rx_id = rx_id if exists else None
        self.text.setPlainText(exists[0]["raw_text"] if exists else "")
        self.pixmap, self.zoom, self.angle = None, 0, 0
        if exists and exists[0]["file_path"]:
            pix = QPixmap(str(RX_DIR / exists[0]["file_path"]))
            self.pixmap = None if pix.isNull() else pix
        self.scale(0)
        self.items.setRowCount(0)
        self.rows = []
        if exists:
            for item in self.store.prescription_items(rx_id):
                self.append_row(item)
        self.dirty = False

    def scale(self, factor):
        if not self.pixmap:
            self.image.clear()
            self.image.setText("لا توجد صورة")
            return
        self.zoom = self.zoom * factor if factor else 0
        pix = self.pixmap
        if self.angle:
            pix = pix.transformed(QTransform().rotate(self.angle), Qt.SmoothTransformation)
        width = int(max(80, min(4000, 320 * self.zoom if self.zoom else 280)))
        self.zoom = width / 320
        self.image.setPixmap(pix.scaledToWidth(width, Qt.SmoothTransformation))

    def rotate(self):
        self.angle = (self.angle + 90) % 360
        self.scale(1)

    def append_row(self, item):
        r = self.items.rowCount()
        self.items.insertRow(r)
        line = QLineEdit(item["raw_line"])
        combo = QComboBox()
        combo.addItem("— غير محدد —", None)
        meds = self.store.medicines()
        likely = [m["id"] for _, m in match_medicines(item["raw_line"], meds)]
        meds.sort(key=lambda m: likely.index(m["id"]) if m["id"] in likely else len(likely))
        for m in meds:
            mark = "★ " if m["id"] in likely else ""
            combo.addItem(f"{mark}{m['trade_name_ar']} | {m['trade_name_en']} {m['strength']}", m["id"])
        combo.setCurrentIndex(max(0, combo.findData(item["medicine_id"])))
        qty = QSpinBox()
        qty.setRange(0, 999)
        qty.setSpecialValueText("غير محددة")
        qty.setValue(item["quantity"] or 0)
        check = QCheckBox()
        check.setChecked(bool(item["pharmacist_confirmed"]))
        for column, widget in ((0, line), (1, combo), (2, qty), (6, check)):
            self.items.setCellWidget(r, column, widget)
        details = " - ".join(filter(None, (item["dose"], item["frequency"], item["duration"]))) or "غير مذكورة"
        confidence = f"{item['match_confidence']:.0%}" if item["match_confidence"] else "-"
        for column, text in ((3, details), (4, confidence), (5, "")):
            self.items.setItem(r, column, QTableWidgetItem(text))
        record = {"item": dict(item), "line": line, "combo": combo, "qty": qty, "check": check}
        self.rows.append(record)

        def changed(_=None):
            self.dirty = True

        def medicine_changed(_=None):
            check.setChecked(False)
            changed()
            self.update_availability(record)

        combo.currentIndexChanged.connect(medicine_changed)
        qty.valueChanged.connect(lambda _: (changed(), self.update_availability(record)))
        line.textEdited.connect(changed)
        check.stateChanged.connect(changed)
        self.update_availability(record)

    def update_availability(self, record):
        r = self.rows.index(record)
        med_id = record["combo"].currentData()
        text, color = "غير موجود", "#DC2626"
        med = self.store.medicine(med_id) if med_id else None
        if med:
            text, color = STATUS[medicine_status(med)]
            if medicine_status(med) in ("ok", "low") and med["quantity"] < (record["qty"].value() or 1):
                text, color = "متوفر جزئياً", "#D97706"
        self.items.item(r, 5).setText(text)
        self.items.item(r, 5).setForeground(QColor(color))

    def add_line(self):
        if not self.rx_id:
            return info(self, "اختر روشتة أولاً")
        self.append_row({"raw_line": "", "medicine_id": None, "dose": "", "frequency": "", "duration": "",
                         "quantity": None, "match_confidence": 0, "dispensed_quantity": 0,
                         "pharmacist_confirmed": 0})
        self.dirty = True

    def delete_line(self):
        r = self.items.currentRow()
        focus = QApplication.focusWidget()
        for i, record in enumerate(self.rows):
            if focus in (record["line"], record["combo"], record["qty"], record["check"]):
                r = i
        if r < 0:
            return info(self, "اختر الصنف المراد حذفه")
        if confirm(self, f"حذف الصنف رقم {r + 1}؟"):
            self.items.removeRow(r)
            self.rows.pop(r)
            self.dirty = True

    def collect(self):
        result = []
        for record in self.rows:
            med_id = record["combo"].currentData()
            result.append(dict(record["item"], raw_line=record["line"].text().strip(), medicine_id=med_id,
                               quantity=record["qty"].value() or None,
                               pharmacist_confirmed=int(record["check"].isChecked() and bool(med_id))))
        return result

    def save(self):
        if self.rx_id:
            if self.store.prescription(self.rx_id)["status"] in ("cancelled", "dispensed"):
                return info(self, "لا يمكن تعديل روشتة ملغاة أو مصروفة")
            self.store.save_items(self.rx_id, self.collect())
            self.dirty = False
            self.app.refresh_all()
            self.app.auto_sync()  # publish the updated availability to the customer

    def send(self):
        if not self.rx_id:
            return info(self, "اختر روشتة أولاً")
        if self.store.prescription(self.rx_id)["status"] in ("cancelled", "dispensed"):
            return info(self, "هذه الروشتة ملغاة أو مصروفة")
        self.save()
        pending = [i for i in self.store.prescription_items(self.rx_id)
                   if i["pharmacist_confirmed"] and (i["quantity"] or 1) > i["dispensed_quantity"]]
        if not pending:
            return info(self, "لا توجد أصناف مؤكدة للصرف")
        sale = self.app.sale_page
        if sale.cart and not confirm(self, "سيتم استبدال محتويات السلة الحالية. متابعة؟"):
            return
        sale.clear()
        sale.rx_id = self.rx_id
        for item in pending:
            med = self.store.medicine(item["medicine_id"])
            need = (item["quantity"] or 1) - item["dispensed_quantity"]
            free = med["quantity"] - sale.cart.get(med["id"], 0)
            sale.add(med["id"], max(1, min(need, free)))
        sale.draw_cart()
        self.app.go(1)

    def show_alternatives(self):
        r = self.items.currentRow()
        focus = QApplication.focusWidget()
        for i, record in enumerate(self.rows):
            if focus in (record["line"], record["combo"], record["qty"], record["check"]):
                r = i
        med_id = self.rows[r]["combo"].currentData() if 0 <= r < len(self.rows) else None
        info(self, alternatives_text(self.store, med_id) if med_id else "اختر صنفاً محدد الدواء")

    def cancel(self):
        if self.rx_id and confirm(self, "هل تريد إلغاء هذه الروشتة؟"):
            self.store.set_rx_status(self.rx_id, "cancelled")
            self.dirty = False
            self.app.refresh_all()


class AlertsPage(Page):
    def __init__(self, app):
        super().__init__(app, "التنبيهات")
        self.table = make_table(["الدواء", "التنبيه", "الكمية", "حد الطلب", "الانتهاء"])
        self.box.addWidget(self.table, 1)
        self.box.addLayout(row(button("توريد كمية", self.restock),
                               button("تصدير قائمة الطلبات", self.export, "light"), None))

    def refresh(self):
        fill_table(self.table, [(m["id"], [m["trade_name_ar"], (t, t, c), m["quantity"],
                                           m["reorder_level"], m["expiry_date"]])
                                for m, t, c in self.store.alerts()])

    def restock(self):
        med_id = selected_id(self.table)
        if not med_id:
            return info(self, "اختر دواءً أولاً")
        if medicine_status(self.store.medicine(med_id)) == "expired":
            return info(self, "الدواء منتهي الصلاحية: عدّل بياناته من صفحة الأدوية بعد استبدال العبوات")
        self.app.restock(med_id)

    def export(self):
        path, _ = QFileDialog.getSaveFileName(self, "تصدير", "reorder.csv", "CSV (*.csv)")
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(["الدواء", "English", "الكمية الحالية", "حد الطلب"])
            for m in self.store.medicines():
                if m["quantity"] <= m["reorder_level"]:
                    writer.writerow([m["trade_name_ar"], m["trade_name_en"], m["quantity"], m["reorder_level"]])
        info(self, "تم التصدير")


class HistoryPage(Page):
    def __init__(self, app):
        super().__init__(app, "سجل المبيعات")
        self.start = QDateEdit(QDate.currentDate().addDays(-30))
        self.end = QDateEdit(QDate.currentDate())
        for edit in (self.start, self.end):
            edit.setCalendarPopup(True)
            edit.setDisplayFormat("yyyy-MM-dd")
            edit.dateChanged.connect(lambda _: self.refresh())
        self.search = QLineEdit()
        self.search.setPlaceholderText("بحث برقم الفاتورة أو اسم العميل")
        self.search.textChanged.connect(lambda _: self.refresh())
        self.box.addLayout(row(label("من"), self.start, label("إلى"), self.end, self.search))
        self.table = make_table(["الفاتورة", "التاريخ", "العميل", "الخصم", "الإجمالي"])
        self.table.doubleClicked.connect(lambda _: self.show_sale())
        self.box.addWidget(self.table, 1)
        self.total = label("", "total")
        self.box.addLayout(row(button("عرض الفاتورة", self.show_sale), None, self.total))
        self.total.setWordWrap(False)

    def refresh(self):
        term = normalize(self.search.text())
        found = [s for s in self.store.sales(self.start.date().toString("yyyy-MM-dd"),
                                             self.end.date().toString("yyyy-MM-dd"))
                 if term in normalize(s["invoice_number"] + " " + s["customer_name"])]
        fill_table(self.table, [(s["id"], [s["invoice_number"], s["created_at"], s["customer_name"],
                                           price_cell(s["discount"]), price_cell(s["total"])]) for s in found])
        self.total.setText(f"{len(found)} فاتورة — {money(sum(s['total'] for s in found))}")

    def show_sale(self):
        sale_id = selected_id(self.table)
        if sale_id:
            show_receipt(self, self.store.sale(sale_id))


class SettingsPage(Page):
    def __init__(self, app):
        super().__init__(app, "الإعدادات")
        self.box.addWidget(label(f"مكان حفظ البيانات: {DATA_DIR}"))
        self.box.addWidget(label("البيانات المعروضة عند أول تشغيل بيانات تجريبية وأسعارها غير حقيقية.", "note"))
        form = QFormLayout()
        self.info_fields = {}
        for key, title in (("info_phone", "تليفون الصيدلية"), ("info_whatsapp", "رقم واتساب"),
                           ("info_address", "العنوان"), ("info_hours", "مواعيد العمل"),
                           ("welcome_message", "رسالة الترحيب (في أول كل رد تلقائي)")):
            field = QLineEdit()
            if key in ("info_phone", "info_whatsapp"):
                field.setLayoutDirection(Qt.LeftToRight)
            elif key == "welcome_message":
                field.setPlaceholderText("اكتب {name} ليظهر اسم العميل. اتركها فارغة لإلغاء الترحيب")
            self.info_fields[key] = field
            form.addRow(title, field)
        self.auto_reply_box = QCheckBox("رد تلقائي مبدئي على استفسارات العملاء (مواعيد، توافر وسعر، توصيل)")
        form.addRow("", self.auto_reply_box)
        form.addRow("", button("حفظ بيانات الصيدلية", self.save_info))
        self.box.addLayout(form)
        self.refresh()
        self.box.addWidget(label("صفحة العملاء على الإنترنت", "title"))
        config = load_cloud_config()
        cloud_form = QFormLayout()
        self.cloud_url, self.cloud_key = QLineEdit(config.get("url", "")), QLineEdit(config.get("key", ""))
        self.cloud_key.setEchoMode(QLineEdit.Password)
        for field in (self.cloud_url, self.cloud_key):
            field.setLayoutDirection(Qt.LeftToRight)
        self.cloud_auto = QCheckBox("مزامنة تلقائية كل 3 دقائق")
        self.cloud_auto.setChecked(config.get("auto", True))
        cloud_form.addRow("رابط الخادم (Project URL)", self.cloud_url)
        cloud_form.addRow("المفتاح السري (service_role)", self.cloud_key)
        cloud_form.addRow("", self.cloud_auto)
        self.box.addLayout(cloud_form)
        self.box.addLayout(row(button("حفظ", self.save_cloud), button("اختبار الاتصال", self.test_cloud, "light"),
                               button("مزامنة الآن", lambda: self.app.sync_now(True), "light"), None))
        self.box.addWidget(label("المفتاح السري يُحفظ على هذا الجهاز فقط ولا يدخل في النسخ الاحتياطي. "
                                 "لا تشاركه ولا تضعه في صفحة العملاء.", "note"))
        for text, slot, kind in (
                ("تغيير الرقم السري لوضع العملاء", self.change_pin, None),
                ("نسخة احتياطية", self.backup, "light"), ("استعادة نسخة احتياطية", self.restore, "light"),
                ("مسح كل الأدوية والمبيعات والروشتات", self.clear, "danger")):
            self.box.addLayout(row(button(text, slot, kind), None))
        self.box.addStretch()

    def refresh(self):
        for key, field in self.info_fields.items():
            field.setText(self.store.setting(key) or "")
        self.auto_reply_box.setChecked(self.store.setting("auto_reply") != "0")

    def save_info(self):
        for key, field in self.info_fields.items():
            self.store.set_setting(key, field.text().strip()[:300])
        self.store.set_setting("auto_reply", "1" if self.auto_reply_box.isChecked() else "0")
        info(self, "تم حفظ بيانات الصيدلية وستظهر في شاشة العملاء")

    def save_cloud(self):
        save_cloud_config({"url": self.cloud_url.text().strip(), "key": self.cloud_key.text().strip(),
                           "auto": self.cloud_auto.isChecked()})
        info(self, "تم حفظ إعدادات صفحة العملاء")

    def test_cloud(self):
        try:
            self.app.cloud_factory(self.cloud_url.text(), self.cloud_key.text()).test()
        except CloudError as error:
            return info(self, f"فشل الاتصال: {error}")
        info(self, "الاتصال سليم")

    def change_pin(self):
        if self.store.setting("pin"):
            old, ok = ask_text(self, "الرقم السري الحالي", True)
            if not ok:
                return
            if not self.store.check_pin(old):
                return info(self, "رقم سري غير صحيح")
        self.app.create_pin()

    def backup(self):
        path, _ = QFileDialog.getSaveFileName(self, "نسخة احتياطية", f"backup-{date.today()}.db", "DB (*.db)")
        if not path:
            return
        if Path(path).resolve() == DB_PATH.resolve():
            return info(self, "اختر ملفاً مختلفاً عن قاعدة البيانات الحالية")
        self.store.backup(path)
        info(self, "تم حفظ النسخة الاحتياطية (صور الروشتات محفوظة في مجلد البيانات)")

    def restore(self):
        path, _ = QFileDialog.getOpenFileName(self, "استعادة", "", "DB (*.db)")
        if not path or not confirm(self, "سيتم استبدال البيانات الحالية. متابعة؟"):
            return
        try:
            self.store.restore(path)
        except (sqlite3.Error, ValueError):
            return info(self, "تعذرت الاستعادة: الملف غير صالح")
        self.app.reset_state()
        info(self, "تمت الاستعادة")

    def clear(self):
        if confirm(self, "سيتم حذف كل الأدوية والمبيعات والروشتات والاستفسارات والعروض نهائياً. متابعة؟"):
            self.store.clear_demo()
            self.app.reset_state()


class ShortagesPage(Page):
    """Procurement list: everything at or below its reorder level, with a suggested order quantity."""

    def __init__(self, app):
        super().__init__(app, "النواقص والطلبيات")
        self.source = QComboBox()
        for text, key in (("كل النواقص", None), ("مستورد فقط", "imported"), ("محلي فقط", "local"),
                          ("غير متوفر تماماً", "out")):
            self.source.addItem(text, key)
        self.source.currentIndexChanged.connect(lambda _: self.refresh())
        self.box.addLayout(row(label("عرض:"), self.source, None))
        self.table = make_table(["الدواء", "المصدر", "الكمية", "حد الطلب", "المقترح طلبه", "الحالة", "حالة الطلب"])
        self.box.addWidget(self.table, 1)
        self.box.addWidget(label("المقترح = ضعف حد الطلب ناقص الكمية الحالية. عند توريد الدواء تُمسح علامة «تم الطلب» تلقائياً.",
                                 "note"))
        self.box.addLayout(row(
            button("تم الطلب", lambda: self.mark(True)), button("إلغاء علامة الطلب", lambda: self.mark(False), "light"),
            button("توريد كمية", self.restock, "light"), None,
            button("تصدير قائمة الطلب CSV", self.export, "light")))
        self.shown = []

    def refresh(self):
        self.shown = self.store.shortages(self.source.currentData())
        fill_table(self.table, [(m["id"], [
            f"{m['trade_name_ar']} {m['strength']}".strip(),
            ("مستورد", "مستورد", "#1F3C77") if m["is_imported"] else "محلي",
            m["quantity"], m["reorder_level"], m["suggested"], status_cell(m),
            (f"تم الطلب {m['ordered_at']}", "1", "#059669") if m["order_status"] == "ordered"
            else ("لم يُطلب بعد", "0", "#DC2626")]) for m in self.shown])

    def chosen(self):
        med_id = selected_id(self.table)
        if med_id is None:
            info(self, "اختر دواءً من الجدول أولاً")
        return med_id

    def mark(self, ordered):
        med_id = self.chosen()
        if med_id:
            self.store.set_order(med_id, ordered)
            self.app.refresh_all()

    def restock(self):
        med_id = self.chosen()
        if med_id:
            self.app.restock(med_id)

    def export(self):
        path, _ = QFileDialog.getSaveFileName(self, "تصدير", "order-list.csv", "CSV (*.csv)")
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(["الدواء", "English", "المصدر", "الكمية الحالية", "حد الطلب", "المقترح طلبه", "حالة الطلب"])
            for m in self.shown:
                writer.writerow([f"{m['trade_name_ar']} {m['strength']}".strip(), m["trade_name_en"],
                                 "مستورد" if m["is_imported"] else "محلي", m["quantity"], m["reorder_level"],
                                 m["suggested"], "تم الطلب" if m["order_status"] == "ordered" else "لم يُطلب"])
        info(self, "تم التصدير")


class AskDialog(QDialog):
    """A customer's question for the pharmacist (medicine, cosmetics or a health condition)."""

    def __init__(self, store, parent=None):
        super().__init__(parent)
        self.store, self.code = store, None
        self.setWindowTitle("اسأل الصيدلي")
        self.resize(580, 580)
        layout = QVBoxLayout(self)
        self.kind = QComboBox()
        for key, text in INQUIRY_KINDS.items():
            self.kind.addItem(text, key)
        self.question = QPlainTextEdit()
        self.question.setPlaceholderText("مثال: ما أفضل كريم مرطب للبشرة الجافة؟ / أبحث عن دواء لـ ...")
        self.name, self.phone = QLineEdit(), QLineEdit()
        self.phone.setLayoutDirection(Qt.LeftToRight)
        self.phone.setPlaceholderText("01xxxxxxxxx")
        form = QFormLayout()
        form.addRow("نوع السؤال", self.kind)
        form.addRow("اسمك (اختياري)", self.name)
        form.addRow("رقم هاتفك للرد (اختياري)", self.phone)
        layout.addLayout(form)
        layout.addWidget(label("اكتب سؤالك:"))
        layout.addWidget(self.question)
        layout.addWidget(label(SAFETY_NOTE, "note"))
        layout.addWidget(dialog_buttons(self, self.save, "إرسال"))

    def save(self):
        text = self.question.toPlainText().strip()
        digits = re.sub(r"\D", "", self.phone.text().translate(DIGITS))
        if len(text) < 3:
            return info(self, "اكتب سؤالك أولاً")
        if len(text) > 1000:
            return info(self, "السؤال طويل جداً (الحد الأقصى 1000 حرف)")
        if self.phone.text().strip() and len(digits) < 8:
            return info(self, "رقم الهاتف غير صحيح")
        self.code = self.store.add_inquiry(self.kind.currentData(), text,
                                           self.name.text().strip()[:80], digits)
        self.accept()


class InquiriesPage(Page):
    def __init__(self, app):
        super().__init__(app, "استفسارات العملاء")
        self.current = None
        self.table = make_table(["الكود", "النوع", "السؤال", "الحالة", "الوقت"])
        self.table.itemSelectionChanged.connect(self.load_selected)
        self.question = QPlainTextEdit()
        self.question.setReadOnly(True)
        self.answer = QPlainTextEdit()
        self.answer.setPlaceholderText("اكتب رد الصيدلي هنا")
        detail = QWidget()
        grid = QGridLayout(detail)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.addWidget(label("سؤال العميل"), 0, 0)
        grid.addWidget(label("ردّ الصيدلي"), 0, 1)
        grid.addWidget(self.question, 1, 0)
        grid.addWidget(self.answer, 1, 1)
        split = QSplitter(Qt.Vertical)
        split.addWidget(self.table)
        split.addWidget(detail)
        self.box.addWidget(split, 1)
        self.box.addWidget(label("يرى العميل الرد في شاشة العملاء بكتابة كود الاستفسار. "
                                 "وجّه الحالات المرضية للطبيب عند الحاجة.", "note"))
        self.box.addLayout(row(button("حفظ الرد", self.save),
                               button("رد عبر واتساب", self.whatsapp, "light"), None,
                               button("إغلاق الاستفسار", self.close_it, "light")))

    def refresh(self):
        items = self.store.inquiries()
        colors = {"new": "#D97706", "answered": "#059669", "closed": "#6B7280"}
        self.table.blockSignals(True)
        fill_table(self.table, [(q["id"], [
            q["reference_code"], INQUIRY_KINDS[q["kind"]], q["question"][:70].replace("\n", " "),
            (INQUIRY_STATUS[q["status"]], INQUIRY_STATUS[q["status"]], colors[q["status"]]),
            q["created_at"]]) for q in items])
        self.table.blockSignals(False)
        if self.current and not any(q["id"] == self.current for q in items):
            self.current = None
            self.question.clear()
            self.answer.clear()

    def load_selected(self):
        inquiry_id = selected_id(self.table)
        if inquiry_id is None or inquiry_id == self.current:
            return
        q = self.store.inquiry(inquiry_id)
        self.current = inquiry_id
        self.question.setPlainText(
            f"الكود: {q['reference_code']}\nالنوع: {INQUIRY_KINDS[q['kind']]}\n"
            f"المصدر: {'صفحة العملاء على الإنترنت' if q['origin'] == 'web' else 'شاشة الصيدلية'}\n"
            f"الاسم: {q['customer_name'] or '-'}\nالهاتف: {q['phone'] or '-'}\n"
            f"الوقت: {q['created_at']}\n\n{q['question']}"
            + (f"\n\n— رد تلقائي وصل للعميل —\n{q['auto_reply']}" if q["auto_reply"] else ""))
        self.answer.setPlainText(q["answer"])

    def save(self):
        text = self.answer.toPlainText().strip()
        if not self.current:
            return info(self, "اختر استفساراً أولاً")
        if not text:
            return info(self, "اكتب الرد أولاً")
        self.store.answer_inquiry(self.current, text[:3000])
        self.app.refresh_all()
        self.app.auto_sync()  # publish the reply for web customers right away
        info(self, "تم حفظ الرد وسيظهر للعميل في شاشة العملاء")

    def whatsapp(self):
        if not self.current:
            return info(self, "اختر استفساراً أولاً")
        q, text = self.store.inquiry(self.current), self.answer.toPlainText().strip()
        if not q["phone"] or not text:
            return info(self, "يلزم أن يكون للعميل رقم هاتف وأن يكون الرد مكتوباً")
        if confirm(self, "سيفتح واتساب برقم العميل لإرسال الرد. متابعة؟"):
            message = f"{APP_NAME} - رداً على استفسارك ({q['reference_code']}):\n{text}"
            QDesktopServices.openUrl(QUrl(whatsapp_url(q["phone"], message)))

    def close_it(self):
        if self.current:
            self.store.close_inquiry(self.current)
            self.app.refresh_all()


def offer_state(offer):
    today = date.today().isoformat()
    if not offer["is_active"]:
        return "متوقف"
    if offer["ends_on"] < today:
        return "منتهي"
    if offer["starts_on"] > today:
        return "لم يبدأ"
    return "ساري"


class OfferDialog(QDialog):
    def __init__(self, store, offer=None, parent=None):
        super().__init__(parent)
        self.store, self.offer = store, offer
        self.setWindowTitle("تعديل عرض" if offer else "إضافة عرض")
        self.setMinimumWidth(480)
        form = QFormLayout(self)
        self.name = QLineEdit()
        self.text = QPlainTextEdit()
        self.text.setMaximumHeight(80)
        self.product = QComboBox()
        self.product.addItem("بدون منتج محدد", None)
        for med in store.medicines():
            self.product.addItem(f"{med['trade_name_ar']} | {med['trade_name_en']} {med['strength']}", med["id"])
        self.old, self.new = QDoubleSpinBox(), QDoubleSpinBox()
        for spin in (self.old, self.new):
            spin.setRange(0, 1_000_000)
            spin.setSuffix(" ج.م")
        self.starts = QDateEdit(QDate.currentDate())
        self.ends = QDateEdit(QDate.currentDate().addDays(14))
        for edit in (self.starts, self.ends):
            edit.setCalendarPopup(True)
            edit.setDisplayFormat("yyyy-MM-dd")
        self.active = QCheckBox("العرض مفعّل")
        self.active.setChecked(True)
        self.product.currentIndexChanged.connect(lambda _: self.autofill())
        for title, widget in (("عنوان العرض *", self.name), ("التفاصيل", self.text), ("المنتج", self.product),
                              ("السعر الأصلي", self.old), ("سعر العرض", self.new), ("يبدأ في", self.starts),
                              ("ينتهي في", self.ends), ("", self.active)):
            form.addRow(title, widget)
        if offer:
            self.name.setText(offer["title"])
            self.text.setPlainText(offer["description"])
            self.product.setCurrentIndex(max(0, self.product.findData(offer["medicine_id"])))
            self.old.setValue((offer["old_price"] or 0) / 100)
            self.new.setValue((offer["offer_price"] or 0) / 100)
            self.starts.setDate(QDate.fromString(offer["starts_on"], "yyyy-MM-dd"))
            self.ends.setDate(QDate.fromString(offer["ends_on"], "yyyy-MM-dd"))
            self.active.setChecked(bool(offer["is_active"]))
        form.addRow(dialog_buttons(self, self.save))

    def autofill(self):
        med_id = self.product.currentData()
        med = self.store.medicine(med_id) if med_id else None
        if med and self.old.value() == 0:
            self.old.setValue(med["selling_price"] / 100)

    def save(self):
        title = self.name.text().strip()
        if not title:
            return info(self, "اكتب عنوان العرض")
        if self.ends.date() < self.starts.date():
            return info(self, "تاريخ النهاية قبل تاريخ البداية")
        if self.old.value() and self.new.value() and self.new.value() > self.old.value():
            return info(self, "سعر العرض أعلى من السعر الأصلي")
        data = {"title": title, "description": self.text.toPlainText().strip(),
                "medicine_id": self.product.currentData(),
                "old_price": round(self.old.value() * 100) or None,
                "offer_price": round(self.new.value() * 100) or None,
                "starts_on": self.starts.date().toString("yyyy-MM-dd"),
                "ends_on": self.ends.date().toString("yyyy-MM-dd"),
                "is_active": int(self.active.isChecked())}
        self.store.save_offer(data, self.offer["id"] if self.offer else None)
        self.accept()


class OffersPage(Page):
    def __init__(self, app):
        super().__init__(app, "العروض")
        self.table = make_table(["العرض", "المنتج", "السعر الأصلي", "سعر العرض", "من", "إلى", "الحالة"])
        self.table.doubleClicked.connect(lambda _: self.edit())
        self.box.addWidget(self.table, 1)
        self.box.addWidget(label("العروض السارية تظهر للعملاء في شاشة العملاء. العرض للعرض فقط ولا يغيّر سعر البيع.", "note"))
        self.box.addLayout(row(button("إضافة عرض", self.add), button("تعديل", self.edit, "light"),
                               button("إيقاف / تشغيل", self.toggle, "light"), None,
                               button("حذف", self.delete, "danger")))

    def refresh(self):
        self.shown = {o["id"]: o for o in self.store.offers()}
        fill_table(self.table, [(o["id"], [
            o["title"], o["med_name"] or "-", price_cell(o["old_price"]) if o["old_price"] else "-",
            price_cell(o["offer_price"]) if o["offer_price"] else "-", o["starts_on"], o["ends_on"],
            offer_state(o)]) for o in self.shown.values()])

    def chosen(self):
        offer_id = selected_id(self.table)
        if offer_id is None:
            info(self, "اختر عرضاً من الجدول أولاً")
        return offer_id

    def add(self):
        if OfferDialog(self.store, parent=self).exec_():
            self.app.refresh_all()

    def edit(self):
        offer_id = self.chosen()
        if offer_id and OfferDialog(self.store, self.shown[offer_id], self).exec_():
            self.app.refresh_all()

    def toggle(self):
        offer_id = self.chosen()
        if offer_id:
            offer = self.shown[offer_id]
            self.store.save_offer({"is_active": 0 if offer["is_active"] else 1}, offer_id)
            self.refresh()

    def delete(self):
        offer_id = self.chosen()
        if offer_id and confirm(self, "حذف هذا العرض نهائياً؟"):
            self.store.delete_offer(offer_id)
            self.refresh()


# --------------------------------------------------------------------------
# Kiosk
# --------------------------------------------------------------------------
class Kiosk(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main, self.store = main, main.store
        self.allow_close, self.failures, self.locked_until = False, 0, 0.0
        self.last_ask, self.code_failures, self.code_locked = -1000.0, 0, 0.0
        self.setObjectName("kiosk")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setWindowTitle(APP_NAME)
        self.setStyleSheet(
            "* { font-size: 18px; } QPushButton { padding: 14px 24px; } "
            "QPushButton[kind='tile'] { background: white; color: #1F3C77; border: 2px solid #D62839;"
            " border-radius: 16px; font-size: 24px; font-weight: bold; padding: 20px; min-height: 120px; }"
            " QPushButton[kind='tile']:hover { background: #EEF2FB; }")
        box = QVBoxLayout(self)
        box.setContentsMargins(40, 24, 40, 24)
        picture = QLabel()
        picture.setPixmap(logo(88))
        welcome = label(f"أهلاً بكم في {APP_NAME}", "title")
        welcome.setWordWrap(False)
        self.home_btn = button("الرئيسية", lambda: self.show_page(0), "light")
        box.addLayout(row(picture, welcome, None, self.home_btn,
                          button("خروج الموظف", self.exit_kiosk, "light")))
        self.stack = QStackedWidget()
        for page in (self.build_home(), self.build_search(), self.build_offers()):
            self.stack.addWidget(page)
        box.addWidget(self.stack, 1)
        self.footer = label("", "note")
        box.addWidget(self.footer)
        box.addWidget(label("هذه الشاشة للاستعلام عن التوفر فقط وليست استشارة طبية. " + CONSULT_NOTE, "note"))
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.idle)
        QApplication.instance().installEventFilter(self)
        self.timer.start(KIOSK_IDLE_MS)
        self.show_page(0)

    # ---- pages ---------------------------------------------------------
    def tile(self, text, slot):
        return button(text, slot, "tile")

    def build_home(self):
        page = QWidget()
        grid = QGridLayout(page)
        grid.setSpacing(18)
        grid.addWidget(Banner(190), 0, 0, 1, 3)
        self.offers_tile = self.tile("🏷️  العروض", lambda: self.show_page(2))
        tiles = [self.tile("🔍  هل الدواء متاح الآن؟\nابحث عن دواء أو منتج", lambda: self.show_page(1)),
                 self.tile("📄  ارفع الروشتة\nواعرف المتاح من أدويتها", self.inquire),
                 self.tile("💬  اسأل الصيدلي\nدواء أو كوزمتكس أو مرض", self.ask),
                 self.offers_tile,
                 self.tile("🔎  تابع ردّ استفسارك\nبكود الاستفسار أو الروشتة", self.follow),
                 self.tile("📞  تواصل معنا\nتليفون وواتساب والعنوان", self.contact)]
        for index, tile in enumerate(tiles):
            grid.addWidget(tile, 1 + index // 3, index % 3)
        return page

    def build_search(self):
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 0, 0, 0)
        self.search = QLineEdit()
        self.search.setPlaceholderText("ابحث باسم الدواء أو المنتج أو المادة الفعالة")
        self.category, self.form = QComboBox(), QComboBox()
        self.category.addItem("كل الأقسام", None)
        used = {m["category_id"] for m in self.store.medicines()}     # customers only see sections with products
        for cat in self.store.categories():
            if cat["id"] in used:
                self.category.addItem(cat["name_ar"], cat["id"])
        self.form.addItem("كل الأشكال", None)
        for name in FORMS:
            self.form.addItem(name, name)
        self.search.textChanged.connect(lambda _: self.refresh())
        self.category.currentIndexChanged.connect(lambda _: self.refresh())
        self.form.currentIndexChanged.connect(lambda _: self.refresh())
        filters = row(self.search, self.category, self.form)
        filters.setStretch(0, 1)
        box.addLayout(filters)
        self.table = make_table(["الدواء / المنتج", "الشكل", "التركيز", "السعر", "متاح الآن؟", "يحتاج روشتة"])
        self.table.verticalHeader().setDefaultSectionSize(52)
        box.addWidget(self.table, 1)
        box.addLayout(row(button("عرض البدائل", self.show_alternatives),
                          button("لم تجد ما تبحث عنه؟ اسأل الصيدلي", self.ask, "light"),
                          button("مسح البحث", self.reset, "light"), None))
        return page

    def build_offers(self):
        self.offers_area = QScrollArea()
        self.offers_area.setWidgetResizable(True)
        self.offers_area.setFrameShape(QFrame.NoFrame)
        self.offers_area.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        return self.offers_area

    def show_page(self, index):
        self.stack.setCurrentIndex(index)
        self.home_btn.setVisible(index != 0)
        if index == 0:
            count = len(self.store.offers(active_only=True))
            self.offers_tile.setText(f"🏷️  العروض ({count})\nأحدث عروض الصيدلية" if count
                                     else "🏷️  العروض\nلا توجد عروض حالياً")
            phone = self.store.setting("info_phone")
            self.footer.setText(f"للتواصل مع الصيدلية: {phone}" if phone else "")
            self.footer.setVisible(bool(phone))
        elif index == 1:
            self.refresh()
        else:
            self.refresh_offers()

    def availability(self, med):
        if medicine_status(med) in ("ok", "low"):
            return "متاح الآن", "متاح الآن", "#059669"
        return "غير متاح حالياً", "غير متاح حالياً", "#DC2626"

    def refresh(self):
        found = self.store.medicines(self.search.text(), self.category.currentData(), self.form.currentData())
        fill_table(self.table, [(m["id"], [
            f"{m['trade_name_ar']} | {m['trade_name_en']}" + (" (مستورد)" if m["is_imported"] else ""),
            m["dosage_form"], m["strength"],
            price_cell(m["selling_price"]), self.availability(m),
            "نعم" if m["requires_prescription"] else "لا"]) for m in found])

    def refresh_offers(self):
        holder = QWidget()
        layout = QVBoxLayout(holder)
        offers = self.store.offers(active_only=True)
        if not offers:
            layout.addWidget(label("لا توجد عروض حالياً. تابعنا قريباً."))
        today = date.today().isoformat()
        for offer in offers:
            card = QFrame()
            card.setObjectName("card")
            inner = QVBoxLayout(card)
            title = label(offer["title"])
            title.setStyleSheet("font-size: 24px; font-weight: bold; color: #1F3C77;")
            inner.addWidget(title)
            if offer["description"]:
                inner.addWidget(label(offer["description"]))
            if offer["offer_price"]:
                price = f"سعر العرض: {money(offer['offer_price'])}"
                if offer["old_price"]:
                    price += f"   (بدلاً من {money(offer['old_price'])})"
                inner.addWidget(label(price))
            if offer["med_name"]:
                ready = offer["med_qty"] > 0 and offer["med_expiry"] >= today
                inner.addWidget(label(f"{offer['med_name']}: " + ("متاح الآن" if ready else "غير متاح حالياً")))
            inner.addWidget(label(f"ساري حتى {offer['ends_on']}"))
            layout.addWidget(card)
        layout.addStretch()
        self.offers_area.setWidget(holder)

    # ---- actions -------------------------------------------------------
    def show_alternatives(self):
        med_id = selected_id(self.table)
        self.popup(alternatives_text(self.store, med_id) if med_id else "اختر دواءً من القائمة أولاً")

    def popup(self, text):
        box = QMessageBox(QMessageBox.Information, APP_NAME, text, parent=self)
        box.addButton("حسناً", QMessageBox.AcceptRole)
        box.setWindowModality(Qt.WindowModal)  # keeps the staff window usable on a second screen
        QTimer.singleShot(KIOSK_IDLE_MS, box.reject)
        box.exec_()

    def run(self, dialog):
        dialog.setWindowModality(Qt.WindowModal)
        QTimer.singleShot(KIOSK_IDLE_MS * 3, dialog.reject)
        return dialog.exec_()

    def inquire(self):
        dialog = PrescriptionInput(self.store, "kiosk", self)
        if not self.run(dialog):
            return
        rx = self.store.prescription(dialog.rx_id)
        self.popup(f"الكود المرجعي: {rx['reference_code']}\n\n"
                   + (rx["auto_reply"] or "سيقوم الصيدلي بقراءة الروشتة ويرد عليك."))

    def ask(self):
        if time.monotonic() - self.last_ask < 20:
            return self.popup("انتظر لحظات قبل إرسال سؤال جديد")
        dialog = AskDialog(self.store, self)
        if self.run(dialog):
            self.last_ask = time.monotonic()
            phone = self.store.setting("info_phone")
            auto = self.store.inquiry_by_code(dialog.code)["auto_reply"]
            self.popup(f"تم إرسال سؤالك للصيدلي.\nكود الاستفسار: {dialog.code}\n\n"
                       + (f"{auto}\n\n" if auto else "")
                       + "احتفظ بالكود ثم اضغط «تابع ردّ استفسارك» لقراءة رد الصيدلي."
                       + (f"\nأو اتصل بنا: {phone}" if phone else ""))

    def follow(self):
        if time.monotonic() < self.code_locked:
            return self.popup("محاولات كثيرة. انتظر دقيقة ثم حاول مرة أخرى")
        code, ok = ask_text(self, "اكتب كود الاستفسار أو الروشتة (مثال: Q-1A2B3C)")
        if not ok or not code:
            return
        inquiry, rx = self.store.inquiry_by_code(code), self.store.prescription_by_code(code)
        if not inquiry and not rx:
            self.code_failures += 1
            if self.code_failures >= 5:
                self.code_failures, self.code_locked = 0, time.monotonic() + 60
            return self.popup("الكود غير صحيح")
        self.code_failures = 0
        if rx:
            return self.popup(f"حالة الروشتة: {RX_STATUS[rx['status']]}"
                              + (f"\n\n{rx['auto_reply']}" if rx["auto_reply"] else ""))
        if inquiry["status"] == "new":
            self.popup("وصل استفسارك للصيدلية وجارٍ الرد عليه."
                       + (f"\n\n{inquiry['auto_reply']}" if inquiry["auto_reply"] else ""))
        else:
            self.popup(f"ردّ الصيدلي:\n\n{inquiry['answer']}\n\n{REPLY_NOTE}")

    def contact(self):
        get = self.store.setting
        lines = [f"{title}: {value}" for title, value in (
            ("تليفون الصيدلية", get("info_phone")), ("واتساب", get("info_whatsapp")),
            ("العنوان", get("info_address")), ("مواعيد العمل", get("info_hours"))) if value]
        self.popup("\n".join(lines or ["اسأل أحد العاملين في الصيدلية"]) +
                   "\n\nللطوارئ الطبية اتصل بالإسعاف 123")

    def reset(self):
        self.search.clear()
        self.category.setCurrentIndex(0)
        self.form.setCurrentIndex(0)
        self.table.clearSelection()

    def idle(self):
        self.reset()
        self.show_page(0)
        self.timer.start(KIOSK_IDLE_MS)

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.KeyPress, QEvent.MouseButtonPress, QEvent.TouchBegin):
            self.timer.start(KIOSK_IDLE_MS)
        return False

    def exit_kiosk(self):
        if time.monotonic() < self.locked_until:
            return self.popup("محاولات كثيرة. انتظر دقيقة ثم حاول مرة أخرى")
        pin, ok = ask_text(self, "أدخل الرقم السري للموظف", True)
        if not ok:
            return
        if self.store.check_pin(pin):
            self.allow_close = True
            self.timer.stop()
            QApplication.instance().removeEventFilter(self)
            self.main.showMaximized()
            self.main.refresh_all()
            self.close()
        else:
            self.failures += 1
            if self.failures >= 3:
                self.failures, self.locked_until = 0, time.monotonic() + 60
            self.popup("رقم سري غير صحيح")

    def closeEvent(self, event):
        event.setAccepted(self.allow_close)


# --------------------------------------------------------------------------
# Main window
# --------------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self, store):
        super().__init__()
        self.store, self.kiosk = store, None
        self.setWindowTitle(APP_NAME)
        self.resize(1300, 740)
        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(220)
        side = QVBoxLayout(sidebar)
        picture = QLabel()
        picture.setPixmap(logo(112))
        picture.setAlignment(Qt.AlignCenter)
        name = label(APP_NAME)
        name.setAlignment(Qt.AlignCenter)
        name.setStyleSheet("font-size: 18px; font-weight: bold; padding-bottom: 14px;")
        side.addWidget(picture)
        side.addWidget(name)
        self.stack = QStackedWidget()
        self.sale_page = SalePage(self)
        self.rx_page = PrescriptionsPage(self)
        pages = [("لوحة التحكم", DashboardPage(self)), ("البيع", self.sale_page),
                 ("الأدوية", MedicinesPage(self)), ("الروشتات", self.rx_page),
                 ("التنبيهات", AlertsPage(self)), ("سجل المبيعات", HistoryPage(self)),
                 ("استفسارات العملاء", InquiriesPage(self)), ("العروض", OffersPage(self)),
                 ("النواقص", ShortagesPage(self)), ("الإعدادات", SettingsPage(self))]
        self.nav = QButtonGroup(self)
        for index, (title, page) in enumerate(pages):
            self.stack.addWidget(page)
            btn = QPushButton(title)
            btn.setCheckable(True)
            btn.clicked.connect(lambda _=False, i=index: self.go(i))
            self.nav.addButton(btn, index)
            side.addWidget(btn)
        side.addStretch()
        side.addWidget(button("وضع العملاء", self.open_kiosk, "light"))
        # In an RTL layout the first widget is placed on the right.
        layout.addWidget(sidebar)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(central)
        for keys, slot in (("F2", lambda: self.go(1)), ("Ctrl+N", self.new_medicine),
                           ("Ctrl+F", self.focus_search), ("F9", self.shortcut_checkout)):
            QShortcut(QKeySequence(keys), self).activated.connect(slot)
        self.seen_incoming = store.incoming_count()
        self.cloud_factory, self.workers, self.syncing = Cloud, [], False
        self.go(0)
        self.refresh_all()
        self.sync_timer = QTimer(self)
        self.sync_timer.timeout.connect(self.auto_sync)
        self.sync_timer.start(SYNC_INTERVAL_MS)
        QTimer.singleShot(8000, self.auto_sync)
        self.poll = QTimer(self)
        self.poll.timeout.connect(self.check_incoming)
        self.poll.start(15_000)
        count = len(store.alerts())
        if count:
            self.statusBar().showMessage(f"يوجد {count} تنبيه للمخزون والصلاحية", 15000)

    def go(self, index):
        self.stack.setCurrentIndex(index)
        self.nav.button(index).setChecked(True)
        self.stack.currentWidget().refresh()

    def refresh_all(self):
        for i in range(self.stack.count()):
            self.stack.widget(i).refresh()
        count = len(self.store.alerts())
        self.nav.button(4).setText(f"التنبيهات ({count})" if count else "التنبيهات")
        missing = sum(1 for m in self.store.shortages() if m["order_status"] != "ordered")
        self.nav.button(8).setText(f"النواقص ({missing})" if missing else "النواقص")
        waiting = self.store.new_inquiries()
        self.nav.button(6).setText(f"استفسارات العملاء ({waiting})" if waiting else "استفسارات العملاء")

    # ---- sync with the customer web page ------------------------------------
    def auto_sync(self):
        if load_cloud_config().get("auto", True):
            self.sync_now()

    def start_worker(self, task, done):
        worker = Worker(task)
        worker.succeeded.connect(done)
        worker.failed.connect(self.sync_failed)
        self.workers = [w for w in self.workers if w.isRunning()] + [worker]
        worker.start()

    def sync_now(self, manual=False):
        config = load_cloud_config()
        if self.syncing:
            return
        if not (config.get("url") and config.get("key")):
            if manual:
                info(self, "أدخل رابط الخادم والمفتاح في الإعدادات أولاً")
            return
        self.sync_manual, self.syncing = manual, True
        try:
            self.cloud = self.cloud_factory(config["url"], config["key"])
        except CloudError as error:
            return self.sync_failed(str(error))
        self.start_worker(self.cloud.fetch_new, self.sync_fetched)

    def sync_fetched(self, fetched):
        try:
            done_q, done_rx, self.sync_new = apply_fetched(self.store, fetched)
            payload = build_payload(self.store)
        except Exception:
            logging.exception("Sync import failed")
            return self.sync_failed("تعذر حفظ الطلبات الجديدة")
        self.start_worker(lambda: self.cloud.push(payload, done_q, done_rx), self.sync_done)

    def sync_done(self, _):
        self.syncing = False
        text = f"تمت المزامنة مع صفحة العملاء ({self.sync_new} طلب جديد)"
        if self.sync_new:
            QApplication.beep()
        self.seen_incoming = self.store.incoming_count()
        self.refresh_all()
        self.statusBar().showMessage(text, 20000)
        if self.sync_manual:
            info(self, text)

    def sync_failed(self, text):
        self.syncing = False
        self.statusBar().showMessage("فشلت المزامنة: " + text, 20000)
        if getattr(self, "sync_manual", False):
            info(self, "فشلت المزامنة: " + text)

    def closeEvent(self, event):
        for worker in self.workers:
            worker.wait(5000)
        super().closeEvent(event)

    def check_incoming(self):
        """Notify staff when a customer sends a question or prescription from the kiosk."""
        count = self.store.incoming_count()
        if count > self.seen_incoming and self.isVisible():
            QApplication.beep()
            self.statusBar().showMessage("وصل استفسار أو روشتة جديدة من العملاء", 30000)
        self.seen_incoming = count
        self.nav.button(6).setText(
            f"استفسارات العملاء ({self.store.new_inquiries()})" if self.store.new_inquiries()
            else "استفسارات العملاء")
        self.stack.widget(6).refresh()
        self.rx_page.refresh()

    def reset_state(self):
        self.sale_page.clear()
        self.rx_page.rx_id, self.rx_page.dirty = None, False
        self.rx_page.load(None)
        self.stack.widget(2).load_categories()
        self.refresh_all()

    def focus_search(self):
        search = getattr(self.stack.currentWidget(), "search", None)
        if search:
            search.setFocus()
            search.selectAll()

    def shortcut_checkout(self):
        if self.stack.currentWidget() is self.sale_page:
            self.sale_page.checkout()

    def new_medicine(self):
        if MedicineDialog(self.store, parent=self).exec_():
            self.refresh_all()

    def new_prescription(self):
        dialog = PrescriptionInput(self.store, "staff", self)
        if dialog.exec_():
            self.go(3)
            self.rx_page.open(dialog.rx_id)
            self.refresh_all()

    def restock(self, med_id):
        amount, ok = QInputDialog.getInt(self, APP_NAME, "الكمية الواردة", 10, 1, 100000)
        if ok:
            self.store.restock(med_id, amount)
            self.refresh_all()

    def create_pin(self):
        pin, ok = ask_text(self, "اختر رقماً سرياً من 4 أرقام على الأقل", True)
        if not ok:
            return False
        again, ok = ask_text(self, "أعد إدخال الرقم السري", True)
        pin, again = pin.translate(DIGITS), again.translate(DIGITS)
        if not ok or pin != again or len(pin) < 4 or not pin.isdigit():
            info(self, "الرقم السري غير صالح أو غير متطابق")
            return False
        self.store.set_pin(pin)
        info(self, "تم حفظ الرقم السري")
        return True

    def open_kiosk(self):
        if not self.store.setting("pin") and not self.create_pin():
            return
        self.kiosk = Kiosk(self)
        others = [s for s in QApplication.screens() if s is not self.screen()]
        if others:
            # Second monitor: customers use it while staff keep working on this one.
            self.kiosk.show()
            self.kiosk.windowHandle().setScreen(others[0])
            self.kiosk.setGeometry(others[0].geometry())
            self.kiosk.showFullScreen()
        else:
            self.kiosk.showFullScreen()
            self.hide()


def main():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setLayoutDirection(Qt.RightToLeft)
    app.setFont(QFont("Segoe UI", 10))
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    app.setWindowIcon(QIcon(logo(128)))
    splash = make_splash()
    splash.show()
    app.processEvents()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=str(DATA_DIR / "errors.log"), encoding="utf-8")

    def report(kind, value, trace):
        logging.error("Unhandled error", exc_info=(kind, value, trace))
        info(None, "حدث خطأ غير متوقع وتم تسجيله في ملف errors.log")

    sys.excepthook = report
    try:
        window = MainWindow(Store(DB_PATH))
    except Exception:
        logging.exception("Startup failed")
        splash.close()
        info(None, "تعذر تشغيل البرنامج. راجع ملف errors.log")
        return 1
    window.showMaximized()
    splash.finish(window)
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
