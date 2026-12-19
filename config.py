"""Konfigurasi global AI Writing Forensic Analyzer."""
import json, os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
PROCESSED_DIR = DATA_DIR / "processed"
REPORT_DIR = DATA_DIR / "reports"
DATASET_DIR = DATA_DIR / "datasets"
MODEL_DIR = BASE_DIR / "models"
DB_PATH = DATA_DIR / "app.db"
SETTINGS_PATH = DATA_DIR / "settings.json"
APP_VERSION = "1.0.0"

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}
MAX_FILE_MB = 25
MIN_WORDS_FOR_ANALYSIS = 80

DEFAULT_SETTINGS = {
    "app_language": "id",
    "doc_language": "id",
    "ocr_enabled": True,
    "ocr_language": "ind+eng",
    "tesseract_cmd": "",
    "reference_check_online": False,   # harus disetujui pengguna
    "llm_enabled": False,               # harus disetujui pengguna
    "llm_provider": "ollama",           # ollama (lokal) | openai_compatible
    "llm_base_url": "http://localhost:11434",
    "llm_model": "llama3.1",
    "keep_uploaded_files": False,
    "contact_email": "",               # untuk polite pool Crossref/OpenAlex
    # Bobot agregasi (dapat dikonfigurasi; BELUM dikalibrasi pada data validasi)
    "weights": {"linguistic": 0.30, "structural": 0.20, "consistency": 0.15,
                "content": 0.15, "ml": 0.20},
    "thresholds": {"low": 0.35, "high": 0.60},
}

def load_settings() -> dict:
    s = json.loads(json.dumps(DEFAULT_SETTINGS))
    if SETTINGS_PATH.exists():
        try:
            user = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
            for k, v in user.items():
                if isinstance(v, dict) and isinstance(s.get(k), dict):
                    s[k].update(v)
                else:
                    s[k] = v
        except Exception:
            pass
    # API key hanya dari environment / .env (tidak disimpan di settings.json)
    s["llm_api_key"] = os.environ.get("LLM_API_KEY", "")
    return s

def save_settings(s: dict) -> None:
    s = {k: v for k, v in s.items() if k != "llm_api_key"}
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SETTINGS_PATH.write_text(json.dumps(s, indent=2, ensure_ascii=False), encoding="utf-8")

def ensure_dirs():
    for d in (UPLOAD_DIR, PROCESSED_DIR, REPORT_DIR, DATASET_DIR, MODEL_DIR):
        d.mkdir(parents=True, exist_ok=True)

def load_dotenv():
    env = BASE_DIR / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))
load_dotenv()
