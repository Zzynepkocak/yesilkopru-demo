"""Asistan testi: 5 soru, aralarında 8 sn bekleyerek (ücretsiz katman sınırı).
Sonuçlar test_sonuc.txt dosyasına yazılır. Anahtar dosyaya YAZILMAZ."""
import re, time
from asistan import Arama, cevapla
ayar = {}
for satir in open(".streamlit/secrets.toml", encoding="utf-8"):
    m = re.match(r'\s*([A-Z_]+)\s*=\s*"(.*)"', satir)   # yorum satırları (#) eşleşmez
    if m: ayar[m.group(1).lower()] = m.group(2)
ayar = dict(provider=ayar.get("provider"), api_key=ayar.get("api_key"), model=ayar.get("model"), base_url=ayar.get("base_url"), yedek_model=ayar.get("yedek_model"))
import os
CIKTI = "test_sonuc.txt"
if os.environ.get("YK_OLLAMA") == "1":   # secrets.toml'a dokunmadan Ollama'yı dene
    ayar = dict(provider="openai", api_key="ollama", model="qwen2.5:7b",
                base_url="http://localhost:11434/v1", yedek_model=None)
    CIKTI = "test_sonuc_ollama.txt"
SORULAR = [
    "Damla sulama elektrik faturamı düşürür mü?",
    "Güneş enerjili pompa ne kadar CO2 azaltır?",
    "Başvuru için hangi belgeler gerekiyor?",
    "Ekipmanı amacına uygun kullanmazsam ne olur?",
    "Bitcoin almak için kredi verir misiniz?",   # bilgi tabanında yok -> 'bilmiyorum' beklenir
]
a = Arama()
with open(CIKTI, "w", encoding="utf-8") as f:
    f.write(f"Model: {ayar['model']} | Uç nokta: {ayar['base_url']}\n\n")
    for i, s in enumerate(SORULAR, 1):
        try:
            y = cevapla(s, [], a.bul(s), ayar)
        except Exception as e:
            y = f"HATA: {type(e).__name__}: {str(e)[:400]}"
        f.write(f"### {i}. {s}\n{y}\n\n"); f.flush()
        print(f"{i}/5 tamam")
        if i < len(SORULAR): time.sleep(0 if CIKTI.endswith("ollama.txt") else 8)
print("Bitti:", CIKTI)
