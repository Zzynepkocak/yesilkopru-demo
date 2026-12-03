"""YeşilKöprü demo uygulaması.  Çalıştırma:  streamlit run app.py
Tüm üretici ve belge verileri HAYALİDİR (ornek_veri.py)."""
import io
from datetime import date

import pandas as pd
import qrcode
import streamlit as st

import importlib

import hesap
import oneriler
import asistan
import ornek_veri

# Çalışırken güncellenen modüller eski hâlleriyle önbellekte kalmasın
for _m in (hesap, oneriler, asistan, ornek_veri):
    importlib.reload(_m)
from asistan import Arama, cevapla
from ornek_veri import URETICILER

st.set_page_config(page_title="YeşilKöprü", page_icon="🌱", layout="wide")
st.markdown("""<style>
div[data-baseweb="select"], div[data-baseweb="select"] * { cursor: pointer !important; }
div[data-baseweb="select"] input { caret-color: transparent; }
div[data-testid="stChatInput"] { border: 1.5px solid #2e7d32; border-radius: 14px;
  box-shadow: 0 2px 10px rgba(46,125,50,.12); }
div[data-testid="stChatInput"]:focus-within { box-shadow: 0 2px 14px rgba(46,125,50,.25); }
</style>""", unsafe_allow_html=True)
YESIL = "#1f7a4d"

# ---------------- durum ----------------
ss = st.session_state
ss.setdefault("basvurular", {})   # id -> dict
ss.setdefault("sohbet", [])
ss.setdefault("sayac", 0)


@st.cache_resource
def arama():
    return Arama()


def llm_ayar():
    try:
        return dict(provider=st.secrets.get("PROVIDER"), api_key=st.secrets.get("API_KEY"),
                    model=st.secrets.get("MODEL"), base_url=st.secrets.get("BASE_URL"),
                    yedek_model=st.secrets.get("YEDEK_MODEL"))
    except Exception:
        return dict(provider=None)


def tl(x):
    return f"{x:,.0f} TL".replace(",", ".")


def ara(q, ad, nd=0):
    a, b = q.loc[ad, "P10"], q.loc[ad, "P90"]
    f = (lambda v: f"{v:,.{nd}f}".replace(",", "."))
    return f"{f(a)}–{f(b)}"


def qr_png(metin):
    img = qrcode.make(metin)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# ---------------- pasaport kartı ----------------
def pasaport_karti(b):
    q = b["sonuc"]
    with st.container(border=True):
        c1, c2 = st.columns([3, 1])
        with c1:
            st.markdown(f"### 🌱 Yeşil Varlık Pasaportu · `{b['id']}`")
            st.markdown(f"{b['uretici']['ad']} · {b['il']} · "
                       f"{b['uretici']['cks']['alan_da']:.0f} da {b['urun']} · "
                       f"Durum: **{b['durum']}**")
            st.write("**Varlık:** " + " + ".join(k for k, _ in b["uretici"]["proforma"]["kalemler"]))
        with c2:
            st.image(qr_png(f"YESILKOPRU|{b['id']}|{b['tarih']}"), width=120)
        m1, m2, m3 = st.columns(3)
        m1.metric("Su tasarrufu (m³/yıl)", ara(q, "dW_m3"))
        if b["enerji"] == "Mazot" and b["ges"]:
            m2.metric("Mazot tasarrufu (L/yıl)", ara(q, "L_mazot_taban") if b["ges"] else "—")
            m3.metric("CO₂ azaltımı (kg/yıl)", ara(q, "CO2_mazot_taban_kg") if b["ges"] else "—")
        elif b["ges"]:
            m2.metric("Şebeke elektriği tasarrufu (kWh/yıl)", ara(q, "E_salma_kWh"))
            m3.metric("CO₂ azaltımı (kg/yıl)", ara(q, "CO2_damla_gunes_kg"))
        else:
            a, z = q.loc["dE_sadece_damla_kWh", "P10"], q.loc["dE_sadece_damla_kWh", "P90"]
            if z < 0:
                m2.metric("Şebeke elektriği (kWh/yıl)", f"{-z:.0f}–{-a:.0f} artış")
            else:
                m2.metric("Şebeke elektriği değişimi (kWh/yıl)", f"{a:.0f} ile {z:.0f} arası")
            m3.metric("CO₂ azaltımı", "İddia edilmiyor",
                      help="Damla tek başına enerji tasarrufunu garanti etmiyor; CO₂ iddiası güneş pompasıyla yapılır.")
        pass
        for u in b["uyarilar"]:
            st.warning(u)
        st.write(f"**Sonra kontrol ölçütü:** damla ile dönüm başına "
                 f"{ara(q, 'damla_m3_da')} m³/da su"
                 + (" ve ≈0 kWh/da şebeke elektriği" if b["ges"] and b["enerji"] == "Şebeke" else ""))



# ---------------- ihtiyaç -> öneri ----------------
import re as _re

URUN_SOZLUK = {"portakal": "Narenciye", "narenciye": "Narenciye", "limon": "Narenciye", "mandalina": "Narenciye",
               "turunçgil": "Narenciye", "zeytin": "Zeytin", "domates": "Domates (açık tarla)",
               "pamuk": "Pamuk", "pancar": "Şeker pancarı"}


def profil_cikar(metin):
    t = metin.lower()
    p = {}
    for il in hesap.ILLER:
        if il.lower() in t or il.lower().replace("ı", "i") in t:
            p["il"] = il
    for k, v in URUN_SOZLUK.items():
        if k in t:
            p["urun"] = v
    m = _re.search(r"(\d+(?:[.,]\d+)?)\s*(dönüm|donum|da\b|dekar)", t)
    if m:
        p["alan_da"] = float(m.group(1).replace(",", "."))
    m = _re.search(r"(\d+)\s*(m|metre)\b[^.]*kuyu|kuyu[^.]*?(\d+)\s*(m|metre)\b", t)
    if m:
        p["kuyu_m"] = int(m.group(1) or m.group(3))
    if any(k in t for k in ("mazot", "dizel", "motorin")):
        p["enerji"] = "mazot"
    elif "elektrik" in t or "şebeke" in t:
        p["enerji"] = "sebeke"
    return p


def oneri_sekmesi():
    _, orta, _ = st.columns([1, 4, 1])
    with orta:
        st.markdown("#### Neye ihtiyacınız var?")
        st.write("Arazinizi ve ihtiyacınızı kendi cümlelerinizle yazın; size uygun seçenekleri sıralayalım.")
        girdi = st.chat_input("Örn: Antalya'da 5 dönüm portakal bahçem var, kuyum 45 metre, mazotlu pompaya ihtiyacım var…",
                              key="ihtiyac_girdi")
        if girdi:
            ss["ihtiyac_metni"] = girdi
        metin = ss.get("ihtiyac_metni", "")
        if metin:
            with st.chat_message("user"):
                st.markdown(metin)
    if not metin:
        return
    p = profil_cikar(metin)
    iller = list(hesap.ILLER)
    if ss.get("_o_metin") != metin or any(k not in ss for k in ("o_il", "o_urun", "o_alan", "o_kuyu", "o_enerji")):          # metin değişti: alanları metinden yeniden doldur
        ss["_o_metin"] = metin
        ss["o_il"] = p.get("il", "Antalya")
        ss["o_urun"] = p.get("urun")
        ss["o_alan"] = float(p.get("alan_da", 5.0))
        ss["o_kuyu"] = int(p.get("kuyu_m", 30))
        ss["o_enerji"] = p.get("enerji", "sebeke")
    if ss.get("o_urun") not in hesap.IL_URUN[ss["o_il"]]:
        ss["o_urun"] = hesap.IL_URUN[ss["o_il"]][0]
    st.write("**Anlaşılan bilgiler** (eksik veya yanlışsa düzeltin):")
    c1, c2, c3, c4, c5 = st.columns(5)
    il = c1.selectbox("İl ", iller, key="o_il")
    urunler = hesap.IL_URUN[il]
    if ss["o_urun"] not in urunler:
        ss["o_urun"] = urunler[0]
    urun = c2.selectbox("Ürün ", urunler, key="o_urun")
    alan = c3.number_input("Alan (dönüm)", 0.5, 500.0, key="o_alan")
    kuyu = c4.number_input("Kuyu (m)", 5, 150, key="o_kuyu",
                           help="Metinde yoksa 30 m varsayılır; üreticiye sorulmalı.")
    enerji = c5.selectbox("Bugünkü pompa", ["sebeke", "mazot"],
                          format_func=lambda x: "Mazotlu" if x == "mazot" else "Şebeke elektrikli", key="o_enerji")
    eksik = [ad for k, ad in (("il", "il"), ("urun", "ürün"), ("alan_da", "alan"), ("kuyu_m", "kuyu derinliği"))
             if k not in p]
    if eksik:
        st.info("Metinde bulunamadı, varsayılan kullanıldı: " + ", ".join(eksik) + ". Üreticiye sorulmalı.")
    hibe = ss.get("ayar_hibe", True)
    ind = ss.get("ayar_ind", 5.0)
    vade = ss.get("ayar_vade", 3)
    df = oneriler.siralama(il=il, urun=urun, A_m2=alan * 1000, H_kuyu=kuyu, hibe=hibe,
                           indirim_puan=ind, vade_yil=vade, mevcut_enerji=enerji)
    st.subheader("Size uygun seçenekler")
    st.write("Sıralama Yeşil Pasaport skoruna göre (CO₂ %35, su %25, 10 yıllık maliyet %40); "
             "en ucuz seçenek her zaman ilk sırada olmayabilir. Aylık toplamlar karşılaştırma içindir.")
    sig = kuyu < df.attrs["basabas_kuyu_m"]
    degerler = _kart_degerleri(df, enerji, ind, vade)
    bugun_aylik = df[df.kod == ("A" if enerji == "mazot" else "B")].iloc[0].yillik_isletme_TL / 12
    st.write(f"Bugünkü pompanızla aylık enerji ve bakım gideriniz ~{tl(bugun_aylik)}. "
             "Kartlardaki aylık toplam, yeni yatırımın taksiti dahil bununla karşılaştırılabilir.")
    kolonlar = st.columns(3)
    for i in range(3):
        with kolonlar[i]:
            _kart(degerler[i], i, enerji, sig, il, urun, alan, kuyu, enerji, onek="o", hedef="son_oneri")
    with st.expander("Tüm seçenekleri karşılaştır"):
        st.dataframe(pd.DataFrame({
            "Seçenek": [v["r"].secenek for v in degerler],
            "Yeşil skor": [int(v["r"].skor) for v in degerler],
            "Yıllık tasarruf": [tl(v["tasarruf"]) for v in degerler],
            "Aylık taksit": [tl(v["taksit"]) for v in degerler],
            "Su (m³/yıl daha az)": [int(round(v["su"])) for v in degerler],
            "CO₂ (kg/yıl daha az)": [int(round(v["co2"])) for v in degerler]}), hide_index=True)
        pass
    if ss.get("son_oneri") in ss.basvurular:
        b = ss.basvurular[ss.son_oneri]
        pasaport_karti(b)

# ---------------- üretici sayfası ----------------
def uretici_sayfasi():
    st.title("YeşilKöprü · Üretici")
    t0, t1, t2 = st.tabs(["🌱 Size uygun yatırım", "💬 Asistan (Keşfet)", "📋 Başvuru belgeleri"])

    with t0:
        oneri_sekmesi()

    with t1:
        ayar = llm_ayar()
        KARSILAMA = ("Merhaba! Ben YeşilKöprü asistanıyım. 🌱\n\n"
                     "Sulama, enerji yatırımı, devlet destekleri ve yeşil finansman süreciniz hakkında "
                     "bilgi almak için buraya yazabilirsiniz.\n\n"
                     "Örneğin: *“Damla sulamaya geçmek için destek alabilir miyim?”*")
        _, orta, _ = st.columns([1, 4, 1])
        with orta:
            if not ayar.get("provider"):
                pass
            mesajlar = st.container()          # mesajlar giriş kutusunun üstünde kalır
            soru = st.chat_input("Sorunuzu yazın…", key="sohbet_girdi")
            with mesajlar:
                with st.chat_message("assistant", avatar="🌱"):
                    st.markdown(KARSILAMA)
                for m in ss.sohbet:
                    with st.chat_message(m["role"], avatar="🌱" if m["role"] == "assistant" else None):
                        st.markdown(m["content"])
                if soru:
                    with st.chat_message("user"):
                        st.markdown(soru)
                    parcalar = arama().bul(soru)
                    with st.chat_message("assistant", avatar="🌱"):
                        with st.spinner("Kaynaklara bakıyorum…"):
                            try:
                                yanit = cevapla(soru, ss.sohbet, parcalar, ayar)
                            except Exception as e:  # demo sırasında çökmesin
                                yanit = (f"Şu an cevap üretemedim ({type(e).__name__}). Kaynak parçaları:\n\n"
                                         + "\n\n".join(f"**{x}:** {y[:400]}" for x, y in parcalar))
                        st.markdown(yanit)
                    ss.sohbet += [{"role": "user", "content": soru}, {"role": "assistant", "content": yanit}]
            if ss.sohbet and st.button("Sohbeti temizle", key="sohbet_temizle"):
                ss.sohbet = []
                st.rerun()

    with t2:
        belge_listesi()



# ---------------- başvuru belgeleri (yükleme yok, kontrol listesi) ----------------
BELGELER = [
    # (kimler için, belge adı, içeriği, nereden alınır)
    ("hepsi", "Kimlik doğrulaması", "Fotokopi gerekmez; T.C. kimlik numaranızla e-Devlet üzerinden doğrulanır.", "e-Devlet"),
    ("hepsi", "Çiftçi Kayıt Sistemi (ÇKS) belgesi", "Adınıza kayıtlı arazi, ürün ve alan (dönüm) bilgisi.",
     "İl/ilçe tarım ve orman müdürlüğü veya e-Devlet"),
    ("hepsi", "Tapu veya kira sözleşmesi", "Yatırım yapılacak parselin size ait olduğunu ya da kiraladığınızı gösterir. "
     "Kiralık arazide kira süresi programın şartını karşılamalıdır.", "Tapu müdürlüğü / noter"),
    ("hepsi", "Proforma fatura", "Satıcıdan: ekipmanın adı, adedi, birim fiyatı ve toplam tutar.", "Ekipman satıcısı"),
    ("hepsi", "Ekipmanın teknik föyü", "Pompa gücü ve verimi, damlatıcı debisi ve basıncı, panel gücü gibi teknik bilgiler.",
     "Ekipman satıcısı veya üretici firma"),
    ("hepsi", "Son 12 ayın elektrik faturaları veya mazot fişleri",
     "Bugünkü enerji tüketiminiz; tasarruf hesabı ve 6–12 ay sonraki kontrol için.", "Elektrik dağıtım şirketi / akaryakıt fişleri"),
    ("hibe", "Sulama projesi", "Sistemin parsele nasıl kurulacağını gösteren proje (damla hatları, filtre, pompa).",
     "Satıcı firma veya proje hazırlayan mühendis"),
    ("gunes", "Toprak koruma izin belgesi (5403 sayılı kanun)",
     "Tarım arazisine güneş paneli kurulacaksa başvuruda istenir.", "İl tarım ve orman müdürlüğü"),
]


def belge_listesi():
    st.subheader("Başvuru için gereken belgeler")
    st.write("Belgeleri buraya yüklemeniz gerekmez. Elinizde olanları işaretleyin; eksikleri aşağıda görürsünüz.")
    b = ss.basvurular.get(ss.get("son_oneri")) if ss.get("son_oneri") else None
    secenekler = [s["ad"] for s in oneriler.SECENEKLER]
    varsayilan = secenekler.index(b["oneri"]["secenek"]) if b and b["oneri"]["secenek"] in secenekler else len(secenekler) - 1
    sec = st.selectbox("Yatırımınız", secenekler, index=varsayilan, key="belge_secenek")
    s = next(x for x in oneriler.SECENEKLER if x["ad"] == sec)
    hibe_var = ss.get("ayar_hibe", True) and s["sulama"] == "damla"
    gunes = s["enerji"] == "gunes"
    liste = [x for x in BELGELER if x[0] == "hepsi" or (x[0] == "hibe" and hibe_var) or (x[0] == "gunes" and gunes)]
    if hibe_var:
        st.write("🎁 Bu yatırım Tarım ve Orman Bakanlığı tasarruflu sulama hibesine uygun; "
                 "hibe için gereken belgeler de listeye eklendi.")
    def _belge_anahtar(ad):
        return f"belge_{sec}_{ad}"
    # Önce eksikler, sonra elde olanlar (işaretlenen en alta iner)
    sirali = sorted(liste, key=lambda x: bool(ss.get(_belge_anahtar(x[1]), False)))
    hazir = []
    for _, ad, icerik, nereden in sirali:
        elde = bool(ss.get(_belge_anahtar(ad), False))
        with st.container(border=True):
            etiket = f":gray[{ad} · ✓ elinizde]" if elde else f"**{ad}**"
            var = st.checkbox(etiket, key=_belge_anahtar(ad))
            if elde:
                st.markdown(f":gray[İçeriği: {icerik}]")
            else:
                st.write(f"İçeriği: {icerik}")
                st.write(f"Nereden alınır: {nereden}")
        if var:
            hazir.append(ad)
    st.progress(len(hazir) / len(liste), text=f"{len(hazir)} / {len(liste)} belge hazır")
    eksik = [x[1] for x in liste if x[1] not in hazir]
    if eksik:
        st.warning("Eksik belgeler: " + ", ".join(eksik))
    else:
        st.success("Tüm belgeleriniz hazır. Başvurunuz bankaya iletilmeye hazır.")

# ---------------- banka sayfası ----------------
def banka_sayfasi():
    st.title("YeşilKöprü · Banka paneli")
    with st.expander("⚙️ Kampanya ayarları", expanded=False):
        st.write("Bu ayarlar üreticinin gördüğü önerileri ve aylık taksitleri belirler.")
        k1, k2, k3 = st.columns(3)
        ss["ayar_hibe"] = k1.toggle("Devlet hibesini hesaba kat", value=ss.get("ayar_hibe", True))
        k1.write("Kapalıysa hibe yokmuş gibi hesaplanır (ör. başvuru dönemi kapalı).")
        ss["ayar_ind"] = k2.number_input("Yeşil seçeneğe kâr payı indirimi (puan)", 0.0, 20.0,
                                         float(ss.get("ayar_ind", 5.0)))
        k2.write("Örn. 5 puan: yıllık %30 yerine %25.")
        ss["ayar_vade"] = k3.select_slider("Vade (yıl)", [1, 2, 3, 4, 5], value=ss.get("ayar_vade", 3))
        k3.write("Vade uzadıkça aylık taksit düşer.")
    if not ss.basvurular:
        st.info("Henüz başvuru yok. Üretici sayfasında bir seçenekle başvurun.")
        return
    tablo = pd.DataFrame([dict(ID=b["id"], Üretici=b["uretici"]["ad"], İl=b["il"], Ürün=b["urun"],
                               Tutar=tl(sum(t for _, t in b["uretici"]["proforma"]["kalemler"])),
                               Uyarı=len(b["uyarilar"]), Durum=b["durum"]) for b in ss.basvurular.values()])
    st.dataframe(tablo, hide_index=True, width="stretch")
    bid = st.selectbox("Başvuru", list(ss.basvurular), index=len(ss.basvurular) - 1)
    b = ss.basvurular[bid]
    t1, t2, t3 = st.tabs(["🔍 Kontrol ve onay", "🪪 Pasaport", "📈 Sonra kontrol"])

    with t1:
        u = b["uretici"]
        st.write("Belgeler bankaya üç yoldan gelir: resmî kayıtlardan (üreticinin onayıyla), satıcıdan "
                 "ya da şubede elden. Sistem elindeki veriyle ön kontrol yapar; her satırı bankacı onaylar.")
        tuketim_var = u.get("faturalar", {}).get("belge", "-") != "-"
        kontroller = [
            ("Arazi büyüklüğü tutuyor mu?",
             f"ÇKS kaydı (Bakanlık, e-Devlet üzerinden) {u['cks']['alan_da']:g} da ↔ "
             f"proforma (satıcıdan) {u['proforma']['alan_da']:g} da",
             "ok" if u["cks"]["alan_da"] == u["proforma"]["alan_da"] else "uyari"),
            ("Ekipman teklifle aynı mı?",
             "Proforma kalemleri (satıcıdan) ↔ teknik föy (satıcıdan, proformanın eki)", "bekle"),
            ("Fatura ve irsaliye sureti dosyada mı, bedel satıcıya bankadan mı ödenecek?",
             "Müşteri vekil olarak aldığında belgeler müşteri adına düzenlenebilir; suretleri bankaya teslim "
             "etmek müşterinin yükümlülüğü (TKBB örnek murabaha sözleşmesi)", "bekle"),
            ("Bugünkü tüketim arazi ile uyumlu mu?",
             "Son 12 ayın elektrik faturası / mazot fişleri (şubede) ↔ hesaplanan su ve enerji ihtiyacı",
             ("uyari" if any("Faturadaki" in x for x in b["uyarilar"]) else "ok") if tuketim_var else "bekle"),
        ]
        simge = {"ok": "✅ Sistem: uyumlu", "uyari": "⚠️ Sistem: uyumsuzluk var", "bekle": "⏳ Belge bekleniyor"}
        onaylar = []
        for i, (soru, kaynak, durum) in enumerate(kontroller):
            with st.container(border=True):
                s1, s2 = st.columns([4, 1])
                s1.markdown(f"**{soru}**  \n{kaynak}  \n{simge[durum]}")
                onaylar.append(s2.checkbox("Kontrol edildi", key=f"kontrol_{bid}_{i}"))
        o = b.get("oneri")
        if o:
            finanse = max(o["yatirim"] - o["hibe"], 0)
            yesil = o["yesil"]
        else:
            finanse = sum(t for _, t in u["proforma"]["kalemler"])
            yesil = False
        vade = ss.get("ayar_vade", 3)
        oran = BAZ_KAR_PAYI - (ss.get("ayar_ind", 5.0) if yesil else 0)
        satis = finanse * (1 + oran / 100 * vade)
        st.markdown(f"**Ödeme planı** (Kampanya ayarlarından; oranlar örnek/varsayım): {vade} yıl vade, "
                    f"yıllık %{oran:g} kâr payı" + (" (yeşil indirim dahil)" if yesil else ""))
        if o and o["hibe"] > 0:
            kopru = o["hibe"] * oran / 100 * KOPRU_AY / 12
            st.write(f"Dilim 1 – köprü: hibe tutarı {tl(o['hibe'])}, ~{KOPRU_AY} ay; hibe ödenince tek seferde "
                     f"kapanır (kâr payı ~{tl(kopru)}). Dilim 2 – ana finansman:")
        st.write(f"Finanse edilen tutar {tl(finanse)} → murabaha satış bedeli **{tl(satis)}**, "
                 f"aylık taksit **{tl(satis / (vade * 12))}**. Bu bedel satışta sabitlenir.")
        hepsi = all(onaylar)
        if not hepsi and b["durum"] == "Ön değerlendirme":
            st.write("Onay için dört satırın hepsi kontrol edilmeli.")
        if st.button("Finansmanı onayla", type="primary", disabled=b["durum"] != "Ön değerlendirme" or not hepsi):
            b["durum"] = "Finanse edildi – yeşil portföy" if yesil else "Finanse edildi"
            st.rerun()

    with t2:
        pasaport_karti(b)

    with t3:
        q = b["sonuc"]
        st.write("6–12 ay sonra ölçüm girilir: kuyu su sayacı ve güneş pompası kontrol cihazının kaydı "
                 "(elle okuma da olabilir). Beklenen değer o yılın iklimine göre düzeltilir.")
        c1, c2, c3 = st.columns(3)
        su = c1.number_input("Ölçülen su (m³/da, yıllık)", 0.0, 2000.0, float(round(q.loc["damla_m3_da", "P50"])))
        kwh = c2.number_input("Ölçülen şebeke elektriği (kWh/da)", 0.0, 1000.0, 0.0)
        iklim = c3.slider("O yılın ET₀'ı normale göre (%)", 80, 120, 100,
                          help="Sıcak/kurak yılda bitki daha çok su ister; beklenen değer bu oranla ölçeklenir.")
        f = iklim / 100
        alt, ust = q.loc["damla_m3_da", "P10"] * f, q.loc["damla_m3_da", "P90"] * f
        if st.button("Değerlendir"):
            if su <= ust and (not b["ges"] or b["enerji"] != "Şebeke" or kwh <= 20):
                b["kontrol"] = ("ok", f"Doğrulandı: {su:.0f} m³/da, beklenen {alt:.0f}–{ust:.0f} m³/da içinde.")
                b["durum"] = "Doğrulandı ✓"
            else:
                b["kontrol"] = ("sapma", f"Sapma: {su:.0f} m³/da, beklenen üst sınır {ust:.0f} m³/da.")
                b["durum"] = "Sapma – inceleme"
        if b["kontrol"]:
            tur, msg = b["kontrol"]
            if tur == "ok":
                st.success(msg + " Uzman onayıyla sonraki finansmanda avantaj önerilebilir.")
            else:
                st.error(msg)
                st.markdown("**Sapma protokolü:** 1) Nedeni anla (arıza, ürün değişimi, ölçüm hatası) · "
                            "2) Düzeltme süresi ver · 3) Düzelmezse yeşil portföyden/sukuk havuzundan çıkar · "
                            "4) Sonraki finansman avantajına yansıt · 5) Yanlış beyan varsa normal hukuki süreç")


# ---------------- tek sayfa demo akışı (v2, üretici dostu) ----------------
import traceback as _tb

BAZ_KAR_PAYI = 30.0
KOPRU_AY = 6  # varsayım: hibe ödemesi kurulumdan ~6 ay sonra  # örnek yıllık kâr payı (%), banka belirler


def _baslik(no, ad, kim):
    st.markdown(f"### {no} · {ad}")
    pass


def _kart_degerleri(df, mevcut_enerji, ind, vade):
    ref = df[df.kod == ("A" if mevcut_enerji == "mazot" else "B")].iloc[0]
    out = []
    for r in df.itertuples():
        finanse = max(r.yatirim_TL - r.hibe_TL, 0)
        oran = BAZ_KAR_PAYI - (ind if r.yesil else 0)
        taksit = finanse * (1 + oran / 100 * vade) / (vade * 12)
        kopru = r.hibe_TL * oran / 100 * KOPRU_AY / 12      # hibe gelene kadar köprünün kâr payı
        out.append(dict(r=r, tasarruf=ref.yillik_isletme_TL - r.yillik_isletme_TL, taksit=taksit,
                        kopru=kopru, aylik_toplam=taksit + r.yillik_isletme_TL / 12,
                        su=ref.su_m3 - r.su_m3, co2=ref.co2_kg - r.co2_kg))
    return out


def _gerekce(r, mevcut_enerji, sig_kuyu):
    if r.kod == "E":
        s = "Pompa güneşle çalışır; " + ("mazot masrafınız biter." if mevcut_enerji == "mazot" else "elektrik faturası neredeyse sıfırlanır.")
    elif r.kod == "D":
        s = "Damla sulama suyu üçte bir azaltır." + (" Kuyunuz sığ olduğu için elektrik tasarrufu sınırlı." if sig_kuyu else "")
    elif r.kod == "C":
        s = "Sulama yöntemi aynı kalır; pompa daha az elektrik harcar."
    elif r.kod == "B":
        s = "En düşük yatırım, ama su ve enerji tasarrufu yok."
    else:
        s = "Mazot gideri yüksek ve çevreye en çok zarar veren seçenek."
    if r.hibe_TL > 0:
        s += f" Devlet hibesi (~{tl(r.hibe_TL)}) hesaba katıldı."
    if r.geri_odeme_yil == r.geri_odeme_yil and r.geri_odeme_yil <= 15:  # nan değilse
        s += f" Ek yatırım ~{r.geri_odeme_yil:.1f} yılda kendini öder."
    return s


def _kart(v, sira, mevcut_enerji, sig_kuyu, il, urun, alan, kuyu, enerji, onek="d", hedef="d_bid"):
    r = v["r"]
    madalya = ["🥇 Size en uygun", "🥈 İkinci seçenek", "🥉 Üçüncü seçenek"][sira]
    with st.container(border=True):
        st.markdown(f"**{madalya}**")
        st.markdown(f"#### {r.secenek}")
        t = v["tasarruf"]
        st.markdown(f"💰 **Yılda ~{tl(t)} tasarruf**" if t >= 0 else f"💰 Yılda ~{tl(-t)} ek gider")
        st.markdown(f"🏦 Aylık taksit **~{tl(v['taksit'])}**")
        st.markdown(f"🧾 Aylık toplam (taksit + enerji ve bakım) **~{tl(v['aylik_toplam'])}**")
        su, co2 = v["su"], v["co2"]
        parca = []
        if su > 1:
            parca.append(f"{su:,.0f} m³ su".replace(",", "."))
        if co2 > 1:
            parca.append(f"{co2:,.0f} kg CO₂".replace(",", "."))
        st.markdown("🌱 " + ("Yılda " + ", ".join(parca) + " daha az" if parca else "Çevresel kazanç yok"))
        st.markdown(_gerekce(r, mevcut_enerji, sig_kuyu))
        if r.hibe_TL > 0:
            st.markdown(f"🎁 Hibe varsayımı: Tarım ve Orman Bakanlığı tasarruflu sulama hibesi, "
                        f"{'güneşli sulama sistemi için %60' if r.kod == 'E' else 'damla sistemi için %50'} ({tl(r.hibe_TL)}). Hibe kurulumdan sonra ödenir; "
                        f"o zamana kadar banka köprü finansman sağlar (~{tl(v['kopru'])} kâr payı). "
                        f"2026 başvuru dönemi kapandı, sonraki dönem beklenir.")
        if st.button("Bu seçenekle başvur", key=f"{onek}_basvur_{sira}", type="primary" if sira == 0 else "secondary"):
            q = hesap.belirsizlik(A_m2=alan * 1000, H_kuyu=kuyu, il=il, urun=urun)
            uretici = dict(ad="Örnek üretici (hayali)", il=il, ilce=il,
                           cks=dict(belge="ÇKS kaydı", alan_da=alan, urun=urun),
                           proforma=dict(belge="Proforma (örnek)", satici="Örnek satıcı (hayali)", alan_da=alan,
                                         kalemler=[(r.secenek, r.yatirim_TL)], ges_kWp=r.panel_kWp),
                           teknik_foy=dict(belge="-", pompa_kW=0, damlatici_bar=1.0), faturalar=dict(belge="-"))
            uy = [f"Kuyu sığ ({kuyu} m): damla tek başına pompa elektriğini azaltmayabilir."] if sig_kuyu else []
            ss.sayac += 1
            bid = f"YK-2026-{ss.sayac:04d}"
            ss.basvurular[bid] = dict(id=bid, uretici=uretici, sonuc=q, uyarilar=uy,
                                      enerji="Mazot" if enerji == "mazot" else "Şebeke", ges=r.kod == "E",
                                      kuyu=kuyu, il=il, urun=urun, durum="Ön değerlendirme",
                                      tarih=date.today().isoformat(), kontrol=None,
                                      oneri=dict(secenek=r.secenek, skor=int(r.skor), sira=int(r.sira),
                                                 yesil=bool(r.yesil), hibe=float(r.hibe_TL),
                                                 yatirim=float(r.yatirim_TL)))
            ss[hedef] = bid


def _demo_akisi():
    st.title("🌱 YeşilKöprü")
    pass

    # 1 · İhtiyaç
    _baslik(1, "İhtiyacınızı yazın", "u")
    metin = st.text_area("Ne yapmak istiyorsunuz?", height=90, key="d_metin",
                         value="Antalya'da 5 dönüm portakal bahçem var, kuyum 45 metre. Sulama için yeni bir pompaya "
                               "ihtiyacım var, şu an mazotlu pompa kullanıyorum.")
    p = profil_cikar(metin)
    iller = list(hesap.ILLER)
    if ss.get("_d_metin") != metin or any(k not in ss for k in ("d_il", "d_urun", "d_alan", "d_kuyu", "d_enerji")):
        ss["_d_metin"] = metin
        ss["d_il"] = p.get("il", "Antalya"); ss["d_urun"] = p.get("urun")
        ss["d_alan"] = float(p.get("alan_da", 5.0)); ss["d_kuyu"] = int(p.get("kuyu_m", 30))
        ss["d_enerji"] = p.get("enerji", "sebeke"); ss.pop("d_bid", None)
    if ss.get("d_urun") not in hesap.IL_URUN[ss["d_il"]]:
        ss["d_urun"] = hesap.IL_URUN[ss["d_il"]][0]
    pompa_ad = "mazotlu pompa" if ss["d_enerji"] == "mazot" else "elektrikli pompa"
    st.success(f"**Anladığımız:** {ss['d_il']} · {ss['d_alan']:g} dönüm · {ss['d_urun']} · "
               f"kuyu {ss['d_kuyu']} m · şu an {pompa_ad}")
    eksik = [ad for k, ad in (("il", "il"), ("urun", "ürün"), ("alan_da", "alan"), ("kuyu_m", "kuyu derinliği"))
             if k not in p]
    if eksik:
        st.warning("Yazdıklarınızda bulamadık: " + ", ".join(eksik) + ". Aşağıdan düzeltebilirsiniz.")
    with st.expander("Bilgileri düzelt", expanded=bool(eksik)):
        c1, c2, c3, c4, c5 = st.columns(5)
        il = c1.selectbox("İl", iller, key="d_il")
        if ss["d_urun"] not in hesap.IL_URUN[il]:
            ss["d_urun"] = hesap.IL_URUN[il][0]
        urun = c2.selectbox("Ürün", hesap.IL_URUN[il], key="d_urun")
        alan = c3.number_input("Alan (dönüm)", 0.5, 500.0, key="d_alan")
        kuyu = c4.number_input("Kuyu derinliği (m)", 5, 150, key="d_kuyu")
        enerji = c5.selectbox("Şu anki pompa", ["sebeke", "mazot"], key="d_enerji",
                              format_func=lambda x: "Mazotlu" if x == "mazot" else "Elektrikli")

    # 2 · Öneriler
    st.divider()
    _baslik(2, "Size uygun seçenekler", "u")
    with st.expander("🏦 Banka ayarları (demo için; banka belirler)"):
        b1, b2, b3 = st.columns(3)
        hibe = b1.toggle("Devlet hibesini hesaba kat", True, key="d_hibe")
        ind = b2.number_input("Yeşil seçeneğe kâr payı indirimi (puan)", 0.0, 20.0, 5.0, key="d_ind")
        vade = b3.select_slider("Vade (yıl)", [1, 2, 3, 4, 5], 3, key="d_vade")
    df = oneriler.siralama(il=il, urun=urun, A_m2=alan * 1000, H_kuyu=kuyu, hibe=hibe,
                           indirim_puan=ind, vade_yil=vade, mevcut_enerji=enerji)
    sig = kuyu < df.attrs["basabas_kuyu_m"]
    degerler = _kart_degerleri(df, enerji, ind, vade)
    kolonlar = st.columns(3)
    for i in range(3):
        with kolonlar[i]:
            _kart(degerler[i], i, enerji, sig, il, urun, alan, kuyu, enerji)
    with st.expander("Tüm seçenekleri karşılaştır"):
        st.dataframe(pd.DataFrame({
            "Seçenek": [v["r"].secenek for v in degerler],
            "Yeşil skor": [int(v["r"].skor) for v in degerler],
            "Yıllık tasarruf": [tl(v["tasarruf"]) for v in degerler],
            "Aylık taksit": [tl(v["taksit"]) for v in degerler],
            "Su (m³/yıl daha az)": [int(round(v["su"])) for v in degerler],
            "CO₂ (kg/yıl daha az)": [int(round(v["co2"])) for v in degerler]}), hide_index=True)
        pass
    b = ss.basvurular.get(ss.get("d_bid"))
    if not b:
        return

    # 3 · Banka
    st.divider()
    _baslik(3, "Banka başvurunuzu değerlendirir", "b")
    o = b["oneri"]
    for ad, ok in [("ÇKS: alan ve ürün beyanla uyumlu", True),
                   ("Proforma: seçilen ekipman ve fiyatla uyumlu", True),
                   ("Fatura banka adına düzenlenecek (murabaha)", True),
                   (f"Öneri sırası {o['sira']}, yeşil skor {o['skor']}/100", o["yesil"])]:
        st.write(("✅ " if ok else "➖ ") + ad)
    finanse = max(o["yatirim"] - o["hibe"], 0)
    oran = BAZ_KAR_PAYI - (ind if o["yesil"] else 0)
    satis = finanse * (1 + oran / 100 * vade)
    c1, c2, c3 = st.columns(3)
    c1.metric("Finanse edilen (hibe sonrası)", tl(finanse))
    c2.metric("Kâr payı (yıllık, örnek)", f"%{oran:.0f}", f"-{ind:.0f} puan yeşil avantaj" if o["yesil"] else None)
    c3.metric("Aylık taksit", tl(satis / (vade * 12)))
    if st.button("Finansmanı onayla", key="d_onay", type="primary", disabled=b["durum"] != "Ön değerlendirme"):
        b["durum"] = "Finanse edildi – yeşil portföy" if o["yesil"] else "Finanse edildi"
        st.rerun()
    if b["durum"] == "Ön değerlendirme":
        return

    # 4 · Pasaport
    st.divider()
    _baslik(4, "Ekipmanınızın Yeşil Pasaportu", "ub")
    pasaport_karti(b)

    # 5 · Sonra kontrol
    st.divider()
    _baslik(5, "6–12 ay sonra: gerçek tasarruf ölçülür", "b")
    q = b["sonuc"]
    c1, c2 = st.columns(2)
    su = c1.number_input("Sayaçta ölçülen su (m³/dönüm, yıllık)", 0.0, 3000.0,
                         float(round(q.loc["damla_m3_da", "P50"])), key="d_su")
    iklim = c2.slider("O yıl normale göre ne kadar sıcak/kurak? (%)", 80, 120, 100, key="d_iklim")
    ust = q.loc["damla_m3_da", "P90"] * iklim / 100
    if st.button("Değerlendir", key="d_deg"):
        if su <= ust:
            b["kontrol"] = ("ok", f"Doğrulandı: {su:.0f} m³/dönüm, beklenen üst sınır {ust:.0f}.")
            b["durum"] = "Doğrulandı ✓"
        else:
            b["kontrol"] = ("sapma", f"Beklenenden fazla su: {su:.0f} m³/dönüm (üst sınır {ust:.0f}).")
            b["durum"] = "Sapma – inceleme"
    if b.get("kontrol"):
        tur, msg = b["kontrol"]
        if tur == "ok":
            st.success(msg + " Yeşil geçmişinize eklendi; bir sonraki finansmanda avantaj.")
        else:
            st.error(msg)
            st.markdown("**Sonraki adımlar:** 1) Nedeni birlikte anlıyoruz · 2) Düzeltmek için süre veriyoruz · "
                        "3) Düzelmezse işlem yeşil portföyden çıkar · 4) Sonraki avantaja yansır")


def demo_akisi():
    try:
        _demo_akisi()
    except Exception:
        st.error("Demo akışında bir hata oluştu. Aşağıdaki metni kopyalayıp Claude'a gönderin.")
        st.code(f"streamlit {st.__version__}\n" + _tb.format_exc())

sayfa = st.sidebar.radio("Görünüm", ["Üretici", "Banka"])
pass
if st.sidebar.button("Demoyu sıfırla"):
    for k in list(ss.keys()):
        del ss[k]
    st.rerun()
if sayfa == "Üretici":
    uretici_sayfasi()
else:
    banka_sayfasi()
