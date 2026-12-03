"""Demo için HAYALİ üretici ve belge verileri. Gerçek kişi/kurum verisi değildir."""

URETICILER = {
    "Örnek Üretici 1 – Kumluca (portakal, derin kuyu)": dict(
        ad="Örnek Üretici 1 (hayali)", il="Antalya", ilce="Kumluca / Antalya",
        cks=dict(belge="ÇKS kaydı (örnek)", alan_da=5.0, urun="Portakal", urun_kod="Narenciye", parsel="Ada 101 / Parsel 7"),
        proforma=dict(belge="Proforma fatura (örnek)", satici="Örnek Sulama Ltd. (hayali)",
                      kalemler=[("Damla sulama sistemi, 5 da (lateral, damlatıcı, filtre)", 85000),
                                ("Güneş enerjili dalgıç pompa seti (1,5 kWp panel + sürücü)", 120000)],
                      alan_da=5.0, ges_kWp=1.5),
        teknik_foy=dict(belge="Teknik föy (örnek)", pompa_kW=1.1, damlatici_bar=1.0,
                        filtre="Disk filtre 130 mikron", panel="3 × 500 Wp"),
        faturalar=dict(belge="Elektrik faturaları, son 12 ay (örnek)", yillik_kWh=820, abone="Tarımsal sulama"),
        beyan=dict(kuyu_m=45, mevcut="Salma", enerji="Şebeke"),
    ),
    "Örnek Üretici 2 – Serik (portakal, sığ kuyu)": dict(
        ad="Örnek Üretici 2 (hayali)", il="Antalya", ilce="Serik / Antalya",
        cks=dict(belge="ÇKS kaydı (örnek)", alan_da=5.0, urun="Portakal", urun_kod="Narenciye", parsel="Ada 55 / Parsel 3"),
        proforma=dict(belge="Proforma fatura (örnek)", satici="Örnek Sulama Ltd. (hayali)",
                      kalemler=[("Damla sulama sistemi, 5 da", 82000)], alan_da=5.0, ges_kWp=0),
        teknik_foy=dict(belge="Teknik föy (örnek)", pompa_kW=1.1, damlatici_bar=1.0,
                        filtre="Disk filtre 130 mikron", panel="-"),
        faturalar=dict(belge="Elektrik faturaları, son 12 ay (örnek)", yillik_kWh=560, abone="Tarımsal sulama"),
        beyan=dict(kuyu_m=20, mevcut="Salma", enerji="Şebeke"),
    ),
    "Örnek Üretici 3 – Finike (portakal, mazotlu pompa)": dict(
        ad="Örnek Üretici 3 (hayali)", il="Antalya", ilce="Finike / Antalya",
        cks=dict(belge="ÇKS kaydı (örnek)", alan_da=5.0, urun="Portakal", urun_kod="Narenciye", parsel="Ada 12 / Parsel 9"),
        proforma=dict(belge="Proforma fatura (örnek)", satici="Örnek Sulama Ltd. (hayali)",
                      kalemler=[("Damla sulama sistemi, 5 da", 84000),
                                ("Güneş enerjili dalgıç pompa seti (1,5 kWp)", 118000)],
                      alan_da=4.0, ges_kWp=1.5),   # bilerek tutarsız: ÇKS 5 da, proforma 4 da
        teknik_foy=dict(belge="Teknik föy (örnek)", pompa_kW=1.1, damlatici_bar=1.0,
                        filtre="Disk filtre 130 mikron", panel="3 × 500 Wp"),
        faturalar=dict(belge="Mazot fişleri, son 12 ay (örnek)", yillik_L=180, abone="-"),
        beyan=dict(kuyu_m=35, mevcut="Salma", enerji="Mazot"),
    ),
}
