"""YeşilKöprü hesap motoru (v0.2) - narenciye, salma->damla, pompa enerjisi, CO2.
Kaynaklar (ayrıntı: Formül Araştırma dokümanı, Bölüm 6):
- ET0: Karaca vd. 2017, Derim 34(2), Antalya 17302 (1960-2014 ort.)
- Yağış: MGM resmi istatistik, Antalya 1930-2025
- Kc: FAO-56 Tablo 12 (turunçgil, %70 kanopi, ot yok); ay geçişleri FAO Tablo 11 ile
- Pe: USDA-SCS (CROPWAT varsayılanı)
- eta: FAO Training Manual 4, Tablo 8
- EF şebeke: ETKB 2022, dağıtım hattından bağlı tüketim noktası (0,478 kgCO2e/kWh)
- EF mazot: IPCC 2006 (74,1 t/TJ; 43,0 TJ/Gg), yoğunluk 0,84 kg/L
"""
import numpy as np

GUN = np.array([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])
ETO_GUN = np.array([1.61, 1.92, 2.56, 3.21, 3.99, 4.83, 5.14, 5.10, 4.24, 3.14, 2.09, 1.61])  # mm/gün
YAGIS = np.array([225.5, 148.1, 90.8, 48.5, 33.3, 10.7, 4.7, 4.3, 16.7, 70.6, 127.7, 250.9])  # mm/ay
KC = np.array([0.70, 0.70, 0.685, 0.67, 0.655, 0.65, 0.65, 0.65, 0.65, 0.66, 0.675, 0.69])
DIZEL_KWH_L = 43.0e6 * 0.84 / 1e3 / 3.6e3   # ~10,03 kWh/L
EF_DIZEL = 74.1e-6 * 43.0 * 0.84 * 1e3      # ~2,68 kg CO2/L
K_POMPA = 0.002725                          # rho*g/3,6e6  (kWh / (m3*m))

# ---------------- İller (MGM resmi istatistik, uzun yıllar ortalaması) ----------------
# tx/tn: ortalama en yüksek/en düşük sıcaklık (°C), P: aylık toplam yağış ortalaması (mm)
# ETo: Antalya için Karaca vd. 2017 Penman-Monteith; diğer iller için FAO-56 Eş. 52
# (Hargreaves-Samani). Doğrulama: Antalya'da HS yıllık 1.262 mm, PM 1.203 mm (+%5);
# yaz aylarında HS ~%15 yüksek -> diğer illerde yaz su ihtiyacı biraz fazla tahmin edilebilir.
ILLER = {
    "Antalya": dict(lat=36.9, eto_pm=ETO_GUN, P=YAGIS,
                    tx=[15.0,15.6,18.0,21.4,25.7,30.8,34.2,34.1,31.2,26.6,21.4,16.7],
                    tn=[6.1,6.4,8.1,11.3,15.3,19.7,22.9,22.9,19.6,15.4,10.9,7.7]),
    "Adana": dict(lat=37.0, P=[110.9,87.6,65.3,51.3,48.4,21.8,10.1,9.2,19.3,42.7,71.6,124.8],
                  tx=[14.9,16.2,19.5,23.8,28.3,31.8,33.9,34.8,33.2,29.1,22.7,16.9],
                  tn=[5.3,6.1,8.3,12.0,15.9,19.9,23.1,23.5,20.3,15.9,10.9,7.0]),
    "İzmir": dict(lat=38.4, P=[134.5,100.9,74.2,45.9,30.9,12.8,4.2,6.4,15.5,44.0,92.3,145.8],
                  tx=[12.5,13.7,16.4,21.0,26.2,30.8,33.3,33.0,29.3,24.1,18.7,14.2],
                  tn=[5.8,6.2,7.7,11.2,15.5,19.9,22.6,22.5,18.8,14.7,10.8,7.6]),
    "Manisa": dict(lat=38.6, P=[127.3,105.7,77.0,55.1,38.4,20.1,9.5,9.0,19.6,51.3,89.2,136.6],
                   tx=[10.9,12.7,16.3,21.5,27.1,32.2,35.1,35.0,30.8,24.4,17.6,12.4],
                   tn=[3.1,3.7,5.4,9.0,13.4,17.7,20.6,20.5,16.3,11.9,7.6,4.6]),
    "Konya": dict(lat=37.9, P=[37.3,28.1,29.2,31.4,43.4,25.4,7.6,6.2,13.6,29.1,32.1,43.0],
                  tx=[4.8,7.0,11.8,17.6,22.3,26.7,30.2,30.3,26.1,19.9,13.2,6.7],
                  tn=[-4.1,-3.3,-0.2,4.4,8.6,12.7,16.0,15.8,11.1,5.9,0.9,-2.2]),
    "Şanlıurfa": dict(lat=37.2, P=[85.4,68.2,64.9,48.5,26.8,4.2,2.0,3.0,4.6,25.3,44.6,78.7],
                      tx=[10.0,12.0,16.5,22.4,28.8,34.8,38.8,38.4,34.0,27.1,18.8,12.1],
                      tn=[2.2,3.0,5.9,10.4,15.4,20.7,24.4,24.1,20.1,14.7,8.6,4.1]),
}

# ---------------- Ürünler (FAO-56 Tablo 11 ve 12) ----------------
# Kc ini/mid/end, evre uzunlukları (gün), başlangıç günü (yılın günü), çok yıllık mı
URUNLER = {
    "Narenciye": dict(kc=(0.70, 0.65, 0.70), L=(60, 90, 120, 95), bas=1, cok_yillik=True,
                      not_="%70 kanopi, yabancı ot yok; Akdeniz evreleri, Ocak başlangıç"),
    "Zeytin": dict(kc=(0.65, 0.70, 0.70), L=(30, 90, 60, 90), bas=60, cok_yillik=True,
                   not_="%40-60 örtü; Akdeniz evreleri, Mart başlangıç"),
    "Domates (açık tarla)": dict(kc=(0.60, 1.15, 0.80), L=(30, 40, 45, 30), bas=121, cok_yillik=False,
                                 not_="Akdeniz, Nisan/Mayıs dikim (1 Mayıs alındı); Kc son 0,70-0,90 ortası"),
    "Pamuk": dict(kc=(0.35, 1.175, 0.60), L=(45, 90, 45, 45), bas=121, cok_yillik=False,
                  not_="FAO kurak bölge evreleri; ekim 1 Mayıs varsayımı; Kc orta 1,15-1,20, son 0,70-0,50 ortası"),
    "Şeker pancarı": dict(kc=(0.35, 1.20, 0.70), L=(25, 35, 50, 50), bas=121, cok_yillik=False,
                          not_="Akdeniz, Mayıs ekim"),
}
# Her ilde gösterilecek ürünler (bölgede yaygın olanlar)
IL_URUN = {"Antalya": ["Narenciye", "Zeytin", "Domates (açık tarla)"],
           "Adana": ["Narenciye", "Pamuk", "Domates (açık tarla)"],
           "İzmir": ["Zeytin", "Domates (açık tarla)", "Pamuk"],
           "Manisa": ["Zeytin", "Domates (açık tarla)", "Pamuk"],
           "Konya": ["Şeker pancarı", "Domates (açık tarla)"],
           "Şanlıurfa": ["Pamuk", "Domates (açık tarla)"]}
ORTA_GUN = np.cumsum(GUN) - GUN / 2


def _ra(lat):
    phi = np.radians(lat); J = ORTA_GUN
    dr = 1 + 0.033 * np.cos(2 * np.pi * J / 365); d = 0.409 * np.sin(2 * np.pi * J / 365 - 1.39)
    ws = np.arccos(-np.tan(phi) * np.tan(d))
    return 24 * 60 / np.pi * 0.0820 * dr * (ws * np.sin(phi) * np.sin(d) + np.cos(phi) * np.cos(d) * np.sin(ws))


def eto_gun(il):
    v = ILLER[il]
    if "eto_pm" in v:
        return np.asarray(v["eto_pm"])
    tx, tn = np.array(v["tx"]), np.array(v["tn"])
    return 0.0023 * 0.408 * _ra(v["lat"]) * ((tx + tn) / 2 + 17.8) * np.sqrt(tx - tn)


def kc_aylik(urun):
    u = URUNLER[urun]; ini, mid, end = u["kc"]; L1, L2, L3, L4 = u["L"]
    kc = np.full(365, ini if u["cok_yillik"] else 0.0)
    for k in range(L1 + L2 + L3 + L4):
        g = (u["bas"] - 1 + k) % 365
        if k < L1: v = ini
        elif k < L1 + L2: v = ini + (mid - ini) * (k - L1) / L2
        elif k < L1 + L2 + L3: v = mid
        else: v = mid + (end - mid) * (k - L1 - L2 - L3) / L4
        kc[g] = v
    sinir = np.concatenate([[0], np.cumsum(GUN)])
    return np.array([kc[sinir[i]:sinir[i + 1]].mean() for i in range(12)])

VARSAYILAN = dict(A_m2=5000, eta_salma=0.60, eta_damla=0.90, H_kuyu=30, h_salma_ek=5,
                  h_damla_ek=20, eta_pompa=0.50, EF_sebeke=0.478, eta_motor_dizel=0.30,
                  eta_pompa_dizel=0.70, ges_verim=7.0, kc_carpani=1.0,
                  il="Antalya", urun="Narenciye")

# Monte Carlo aralıkları: (alt, merkez, üst) üçgen dağılım; EF düzgün dağılım
ARALIK = dict(eta_salma=(0.45, 0.60, 0.65), eta_damla=(0.85, 0.90, 0.95),
              H_kuyu=None,  # kuyu derinliği üreticiden gelir; +/- %25 alınır
              h_damla_ek=(15, 20, 30), eta_pompa=(0.40, 0.50, 0.64),
              eta_motor_dizel=(0.25, 0.30, 0.40), ges_verim=(6.0, 7.0, 8.3),
              kc_carpani=(0.9, 1.0, 1.15))


def etkili_yagis(P):
    P = np.asarray(P, dtype=float)
    return np.where(P < 250, P * (125 - 0.2 * P) / 125, 125 + 0.1 * P)


def nir_aylik(eto_gun=ETO_GUN, kc=KC, P=YAGIS):
    etc = kc * eto_gun * GUN
    return np.maximum(0, etc - etkili_yagis(P))   # mm/ay


def hesapla(**p):
    q = {**VARSAYILAN, **p}
    A = q["A_m2"]
    nir = nir_aylik(eto_gun=eto_gun(q["il"]), kc=kc_aylik(q["urun"]) * q["kc_carpani"],
                    P=np.asarray(ILLER[q["il"]]["P"]))
    NIR_m = nir.sum() / 1000
    W_s = NIR_m * A / q["eta_salma"]
    W_d = NIR_m * A / q["eta_damla"]
    H_s = q["H_kuyu"] + q["h_salma_ek"]
    H_d = H_s + q["h_damla_ek"]
    E_s = W_s * H_s * K_POMPA / q["eta_pompa"]
    E_d = W_d * H_d * K_POMPA / q["eta_pompa"]
    su_kwh_L = DIZEL_KWH_L * q["eta_motor_dizel"] * q["eta_pompa_dizel"]
    L_s = W_s * H_s * K_POMPA / su_kwh_L
    E_d_ay = (nir / 1000 * A / q["eta_damla"]) * H_d * K_POMPA / q["eta_pompa"]
    kWp = (E_d_ay / GUN).max() / q["ges_verim"]
    Hb = ((q["h_salma_ek"] + q["h_damla_ek"]) / q["eta_damla"] - q["h_salma_ek"] / q["eta_salma"]) \
        / (1 / q["eta_salma"] - 1 / q["eta_damla"])
    return dict(
        NIR_mm=nir.sum(), W_salma_m3=W_s, W_damla_m3=W_d, dW_m3=W_s - W_d,
        E_salma_kWh=E_s, E_damla_kWh=E_d, dE_sadece_damla_kWh=E_s - E_d,
        CO2_damla_gunes_kg=E_s * q["EF_sebeke"],
        L_mazot_taban=L_s, CO2_mazot_taban_kg=L_s * EF_DIZEL,
        GES_kWp=kWp, basabas_kuyu_m=Hb,
        damla_m3_da=W_d / (A / 1000), salma_m3_da=W_s / (A / 1000),
    )


def belirsizlik(N=3000, tohum=42, **p):
    """Merkez + P10/P50/P90. p: üreticiye özgü değerler (A_m2, H_kuyu, ...)."""
    rng = np.random.default_rng(tohum)
    tri = lambda a, c, b: rng.triangular(a, c, b, N)
    H = p.get("H_kuyu", VARSAYILAN["H_kuyu"])
    ornek = {k: tri(*v) for k, v in ARALIK.items() if v is not None}
    ornek["H_kuyu"] = tri(H * 0.75, H, H * 1.25)
    ornek["EF_sebeke"] = rng.uniform(0.442, 0.478, N)
    sabit = {k: v for k, v in p.items() if k not in ornek}
    satirlar = [hesapla(**sabit, **{k: v[i] for k, v in ornek.items()}) for i in range(N)]
    import pandas as pd
    df = pd.DataFrame(satirlar)
    q = df.quantile([0.1, 0.5, 0.9]).T
    q.columns = ["P10", "P50", "P90"]
    q["merkez"] = pd.Series(hesapla(**p))
    q.attrs["damla_enerji_artis_olasiligi"] = float((df.dE_sadece_damla_kWh < 0).mean())
    return q
