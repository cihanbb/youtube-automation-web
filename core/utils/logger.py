"""
Loglama ve izleme sistemi
"""
import logging
import sys
from pathlib import Path
from datetime import datetime
from .config import Config

class ColoredFormatter(logging.Formatter):
    """Renkli console output için formatter"""
    
    COLORS = {
        'DEBUG': '\033[36m',     # Cyan
        'INFO': '\033[32m',      # Green
        'WARNING': '\033[33m',   # Yellow
        'ERROR': '\033[31m',     # Red
        'CRITICAL': '\033[35m',  # Magenta
        'RESET': '\033[0m'
    }
    
    def format(self, record):
        color = self.COLORS.get(record.levelname, self.COLORS['RESET'])
        record.levelname = f"{color}{record.levelname}{self.COLORS['RESET']}"
        return super().format(record)


def setup_logger(name: str = "ai_youtube_automation") -> logging.Logger:
    """
    Logger'ı yapılandır ve döndür
    
    Args:
        name: Logger adı
        
    Returns:
        Yapılandırılmış logger instance
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, Config.LOG_LEVEL))
    
    # Önceki handler'ları temizle
    logger.handlers.clear()
    
    # Console handler (renkli)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_formatter = ColoredFormatter(
        '%(levelname)s | %(asctime)s | %(name)s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    console_handler.setFormatter(console_formatter)
    
    # File handler
    log_file = Config.LOGS_DIR / f"{datetime.now().strftime('%Y%m%d')}_automation.log"
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter(
        '%(levelname)s | %(asctime)s | %(name)s | %(funcName)s:%(lineno)d | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(file_formatter)
    
    # Handler'ları ekle
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)
    
    return logger


# Varsayılan logger
logger = setup_logger()
