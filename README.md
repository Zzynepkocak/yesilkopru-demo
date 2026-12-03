# YeşilKöprü demo

Kurulum ve çalıştırma:

    pip install -r requirements.txt
    streamlit run app.py

LLM bağlamak için `.streamlit/secrets.toml.example` dosyasını `.streamlit/secrets.toml` olarak
kopyalayıp anahtarı yazın (bu dosyayı GitHub'a yüklemeyin). Anahtar yoksa asistan yedek
modda çalışır: kaynak parçalarını gösterir, demo çökmez.

Dosyalar
- app.py — Üretici (Asistan, Başvuru hazırla) ve Banka (Kontrol, Pasaport, Sonra kontrol) sayfaları
- hesap.py — hesap motoru + belirsizlik analizi (kaynaklar dosyanın başında)
- asistan.py — BM25 arama + LLM (Anthropic veya OpenAI)
- ornek_veri.py — 3 HAYALİ üretici: derin kuyu (ideal), sığ kuyu (uyarı), mazot + alan tutarsızlığı
- kb/ — asistanın bilgi tabanı; kb/README.md'deki belgeleri ekleyin

Demo akışı (2–3 dk): Asistana soru → Örnek Üretici 1 ile ön-pasaport → Banka: kontrol + onay →
Pasaport → Sonra kontrol (önce doğrulandı, sonra 900 m³/da girip sapma protokolü).
