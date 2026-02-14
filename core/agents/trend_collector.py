"""
Google Trends'den günlük trend verilerini toplayan agent
"""
from pytrends.request import TrendReq
from typing import List, Dict
import time
from utils import logger, Config, db


class TrendCollectorAgent:
    """Google Trends veri toplama ajanı"""
    
    def __init__(self):
        self.pytrends = TrendReq(
            hl=Config.LANGUAGE[:2],  # 'tr'
            tz=180  # UTC+3 (Türkiye)
        )
        self.region = Config.TRENDS_REGION
        self.count = Config.TRENDS_COUNT
    
    def get_daily_trends(self) -> List[Dict[str, any]]:
        """
        Günlük trendleri al
        
        Returns:
            List of trend dictionaries with topic, rank, traffic info
        """
        try:
            logger.info(f"Google Trends verisi çekiliyor... (Bölge: {self.region})")
            
            # Günlük trendleri al
            trending_searches = self.pytrends.trending_searches(pn=self.region.lower())
            
            if trending_searches.empty:
                logger.warning("Trend verisi bulunamadı!")
                return []
            
            trends = []
            
            # İlk N trend'i al
            for idx, topic in enumerate(trending_searches[0][:self.count], 1):
                trend_data = {
                    'topic': topic,
                    'rank': idx,
                    'traffic': None,  # Pytrends doğrudan trafik verisi vermiyor
                    'related_queries': None
                }
                
                # Detaylı bilgi al (opsiyonel, rate limit riski var)
                try:
                    self._enrich_trend_data(trend_data)
                    time.sleep(1)  # Rate limiting için bekleme
                except Exception as e:
                    logger.warning(f"Trend detayları alınamadı ({topic}): {e}")
                
                trends.append(trend_data)
                
                # Veritabanına kaydet
                db.add_trend(
                    topic=trend_data['topic'],
                    rank=trend_data['rank'],
                    traffic=trend_data['traffic'],
                    related_queries=trend_data['related_queries']
                )
                
                logger.info(f"✓ Trend #{idx}: {topic}")
            
            logger.info(f"Toplam {len(trends)} trend toplandı")
            return trends
            
        except Exception as e:
            logger.error(f"Trend toplama hatası: {e}")
            raise
    
    def _enrich_trend_data(self, trend_data: Dict):
        """
        Trend verilerini zenginleştir (ilgili sorgular, vs.)
        
        Args:
            trend_data: Trend data dictionary (in-place update)
        """
        topic = trend_data['topic']
        
        try:
            # Interest over time (trafik göstergesi)
            self.pytrends.build_payload([topic], timeframe='now 1-d')
            interest_df = self.pytrends.interest_over_time()
            
            if not interest_df.empty and topic in interest_df.columns:
                trend_data['traffic'] = int(interest_df[topic].mean())
            
            # İlgili sorgular
            related = self.pytrends.related_queries()
            if topic in related and 'top' in related[topic]:
                top_queries = related[topic]['top']
                if not top_queries.empty:
                    # İlk 3 ilgili sorguyu al
                    queries = top_queries['query'].head(3).tolist()
                    trend_data['related_queries'] = ', '.join(queries)
                    
        except Exception as e:
            logger.debug(f"Zenginleştirme hatası ({topic}): {e}")
    
    def get_realtime_trends(self) -> List[str]:
        """
        Gerçek zamanlı trendleri al (alternatif metod)
        
        Returns:
            List of trending topics
        """
        try:
            # Realtime trending searches
            rt_trends = self.pytrends.realtime_trending_searches(pn=self.region)
            
            if not rt_trends.empty:
                return rt_trends['title'].head(self.count).tolist()
            
            return []
            
        except Exception as e:
            logger.warning(f"Realtime trends alınamadı: {e}")
            return []
    
    def get_trends_by_category(self, category: str = None) -> List[str]:
        """
        Kategoriye göre trendleri al
        
        Args:
            category: Kategori adı (örn: 'technology', 'sports')
            
        Returns:
            List of trending topics in category
        """
        # Not: pytrends kategori desteği sınırlı
        # Web scraping veya alternatif API kullanılabilir
        pass


if __name__ == "__main__":
    # Test
    collector = TrendCollectorAgent()
    trends = collector.get_daily_trends()
    
    print("\n=== GÜNLÜK TRENDLER ===")
    for trend in trends:
        print(f"\n#{trend['rank']}: {trend['topic']}")
        if trend['traffic']:
            print(f"   Trafik: {trend['traffic']}")
        if trend['related_queries']:
            print(f"   İlgili: {trend['related_queries']}")
