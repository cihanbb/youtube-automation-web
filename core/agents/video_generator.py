"""
Video oluşturma ajanı - TTS + Görsel + Montaj
"""
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List
import openai
from openai import OpenAI
from moviepy.editor import (
    ImageClip, AudioFileClip, concatenate_videoclips,
    CompositeVideoClip, TextClip, ColorClip
)
from PIL import Image, ImageDraw, ImageFont
import requests
from io import BytesIO
from utils import logger, Config, db


class VideoGeneratorAgent:
    """Video üretim ajanı"""
    
    def __init__(self):
        self.openai_client = OpenAI(api_key=Config.OPENAI_API_KEY)
        self.resolution = self._parse_resolution(Config.VIDEO_RESOLUTION)
        self.fps = Config.VIDEO_FPS
    
    def _parse_resolution(self, res_str: str) -> tuple:
        """Resolution string'i parse et (örn: '1080p' -> (1920, 1080))"""
        resolutions = {
            '720p': (1280, 720),
            '1080p': (1920, 1080),
            '1440p': (2560, 1440),
            '4k': (3840, 2160)
        }
        return resolutions.get(res_str.lower(), (1920, 1080))
    
    def create_video(self, script_data: Dict, video_id: int = None) -> Dict[str, str]:
        """
        Senaryo verisinden video oluştur
        
        Args:
            script_data: Script dictionary (title, intro, main_content, etc.)
            video_id: Database video ID
            
        Returns:
            Dict with video_path, thumbnail_path, duration
        """
        try:
            logger.info(f"Video oluşturuluyor: {script_data['title']}")
            
            # 1. Ses üret (TTS)
            audio_path = self._generate_audio(script_data)
            
            # 2. Görseller üret
            images = self._generate_images(script_data)
            
            # 3. Video montaj
            video_path = self._assemble_video(script_data, audio_path, images)
            
            # 4. Thumbnail oluştur
            thumbnail_path = self._create_thumbnail(script_data, images[0] if images else None)
            
            # 5. Metadata
            from moviepy.editor import VideoFileClip
            with VideoFileClip(str(video_path)) as clip:
                duration = clip.duration
            
            result = {
                'video_path': str(video_path),
                'thumbnail_path': str(thumbnail_path),
                'audio_path': str(audio_path),
                'duration': duration
            }
            
            # Veritabanını güncelle
            if video_id:
                db.update_video(
                    video_id,
                    video_path=str(video_path),
                    thumbnail_path=str(thumbnail_path),
                    status='video_created'
                )
            
            logger.info(f"✓ Video oluşturuldu: {video_path.name} ({duration:.1f}s)")
            
            return result
            
        except Exception as e:
            logger.error(f"Video oluşturma hatası: {e}")
            raise
    
    def _generate_audio(self, script_data: Dict) -> Path:
        """
        TTS ile ses dosyası oluştur
        
        Args:
            script_data: Script verisi
            
        Returns:
            Path to audio file
        """
        logger.info("Ses üretiliyor (TTS)...")
        
        # Tam metni birleştir
        full_text = "\n\n".join([
            script_data.get('intro', ''),
            script_data.get('main_content', ''),
            script_data.get('conclusion', '')
        ]).strip()
        
        # OpenAI TTS
        response = self.openai_client.audio.speech.create(
            model=Config.OPENAI_TTS_MODEL,
            voice=Config.VOICE_MODEL,
            input=full_text
        )
        
        # Dosyaya kaydet
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_title = "".join(c for c in script_data['title'] if c.isalnum() or c in (' ', '-', '_'))[:30]
        audio_filename = f"{timestamp}_{safe_title}.mp3"
        audio_path = Config.AUDIO_DIR / audio_filename
        
        response.stream_to_file(audio_path)
        
        logger.info(f"✓ Ses oluşturuldu: {audio_path.name}")
        
        return audio_path
    
    def _generate_images(self, script_data: Dict, count: int = 4) -> List[Path]:
        """
        AI ile görseller üret
        
        Args:
            script_data: Script verisi
            count: Üretilecek görsel sayısı
            
        Returns:
            List of image paths
        """
        logger.info(f"Görseller üretiliyor ({count} adet)...")
        
        images = []
        visual_suggestions = script_data.get('visual_suggestions', '')
        
        # Görsel prompt'ları oluştur
        prompts = self._create_image_prompts(script_data, count)
        
        for idx, prompt in enumerate(prompts, 1):
            try:
                logger.info(f"  Görsel {idx}/{count} üretiliyor...")
                
                # DALL-E ile görsel üret
                response = self.openai_client.images.generate(
                    model=Config.OPENAI_IMAGE_MODEL,
                    prompt=prompt,
                    size="1024x1024",
                    quality="standard",
                    n=1
                )
                
                # Görseli indir ve kaydet
                image_url = response.data[0].url
                img_response = requests.get(image_url)
                img = Image.open(BytesIO(img_response.content))
                
                # Resize to video resolution
                img = img.resize(self.resolution, Image.Resampling.LANCZOS)
                
                # Kaydet
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                img_filename = f"{timestamp}_scene{idx}.png"
                img_path = Config.OUTPUT_DIR / "images" / img_filename
                img_path.parent.mkdir(exist_ok=True)
                
                img.save(img_path)
                images.append(img_path)
                
                logger.info(f"  ✓ Görsel {idx} kaydedildi")
                
            except Exception as e:
                logger.warning(f"Görsel {idx} oluşturulamadı: {e}")
                # Fallback: düz renkli arka plan
                fallback_img = self._create_fallback_image(script_data['title'], idx)
                images.append(fallback_img)
        
        return images
    
    def _create_image_prompts(self, script_data: Dict, count: int) -> List[str]:
        """
        Görsel prompt'ları oluştur
        
        Args:
            script_data: Script verisi
            count: Prompt sayısı
            
        Returns:
            List of image prompts
        """
        base_style = "modern, professional, clean, minimalist style, high quality"
        topic = script_data['title']
        
        # Basit prompt'lar oluştur
        prompts = [
            f"A modern illustration representing {topic}, {base_style}",
            f"Abstract visualization of {topic}, geometric shapes, {base_style}",
            f"Technology and innovation theme related to {topic}, {base_style}",
            f"Futuristic concept art about {topic}, {base_style}"
        ]
        
        return prompts[:count]
    
    def _create_fallback_image(self, title: str, index: int) -> Path:
        """
        Basit fallback görsel oluştur
        
        Args:
            title: Video başlığı
            index: Görsel numarası
            
        Returns:
            Path to created image
        """
        # Gradient arka plan
        img = Image.new('RGB', self.resolution, color=(30, 40, 60))
        draw = ImageDraw.Draw(img)
        
        # Basit metin ekle
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 60)
        except:
            font = ImageFont.load_default()
        
        # Merkeze metin
        text = f"#{index}"
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        
        position = (
            (self.resolution[0] - text_width) // 2,
            (self.resolution[1] - text_height) // 2
        )
        
        draw.text(position, text, fill=(255, 255, 255), font=font)
        
        # Kaydet
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        img_filename = f"{timestamp}_fallback{index}.png"
        img_path = Config.OUTPUT_DIR / "images" / img_filename
        img_path.parent.mkdir(exist_ok=True)
        
        img.save(img_path)
        
        return img_path
    
    def _assemble_video(self, script_data: Dict, audio_path: Path, 
                       images: List[Path]) -> Path:
        """
        Video montaj yap
        
        Args:
            script_data: Script verisi
            audio_path: Ses dosyası
            images: Görsel dosyaları
            
        Returns:
            Path to final video
        """
        logger.info("Video montajı yapılıyor...")
        
        # Ses dosyasını yükle
        audio = AudioFileClip(str(audio_path))
        total_duration = audio.duration
        
        # Her görselin süresi
        duration_per_image = total_duration / len(images)
        
        # Görsel clip'leri oluştur
        clips = []
        for img_path in images:
            clip = ImageClip(str(img_path), duration=duration_per_image)
            clips.append(clip)
        
        # Clip'leri birleştir
        video = concatenate_videoclips(clips, method="compose")
        
        # Ses ekle
        video = video.set_audio(audio)
        
        # Başlık overlay ekle (ilk 3 saniye)
        title_clip = TextClip(
            script_data['title'],
            fontsize=70,
            color='white',
            bg_color='black',
            size=self.resolution
        ).set_duration(3).set_position('center')
        
        final_video = CompositeVideoClip([video, title_clip.set_start(0)])
        
        # Kaydet
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_title = "".join(c for c in script_data['title'] if c.isalnum() or c in (' ', '-', '_'))[:30]
        video_filename = f"{timestamp}_{safe_title}.mp4"
        video_path = Config.VIDEOS_DIR / video_filename
        
        final_video.write_videofile(
            str(video_path),
            fps=self.fps,
            codec='libx264',
            audio_codec='aac',
            threads=4,
            preset='medium'
        )
        
        # Cleanup
        audio.close()
        final_video.close()
        
        logger.info(f"✓ Video montajı tamamlandı: {video_path.name}")
        
        return video_path
    
    def _create_thumbnail(self, script_data: Dict, first_image: Path = None) -> Path:
        """
        Video thumbnail'i oluştur
        
        Args:
            script_data: Script verisi
            first_image: İlk görsel (varsa)
            
        Returns:
            Path to thumbnail
        """
        logger.info("Thumbnail oluşturuluyor...")
        
        if first_image and first_image.exists():
            img = Image.open(first_image)
        else:
            # Basit thumbnail
            img = Image.new('RGB', (1280, 720), color=(20, 30, 50))
        
        # Başlık ekle
        draw = ImageDraw.Draw(img)
        
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 80)
        except:
            font = ImageFont.load_default()
        
        # Metin kutusu arka planı
        title = script_data['title']
        
        # Metni çiz (basit versiyon)
        bbox = draw.textbbox((0, 0), title, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        
        # Arka plan dikdörtgeni
        padding = 40
        rect_coords = [
            (img.width // 2 - text_width // 2 - padding, img.height // 2 - text_height // 2 - padding),
            (img.width // 2 + text_width // 2 + padding, img.height // 2 + text_height // 2 + padding)
        ]
        
        draw.rectangle(rect_coords, fill=(0, 0, 0, 180))
        
        # Metin
        position = (img.width // 2 - text_width // 2, img.height // 2 - text_height // 2)
        draw.text(position, title, fill=(255, 255, 255), font=font)
        
        # Kaydet
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_title = "".join(c for c in script_data['title'] if c.isalnum() or c in (' ', '-', '_'))[:30]
        thumb_filename = f"{timestamp}_{safe_title}_thumb.jpg"
        thumb_path = Config.THUMBNAILS_DIR / thumb_filename
        
        img.save(thumb_path, quality=95)
        
        logger.info(f"✓ Thumbnail oluşturuldu: {thumb_path.name}")
        
        return thumb_path


if __name__ == "__main__":
    # Test
    test_script = {
        'title': 'Test Video: Yapay Zeka Trendleri',
        'intro': 'Merhaba! Bugün yapay zeka trendlerinden bahsedeceğiz.',
        'main_content': 'ChatGPT ve diğer AI araçları dünyayı değiştiriyor. İşte en önemli gelişmeler...',
        'conclusion': 'Takipte kalın, daha fazla içerik için abone olmayı unutmayın!'
    }
    
    agent = VideoGeneratorAgent()
    result = agent.create_video(test_script)
    
    print("\n=== VIDEO OLUŞTURULDU ===")
    print(f"Video: {result['video_path']}")
    print(f"Thumbnail: {result['thumbnail_path']}")
    print(f"Süre: {result['duration']:.1f} saniye")
