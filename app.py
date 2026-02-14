#!/usr/bin/env python3
"""
AI YouTube Otomasyon - Web Dashboard
iPhone Safari'den kullanılabilir kontrol paneli
"""
from flask import Flask, render_template, request, jsonify, send_file
from flask_cors import CORS
import sys
from pathlib import Path
import json
from datetime import datetime
import threading
import os

# Ana proje modüllerini import et
sys.path.insert(0, str(Path(__file__).parent / 'core'))

from core.utils import logger, Config, db
from core.agents import (
    TrendCollectorAgent,
    ResearchAgent,
    VideoGeneratorAgent,
    YouTubePublisherAgent
)

app = Flask(__name__)
CORS(app)
app.config['SECRET_KEY'] = 'your-secret-key-change-this'

# Global state
current_job = {
    'status': 'idle',  # idle, running, completed, error
    'progress': 0,
    'message': '',
    'videos': []
}

def run_automation_job(trends=None):
    """Background thread için otomasyon görevi"""
    global current_job
    
    try:
        current_job['status'] = 'running'
        current_job['progress'] = 10
        current_job['message'] = 'Trendler toplanıyor...'
        
        # 1. Trend Collection
        collector = TrendCollectorAgent()
        if trends:
            trend_list = [{'topic': t.strip(), 'rank': i+1} for i, t in enumerate(trends)]
        else:
            trend_list = collector.get_daily_trends()
        
        current_job['progress'] = 25
        current_job['message'] = f'{len(trend_list)} trend toplandı'
        
        # 2. Research & Script
        researcher = ResearchAgent()
        scripts = []
        
        for idx, trend in enumerate(trend_list):
            current_job['progress'] = 25 + (idx * 15)
            topic = trend['topic'] if isinstance(trend, dict) else trend
            current_job['message'] = f'Araştırılıyor: {topic}'
            
            script = researcher.research_and_create_script(topic, trend)
            scripts.append(script)
        
        current_job['progress'] = 55
        current_job['message'] = 'Videolar oluşturuluyor...'
        
        # 3. Video Generation
        generator = VideoGeneratorAgent()
        videos = []
        
        for idx, script in enumerate(scripts):
            current_job['progress'] = 55 + (idx * 10)
            current_job['message'] = f'Video üretiliyor: {script["title"]}'
            
            video_data = generator.create_video(script)
            video_data['script'] = script
            videos.append(video_data)
        
        current_job['progress'] = 85
        current_job['message'] = 'YouTube\'a yükleniyor...'
        
        # 4. YouTube Upload
        publisher = YouTubePublisherAgent()
        
        for idx, video in enumerate(videos):
            current_job['progress'] = 85 + (idx * 5)
            current_job['message'] = f'Yükleniyor: {video["script"]["title"]}'
            
            result = publisher.upload_video(
                Path(video['video_path']),
                video['script'],
                Path(video['thumbnail_path'])
            )
            
            video['youtube_url'] = result['youtube_url']
        
        current_job['status'] = 'completed'
        current_job['progress'] = 100
        current_job['message'] = f'{len(videos)} video başarıyla yüklendi!'
        current_job['videos'] = videos
        
    except Exception as e:
        logger.error(f"Job error: {e}")
        current_job['status'] = 'error'
        current_job['message'] = str(e)


@app.route('/')
def index():
    """Ana sayfa"""
    return render_template('index.html')


@app.route('/api/status')
def get_status():
    """Mevcut job durumu"""
    return jsonify(current_job)


@app.route('/api/stats')
def get_stats():
    """Sistem istatistikleri"""
    stats = db.get_statistics()
    return jsonify(stats)


@app.route('/api/videos')
def get_videos():
    """Bugün oluşturulan videolar"""
    videos = db.get_today_videos()
    return jsonify(videos)


@app.route('/api/start', methods=['POST'])
def start_job():
    """Yeni job başlat"""
    global current_job
    
    if current_job['status'] == 'running':
        return jsonify({'error': 'Bir iş zaten çalışıyor'}), 400
    
    data = request.json or {}
    trends = data.get('trends', '').split(',') if data.get('trends') else None
    
    # Reset state
    current_job = {
        'status': 'running',
        'progress': 0,
        'message': 'Başlatılıyor...',
        'videos': []
    }
    
    # Background thread'de çalıştır
    thread = threading.Thread(target=run_automation_job, args=(trends,))
    thread.daemon = True
    thread.start()
    
    return jsonify({'message': 'İş başlatıldı'})


@app.route('/api/test', methods=['POST'])
def test_connection():
    """API bağlantı testi"""
    try:
        Config.validate()
        return jsonify({
            'status': 'ok',
            'message': 'Tüm API bağlantıları çalışıyor'
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))