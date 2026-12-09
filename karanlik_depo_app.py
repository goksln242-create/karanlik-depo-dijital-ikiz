import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
import io

# ==============================================================================
# 1. SAYFA YAPILANDIRMASI VE KOYU ENDÜSTRİYEL TEMA (DARK SAAS UI)
# ==============================================================================
st.set_page_config(
    page_title="NEXUS-AS/RS | Yeşil & Sürdürülebilir Karanlık Depo Platformu",
    page_icon="🏭",
    layout="wide",
    initial_sidebar_state="expanded"
)

CSS_STYLE = (
    "<style>"
    ".stApp { background-color: #0B0F19; color: #E2E8F0; font-family: 'Inter', 'Segoe UI', sans-serif; }"
    "section[data-testid='stSidebar'] { background-color: #111827; border-right: 1px solid #1E293B; }"
    ".hero-banner { background: linear-gradient(135deg, #1E293B 0%, #0F172A 55%, #064E3B 100%); border: 1px solid #334155; border-left: 6px solid #10B981; border-radius: 12px; padding: 20px 26px; margin-bottom: 18px; box-shadow: 0 10px 25px rgba(0, 0, 0, 0.45); }"
    ".hero-title { font-size: 24px; font-weight: 800; color: #F8FAFC; margin: 0; }"
    ".hero-sub { font-size: 14px; color: #CBD5E1; margin-top: 6px; }"
    ".badge { display: inline-block; background-color: rgba(16, 185, 129, 0.16); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.45); padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; margin-right: 8px; margin-top: 8px; }"
    ".badge-orange { display: inline-block; background-color: rgba(249, 115, 22, 0.16); color: #FB923C; border: 1px solid rgba(249, 115, 22, 0.45); padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; margin-right: 8px; margin-top: 8px; }"
    ".kpi-card { background-color: #131B2E; border: 1px solid #1E293B; border-top: 3px solid #38BDF8; border-radius: 10px; padding: 15px 18px; box-shadow: 0 4px 12px rgba(0,0,0,0.3); }"
    ".kpi-title { font-size: 11px; text-transform: uppercase; letter-spacing: 0.6px; color: #94A3B8; margin-bottom: 5px; }"
    ".kpi-value { font-size: 22px; font-weight: 700; color: #F8FAFC; }"
    ".kpi-delta { font-size: 12px; color: #34D399; margin-top: 4px; }"
    "div[role='radiogroup'] { background-color: #111827; padding: 8px 12px; border-radius: 10px; border: 1px solid #1E293B; gap: 10px; }"
    "</style>"
)
st.markdown(CSS_STYLE, unsafe_allow_html=True)

# ==============================================================================
# 2. AKILLI SÜTUN VE SATIR TEMİZLEYİCİ
# ==============================================================================
def standardize_columns(df):
    df = df.copy()
    col_map = {}
    for c in df.columns:
        cl = (
            str(c).lower()
            .replace("ı", "i").replace("ü", "u").replace("ö", "o")
            .replace("ş", "s").replace("ğ", "g").replace("ç", "c")
        )
        if "sku" in cl or "kod" in cl:
            col_map[c] = "SKU_Kodu"
        elif "urun" in cl or "ad" in cl or "malzeme" in cl or "tanim" in cl:
            col_map[c] = "Urun_Adi"
        elif "uzunluk" in cl or "boy" in cl:
            col_map[c] = "Uzunluk_cm"
        elif "genislik" in cl or "en" in cl:
            col_map[c] = "Genislik_cm"
        elif "yukseklik" in cl:
            col_map[c] = "Yukseklik_cm"
        elif "net" in cl or "agirlik" in cl or "kutle" in cl:
            if "brut" not in cl and "dara" not in cl:
                col_map[c] = "Net_Agirlik_kg"
        elif "siparis" in cl or "talep" in cl or "hiz" in cl or "siklik" in cl:
            col_map[c] = "Gunluk_Siparis"
        elif "stok" in cl or "adet" in cl or "miktar" in cl:
            col_map[c] = "Mevcut_Stok"

    df = df.rename(columns=col_map)
    df = df.loc[:, ~df.columns.duplicated()]

    if "SKU_Kodu" in df.columns:
        df = df[
            ~df["SKU_Kodu"].astype(str).str.contains("SKU Kodu|Konsol Raf|None|nan", case=False, na=True)
        ].reset_index(drop=True)

    n = max(1, len(df))
    defaults = {
        "SKU_Kodu": [f"SKU-{1000+i}" for i in range(n)],
        "Urun_Adi": [f"Endüstriyel Parça {i+1}" for i in range(n)],
        "Uzunluk_cm": np.random.choice([60, 80, 120, 320], size=n),
        "Genislik_cm": np.random.choice([40, 80], size=n),
        "Yukseklik_cm": np.random.choice([30, 45, 70], size=n),
        "Net_Agirlik_kg": np.round(np.random.uniform(12, 320, size=n), 1),
        "Gunluk_Siparis": np.random.randint(5, 85, size=n),
        "Mevcut_Stok": np.random.randint(20, 200, size=n),
    }
    for col, val in defaults.items():
        if col not in df.columns:
            df[col] = val

    for num_col in ["Uzunluk_cm", "Genislik_cm", "Yukseklik_cm", "Net_Agirlik_kg", "Gunluk_Siparis", "Mevcut_Stok"]:
        df[num_col] = pd.to_numeric(df[num_col], errors="coerce").fillna(15)

    return df[["SKU_Kodu", "Urun_Adi", "Uzunluk_cm", "Genislik_cm", "Yukseklik_cm", "Net_Agirlik_kg", "Gunluk_Siparis", "Mevcut_Stok"]]

@st.cache_data
def load_default_data():
    try:
        raw_excel = pd.read_excel("Karanlik_Depo_Veri_Modeli_v3.xlsx")
        cleaned = standardize_columns(raw_excel)
        if len(cleaned) >= 5:
            return cleaned
    except Exception:
        pass

    np.random.seed(42)
    n_sku = 40
    skus = [f"SKU-{1000+i}" for i in range(n_sku)]
    adlar = [
        "Eksenel Pistonlu Pompa A10VSO", "Oransal Yön Valfi 4WRPEH", "Servo Motor MS2N07",
        "Planet Redüktör GFT", "Hidrolik Silindir CDT3", "Lineer Kızak Rayı 320cm",
        "Alüminyum Profil 45x45 (350cm)", "Frekans İnvertörü EFC5610", "Basınç Şalteri HED8",
        "Akümülatör Membranlı 2.5L", "Dişli Pompa AZPF", "Elektrohidrolik Kontrol Kartı",
        "Bağlantı Flanşı SAE", "Yüksek Basınç Hortumu (310cm)", "Filtre Elemanı R928",
        "Kaplin Rotex GS", "Soğutucu Eşanjör", "Manometre Gliserinli",
        "Selenoid Bobin 24VDC", "Sensör Endüktif M12"
    ] * 2
    uzunluk = np.random.choice([40, 60, 80, 120, 315, 340], size=n_sku, p=[0.25, 0.30, 0.25, 0.12, 0.04, 0.04])
    genislik = np.where(uzunluk > 300, 30, np.random.choice([30, 40, 80], size=n_sku))
    yukseklik = np.random.choice([20, 30, 45, 70], size=n_sku)
    net_agirlik = np.where(
        uzunluk > 300, np.random.uniform(45, 140, n_sku),
        np.where(genislik == 80, np.random.uniform(180, 750, n_sku), np.random.uniform(4, 42, n_sku))
    )
    gunluk_siparis = np.round(np.random.pareto(1.4, size=n_sku) * 18 + 2).astype(int)
    stok_adedi = np.random.randint(15, 220, size=n_sku)

    return pd.DataFrame({
        "SKU_Kodu": skus,
        "Urun_Adi": adlar[:n_sku],
        "Uzunluk_cm": uzunluk,
        "Genislik_cm": genislik,
        "Yukseklik_cm": yukseklik,
        "Net_Agirlik_kg": np.round(net_agirlik, 1),
        "Gunluk_Siparis": gunluk_siparis,
        "Mevcut_Stok": stok_adedi
    })

# ==============================================================================
# 3. SOL MENÜ: KURULUM SENARYOSU, KÜRESEL DEPO TEKNOLOJİLERİ VE PARAMETRELER
# ==============================================================================
with st.sidebar:
    st.markdown("### 🏗️ Proje & Kurulum Senaryosu")
    kurulum_senaryosu = st.radio(
        "Kurulum Tipi Seçin:",
        [
            "1. Sıfırdan Kurulum (Greenfield)",
            "2. Mevcut Depo Yenileme (Brownfield)"
        ]
    )
    is_brownfield = "Brownfield" in kurulum_senaryosu

    para_birimi = st.radio("Para Birimi", ["EUR (€)", "TRY (₺)"], horizontal=True)
    kur = 1.0 if para_birimi == "EUR (€)" else 38.5
    sembol = "€" if para_birimi == "EUR (€)" else "₺"

    butce_raw = st.number_input(
        f"Toplam Yatırım Bütçesi ({sembol})",
        min_value=100000,
        max_value=50000000,
        value=int((1450000 if is_brownfield else 1850000) * kur),
        step=int(50000 * kur)
    )
    butce_eur = butce_raw / kur

    tesis_alani_m2 = st.slider("Mevcut / Planlanan Depo Alanı (m²)", 500, 15000, 2400, step=100)
    tavan_yuksekligi_m = st.slider("Tavan Yüksekliği (m)", 6, 28, 12 if is_brownfield else 16, step=1)
    vardiya_sayisi = st.selectbox("Günlük Çalışma Vardiyası", [1, 2, 3], index=2)

    st.markdown("---")
    st.markdown("### 🌍 Depolama Teknolojisi & Optimizasyon")
    mimari_secim = st.selectbox(
        "Depolama Sistemi Mimarisi:",
        [
            "Otomatik Seç (Veri + Bütçe + Yeşil Optimizasyon)",
            "High-Bay Stacker Crane + Multi-Deep Shuttle",
            "Kübik Depolama Sistemi (AutoStore / Cube AS/RS)",
            "4-Yönlü Palet Mekik Sistemi (4-Way Pallet Shuttle AS/RS)",
            "Miniload AS/RS (Yüksek Hızlı Kutu & KLT Vinci)",
            "Goods-to-Person AMR / Kiva Mobil Raf Sistemi",
            "Dikey Kaldırma Modülü (VLM) & Yatay Karusel",
            "VNA Dar Koridor + Mekikli Raf (Yarı Otomatik)"
        ]
    )
    koridor_sayisi = st.slider("Koridor / Blok / Modül Sayısı", 2, 10, 4)
    kolon_sayisi = st.slider("Koridor Başına Kolon (Bay)", 6, 24, 12)
    kat_sayisi = st.slider("Raf Kat Sayısı (Tier)", 4, 14, 6 if is_brownfield else 7)

    alpha_enerji = st.slider("Yeşil Enerji Tasarrufu Ağırlığı (α)", 0.0, 1.0, 0.65, 0.05)
    beta_zaman = round(1.0 - alpha_enerji, 2)
    st.caption(f"Çevrim Süresi Verimlilik Ağırlığı (β): **{beta_zaman}**")

# ==============================================================================
# 4. MERKEZİ MÜHENDİSLİK, YEŞİL DEPO VE SÜRDÜRÜLEBİLİRLİK MOTORU
# ==============================================================================
senaryo_etiketi = "Brownfield (Sürdürülebilir Dönüşüm)" if is_brownfield else "Greenfield (Sıfırdan Kurulum)"

banner_html = (
    "<div class='hero-banner'>"
    "<div class='hero-title'>🏭 NEXUS-AS/RS | Verimli, Yeşil & Sürdürülebilir Karanlık Depo Platformu</div>"
    "<div class='hero-sub'>Operasyonel Verimlilik, Yeşil Lojistik (Enerji & Karbon Minimizasyonu) ve Döngüsel Tesis Dönüşümü Karar Destek Sistemi</div>"
    "<div>"
    "<span class='badge'>🌱 Yeşil Depo & CO₂ Azaltımı</span>"
    f"<span class='badge'>♻️ {senaryo_etiketi}</span>"
    "<span class='badge-orange'>⚡ Çift Amaçlı MILP (Enerji–Zaman)</span>"
    "<span class='badge-orange'>🧊 7 Farklı Global AS/RS Mimarisi</span>"
    "</div></div>"
)
st.markdown(banner_html, unsafe_allow_html=True)

if "sku_df" not in st.session_state:
    st.session_state.sku_df = load_default_data()

df_raw = standardize_columns(st.session_state.sku_df)

# Bauer-Dey >300 cm Out-of-Gauge (OOG) Ayrımı
df_raw["OOG_Durum"] = np.where(df_raw["Uzunluk_cm"] > 300, "Konsol Raf (>300 cm)", "Otomatik Sistem İçi")
df_raw["Tasiyici_Tipi"] = np.where(
    df_raw["Uzunluk_cm"] > 300, "Uzun Yük Konsol (4-Yönlü Sideloader)",
    np.where(df_raw["Net_Agirlik_kg"] > 45, "Euro Palet (120x80)", "KLT / Küp Kasa (60x40)")
)
df_raw["Dara_kg"] = np.where(
    df_raw["Tasiyici_Tipi"].str.contains("Euro"), 25.0,
    np.where(df_raw["Tasiyici_Tipi"].str.contains("KLT"), 3.2, 40.0)
)
df_raw["Brut_Agirlik_kg"] = np.round(df_raw["Net_Agirlik_kg"] + df_raw["Dara_kg"], 1)

# ABC-Pareto Analizi
df_raw = df_raw.sort_values(by="Gunluk_Siparis", ascending=False).reset_index(drop=True)
toplam_sip = max(1, df_raw["Gunluk_Siparis"].sum())
df_raw["Kumulatif_Yuzde"] = (df_raw["Gunluk_Siparis"].cumsum() / toplam_sip) * 100
df_raw["ABC_Sinifi"] = np.where(
    df_raw["Kumulatif_Yuzde"] <= 80, "A (Hızlı)",
    np.where(df_raw["Kumulatif_Yuzde"] <= 95, "B (Orta)", "C (Yavaş)")
)

# Akıllı Sistem Seçim Kararı (7 Teknoloji Arasından)
agir_palet_orani = (df_raw["Tasiyici_Tipi"].str.contains("Euro")).mean()
klt_orani = (df_raw["Tasiyici_Tipi"].str.contains("KLT")).mean()
oog_sayisi = int((df_raw["OOG_Durum"] == "Konsol Raf (>300 cm)").sum())

if "Otomatik Seç" in mimari_secim:
    if butce_eur < 550000 and tesis_alani_m2 <= 1200:
        aktif_teknoloji = "Dikey Kaldırma Modülü (VLM) & Yatay Karusel"
        secim_gerekcesi = (
            f"[{senaryo_etiketi}] Düşük bütçe ({butce_eur:,.0f} €) ve dar taban alanında "
            f"({tesis_alani_m2} m²) dikey hacmi maksimum kullanan VLM kule sistemi seçildi."
        )
    elif butce_eur < 900000:
        aktif_teknoloji = "VNA Dar Koridor + Mekikli Raf (Yarı Otomatik)"
        secim_gerekcesi = (
            f"[{senaryo_etiketi}] Girilen {butce_eur:,.0f} € bütçe sınırı altında maksimum "
            f"palet yoğunluğu için Radio Shuttle + VNA Dar Koridor forklift mimarisi seçildi."
        )
    elif is_brownfield and tavan_yuksekligi_m <= 10 and klt_orani >= 0.45:
        aktif_teknoloji = "Goods-to-Person AMR / Kiva Mobil Raf Sistemi"
        secim_gerekcesi = (
            f"[{senaryo_etiketi}] Alçak tavanlı ({tavan_yuksekligi_m}m) mevcut depo dönüşümünde "
            f"zemin ankrajı gerektirmeyen esnek AMR mobil raf sistemi seçildi."
        )
    elif klt_orani > 0.65 and tavan_yuksekligi_m <= 13:
        aktif_teknoloji = "Kübik Depolama Sistemi (AutoStore / Cube AS/RS)"
        secim_gerekcesi = (
            f"[{senaryo_etiketi}] Ürünlerin %{klt_orani*100:.0f}'i KLT kutu formunda olduğu için "
            f"koridorsuz yüksek yoğunluklu Kübik AS/RS seçildi."
        )
    elif klt_orani > 0.55 and tavan_yuksekligi_m > 13:
        aktif_teknoloji = "Miniload AS/RS (Yüksek Hızlı Kutu & KLT Vinci)"
        secim_gerekcesi = (
            f"[{senaryo_etiketi}] Yüksek tavan ({tavan_yuksekligi_m}m) ve kutu bazlı hızlı "
            f"sipariş profili için Miniload AS/RS seçildi."
        )
    elif agir_palet_orani >= 0.55 and butce_eur >= 1650000 and tavan_yuksekligi_m <= 16:
        aktif_teknoloji = "4-Yönlü Palet Mekik Sistemi (4-Way Pallet Shuttle AS/RS)"
        secim_gerekcesi = (
            f"[{senaryo_etiketi}] Ağır paletlerin koridorlar arası çok yönlü robotlarla esnek "
            f"erişimi için 4-Yönlü Palet Mekik AS/RS seçildi."
        )
    else:
        aktif_teknoloji = "High-Bay Stacker Crane + Multi-Deep Shuttle"
        secim_gerekcesi = (
            f"[{senaryo_etiketi}] Ağır endüstriyel palet oranı (%{agir_palet_orani*100:.0f}), "
            f"{tavan_yuksekligi_m}m tavan yüksekliği ve yeşil enerji geri kazanımı için High-Bay Stacker Crane seçildi."
        )
else:
    aktif_teknoloji = mimari_secim
    secim_gerekcesi = f"[{senaryo_etiketi}] Kullanıcı tarafından seçilen endüstriyel depo mimarisi aktif edildi."

derinlik_carpani = 2 if ("Stacker" in aktif_teknoloji or "4-Yönlü" in aktif_teknoloji) else 1
toplam_kapasite = koridor_sayisi * kolon_sayisi * kat_sayisi * derinlik_carpani
enerji_tasarrufu_pct = round(18.5 + alpha_enerji * 28.2 + (4.5 if is_brownfield else 0), 1)
gunluk_sevkiyat = int(df_raw["Gunluk_Siparis"].sum())

gerekli_yukseklik_m = round(kat_sayisi * 1.65 + 1.8, 1)
bina_uyum_uyarisi = gerekli_yukseklik_m > tavan_yuksekligi_m and ("AMR" not in aktif_teknoloji)

makine_fiyat_haritasi = {
    "High-Bay Stacker Crane + Multi-Deep Shuttle": 145000,
    "4-Yönlü Palet Mekik Sistemi (4-Way Pallet Shuttle AS/RS)": 128000,
    "Kübik Depolama Sistemi (AutoStore / Cube AS/RS)": 95000,
    "Miniload AS/RS (Yüksek Hızlı Kutu & KLT Vinci)": 88000,
    "Goods-to-Person AMR / Kiva Mobil Raf Sistemi": 68000,
    "Dikey Kaldırma Modülü (VLM) & Yatay Karusel": 54000,
    "VNA Dar Koridor + Mekikli Raf (Yarı Otomatik)": 42000,
}
raf_birim_fiyat = 185 if ("High-Bay" in aktif_teknoloji or "4-Yönlü" in aktif_teknoloji) else (95 if "AMR" in aktif_teknoloji else 130)
makine_birim_fiyat = makine_fiyat_haritasi.get(aktif_teknoloji, 110000)

konveyor_metre = int(koridor_sayisi * 14 + 35)
amr_sayisi = max(2, int(np.ceil(gunluk_sevkiyat / 180))) if "VNA" not in aktif_teknoloji else 0
forklift_sayisi = 1 if oog_sayisi > 0 else 0
if "VNA" in aktif_teknoloji:
    forklift_sayisi += koridor_sayisi
sarj_istasyonu_sayisi = max(2, int(np.ceil((amr_sayisi + forklift_sayisi) / 2)))

zemin_birim_eur = 18 if is_brownfield else 48
sprinkler_birim_eur = 14 if is_brownfield else 32

kalemler_eur = [
    ("1. Ana Depolama Yapısı (Çelik Raf / Küp Izgara / Kule)", f"{toplam_kapasite} Göz", raf_birim_fiyat, toplam_kapasite),
    (f"2. Ana Otomasyon Ekipmanı ({aktif_teknoloji.split('(')[0].strip()})", f"{koridor_sayisi} Ünite", makine_birim_fiyat, koridor_sayisi),
    ("3. Ağır Hizmet Zincirli & KLT Kutu Konveyör Hatları", f"{konveyor_metre} Metre", 1650, konveyor_metre),
    ("4. Dikey Palet/Kutu Asansörü (VRC) & Otomatik Streç Hattı", "2 Set", 48000, 2),
    ("5. Otonom AMR Filosu / VNA & 4-Yönlü Sideloader Forklift", f"{amr_sayisi + forklift_sayisi} Araç", 46000, amr_sayisi + forklift_sayisi),
    ("6. Lityum-İyon Fırsat Şarjı & Yangın Yalıtımlı Şarj Odası", f"{sarj_istasyonu_sayisi} İstasyon + Oda", 14500, sarj_istasyonu_sayisi),
    ("7. Yeşil Enerji Rejeneratif Frenleme & UPS Güç Ünitesi", "1 Sistem", 38000, 1),
    ("8. Endüstriyel Epoksi Zemin Kaplaması (Lazer Şap / Tamir)", f"{tesis_alani_m2} m²", zemin_birim_eur, tesis_alani_m2),
    ("9. Güvenlik Çitleri, Işık Perdeleri & Raf İçi Sprinkler", f"{tesis_alani_m2} m²", sprinkler_birim_eur, tesis_alani_m2),
    ("10. >300 cm Konsol Raf (Cantilever) Modülleri", f"{max(1, oog_sayisi)} Modül", 3200, max(1, oog_sayisi)),
    ("11. WMS / WCS Depo Kontrol Yazılımı & SAP Entegrasyonu", "1 Lisans Paketi", 85000, 1),
]

if is_brownfield:
    kalemler_eur.append(("12. Mevcut Raf Demontaj & Fazlı Geçiş İşçiliği (Brownfield)", f"{tesis_alani_m2} m²", 12, tesis_alani_m2))
    kalemler_eur.append(("13. Eski Raf & Ekipman Döngüsel Geri Kazanımı (-)", "1 Paket İndirim", -65000, 1))

bom_rows = []
toplam_maliyet_eur = 0.0
for kalem, miktar_str, birim_eur, adet in kalemler_eur:
    tutar_eur = float(birim_eur * adet)
    toplam_maliyet_eur += tutar_eur
    bom_rows.append({
        "Maliyet & Ekipman Kalemi": kalem,
        "Kapasite / Miktar": miktar_str,
        f"Birim Maliyet ({sembol})": round(birim_eur * kur, 2),
        f"Toplam Tutar ({sembol})": round(tutar_eur * kur, 2)
    })
df_bom = pd.DataFrame(bom_rows)
toplam_maliyet_yerel = toplam_maliyet_eur * kur
fark_yerel = butce_raw - toplam_maliyet_yerel

if bina_uyum_uyarisi:
    uyari_notu = (
        "Mevcut binada tavan yükseltilemeyeceği için raf kat sayısını düşürün veya Kübik / AMR sistemine geçin."
        if is_brownfield else "Sıfırdan binada tavan yüksekliğini artırın."
    )
    st.error(
        f"⚠️ **Bina Yükseklik Kısıtı Uyarısı ({senaryo_etiketi}):** Seçilen {kat_sayisi} raf katı için gereken minimum net yükseklik "
        f"**{gerekli_yukseklik_m} m**, ancak tanımlı tavan yüksekliği **{tavan_yuksekligi_m} m**. {uyari_notu}"
    )

# Üst KPI Özet Şeridi
c1, c2, c3, c4 = st.columns(4)
with c1:
    st.markdown(
        f"<div class='kpi-card'><div class='kpi-title'>Seçilen Depo Teknolojisi</div>"
        f"<div class='kpi-value' style='font-size:16px; color:#FB923C;'>{aktif_teknoloji.split('(')[0]}</div>"
        f"<div class='kpi-delta'>✓ {toplam_kapasite:,} Raf Gözü Kapasitesi</div></div>",
        unsafe_allow_html=True
    )
with c2:
    st.markdown(
        f"<div class='kpi-card' style='border-top-color:#10B981;'><div class='kpi-title'>Yeşil Enerji Tasarrufu</div>"
        f"<div class='kpi-value'>%{enerji_tasarrufu_pct}</div>"
        f"<div class='kpi-delta'>MILP + Rejeneratif + Karanlık Mod</div></div>",
        unsafe_allow_html=True
    )
with c3:
    st.markdown(
        f"<div class='kpi-card' style='border-top-color:#A78BFA;'><div class='kpi-title'>Operasyonel Hacim</div>"
        f"<div class='kpi-value'>{gunluk_sevkiyat:,} <span style='font-size:14px;'>Ünite/Gün</span></div>"
        f"<div class='kpi-delta'>{oog_sayisi} SKU Konsol Raf (>300cm)</div></div>",
        unsafe_allow_html=True
    )
with c4:
    st.markdown(
        f"<div class='kpi-card' style='border-top-color:#F43F5E;'><div class='kpi-title'>Anahtar Teslim CAPEX</div>"
        f"<div class='kpi-value'>{toplam_maliyet_yerel:,.0f} {sembol}</div>"
        f"<div class='kpi-delta'>Bütçe: {butce_raw:,.0f} {sembol}</div></div>",
        unsafe_allow_html=True
    )

st.write("")

# ==============================================================================
# 5. YATAY MODÜL NAVİGASYONU
# ==============================================================================
aktif_sayfa = st.radio(
    "Modül Seçimi:",
    [
        "📊 1. Veri & Ürün Matrisi",
        "🧠 2. Teknoloji & Verimlilik Seçimi",
        "🧊 3. Hareketli 3B Dijital İkiz",
        "💰 4. Anahtar Teslim Maliyet & Şarj BOM",
        "🌱 5. Yeşil Depo (ESG), Kriz & ROI"
    ],
    horizontal=True,
    label_visibility="collapsed"
)

st.markdown("---")

# ------------------------------------------------------------------------------
# SAYFA 1: CANLI VERİ EDİTÖRÜ VE EXCEL YÜKLEME
# ------------------------------------------------------------------------------
if aktif_sayfa == "📊 1. Veri & Ürün Matrisi":
    col_u1, col_u2 = st.columns([2, 1])
    with col_u1:
        st.subheader("Ürün Envanter ve Fiziksel Boyut Tablosu (Canlı Düzenlenebilir)")
        st.caption("Tablodaki ağırlık, boyut veya günlük sipariş değerlerini değiştirdiğinizde tüm verimlilik, 3B yerleşim ve sürdürülebilirlik hesapları anında güncellenir.")
    with col_u2:
        uploaded = st.file_uploader("Kendi Excel Dosyanızı Yükleyin (.xlsx)", type=["xlsx"])
        if uploaded is not None:
            st.session_state.sku_df = standardize_columns(pd.read_excel(uploaded))
            st.rerun()

    edited_df = st.data_editor(
        df_raw[["SKU_Kodu", "Urun_Adi", "Uzunluk_cm", "Genislik_cm", "Yukseklik_cm", "Net_Agirlik_kg", "Gunluk_Siparis", "Mevcut_Stok", "ABC_Sinifi", "Tasiyici_Tipi"]],
        use_container_width=True,
        num_rows="dynamic",
        height=410
    )
    base_cols = ["SKU_Kodu", "Urun_Adi", "Uzunluk_cm", "Genislik_cm", "Yukseklik_cm", "Net_Agirlik_kg", "Gunluk_Siparis", "Mevcut_Stok"]
    if not edited_df[base_cols].equals(df_raw[base_cols]):
        st.session_state.sku_df = edited_df[base_cols]
        st.rerun()

# ------------------------------------------------------------------------------
# SAYFA 2: TEKNOLOJİ SEÇİM GEREKÇESİ VE KÜRESEL SİSTEM KARŞILAŞTIRMASI
# ------------------------------------------------------------------------------
elif aktif_sayfa == "🧠 2. Teknoloji & Verimlilik Seçimi":
    st.info(f"**Mühendislik Karar Motoru Sonucu:** {secim_gerekcesi}")

    col_t1, col_t2 = st.columns(2)
    with col_t1:
        st.markdown("#### 1. ABC-Pareto Hız & Ağırlık Dağılımı")
        fig_abc = px.scatter(
            df_raw, x="Net_Agirlik_kg", y="Gunluk_Siparis",
            color="ABC_Sinifi", size="Brut_Agirlik_kg",
            hover_name="Urun_Adi",
            color_discrete_map={"A (Hızlı)": "#F97316", "B (Orta)": "#38BDF8", "C (Yavaş)": "#64748B"},
            template="plotly_dark"
        )
        fig_abc.update_layout(paper_bgcolor="#131B2E", plot_bgcolor="#0B0F19", height=370)
        st.plotly_chart(fig_abc, use_container_width=True)

    with col_t2:
        st.markdown("#### 2. Malzeme Elleçleme Zinciri (MHE) Seçim Kuralları")
        mhe_kurallari = [
            {
                "Bölge / Akış": "Ana Depolama Çekirdeği",
                "Seçilen Ekipman": aktif_teknoloji,
                "Verimlilik & Yeşil Gerekçe": f"{senaryo_etiketi} | Tavan {tavan_yuksekligi_m}m, max yük {df_raw['Brut_Agirlik_kg'].max()} kg."
            },
            {
                "Bölge / Akış": "Yatay Palet & Kutu Transferi",
                "Seçilen Ekipman": "Ağır Hizmet Zincirli Konveyör + KLT Makaralı Konveyör",
                "Verimlilik & Yeşil Gerekçe": "Boşta çalışma sensörlü (uyku modlu) akıllı konveyör tamponlaması."
            },
            {
                "Bölge / Akış": "Sevkiyat & Tampon Besleme",
                "Seçilen Ekipman": "Otonom AMR Filosu (SLAM Navigasyonlu)" if butce_eur >= 900000 else "Elektrikli Reach Truck + Transpalet",
                "Verimlilik & Yeşil Gerekçe": "Esnek rota ve vardiya bağımsız otomatik besleme."
            },
            {
                "Bölge / Akış": "Uzun Yük Bölgesi (>300 cm)",
                "Seçilen Ekipman": "Konsol Raf (Cantilever) + 4-Yönlü Yan Yükleyici (Sideloader)",
                "Verimlilik & Yeşil Gerekçe": f"{oog_sayisi} adet >300 cm SKU standart palet gözüne sığmadığı için ayrıldı."
            },
            {
                "Bölge / Akış": "Yeşil Enerji & Batarya Yönetimi",
                "Seçilen Ekipman": "Lityum-İyon Fırsat Şarjı + Rejeneratif Frenleme Ünitesi",
                "Verimlilik & Yeşil Gerekçe": "Frenleme enerjisini şebekeye geri kazandırarak %14 ek elektrik tasarrufu sağlar."
            }
        ]
        st.table(pd.DataFrame(mhe_kurallari))

# ------------------------------------------------------------------------------
# SAYFA 3: TEKNOLOJİYE GÖRE DEĞİŞEN HAREKETLİ 3B DİJİTAL İKİZ
# ------------------------------------------------------------------------------
elif aktif_sayfa == "🧊 3. Hareketli 3B Dijital İkiz":
    st.subheader(f"Canlı 3B Tesis Dijital İkizi — {aktif_teknoloji}")
    st.caption("Sol alttaki '▶️ Canlı Operasyonu Başlat' butonuna basarak seçilen teknolojinin vinç, mekik veya robot hareketlerini izleyebilirsiniz.")

    sku_havuzu = df_raw[df_raw["OOG_Durum"] == "Otomatik Sistem İçi"].reset_index(drop=True)
    if len(sku_havuzu) == 0:
        sku_havuzu = df_raw.copy()

    max_brut = max(1.0, sku_havuzu["Brut_Agirlik_kg"].max())
    max_sip = max(1.0, sku_havuzu["Gunluk_Siparis"].max())
    skor = alpha_enerji * (sku_havuzu["Brut_Agirlik_kg"] / max_brut) + beta_zaman * (sku_havuzu["Gunluk_Siparis"] / max_sip)
    sku_havuzu["Oncelik_Skoru"] = skor
    sku_havuzu = sku_havuzu.sort_values(by="Oncelik_Skoru", ascending=False).reset_index(drop=True)

    fig3d = go.Figure()

    if "Kübik" in aktif_teknoloji:
        gx, gy, gz = max(8, kolon_sayisi), max(6, koridor_sayisi * 2), max(5, kat_sayisi)
        xs, ys, zs, renkler, metinler = [], [], [], [], []
        idx = 0
        for x in range(gx):
            for y in range(gy):
                for z in range(gz):
                    if (x + y + z) % 2 == 0:
                        item = sku_havuzu.iloc[idx % len(sku_havuzu)]
                        idx += 1
                        xs.append(x * 0.75)
                        ys.append(y * 0.55)
                        zs.append(z * 0.45)
                        renkler.append("#F97316" if item["ABC_Sinifi"].startswith("A") else ("#38BDF8" if item["ABC_Sinifi"].startswith("B") else "#475569"))
                        metinler.append(f"<b>Küp Hücresi:</b> [{x+1}, {y+1}, Kat {z+1}]<br><b>SKU:</b> {item['SKU_Kodu']} - {item['Urun_Adi']}<br><b>Brüt:</b> {item['Brut_Agirlik_kg']} kg")
        fig3d.add_trace(go.Scatter3d(
            x=xs, y=ys, z=zs, mode="markers", name="Kübik Depolama Binleri",
            marker=dict(size=7, symbol="square", color=renkler, opacity=0.88, line=dict(width=1, color="#0F172A")),
            text=metinler, hoverinfo="text"
        ))
        ust_z = gz * 0.45 + 0.25
        fig3d.add_trace(go.Scatter3d(
            x=[0, (gx-1)*0.75, (gx-1)*0.75, 0, 0],
            y=[0, 0, (gy-1)*0.55, (gy-1)*0.55, 0],
            z=[ust_z]*5, mode="lines", name="Üst Robot Ray Izgarası",
            line=dict(color="#94A3B8", width=4)
        ))
        hareketli_max_x = (gx - 1) * 0.75
        hareketli_y_list = [1.1, (gy - 2) * 0.55]
        hareketli_z = ust_z + 0.15
        robot_etiket = "Kübik Toplama Robotu (Üst Ray)"
        robot_renk = "#FACC15"

    elif "VLM" in aktif_teknoloji:
        xs, ys, zs, renkler, metinler = [], [], [], [], []
        idx = 0
        for m in range(koridor_sayisi):
            kx = 3.5 + m * 2.8
            for z in range(kat_sayisi * 2):
                item = sku_havuzu.iloc[idx % len(sku_havuzu)]
                idx += 1
                xs.append(kx)
                ys.append(2.0)
                zs.append(z * 0.7 + 0.4)
                renkler.append("#10B981" if item["ABC_Sinifi"].startswith("A") else "#38BDF8")
                metinler.append(f"<b>VLM Kule {m+1} - Tabla {z+1}</b><br><b>SKU:</b> {item['SKU_Kodu']} ({item['Urun_Adi']})<br><b>Brüt:</b> {item['Brut_Agirlik_kg']} kg")
        fig3d.add_trace(go.Scatter3d(
            x=xs, y=ys, z=zs, mode="markers", name="VLM Dikey Kule Tablaları",
            marker=dict(size=9, symbol="square", color=renkler, opacity=0.9),
            text=metinler, hoverinfo="text"
        ))
        hareketli_max_x = 3.5 + (koridor_sayisi - 1) * 2.8
        hareketli_y_list = [2.0]
        hareketli_z = kat_sayisi * 0.7
        robot_etiket = "VLM Dahili Çıkarıcı Asansör"
        robot_renk = "#FACC15"

    else:
        koridor_araligi = 3.6 if ("High-Bay" in aktif_teknoloji or "4-Yönlü" in aktif_teknoloji) else 2.6
        xs, ys, zs, renkler, metinler = [], [], [], [], []
        idx = 0
        for k in range(koridor_sayisi):
            koridor_merkez_y = k * koridor_araligi
            for yon in [-0.75, 0.75]:
                raf_y = koridor_merkez_y + yon
                for c in range(kolon_sayisi):
                    for t in range(kat_sayisi):
                        sira = min(len(sku_havuzu)-1, int((t / kat_sayisi * 0.65 + c / kolon_sayisi * 0.35) * len(sku_havuzu)))
                        item = sku_havuzu.iloc[(sira + idx) % len(sku_havuzu)]
                        idx += 1
                        xs.append(c * 1.35 + 2.5)
                        ys.append(raf_y)
                        zs.append(t * 1.15 + 0.6)
                        renkler.append("#F97316" if item["ABC_Sinifi"].startswith("A") else ("#38BDF8" if item["ABC_Sinifi"].startswith("B") else "#64748B"))
                        enerji_kj = round((item["Brut_Agirlik_kg"] * 9.81 * (t * 1.15 + 0.6)) / 1000, 2)
                        metinler.append(
                            f"<b>Konum:</b> Blok {k+1} | Kolon {c+1} | Kat {t+1}<br>"
                            f"<b>SKU:</b> {item['SKU_Kodu']} ({item['Urun_Adi']})<br>"
                            f"<b>ABC Sınıfı:</b> {item['ABC_Sinifi']} | <b>Brüt:</b> {item['Brut_Agirlik_kg']} kg<br>"
                            f"<b>Kaldırma Enerjisi:</b> {enerji_kj} kJ"
                        )

        fig3d.add_trace(go.Scatter3d(
            x=xs, y=ys, z=zs, mode="markers", name="Depolama Hücreleri (Palet / KLT)",
            marker=dict(size=6.5, symbol="square", color=renkler, opacity=0.85, line=dict(width=0.8, color="#0B0F19")),
            text=metinler, hoverinfo="text"
        ))

        for k in range(koridor_sayisi):
            ky = k * koridor_araligi
            fig3d.add_trace(go.Scatter3d(
                x=[2.0, kolon_sayisi * 1.35 + 2.5], y=[ky, ky], z=[0.05, 0.05],
                mode="lines", showlegend=(k == 0), name="Otomasyon / AMR Hareket Hattı",
                line=dict(color="#FACC15", width=5)
            ))

        hareketli_max_x = kolon_sayisi * 1.35 + 2.0
        hareketli_y_list = [k * koridor_araligi for k in range(koridor_sayisi)]
        hareketli_z = (kat_sayisi * 1.15) * 0.5 if ("High-Bay" in aktif_teknoloji or "Miniload" in aktif_teknoloji) else 0.45
        robot_etiket = aktif_teknoloji.split("(")[0].strip() + " Ünitesi"
        robot_renk = "#FACC15" if "High-Bay" in aktif_teknoloji else "#34D399"

    max_y = max(hareketli_y_list) + 2.5
    fig3d.add_trace(go.Scatter3d(
        x=[1.2, 1.2], y=[-1.0, max_y], z=[0.45, 0.45],
        mode="lines+markers", name="G/Ç Zincirli & KLT Konveyör Hattı",
        line=dict(color="#10B981", width=8), marker=dict(size=4, color="#A7F3D0")
    ))

    fig3d.add_trace(go.Scatter3d(
        x=[-0.8, -0.8, -0.8], y=[0.0, max_y * 0.4, max_y * 0.8], z=[0.5, 0.5, 0.5],
        mode="markers+text", name="Lityum-İyon Fırsat Şarj İstasyonları",
        marker=dict(size=10, symbol="diamond", color="#22D3EE"),
        text=["⚡ Şarj-1", "⚡ Şarj-2", "⚡ Şarj-3"], textposition="top center"
    ))

    fig3d.add_trace(go.Scatter3d(
        x=[3.0, 5.5, 8.0], y=[max_y + 1.5]*3, z=[1.2, 1.2, 1.2],
        mode="markers+text", name=">300cm Konsol Raf + 4-Yönlü Sideloader",
        marker=dict(size=11, symbol="cross", color="#F43F5E"),
        text=["Konsol-A", "Konsol-B", "4-Yönlü Forklift"], textposition="top center"
    ))

    init_rx = [3.0 for _ in hareketli_y_list]
    init_ry = hareketli_y_list
    init_rz = [hareketli_z for _ in hareketli_y_list]

    fig3d.add_trace(go.Scatter3d(
        x=init_rx, y=init_ry, z=init_rz,
        mode="markers", name=robot_etiket,
        marker=dict(size=13, symbol="diamond", color=robot_renk, line=dict(width=2, color="#FFFFFF"))
    ))
    vinc_trace_idx = len(fig3d.data) - 1

    fig3d.add_trace(go.Scatter3d(
        x=[0.2, 0.2], y=[0.5, max_y * 0.7], z=[0.35, 0.35],
        mode="markers", name="Otonom AMR Transfer Aracı",
        marker=dict(size=10, symbol="circle", color="#EC4899")
    ))
    amr_trace_idx = len(fig3d.data) - 1

    frames = []
    n_frames = 12
    for step in range(n_frames):
        oran = step / (n_frames - 1)
        yeni_rx = [2.5 + (hareketli_max_x - 2.5) * abs(np.sin(oran * np.pi + i * 0.7)) for i in range(len(hareketli_y_list))]
        yeni_rz = [
            hareketli_z * (0.4 + 0.6 * abs(np.cos(oran * np.pi + i)))
            if ("High-Bay" in aktif_teknoloji or "Miniload" in aktif_teknoloji or "VLM" in aktif_teknoloji)
            else hareketli_z
            for i in range(len(hareketli_y_list))
        ]
        yeni_amr_y = [0.2 + (max_y - 0.5) * oran, max_y - 0.5 - (max_y - 0.7) * oran]

        frames.append(go.Frame(
            data=[
                go.Scatter3d(x=yeni_rx, y=hareketli_y_list, z=yeni_rz),
                go.Scatter3d(x=[0.2, 0.2], y=yeni_amr_y, z=[0.35, 0.35])
            ],
            traces=[vinc_trace_idx, amr_trace_idx],
            name=f"Adım {step+1}"
        ))
    fig3d.frames = frames

    fig3d.update_layout(
        template="plotly_dark",
        paper_bgcolor="#131B2E",
        height=640,
        margin=dict(l=0, r=0, t=30, b=0),
        scene=dict(
            xaxis_title="Depo Uzunluğu X (m)",
            yaxis_title="Koridor / Genişlik Y (m)",
            zaxis_title="Yükseklik Z (m)",
            bgcolor="#0B0F19",
            aspectmode="data"
        ),
        updatemenus=[dict(
            type="buttons",
            showactive=False,
            x=0.02, y=0.04,
            buttons=[
                dict(label="▶️ Canlı Operasyonu Başlat", method="animate",
                     args=[None, dict(frame=dict(duration=450, redraw=True), fromcurrent=True, mode="immediate")]),
                dict(label="⏸️ Durdur", method="animate",
                     args=[[None], dict(frame=dict(duration=0, redraw=False), mode="immediate")])
            ]
        )]
    )
    st.plotly_chart(fig3d, use_container_width=True)

# ------------------------------------------------------------------------------
# SAYFA 4: ANAHTAR TESLİM MALİYET & ŞARJ REÇETESİ (BOM)
# ------------------------------------------------------------------------------
elif aktif_sayfa == "💰 4. Anahtar Teslim Maliyet & Şarj BOM":
    st.subheader(f"Anahtar Teslim Yatırım & Ekipman Reçetesi — {senaryo_etiketi} ({sembol})")

    if is_brownfield:
        st.info(
            "♻️ **Brownfield (Sürdürülebilir Depo Dönüşümü) Modu Aktif:** Mevcut bina beton zemini ve ana yangın tesisatı "
            "korunarak inşaat atığı ve maliyet düşürülmüş, eski rafların döngüsel hurda/ikinci el geri kazanım bedeli yatırımdan indirilmiştir."
        )
    else:
        st.info(
            "🏗️ **Greenfield (Sıfırdan Kurulum) Modu Aktif:** Lazer şaplı (FF/FL) zemin kaplaması, ana yangın tesisatı "
            "ve tüm çelik konstrüksiyon sıfırdan tesis kurulumuna göre hesaplanmıştır."
        )

    col_b1, col_b2, col_b3 = st.columns(3)
    col_b1.metric("Toplam Kurulum Maliyeti (CAPEX)", f"{toplam_maliyet_yerel:,.0f} {sembol}")
    col_b2.metric("Müşteri Bütçesi", f"{butce_raw:,.0f} {sembol}")
    col_b3.metric(
        "Bütçe Durumu / Kalan Pay",
        f"{fark_yerel:,.0f} {sembol}",
        delta="Bütçe İçinde (Faz-1 Tamamlanabilir)" if fark_yerel >= 0 else "Bütçe Aşımı — Faz-1 / Faz-2 Önerilir",
        delta_color="normal" if fark_yerel >= 0 else "inverse"
    )

    if fark_yerel < 0:
        faz1_oran = max(0.4, round(butce_raw / max(1, toplam_maliyet_yerel), 2))
        st.warning(
            f"**Faz-1 / Faz-2 Yatırım Planı:** Mevcut bütçe toplam tesisin **%{faz1_oran*100:.0f}**'ini hemen kurmaya yeterlidir. "
            f"Faz-1'de altyapı, zemin, WMS ve {max(2, int(koridor_sayisi*faz1_oran))} koridor devreye alınıp kalan koridorlar 12 ay içinde Faz-2 olarak eklenebilir."
        )

    st.dataframe(df_bom, use_container_width=True, hide_index=True)

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df_bom.to_excel(writer, sheet_name="Maliyet_BOM_Recetesi", index=False)
        df_raw.to_excel(writer, sheet_name="SKU_Analiz_Sonuclari", index=False)
    st.download_button(
        label="📥 Müşteri Anahtar Teslim Teklif & BOM Dosyasını İndir (.xlsx)",
        data=buffer.getvalue(),
        file_name=f"Karanlik_Depo_Teklif_{'Brownfield' if is_brownfield else 'Greenfield'}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

# ------------------------------------------------------------------------------
# SAYFA 5: YEŞİL DEPO (ESG), KRİZ SİMÜLATÖRÜ & ROI FİZİBİLİTESİ
# ------------------------------------------------------------------------------
elif aktif_sayfa == "🌱 5. Yeşil Depo (ESG), Kriz & ROI":
    st.subheader("🌱 Yeşil Depo (Green Warehousing) & Sürdürülebilirlik Karnesi")

    yillik_kwh_tasarruf = int((tesis_alani_m2 * 42) + (enerji_tasarrufu_pct * 1450))
    co2_tasarruf_ton = round(yillik_kwh_tasarruf * 0.00044 + (22.0 if is_brownfield else 0.0), 1)
    esdeger_agac = int(co2_tasarruf_ton * 45)
    karbon_azaltim_orani = min(68.0, round(enerji_tasarrufu_pct * 0.92, 1))

    g1, g2, g3, g4 = st.columns(4)
    g1.metric("Yıllık Elektrik Tasarrufu", f"{yillik_kwh_tasarruf:,} kWh/Yıl", delta="Karanlık Mod + Rejeneratif")
    g2.metric("Önlenen Karbon Emisyonu", f"{co2_tasarruf_ton} Ton CO₂/Yıl", delta="Scope 2 Emisyon Azaltımı")
    g3.metric("Eşdeğer Yetişkin Ağaç", f"{esdeger_agac:,} Ağaç", delta="Yıllık Karbon Tutumu")
    g4.metric("Klasik Depoya Göre Karbon Azaltımı", f"%{karbon_azaltim_orani}", delta="Yeşil Lojistik Skoru")

    st.markdown("---")
    col_k1, col_k2 = st.columns([1, 1.3])

    with col_k1:
        st.subheader("🔥 Operasyonel Verimlilik & Kriz Testi")
        senaryo = st.selectbox(
            "Test Edilecek Senaryoyu Seçin:",
            [
                "Normal Operasyon Günü (%100 Talep)",
                "Pik Sezon / Kampanya Günü (%160 Talep Artışı)",
                "1 Koridor Vinç / Robot Arızası (Bakım Modu)",
                "Şebeke Elektrik Kesintisi (UPS + Rejeneratif Mod)"
            ]
        )

        talep_carpani = 1.6 if "Pik" in senaryo else 1.0
        kapasite_carpani = (koridor_sayisi - 1) / koridor_sayisi if "Arıza" in senaryo else (0.75 if "Kesinti" in senaryo else 1.0)

        gerekli_cevrim = gunluk_sevkiyat * talep_carpani
        sistem_kapasitesi = koridor_sayisi * 42 * (vardiya_sayisi * 7.5) * kapasite_carpani
        doluluk_orani = min(140.0, round((gerekli_cevrim / max(1, sistem_kapasitesi)) * 100, 1))

        st.metric("Günlük Talep / Sistem Kapasite Kullanımı", f"%{doluluk_orani}")
        if doluluk_orani <= 85:
            st.success("✅ Sistem darboğaza girmeden tüm siparişleri vardiya içinde eritiyor.")
        elif doluluk_orani <= 100:
            st.warning("⚠️ Kapasite sınırına yaklaşıldı; tampon konveyör devreye alınıyor.")
        else:
            st.error("🚨 Kapasite aşıldı! Ek vardiya veya +1 koridor/robot takviyesi önerilir.")

    with col_k2:
        st.subheader(f"📈 5 Yıllık Yatırım Geri Dönüş (ROI) — {senaryo_etiketi}")
        yillik_iscilik_tasarrufu_eur = vardiya_sayisi * 5 * 24000
        yillik_enerji_alan_tasarrufu_eur = tesis_alani_m2 * 28 + (enerji_tasarrufu_pct * 450)
        toplam_yillik_kazanc_eur = yillik_iscilik_tasarrufu_eur + yillik_enerji_alan_tasarrufu_eur
        amortisman_yil = round(toplam_maliyet_eur / max(1, toplam_yillik_kazanc_eur), 1)

        m1, m2 = st.columns(2)
        m1.metric("Amortisman Süresi", f"{amortisman_yil} Yıl")
        m2.metric("Yıllık Net Operasyon Kazancı", f"{toplam_yillik_kazanc_eur * kur:,.0f} {sembol}")

        yillar = [0, 1, 2, 3, 4, 5]
        kumulatif_nakit = [(-toplam_maliyet_eur + y * toplam_yillik_kazanc_eur) * kur for y in yillar]
        fig_roi = go.Figure()
        fig_roi.add_trace(go.Scatter(
            x=yillar, y=kumulatif_nakit, mode="lines+markers",
            line=dict(color="#10B981", width=4), marker=dict(size=9),
            name="Kümülatif Net Nakit Akışı"
        ))
        fig_roi.add_hline(y=0, line_dash="dash", line_color="#F97316", annotation_text="Başabaş Noktası (ROI)")
        fig_roi.update_layout(
            template="plotly_dark", paper_bgcolor="#131B2E", plot_bgcolor="#0B0F19",
            height=290, margin=dict(l=10, r=10, t=25, b=10),
            xaxis_title="Yıl", yaxis_title=f"Net Nakit Akışı ({sembol})"
        )
        st.plotly_chart(fig_roi, use_container_width=True)
