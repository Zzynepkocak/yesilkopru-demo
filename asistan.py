"""Basit RAG asistanı: kb/ klasöründeki .md/.txt belgelerinden BM25 ile parça bulur,
LLM'e yalnızca bu parçalarla cevap verdirir. API anahtarı yoksa bulunan parçaları gösterir."""
import math
import re
from collections import Counter
from pathlib import Path

KB = Path(__file__).parent / "kb"
TR = str.maketrans("İIÇĞÖŞÜ", "iıçğöşü")
DURAK = set("ve veya ile bir bu şu da de mi mı mu mü ne için gibi daha en çok olan olarak ki ise".split())

SISTEM = """Sen YeşilKöprü'nün asistanısın. Küçük tarım üreticilerine yeşil finansman ve
destek programları hakkında sade Türkçe ile bilgi verirsin.
Kurallar:
- Yalnızca aşağıdaki KAYNAKLAR'daki bilgiyi kullan. Kaynakta yoksa "Bu konuda elimde
  doğrulanmış bilgi yok, bankanızın temsilcisine sorun" de.
- Her cevabın sonunda kullandığın kaynak dosya adlarını [kaynak: dosya] diye yaz.
- Kredi onayı, faiz/kâr payı oranı veya kesin uygunluk sözü verme; "ön değerlendirme" de.
- Kısa yaz: en fazla 6 cümle veya 5 madde."""


def _kelimeler(t):
    t = t.translate(TR).lower()
    return [w for w in re.findall(r"[a-zçğıöşü0-9]+", t) if w not in DURAK and len(w) > 1]


def _parcala():
    parcalar = []
    for f in sorted(KB.glob("*.md")) + sorted(KB.glob("*.txt")):
        if f.name.lower() == "readme.md":
            continue
        metin = f.read_text(encoding="utf-8")
        for p in re.split(r"\n\s*\n", metin):
            p = p.strip()
            if len(p) > 40:
                parcalar.append((f.name, p))
    return parcalar


class Arama:
    def __init__(self):
        self.parcalar = _parcala()
        self.belgeler = [Counter(_kelimeler(p)) for _, p in self.parcalar]
        self.ort = sum(sum(b.values()) for b in self.belgeler) / max(1, len(self.belgeler))
        df = Counter()
        for b in self.belgeler:
            df.update(b.keys())
        n = len(self.belgeler)
        self.idf = {w: math.log(1 + (n - c + 0.5) / (c + 0.5)) for w, c in df.items()}

    def bul(self, soru, k=4, k1=1.5, b=0.75):
        q = _kelimeler(soru)
        skorlar = []
        for i, d in enumerate(self.belgeler):
            uz = sum(d.values())
            s = sum(self.idf.get(w, 0) * d[w] * (k1 + 1) / (d[w] + k1 * (1 - b + b * uz / self.ort))
                    for w in q if w in d)
            skorlar.append((s, i))
        skorlar.sort(reverse=True)
        return [self.parcalar[i] for s, i in skorlar[:k] if s > 0]


def cevapla(soru, gecmis, parcalar, ayar):
    """ayar: dict(provider='anthropic'|'openai'|None, api_key, model, base_url)
    Gemini ve Ollama, OpenAI uyumlu uç nokta ile provider='openai' + base_url olarak çalışır."""
    kaynak = "\n\n".join(f"[{ad}]\n{p}" for ad, p in parcalar) or "(kaynak bulunamadı)"
    mesajlar = [*gecmis[-6:], {"role": "user", "content": f"KAYNAKLAR:\n{kaynak}\n\nSORU: {soru}"}]
    if ayar.get("provider") == "anthropic":
        import anthropic
        c = anthropic.Anthropic(api_key=ayar["api_key"])
        r = c.messages.create(model=ayar["model"], max_tokens=600, system=SISTEM, messages=mesajlar)
        return r.content[0].text
    if ayar.get("provider") == "openai":
        from openai import OpenAI
        c = OpenAI(api_key=ayar.get("api_key") or "yok", base_url=ayar.get("base_url") or None,
                   timeout=120 if "localhost" in (ayar.get("base_url") or "") else 25,
                   max_retries=0)   # bulut modeli uzun bekletmesin; yerel model ilk açılışta yavaş yüklenir
        modeller = [m for m in (ayar.get("model"), ayar.get("yedek_model")) if m]
        hata = None
        for model in modeller:   # ana model meşgulse (503/429) yedek modele geç
            try:
                r = c.chat.completions.create(model=model, max_tokens=2048,
                                              messages=[{"role": "system", "content": SISTEM}, *mesajlar])
                return r.choices[0].message.content
            except Exception as e:
                hata = e
        raise hata
    # Yedek mod: LLM yok, bulunan parçaları göster
    if not parcalar:
        return "Bu konuda elimde doğrulanmış bilgi yok, bankanızın temsilcisine sorun."
    return "LLM bağlı değil; ilgili kaynak parçaları:\n\n" + "\n\n".join(
        f"**{ad}:** {p[:500]}" for ad, p in parcalar)
