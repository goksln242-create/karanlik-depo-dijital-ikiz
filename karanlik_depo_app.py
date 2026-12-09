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

st.markdown("""
<style>
    .stApp {
        background-color: #0B0F19;
        color: #E2E8F0;
        font-family: 'Inter', 'Segoe UI', sans-serif;
    }
    section[data-testid="stSidebar"] {
        background-color: #111827;
        border-right: 1px solid #1E293B;
    }
    .hero-banner {
        background: linear-gradient(135deg, #1E293B 0%, #0F172A 55%, #064E3B 100%);
        border: 1px solid #334155;
        border-left: 6px solid #10B981;
        border-radius: 12px;
        padding: 20px 26px;
        margin-bottom: 18px;
        box-shadow: 0 10px 25px rgba(0, 0, 0, 0.45);
    }
    .hero-title {
        font-size: 24px;
        font-weight: 800;
        color: #F8FAFC;
        margin: 0;
    }
    .hero-sub {
        font-size: 14px;
        color: #CBD5E1;
        margin-top: 6px;
    }
    .badge {
        display: inline-block;
        background-color: rgba(16, 185, 129, 0.16);
        color: #34D399;
        border: 1px solid rgba(16, 185, 129, 0.45);
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 600;
        margin-right: 8px;
        margin-top: 8px;
    }
    .badge-orange {
        display: inline-block;
        background-color: rgba(249, 115, 22, 0.16);
        color: #FB923C;
        border: 1px solid rgba(249, 115, 22, 0.45);
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 600;
        margin-right: 8px;
        margin-top: 8px;
    }
    .kpi-card {
        background-color: #131B2E;
        border: 1px solid #1E293B;
        border-top: 3px solid #38BDF8;
        border-radius: 10px;
        padding: 15px 18px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.3);
    }
    .kpi-title {
        font-size: 11px;
        text-transform: uppercase;
        letter-spacing: 0.6px;
        color: #94A3B8;
        margin-bottom: 5px;
    }
    .kpi-value {
        font-size: 22px;
        font-weight: 700;
        color: #F8FAFC;
    }
    .kpi-delta {
        font-size: 12px;
        color: #34D399;
        margin-top: 4px;
    }
    div[role="radiogroup"] {
        background-color: #111827;
        padding: 8px 12px;
        border-radius: 10px;
        border: 1px solid #1E293B;
        gap: 10px;
    }
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# 2. AKILLI SÜTUN VE SATIR TEMİZLEYİCİ
# ==============================================================================
def standardize_columns(df):
    df = df.copy()
    col_map = {}
    for c in df.columns:
        cl = str(c).lower().replace("ı", "i").replace("ü", "u").replace("ö", "o").replace("ş", "s").replace("ğ", "g").replace("ç", "c")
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
        df = df[~df["SKU_Kodu"].astype(str).str.contains("SKU Kodu|Konsol Raf|None|nan", case=False, na=True)].reset_index(drop=True)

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
    net_agirlik = np.where(uzunluk > 300, np.random.uniform(45, 140, n_sku),
                  np.where(genislik == 80, np.random.uniform(180, 750, n_sku), np.random.uniform(4, 42, n_sku)))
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
st.markdown(f"""
<div class="hero-banner">
    <div class="hero-title">🏭 NEXUS-AS/RS | Verimli, Yeşil & Sürdürülebilir Karanlık Depo Platformu</div>
    <div class="hero-sub">Operasyonel Verimlilik, Yeşil Lojistik (Enerji & Karbon Minimizasyonu) ve Döngüsel Tesis Dönüşümü Karar Destek Sistemi</div>
    <div>
        <span class="badge">🌱 Yeşil Depo & CO₂ Azaltımı</span>
        <span class="badge">♻️ {senaryo_etiketi}</span>
        <span class="badge-orange">⚡ Çift Amaçlı MILP (Enerji–Zaman)</span>
        <span class="badge-orange">🧊 7 Farklı Global AS/RS Mimarisi</span>
    </div>
</div>
""", unsafe_allow_html=True)

if "sku_df" not in st.session_state:
    st.session_state.sku_df = load_default_data()

df_raw = standardize_columns(st.session_state.sku_df)

# Bauer-Dey >300 cm Out-of-Gauge (OOG) Ayrımı
df_raw["OOG_Durum"] = np.where(df_raw["Uzunluk_cm"] > 300, "Konsol Raf (>300 cm)", "Otomatik Sistem İçi")
df_raw["Tasiyici_Tipi"] = np.where(
    df_raw["Uzunluk_cm"] > 300, "Uzun Yük Konsol (4-Yönlü Sideloader)",
    np.where(df_raw["Net_Agirlik_kg"] > 45, "Euro Palet (120x80)", "KLT / Küp Kasa (60x40)")
)
df_raw["Dara_kg"] = np.where(df_raw["Tasiyici_Tipi"].str.contains("Euro"), 25.0,
                    np.where(df_raw["Tasiyici_Tipi"].str.contains("KLT"), 3.2, 40.0))
df_raw["Brut_Agirlik_kg"] = np.round(df_raw["Net_Agirlik_kg"] + df_raw["Dara_kg"], 1)

# ABC-Pareto Analizi
df_raw = df_raw.sort_values(by="Gunluk_Siparis", ascending=False).reset_index(drop=True)
toplam_sip = max(1, df_raw["Gunluk_Siparis"].sum())
df_raw["Kumulatif_Yuzde"] = (df_raw["Gunluk_Siparis"].cumsum() / toplam_sip) * 100
df_raw["ABC_Sinifi"] = np.where(df_raw["Kumulatif_Yuzde"] <= 80, "A (Hızlı)",
                       np.where(df_raw["Kumulatif_Yuzde"] <= 95, "B (Orta)", "C (Yavaş)"))

# Akıllı Sistem Seçim Kararı (7 Teknoloji Arasından)
agir_palet_orani = (df_raw["Tasiyici_Tipi"].str.contains("Euro")).mean()
klt_orani = (df_raw["Tasiyici_Tipi"].str.contains("KLT")).mean()
oog_sayisi = int((df_raw["OOG_Durum"] == "Konsol Raf (>300 cm)").sum())

if "Otomatik Seç" in mimari_secim:
    if butce_eur < 550000 and tesis_alani_m2 <= 1200:
        aktif_teknoloji = "Dikey Kaldırma Modülü (VLM) & Yatay Karusel"
        secim_gerekcesi = f"[{senaryo_etiketi}] Düşük bütçe ({butce_eur:,.0f} €) ve dar taban alanında ({tesis_alani_m2} m²) dikey hacmi maksimum kullanan VLM kule sistemi seçildi."
    elif butce_eur < 900000:
        aktif_teknoloji = "VNA Dar Koridor + Mekikli Raf (Yarı Otomatik)"
        secim_gerekcesi = f"[{senaryo_etiketi}] Girilen {butce_eur:,.0f} € bütçe sınırı altında maksimum palet yoğunluğu için Radio Shuttle + VNA Dar Koridor forklift mimarisi seçildi."
    elif is_brownfield and tavan_yuksekligi_m <= 10 and klt_orani >= 0.45:
        aktif_teknoloji = "Goods-to-Person AMR / Kiva Mobil Raf Sistemi"
        secim_gerekcesi = f"[{senaryo_etiketi}] Alçak tavanlı ({tavan_yuksekligi_m}m) mevcut depo dönüşümünde zemin ankrajı gerektirmeyen esnek AMR mobil raf sistemi seçildi."
    elif klt_orani > 0.65 and tavan_yuksekligi_m <= 13:
        aktif_teknoloji = "Kübik Depolama Sistemi (AutoStore / Cube AS/RS)"
        secim_gerekcesi = f"[{senaryo_etiketi}] Ürünlerin %{klt_orani*100:.0f}'i KLT kutu formunda olduğu için koridorsuz yüksek yoğunluklu Kübik AS/RS seçildi."
    elif klt_orani > 0.55 and tavan_yuksekligi_m > 13:
        aktif_teknoloji = "Miniload AS/RS (Yüksek Hızlı Kutu & KLT Vinci)"
        secim_gerekcesi = f"[{senaryo_etiketi}] Yüksek tavan ({tavan_yuksekligi_m}m) ve kut
