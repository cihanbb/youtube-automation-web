"""
Yapılandırma ayarları ve environment variables yönetimi
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# .env dosyasını yükle
load_dotenv()

class Config:
    """Sistem yapılandırma ayarları"""
    
    # Proje yolları
    BASE_DIR = Path(__file__).parent.parent
    OUTPUT_DIR = BASE_DIR / "output"
    SCRIPTS_DIR = OUTPUT_DIR / "scripts"
    VIDEOS_DIR = OUTPUT_DIR / "videos"
    THUMBNAILS_DIR = OUTPUT_DIR / "thumbnails"
    AUDIO_DIR = OUTPUT_DIR / "audio"
    DATA_DIR = BASE_DIR / "data"
    LOGS_DIR = BASE_DIR / "logs"
    
    # API Anahtarları
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    STABILITY_API_KEY = os.getenv("STABILITY_API_KEY")
    
    # YouTube API
    YOUTUBE_CLIENT_ID = os.getenv("YOUTUBE_CLIENT_ID")
    YOUTUBE_CLIENT_SECRET = os.getenv("YOUTUBE_CLIENT_SECRET")
    YOUTUBE_CLIENT_SECRETS_FILE = BASE_DIR / "client_secrets.json"
    
    # Video Ayarları
    VIDEO_RESOLUTION = os.getenv("VIDEO_RESOLUTION", "1080p")
    VIDEO_FPS = int(os.getenv("VIDEO_FPS", "30"))
    VIDEO_DURATION = int(os.getenv("VIDEO_DURATION", "90"))
    
    # İçerik Ayarları
    LANGUAGE = os.getenv("LANGUAGE", "tr-TR")
    CONTENT_STYLE = os.getenv("CONTENT_STYLE", "informative")
    VOICE_MODEL = os.getenv("VOICE_MODEL", "alloy")
    
    # Google Trends Ayarları
    TRENDS_REGION = "TR"  # Türkiye
    TRENDS_COUNT = 3  # İlk 3 trend
    
    # YouTube Ayarları
    YOUTUBE_CATEGORY_ID = os.getenv("YOUTUBE_CATEGORY_ID", "28")
    YOUTUBE_PRIVACY = os.getenv("YOUTUBE_PRIVACY", "public")
    YOUTUBE_MADE_FOR_KIDS = os.getenv("YOUTUBE_MADE_FOR_KIDS", "false").lower() == "true"
    
    # Veritabanı
    DB_PATH = DATA_DIR / "videos.db"
    
    # Loglama
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE = LOGS_DIR / "automation.log"
    
    # AI Model Ayarları
    CLAUDE_MODEL = "claude-sonnet-4-20250514"
    OPENAI_TTS_MODEL = "tts-1-hd"
    OPENAI_IMAGE_MODEL = "dall-e-3"
    
    # Prompt Şablonları
    RESEARCH_SYSTEM_PROMPT = """Sen deneyimli bir içerik araştırmacısı ve senaryo yazarısın.
Görevin, verilen trend konusu hakkında kapsamlı araştırma yapıp, 60-90 saniye uzunluğunda 
ilgi çekici bir video senaryosu yazmak.

Senaryo özellikleri:
- Açık, anlaşılır ve akıcı Türkçe
- Dikkat çekici giriş (hook)
- 3-4 ana nokta
- Güçlü sonuç/call-to-action
- Fact-based, doğru bilgiler
- Güncel ve ilgi çekici
"""

    VIDEO_SCRIPT_TEMPLATE = """
Konu: {topic}
Trend Açıklaması: {trend_info}

Lütfen bu konu hakkında:
1. Web'de güncel araştırma yap
2. En önemli bilgileri belirle
3. 60-90 saniyelik video senaryosu yaz

Senaryo formatı:
---
BAŞLIK: [Çekici başlık]

GİRİŞ (10-15 saniye):
[Hook - dikkat çekici açılış]

ANA İÇERİK (40-60 saniye):
[3-4 ana nokta, açık ve net]

SONUÇ (10-15 saniye):
[Özet ve call-to-action]

GÖRSEL ÖNERİLERİ:
[Her bölüm için görsel açıklaması]
---
"""

    @classmethod
    def validate(cls):
        """Gerekli ayarların yapılıp yapılmadığını kontrol et"""
        required = {
            "ANTHROPIC_API_KEY": cls.ANTHROPIC_API_KEY,
            "OPENAI_API_KEY": cls.OPENAI_API_KEY,
        }
        
        missing = [key for key, value in required.items() if not value]
        
        if missing:
            raise ValueError(
                f"Eksik yapılandırma: {', '.join(missing)}. "
                f"Lütfen .env dosyasını kontrol edin."
            )
    
    @classmethod
    def create_directories(cls):
        """Gerekli dizinleri oluştur"""
        for directory in [
            cls.OUTPUT_DIR, cls.SCRIPTS_DIR, cls.VIDEOS_DIR,
            cls.THUMBNAILS_DIR, cls.AUDIO_DIR, cls.DATA_DIR, cls.LOGS_DIR
        ]:
            directory.mkdir(parents=True, exist_ok=True)


# Uygulama başlatıldığında
Config.create_directories()
