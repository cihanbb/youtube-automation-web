"""
YouTube'a video yükleme ajanı
"""
import os
from pathlib import Path
from datetime import datetime
from typing import Dict, Optional
import pickle
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError
from utils import logger, Config, db


class YouTubePublisherAgent:
    """YouTube yayınlama ajanı"""
    
    # YouTube API scopes
    SCOPES = ['https://www.googleapis.com/auth/youtube.upload']
    
    def __init__(self):
        self.youtube = None
        self.authenticate()
    
    def authenticate(self):
        """YouTube API kimlik doğrulaması"""
        creds = None
        token_file = Config.BASE_DIR / 'token.pickle'
        
        # Token dosyası varsa yükle
        if token_file.exists():
            with open(token_file, 'rb') as token:
                creds = pickle.load(token)
        
        # Token yoksa veya geçersizse yenile
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                logger.info("YouTube token yenileniyor...")
                creds.refresh(Request())
            else:
                logger.info("YouTube kimlik doğrulaması yapılıyor...")
                
                if not Config.YOUTUBE_CLIENT_SECRETS_FILE.exists():
                    raise FileNotFoundError(
                        f"client_secrets.json bulunamadı: {Config.YOUTUBE_CLIENT_SECRETS_FILE}\n"
                        "Google Cloud Console'dan OAuth 2.0 credentials oluşturup "
                        "dosyayı proje dizinine kaydedin."
                    )
                
                flow = InstalledAppFlow.from_client_secrets_file(
                    Config.YOUTUBE_CLIENT_SECRETS_FILE,
                    self.SCOPES
                )
                creds = flow.run_local_server(port=0)
            
            # Token'ı kaydet
            with open(token_file, 'wb') as token:
                pickle.dump(creds, token)
        
        # YouTube service oluştur
        self.youtube = build('youtube', 'v3', credentials=creds)
        logger.info("✓ YouTube API bağlantısı kuruldu")
    
    def upload_video(self, video_path: Path, script_data: Dict, 
                    thumbnail_path: Path = None, video_id: int = None) -> Dict[str, str]:
        """
        YouTube'a video yükle
        
        Args:
            video_path: Video dosyası yolu
            script_data: Script verisi (metadata için)
            thumbnail_path: Thumbnail yolu
            video_id: Database video ID
            
        Returns:
            Dict with youtube_id, youtube_url
        """
        try:
            logger.info(f"YouTube'a yükleniyor: {script_data['title']}")
            
            # Metadata hazırla
            metadata = self._prepare_metadata(script_data)
            
            # Video yükle
            youtube_id = self._upload_to_youtube(video_path, metadata)
            youtube_url = f"https://www.youtube.com/watch?v={youtube_id}"
            
            logger.info(f"✓ Video yüklendi: {youtube_url}")
            
            # Thumbnail yükle
            if thumbnail_path and thumbnail_path.exists():
                self._upload_thumbnail(youtube_id, thumbnail_path)
            
            # Veritabanını güncelle
            if video_id:
                db.update_video(
                    video_id,
                    youtube_id=youtube_id,
                    youtube_url=youtube_url,
                    status='uploaded',
                    uploaded_at=datetime.now().isoformat()
                )
            
            result = {
                'youtube_id': youtube_id,
                'youtube_url': youtube_url
            }
            
            logger.info(f"✓ Yayın tamamlandı: {youtube_url}")
            
            return result
            
        except HttpError as e:
            logger.error(f"YouTube API hatası: {e}")
            raise
        except Exception as e:
            logger.error(f"Yükleme hatası: {e}")
            raise
    
    def _prepare_metadata(self, script_data: Dict) -> Dict:
        """
        Video metadata'sını hazırla
        
        Args:
            script_data: Script verisi
            
        Returns:
            YouTube metadata dictionary
        """
        title = script_data['title']
        
        # Description oluştur
        description = f"""{script_data.get('intro', '')}

{script_data.get('main_content', '')}

---
Bu video AI tarafından otomatik olarak oluşturulmuştur.

#trending #gündem #haber #ai
"""
        
        # Tags oluştur
        tags = [
            'trending',
            'gündem',
            'haber',
            'türkiye',
            'ai',
            'otomatik'
        ]
        
        # Başlıktan anahtar kelimeler ekle
        words = title.split()
        tags.extend([w.lower() for w in words if len(w) > 3][:5])
        
        metadata = {
            'snippet': {
                'title': title[:100],  # YouTube limiti: 100 karakter
                'description': description[:5000],  # YouTube limiti: 5000 karakter
                'tags': tags[:15],  # YouTube tavsiyesi: max 15 tag
                'categoryId': Config.YOUTUBE_CATEGORY_ID,
                'defaultLanguage': 'tr',
                'defaultAudioLanguage': 'tr'
            },
            'status': {
                'privacyStatus': Config.YOUTUBE_PRIVACY,
                'madeForKids': Config.YOUTUBE_MADE_FOR_KIDS,
                'selfDeclaredMadeForKids': Config.YOUTUBE_MADE_FOR_KIDS
            }
        }
        
        return metadata
    
    def _upload_to_youtube(self, video_path: Path, metadata: Dict) -> str:
        """
        YouTube'a video dosyası yükle
        
        Args:
            video_path: Video dosyası
            metadata: Video metadata
            
        Returns:
            YouTube video ID
        """
        # Media upload
        media = MediaFileUpload(
            str(video_path),
            chunksize=-1,  # Upload in a single request
            resumable=True,
            mimetype='video/mp4'
        )
        
        # Insert request
        request = self.youtube.videos().insert(
            part=','.join(metadata.keys()),
            body=metadata,
            media_body=media
        )
        
        # Upload
        response = None
        while response is None:
            status, response = request.next_chunk()
            if status:
                progress = int(status.progress() * 100)
                logger.info(f"  Yükleme: %{progress}")
        
        youtube_id = response['id']
        
        return youtube_id
    
    def _upload_thumbnail(self, youtube_id: str, thumbnail_path: Path):
        """
        Video thumbnail'ini yükle
        
        Args:
            youtube_id: YouTube video ID
            thumbnail_path: Thumbnail dosyası
        """
        try:
            logger.info("Thumbnail yükleniyor...")
            
            self.youtube.thumbnails().set(
                videoId=youtube_id,
                media_body=MediaFileUpload(str(thumbnail_path))
            ).execute()
            
            logger.info("✓ Thumbnail yüklendi")
            
        except HttpError as e:
            logger.warning(f"Thumbnail yüklenemedi: {e}")
    
    def update_video_stats(self, video_id: int, youtube_id: str):
        """
        Video istatistiklerini güncelle
        
        Args:
            video_id: Database video ID
            youtube_id: YouTube video ID
        """
        try:
            # Video istatistiklerini al
            request = self.youtube.videos().list(
                part='statistics',
                id=youtube_id
            )
            
            response = request.execute()
            
            if response['items']:
                stats = response['items'][0]['statistics']
                
                db.update_video(
                    video_id,
                    views=int(stats.get('viewCount', 0)),
                    likes=int(stats.get('likeCount', 0)),
                    comments=int(stats.get('commentCount', 0))
                )
                
                logger.info(f"Video istatistikleri güncellendi (ID: {youtube_id})")
        
        except Exception as e:
            logger.warning(f"İstatistik güncelleme hatası: {e}")
    
    def batch_upload(self, videos_data: list) -> list:
        """
        Birden fazla video yükle
        
        Args:
            videos_data: List of (video_path, script_data, thumbnail_path, video_id) tuples
            
        Returns:
            List of upload results
        """
        results = []
        
        for idx, (video_path, script_data, thumbnail_path, video_id) in enumerate(videos_data, 1):
            try:
                logger.info(f"\n--- Video {idx}/{len(videos_data)} yükleniyor ---")
                
                result = self.upload_video(
                    video_path,
                    script_data,
                    thumbnail_path,
                    video_id
                )
                
                results.append({
                    'success': True,
                    'video_id': video_id,
                    **result
                })
                
            except Exception as e:
                logger.error(f"Video {idx} yüklenemedi: {e}")
                results.append({
                    'success': False,
                    'video_id': video_id,
                    'error': str(e)
                })
        
        return results


if __name__ == "__main__":
    # Test (dikkat: gerçek yükleme yapar!)
    print("Bu test, gerçek bir YouTube yüklemesi yapar!")
    print("Devam etmek için 'EVET' yazın:")
    
    if input().strip().upper() == "EVET":
        agent = YouTubePublisherAgent()
        
        # Test videosu oluştur (basit)
        test_script = {
            'title': 'Test Video - AI Otomasyon',
            'intro': 'Bu bir test videosudur.',
            'main_content': 'AI otomasyon sistemi test ediliyor.'
        }
        
        print("\nTest için geçerli bir video dosyası yolu girin:")
        video_path = Path(input().strip())
        
        if video_path.exists():
            result = agent.upload_video(video_path, test_script)
            print(f"\n✓ Başarılı: {result['youtube_url']}")
        else:
            print("Video dosyası bulunamadı!")
