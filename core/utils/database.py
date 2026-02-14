"""
Veritabanı işlemleri - Üretilen videoları takip et
"""
import sqlite3
from datetime import datetime
from typing import List, Dict, Optional
from pathlib import Path
from .config import Config
from .logger import logger


class Database:
    """Video üretim takibi için SQLite veritabanı"""
    
    def __init__(self, db_path: Path = None):
        self.db_path = db_path or Config.DB_PATH
        self.init_database()
    
    def init_database(self):
        """Veritabanını ve tabloları oluştur"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Videos tablosu
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS videos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trend_topic TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT,
                    script_path TEXT,
                    video_path TEXT,
                    thumbnail_path TEXT,
                    youtube_id TEXT,
                    youtube_url TEXT,
                    status TEXT DEFAULT 'created',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    uploaded_at TIMESTAMP,
                    views INTEGER DEFAULT 0,
                    likes INTEGER DEFAULT 0,
                    comments INTEGER DEFAULT 0
                )
            """)
            
            # Trends tablosu
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS trends (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic TEXT NOT NULL,
                    rank INTEGER,
                    traffic INTEGER,
                    related_queries TEXT,
                    fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    processed BOOLEAN DEFAULT 0
                )
            """)
            
            # Logs tablosu
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS execution_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_date DATE NOT NULL,
                    trends_collected INTEGER DEFAULT 0,
                    videos_created INTEGER DEFAULT 0,
                    videos_uploaded INTEGER DEFAULT 0,
                    errors INTEGER DEFAULT 0,
                    duration_seconds REAL,
                    status TEXT,
                    error_message TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            conn.commit()
            logger.info(f"Veritabanı başlatıldı: {self.db_path}")
    
    def add_trend(self, topic: str, rank: int, traffic: int = None, 
                  related_queries: str = None) -> int:
        """Yeni trend ekle"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO trends (topic, rank, traffic, related_queries)
                VALUES (?, ?, ?, ?)
            """, (topic, rank, traffic, related_queries))
            conn.commit()
            return cursor.lastrowid
    
    def add_video(self, trend_topic: str, title: str, description: str = None,
                  script_path: str = None) -> int:
        """Yeni video kaydı ekle"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO videos (trend_topic, title, description, script_path)
                VALUES (?, ?, ?, ?)
            """, (trend_topic, title, description, script_path))
            conn.commit()
            return cursor.lastrowid
    
    def update_video(self, video_id: int, **kwargs):
        """Video kaydını güncelle"""
        allowed_fields = {
            'video_path', 'thumbnail_path', 'youtube_id', 'youtube_url',
            'status', 'uploaded_at', 'views', 'likes', 'comments'
        }
        
        updates = {k: v for k, v in kwargs.items() if k in allowed_fields}
        
        if not updates:
            return
        
        set_clause = ", ".join([f"{k} = ?" for k in updates.keys()])
        values = list(updates.values()) + [video_id]
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(f"""
                UPDATE videos SET {set_clause} WHERE id = ?
            """, values)
            conn.commit()
    
    def mark_trend_processed(self, topic: str):
        """Trend'i işlenmiş olarak işaretle"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE trends SET processed = 1 
                WHERE topic = ? AND DATE(fetched_at) = DATE('now')
            """, (topic,))
            conn.commit()
    
    def get_unprocessed_trends(self, limit: int = 3) -> List[Dict]:
        """İşlenmemiş trendleri getir"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM trends 
                WHERE processed = 0 AND DATE(fetched_at) = DATE('now')
                ORDER BY rank ASC
                LIMIT ?
            """, (limit,))
            return [dict(row) for row in cursor.fetchall()]
    
    def get_today_videos(self) -> List[Dict]:
        """Bugün oluşturulan videoları getir"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM videos 
                WHERE DATE(created_at) = DATE('now')
                ORDER BY created_at DESC
            """)
            return [dict(row) for row in cursor.fetchall()]
    
    def log_execution(self, run_date: str, trends_collected: int = 0,
                     videos_created: int = 0, videos_uploaded: int = 0,
                     errors: int = 0, duration: float = 0,
                     status: str = "success", error_message: str = None):
        """Çalıştırma logunu kaydet"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO execution_logs 
                (run_date, trends_collected, videos_created, videos_uploaded,
                 errors, duration_seconds, status, error_message)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (run_date, trends_collected, videos_created, videos_uploaded,
                  errors, duration, status, error_message))
            conn.commit()
    
    def get_statistics(self, days: int = 7) -> Dict:
        """İstatistikleri getir"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Toplam video sayısı
            cursor.execute("SELECT COUNT(*) FROM videos")
            total_videos = cursor.fetchone()[0]
            
            # Yüklenen video sayısı
            cursor.execute("SELECT COUNT(*) FROM videos WHERE status = 'uploaded'")
            uploaded_videos = cursor.fetchone()[0]
            
            # Son N gün istatistikleri
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_runs,
                    SUM(videos_created) as total_created,
                    SUM(videos_uploaded) as total_uploaded,
                    SUM(errors) as total_errors,
                    AVG(duration_seconds) as avg_duration
                FROM execution_logs
                WHERE run_date >= DATE('now', ?)
            """, (f'-{days} days',))
            
            stats = cursor.fetchone()
            
            return {
                'total_videos': total_videos,
                'uploaded_videos': uploaded_videos,
                'last_7_days': {
                    'runs': stats[0] or 0,
                    'created': stats[1] or 0,
                    'uploaded': stats[2] or 0,
                    'errors': stats[3] or 0,
                    'avg_duration': stats[4] or 0
                }
            }


# Singleton instance
db = Database()
