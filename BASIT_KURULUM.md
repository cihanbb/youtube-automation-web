# 📱 iPhone İçin Basit Kurulum Rehberi

## Ne Yapacağız?
Bir bulut sunucu kiralayıp sistemi oraya kuracağız. Sonra iPhone'dan web tarayıcı ile kullanacağız.

## 1. Bulut Sunucu Kirala (5 dakika)

**DigitalOcean öneriyorum** - En basit
- https://www.digitalocean.com
- Sign Up → Email ile kayıt
- Create Droplet:
  * Ubuntu 24.04
  * $6/ay plan
  * Password oluştur
- IP adresini not al (örn: 123.45.67.89)

## 2. Termius İndir (iPhone)

- App Store → "Termius" ara ve indir (ücretsiz)
- New Host:
  * Hostname: Sunucu IP'niz
  * Username: root
  * Password: Oluşturduğunuz şifre
- Connect

## 3. Kurulum Komutları (Termius'ta çalıştır)

```bash
# Kopyala yapıştır (teker teker):

# 1. Güncelle
apt update && apt upgrade -y

# 2. Python kur
apt install -y python3 python3-pip python3-venv git nginx

# 3. Projeyi indir (GitHub'a yükledikten sonra)
cd /var/www
git clone GITHUB_LINK youtube-automation

# 4. Kur
cd youtube-automation
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 5. API Anahtarlarını gir
nano .env
# Anahtarları yapıştır, CTRL+X, Y, Enter

# 6. Çalıştır
gunicorn --bind 0.0.0.0:80 app:app
```

## 4. iPhone'dan Aç

Safari → `http://SUNUCU_IP_ADRESI`

TAMAM! 🎉

---

## Daha Basit Alternatif: Replit Kullanın

1. https://replit.com → Sign Up (ücretsiz)
2. New Repl → Import from GitHub
3. Projeyi yükle
4. Run tıkla
5. iPhone'dan linki aç

BITTI!
