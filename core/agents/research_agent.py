"""
İçerik araştırma ve senaryo yazma ajanı (Claude AI kullanarak)
"""
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Optional
import anthropic
from utils import logger, Config, db


class ResearchAgent:
    """İçerik araştırma ve script yazma ajanı"""
    
    def __init__(self):
        self.client = anthropic.Anthropic(api_key=Config.ANTHROPIC_API_KEY)
        self.model = Config.CLAUDE_MODEL
    
    def research_and_create_script(self, trend_topic: str, 
                                   trend_info: Dict = None) -> Dict[str, str]:
        """
        Trend konusunu araştır ve video senaryosu oluştur
        
        Args:
            trend_topic: Trend konusu
            trend_info: Ek trend bilgileri (ilgili sorgular, vs.)
            
        Returns:
            Dict with title, script, visual_suggestions, metadata
        """
        try:
            logger.info(f"Araştırma başlatılıyor: {trend_topic}")
            
            # İçerik araştırması yap
            research_data = self._research_topic(trend_topic, trend_info)
            
            logger.info(f"Senaryo yazılıyor: {trend_topic}")
            
            # Senaryo oluştur
            script_data = self._generate_script(trend_topic, research_data)
            
            # Dosyaya kaydet
            script_path = self._save_script(trend_topic, script_data)
            script_data['script_path'] = str(script_path)
            
            logger.info(f"✓ Senaryo tamamlandı: {script_data['title']}")
            
            return script_data
            
        except Exception as e:
            logger.error(f"Araştırma/senaryo hatası ({trend_topic}): {e}")
            raise
    
    def _research_topic(self, topic: str, trend_info: Dict = None) -> str:
        """
        Konuyu web'de araştır
        
        Args:
            topic: Araştırılacak konu
            trend_info: Ek bilgiler
            
        Returns:
            Araştırma özeti
        """
        research_prompt = f"""Lütfen "{topic}" konusunu araştır ve aşağıdaki bilgileri topla:

1. Bu trend neden popüler? (Güncel olaylar, haberler)
2. Ana gerçekler ve veriler
3. İnsanların ilgisini çeken yönler
4. İlgili terimler ve kavramlar

İlgili sorgular: {trend_info.get('related_queries', 'Yok') if trend_info else 'Yok'}

Araştırma sonuçlarını özet olarak sun. Web'de arama yaparak güncel bilgileri bul."""

        try:
            # Claude'a web araması yaparak araştırma yaptırıyoruz
            response = self.client.messages.create(
                model=self.model,
                max_tokens=2000,
                system=Config.RESEARCH_SYSTEM_PROMPT,
                messages=[{
                    "role": "user",
                    "content": research_prompt
                }],
                # Web search tool kullanımı için
                tools=[
                    {
                        "type": "web_search_20250305",
                        "name": "web_search"
                    }
                ]
            )
            
            # Response'dan text içeriği çıkar
            research_text = ""
            for block in response.content:
                if block.type == "text":
                    research_text += block.text
            
            return research_text
            
        except Exception as e:
            logger.warning(f"Web araştırması başarısız, devam ediliyor: {e}")
            return f"Trend: {topic}"
    
    def _generate_script(self, topic: str, research_data: str) -> Dict[str, str]:
        """
        Araştırma verisinden senaryo oluştur
        
        Args:
            topic: Video konusu
            research_data: Araştırma sonuçları
            
        Returns:
            Script dictionary with title, intro, main_content, conclusion, visuals
        """
        script_prompt = Config.VIDEO_SCRIPT_TEMPLATE.format(
            topic=topic,
            trend_info=research_data
        )
        
        response = self.client.messages.create(
            model=self.model,
            max_tokens=3000,
            system=Config.RESEARCH_SYSTEM_PROMPT + "\n\nSenaryo formatına kesinlikle uy!",
            messages=[{
                "role": "user",
                "content": script_prompt
            }]
        )
        
        # Response'ı parse et
        script_text = ""
        for block in response.content:
            if block.type == "text":
                script_text = block.text
                break
        
        # Senaryoyu bölümlere ayır
        script_data = self._parse_script(script_text, topic)
        
        return script_data
    
    def _parse_script(self, script_text: str, topic: str) -> Dict[str, str]:
        """
        Senaryo metnini bölümlere ayır
        
        Args:
            script_text: Ham senaryo metni
            topic: Konu
            
        Returns:
            Parsed script dictionary
        """
        lines = script_text.strip().split('\n')
        
        script_data = {
            'title': topic,
            'intro': '',
            'main_content': '',
            'conclusion': '',
            'visual_suggestions': '',
            'full_script': script_text
        }
        
        current_section = None
        
        for line in lines:
            line = line.strip()
            
            if not line or line.startswith('---'):
                continue
            
            # Bölüm başlıklarını tespit et
            if line.startswith('BAŞLIK:') or line.startswith('TITLE:'):
                script_data['title'] = line.split(':', 1)[1].strip()
            elif line.startswith('GİRİŞ') or line.startswith('INTRO'):
                current_section = 'intro'
            elif line.startswith('ANA İÇERİK') or line.startswith('MAIN'):
                current_section = 'main_content'
            elif line.startswith('SONUÇ') or line.startswith('CONCLUSION'):
                current_section = 'conclusion'
            elif line.startswith('GÖRSEL') or line.startswith('VISUAL'):
                current_section = 'visual_suggestions'
            elif current_section:
                script_data[current_section] += line + '\n'
        
        # Temizle
        for key in ['intro', 'main_content', 'conclusion', 'visual_suggestions']:
            script_data[key] = script_data[key].strip()
        
        return script_data
    
    def _save_script(self, topic: str, script_data: Dict) -> Path:
        """
        Senaryoyu dosyaya kaydet
        
        Args:
            topic: Konu
            script_data: Senaryo verisi
            
        Returns:
            Path to saved script file
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_topic = "".join(c for c in topic if c.isalnum() or c in (' ', '-', '_')).strip()
        safe_topic = safe_topic.replace(' ', '_')[:50]
        
        filename = f"{timestamp}_{safe_topic}.json"
        filepath = Config.SCRIPTS_DIR / filename
        
        # JSON olarak kaydet
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(script_data, f, ensure_ascii=False, indent=2)
        
        logger.info(f"Senaryo kaydedildi: {filepath.name}")
        
        return filepath
    
    def create_multiple_scripts(self, trends: list) -> list:
        """
        Birden fazla trend için senaryo oluştur
        
        Args:
            trends: List of trend dictionaries
            
        Returns:
            List of script data dictionaries
        """
        scripts = []
        
        for trend in trends:
            try:
                topic = trend.get('topic') or trend
                trend_info = trend if isinstance(trend, dict) else None
                
                script = self.research_and_create_script(topic, trend_info)
                scripts.append(script)
                
                # Veritabanına kaydet
                video_id = db.add_video(
                    trend_topic=topic,
                    title=script['title'],
                    description=script.get('main_content', '')[:500],
                    script_path=script['script_path']
                )
                
                script['video_id'] = video_id
                
            except Exception as e:
                logger.error(f"Senaryo oluşturulamadı ({topic}): {e}")
                continue
        
        return scripts


if __name__ == "__main__":
    # Test
    agent = ResearchAgent()
    
    test_topic = "Yapay Zeka ve ChatGPT"
    script = agent.research_and_create_script(test_topic)
    
    print("\n=== OLUŞTURULAN SENARYO ===")
    print(f"Başlık: {script['title']}")
    print(f"\nGiriş:\n{script['intro']}")
    print(f"\nAna İçerik:\n{script['main_content']}")
    print(f"\nSonuç:\n{script['conclusion']}")
