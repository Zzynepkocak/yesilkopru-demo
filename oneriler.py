"""YeşilKöprü öneri motoru: bir ihtiyaca (sulama pompası) karşılık seçenekleri
üreticinin arazisine göre hesaplar ve Yeşil Pasaport öneri skoruyla sıralar.

FİYATLAR HAYALİDİR (demo). Gerçek sistemde proforma / anlaşmalı satıcı kataloğundan gelir.
İşletme fiyatları (kaynaklı, Kasım 2026 / Nisan 2026):
- Motorin, Antalya: 97,60 TL/L (motor1.com, 13.11.2026, Petrol Ofisi)
- Tarımsal sulama elektriği, AG tek zamanlı, vergiler dahil: 4,94 TL/kWh (EPDK Nisan 2026 tarifesi)
Hibe oranları: Tarım ve Orman Bakanlığı 2026 Tasarruflu Tarımsal Sulama programı
(damla %50, güneş enerjili sulama sistem+panel %60).
"""
import math

import pandas as pd

import hesap

MOTORIN_TL_L = 97.60
ELEKTRIK_TL_KWH = 4.94
YIL = 10  # toplam sahip olma maliyeti ufku

# Hayali fiyatlar (TL). damla alanla, güneş kurulu güçle ölçeklenir.
FIYAT = dict(mazot_pompa=45_000, std_pompa=40_000, verimli_pompa=60_000,
             damla_da=17_000, gunes_sabit=50_000, gunes_kwp=45_000)
BAKIM = dict(mazot=0.05, elektrik=0.02, damla=0.03, gunes=0.01)  # yıllık, yatırımın oranı (varsayım)

SECENEKLER = [
    dict(kod="A", ad="Mazotlu pompa (salma devam)", sulama="salma", enerji="mazot", eta=None, yesil=False),
    dict(kod="B", ad="Standart elektrikli pompa (salma devam)", sulama="salma", enerji="sebeke", eta=0.50, yesil=False),
    dict(kod="C", ad="Verimli elektrikli pompa, IE4 motor (salma devam)", sulama="salma", enerji="sebeke", eta=0.64, yesil=False),
    dict(kod="D", ad="Verimli elektrikli pompa + damla sulama", sulama="damla", enerji="sebeke", eta=0.64, yesil=True),
    dict(kod="E", ad="Güneş enerjili pompa + damla sulama", sulama="damla", enerji="gunes", eta=0.50, yesil=True),
]


def _maliyet(s, A_da, kwp):
    pompa = {"mazot": FIYAT["mazot_pompa"], "sebeke": FIYAT["verimli_pompa"] if s["eta"] == 0.64 else FIYAT["std_pompa"],
             "gunes": 0}[s["enerji"]]
    damla = FIYAT["damla_da"] * A_da if s["sulama"] == "damla" else 0
    gunes = FIYAT["gunes_sabit"] + FIYAT["gunes_kwp"] * kwp if s["enerji"] == "gunes" else 0
    if s["enerji"] == "gunes":                      # güneş enerjili sulama: sistem+panel %60
        hibe = 0.60 * (damla + gunes)
    else:                                           # damla %50 (pompa hariç, temkinli)
        hibe = 0.50 * damla
    bakim = BAKIM["mazot"] * pompa if s["enerji"] == "mazot" else BAKIM["elektrik"] * pompa
    bakim += BAKIM["damla"] * damla + BAKIM["gunes"] * gunes
    return pompa + damla + gunes, hibe, bakim


def siralama(il="Antalya", urun="Narenciye", A_m2=5000, H_kuyu=30, hibe=True,
             indirim_puan=5.0, vade_yil=3, agirlik=(0.35, 0.25, 0.40), mevcut_enerji="sebeke"):
    """Seçenekleri hesaplar ve sıralar.
    indirim_puan: bankanın yeşil seçeneklere uyguladığı yıllık kâr payı indirimi (puan) - ÖRNEK, banka belirler.
    agirlik: (CO2, su, 10 yıllık net maliyet) ağırlıkları."""
    A_da = A_m2 / 1000
    m = hesap.hesapla(A_m2=A_m2, H_kuyu=H_kuyu, il=il, urun=urun)
    k, q = hesap.K_POMPA, hesap.VARSAYILAN
    satir = []
    for s in SECENEKLER:
        W = m["W_damla_m3"] if s["sulama"] == "damla" else m["W_salma_m3"]
        H = H_kuyu + q["h_salma_ek"] + (q["h_damla_ek"] if s["sulama"] == "damla" else 0)
        su_enerji = W * H * k                                  # kWh (suya verilen)
        kwp = math.ceil(m["GES_kWp"] * 1.3 * 2) / 2 if s["enerji"] == "gunes" else 0   # %30 pay, 0,5'e yuvarla
        kwh = litre = 0.0
        if s["enerji"] == "mazot":
            litre = su_enerji / (hesap.DIZEL_KWH_L * q["eta_motor_dizel"] * q["eta_pompa_dizel"])
        elif s["enerji"] == "sebeke":
            kwh = su_enerji / s["eta"]
        co2 = kwh * q["EF_sebeke"] + litre * hesap.EF_DIZEL
        yatirim, hb, bakim = _maliyet(s, A_da, kwp)
        hb = hb if hibe else 0.0
        avantaj = (yatirim - hb) * indirim_puan / 100 * vade_yil if s["yesil"] else 0.0
        isletme = kwh * ELEKTRIK_TL_KWH + litre * MOTORIN_TL_L + bakim
        net = yatirim - hb - avantaj
        satir.append(dict(kod=s["kod"], secenek=s["ad"], yesil=s["yesil"], su_m3=W, elektrik_kWh=kwh,
                          mazot_L=litre, co2_kg=co2, panel_kWp=kwp, yatirim_TL=yatirim, hibe_TL=hb,
                          kar_payi_avantaji_TL=avantaj, net_yatirim_TL=net, yillik_isletme_TL=isletme,
                          tco10_TL=net + YIL * isletme))
    df = pd.DataFrame(satir)

    def iyi(x):  # düşük iyi -> 0..1 (1 en iyi)
        r = x.max() - x.min()
        return (x.max() - x) / r if r > 0 else x * 0 + 1
    w1, w2, w3 = agirlik
    df["skor"] = (100 * (w1 * iyi(df.co2_kg) + w2 * iyi(df.su_m3) + w3 * iyi(df.tco10_TL))).round(0)
    # Geri ödeme: üreticinin bugünkü durumuna en yakın seçeneğe göre (mazotluysa A, değilse B)
    ref = df[df.kod == ("A" if mevcut_enerji == "mazot" else "B")].iloc[0]
    df["geri_odeme_yil"] = [
        (r.net_yatirim_TL - ref.net_yatirim_TL) / (ref.yillik_isletme_TL - r.yillik_isletme_TL)
        if r.yillik_isletme_TL < ref.yillik_isletme_TL and r.net_yatirim_TL > ref.net_yatirim_TL else float("nan")
        for r in df.itertuples()]
    df["ekonomik"] = df.tco10_TL <= 1.5 * df.tco10_TL.min()
    df = df.sort_values("skor", ascending=False).reset_index(drop=True)
    df.insert(0, "sira", range(1, len(df) + 1))
    df.attrs.update(basabas_kuyu_m=m["basabas_kuyu_m"], H_kuyu=H_kuyu, il=il, urun=urun, A_da=A_da)
    return df


def gerekce(df):
    """Her seçenek için kısa, sade Türkçe açıklama."""
    en_kotu_co2 = df.co2_kg.max()
    salma_su = df.su_m3.max()
    out = []
    for r in df.itertuples():
        p = [f"{r.sira}. {r.secenek} — skor {r.skor:.0f}/100"]
        if r.co2_kg < 1:
            p.append("işletmede neredeyse sıfır CO₂")
        else:
            p.append(f"yılda ~{r.co2_kg:,.0f} kg CO₂".replace(",", "."))
        if r.su_m3 < salma_su * 0.99:
            p.append(f"yılda ~{salma_su - r.su_m3:,.0f} m³ su tasarrufu".replace(",", "."))
        p.append(f"10 yıllık toplam maliyet ~{r.tco10_TL/1000:,.0f} bin TL".replace(",", "."))
        if r.hibe_TL > 0:
            p.append(f"Bakanlık hibesi ~{r.hibe_TL/1000:,.0f} bin TL".replace(",", "."))
        if not math.isnan(r.geri_odeme_yil) and r.geri_odeme_yil <= 15:
            p.append(f"ek yatırım ~{r.geri_odeme_yil:.1f} yılda kendini öder")
        if not r.ekonomik:
            p.append("10 yıllık maliyeti en ucuz seçeneğin 1,5 katından fazla"
                     + (" (hibe başvurusu yapılırsa durum değişebilir)" if r.hibe_TL == 0 and r.yesil else ""))
        out.append("; ".join(p))
    if df.attrs["H_kuyu"] < df.attrs["basabas_kuyu_m"]:
        out.append(f"Not: Kuyunuz sığ ({df.attrs['H_kuyu']:.0f} m < ~{df.attrs['basabas_kuyu_m']:.0f} m); "
                   "damla tek başına pompa elektriğini azaltmayabilir. Enerji tasarrufu güneş pompasından gelir.")
    return out
