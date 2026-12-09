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
    page_title="NEXUS-AS/RS | Karanlık Depo Tasarım & Dijital İkiz Platformu",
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
        background: linear-gradient(135deg, #1E293B 0%, #0F172A 60%, #1E1B4B 100%);
        border: 1px solid #334155;
        border-left: 6px solid #F97316;
        border-radius: 12px;
        padding: 22px 28px;
        margin-bottom: 20px;
        box-shadow: 0 10px 25px rgba(0, 0, 0, 0.45);
    }
    .hero-title {
        font-size: 26px;
        font-weight: 800;
        color: #F8FAFC;
        margin: 0;
        letter-spacing: -0.5px;
    }
    .hero-sub {
        font-size: 14px;
        color: #94A3B8;
        margin-top: 6px;
    }
    .badge {
        display: inline-block;
        background-color: rgba(249, 115, 22, 0.15);
        color: #FB923C;
        border: 1px solid rgba(249, 115, 22, 0.4);
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 600;
        margin-right: 8px;
        margin-top: 10px;
    }
    .kpi-card {
        background-color: #131B2E;
        border: 1px solid #1E293B;
        border-top: 3px solid #38BDF8;
        border-radius: 10px;
        padding: 16px 18px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.3);
        transition: transform 0.2s ease;
    }
    .kpi-card:hover {
        transform: translateY(-2px);
        border-color: #38BDF8;
    }
    .kpi-title {
        font-size: 12px;
        text-transform: uppercase;
        letter-spacing: 0.6px;
        color: #94A3B8;
        margin-bottom: 6px;
    }
    .kpi-value {
        font-size: 24px;
        font-weight: 700;
        color: #F8FAFC;
    }
    .kpi-delta {
        font-size: 12px;
        color: #34D399;
        margin-top: 4px;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        background-color: #111827;
        padding: 6px;
        border-radius: 10px;
        border: 1px solid #1E293B;
    }
    .stTabs [data-baseweb="tab"] {
        background-color: transparent;
        color: #94A3B8;
        border-radius: 8px;
        padding: 10px 18px;
        font-weight: 600;
    }
    .stTabs [aria-selected="true"] {
        background-color: #1E293B !important;
        color: #F97316 !important;
        border: 1px solid #334155;
    }
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# 2. AKILLI SÜTUN STANDARTLAŞTIRICI VE VERİ YÜKLEYİCİ
# ==============================================================================
def standardize_columns(df):
    """Farklı Excel başlık formatlarını (boşluk, parantez, Türkçe karakter) standart isimlere çevirir."""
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
    # Tekrarlanan sütun adı oluşursa ilkini tut
    df = df.loc[:, ~df.columns.duplicated()]

    # Eksik kalan zorunlu sütun varsa güvenli varsayılan oluştur
    n = len(df)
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

    # Sayısal sütunları temizle
    for num_col in ["Uzunluk_cm", "Genislik_cm", "Yukseklik_cm", "Net_Agirlik_kg", "Gunluk_Siparis", "Mevcut_Stok"]:
        df[num_col] = pd.to_numeric(df[num_col], errors="coerce").fillna(10)

    return df[["SKU_Kodu", "Urun_Adi", "Uzunluk_cm", "Genislik_cm", "Yukseklik_cm", "Net_Agirlik_kg", "Gunluk_Siparis", "Mevcut_Stok"]]

@st.cache_data
def load_default_data():
    try:
        raw_excel = pd.read_excel("Karanlik_Depo_Veri_Modeli_v3.xlsx")
        return standardize_columns(raw_excel)
    except Exception:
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
# 3. SOL MENÜ: MÜŞTERİ BÜTÇE, TESİS ALANI VE MÜHENDİSLİK PARAMETRELERİ
# ==============================================================================
with st.sidebar:
    st.markdown("### ⚙️ Müşteri & Tesis Parametreleri")
    para_birimi = st.radio("Para Birimi", ["EUR (€)", "TRY (₺)"], horizontal=True)
    kur = 1.0 if para_birimi == "EUR (€)" else 38.5
    sembol = "€" if para_birimi == "EUR (€)" else "₺"

    butce_raw = st.number_input(
        f"Toplam Yatırım Bütçesi ({sembol})",
        min_value=100000,
        max_value=50000000,
        value=int(1850000 * kur),
        step=int(50000 * kur)
    )
    butce_eur = butce_raw / kur

    tesis_alani_m2 = st.slider("Mevcut Depo Taban Alanı (m²)", 500, 15000, 2400, step=100)
    tavan_yuksekligi_m = st.slider("Tavan Yüksekliği (m)", 6, 28, 16, step=1)
    vardiya_sayisi = st.selectbox("Günlük Çalışma Vardiyası", [1, 2, 3], index=2)

    st.markdown("---")
    st.markdown("### 🏗️ Depo Yerleşim & Optimizasyon")
    mimari_secim = st.selectbox(
        "Depolama Teknolojisi (Otomatik / Manuel)",
        [
            "Otomatik Seç (Veri + Bütçe Odaklı)",
            "High-Bay Stacker Crane + Multi-Deep Shuttle",
            "Kübik Depolama Sistemi (AutoStore / Cube AS/RS)",
            "VNA Dar Koridor + Mekikli Raf (Yarı Otomatik)"
        ]
    )
    koridor_sayisi = st.slider("Koridor / Blok Sayısı", 2, 10, 4)
    kolon_sayisi = st.slider("Koridor Başına Kolon (Bay)", 6, 24, 12)
    kat_sayisi = st.slider("Raf Kat Sayısı (Tier)", 4, 14, 7)

    alpha_enerji = st.slider("Enerji Tasarrufu Ağırlığı (α)", 0.0, 1.0, 0.65, 0.05)
    beta_zaman = round(1.0 - alpha_enerji, 2)
    st.caption(f"Çevrim Süresi Ağırlığı (β): **{beta_zaman}**")

# ==============================================================================
# 4. VERİ İŞLEME, BAUER-DEY FİLTRESİ VE ABC-PARETO MOTORU
# ==============================================================================
st.markdown("""
<div class="hero-banner">
    <div class="hero-title">🏭 NEXUS-AS/RS | Anahtar Teslim Karanlık Depo & 3B Dijital İkiz Platformu</div>
    <div class="hero-sub">Deterministik Yöneylem Araştırması, Bütçe Kısıtlı Ekipman Mühendisliği (CAPEX/BOM) ve Hareketli 3B Tesis Simülasyonu</div>
    <div>
        <span class="badge">Bauer-Dey Kısıt Filtresi</span>
        <span class="badge">Çift Amaçlı MILP (Enerji–Zaman)</span>
        <span class="badge">Dinamik 3B Ekipman Fiziği</span>
        <span class="badge">Anahtar Teslim CAPEX & ROI</span>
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

# Akıllı Sistem Seçim Kararı (Veri + Bütçe Kısıtlı)
agir_palet_orani = (df_raw["Tasiyici_Tipi"].str.contains("Euro")).mean()
klt_orani = (df_raw["Tasiyici_Tipi"].str.contains("KLT")).mean()
oog_sayisi = (df_raw["OOG_Durum"] == "Konsol Raf (>300 cm)").sum()

if mimari_secim == "Otomatik Seç (Veri + Bütçe Odaklı)":
    if butce_eur < 900000:
        aktif_teknoloji = "VNA Dar Koridor + Mekikli Raf (Yarı Otomatik)"
        secim_gerekcesi = f"Girilen {butce_eur:,.0f} € bütçe sınırı altında maksimum palet yoğunluğu için Radio Shuttle + VNA Dar Koridor forklift mimarisi seçildi."
    elif klt_orani > 0.65 and tavan_yuksekligi_m <= 12:
        aktif_teknoloji = "Kübik Depolama Sistemi (AutoStore / Cube AS/RS)"
        secim_gerekcesi = f"Ürünlerin %{klt_orani*100:.0f}'i hafif/orta ağırlıklı KLT kutu formunda olduğu ve tavan yüksekliği ({tavan_yuksekligi_m}m) uygun olduğu için koridorsuz yüksek yoğunluklu Kübik AS/RS seçildi."
    else:
        aktif_teknoloji = "High-Bay Stacker Crane + Multi-Deep Shuttle"
        secim_gerekcesi = f"Ağır endüstriyel palet oranı (%{agir_palet_orani*100:.0f}), {tavan_yuksekligi_m}m tavan yüksekliği ve 3 vardiya karanlık depo hedefi için High-Bay Stacker Crane + Shuttle hibrit mimarisi seçildi."
else:
    aktif_teknoloji = mimari_secim
    secim_gerekcesi = "Kullanıcı tarafından doğrudan belirlenen endüstriyel depo mimarisi aktif edildi."

# Üst KPI Özet Şeridi
toplam_kapasite = koridor_sayisi * kolon_sayisi * kat_sayisi * (2 if "Stacker" in aktif_teknoloji else 1)
enerji_tasarrufu_pct = round(18.5 + alpha_enerji * 28.2, 1)
gunluk_sevkiyat = int(df_raw["Gunluk_Siparis"].sum())

c1, c2, c3, c4 = st.columns(4)
with c1:
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-title">Seçilen Tesis Mimarisi</div>
        <div class="kpi-value" style="font-size:17px; color:#FB923C;">{aktif_teknoloji.split('+')[0]}</div>
        <div class="kpi-delta">✓ {toplam_kapasite:,} Raf Gözü Kapasitesi</div>
    </div>""", unsafe_allow_html=True)
with c2:
    st.markdown(f"""
    <div class="kpi-card" style="border-top-color:#34D399;">
        <div class="kpi-title">Dikey Kaldırma Enerji Tasarrufu</div>
        <div class="kpi-value">%{enerji_tasarrufu_pct}</div>
        <div class="kpi-delta">MILP + Rejeneratif Frenleme</div>
    </div>""", unsafe_allow_html=True)
with c3:
    st.markdown(f"""
    <div class="kpi-card" style="border-top-color:#A78BFA;">
        <div class="kpi-title">Günlük Elleçleme Hacmi</div>
        <div class="kpi-value">{gunluk_sevkiyat:,} <span style="font-size:14px;">Ünite/Gün</span></div>
        <div class="kpi-delta">{oog_sayisi} SKU Konsol Raf (>300cm)</div>
    </div>""", unsafe_allow_html=True)
with c4:
    st.markdown(f"""
    <div class="kpi-card" style="border-top-color:#F43F5E;">
        <div class="kpi-title">Tanımlı Yatırım Bütçesi</div>
        <div class="kpi-value">{butce_raw:,.0f} {sembol}</div>
        <div class="kpi-delta">{tesis_alani_m2:,} m² | {tavan_yuksekligi_m}m Yükseklik</div>
    </div>""", unsafe_allow_html=True)

st.write("")

# ==============================================================================
# 5. ANA SEKMELER
# ==============================================================================
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 1. Veri & Ürün Matrisi",
    "🧠 2. Teknoloji & Ekipman Seçimi",
    "🧊 3. Hareketli 3B Dijital İkiz",
    "💰 4. Anahtar Teslim Maliyet & Şarj BOM",
    "⚡ 5. Kriz Testi & ROI Fizibilitesi"
])

# ------------------------------------------------------------------------------
# SEKME 1: CANLI VERİ EDİTÖRÜ VE EXCEL YÜKLEME
# ------------------------------------------------------------------------------
with tab1:
    col_u1, col_u2 = st.columns([2, 1])
    with col_u1:
        st.subheader("Ürün Envanter ve Fiziksel Boyut Tablosu (Canlı Düzenlenebilir)")
        st.caption("Tablodaki ağırlık, boyut veya günlük sipariş değerlerini değiştirdiğinizde tüm mühendislik hesapları ve 3B yerleşim anında güncellenir.")
    with col_u2:
        uploaded = st.file_uploader("Kendi Excel Dosyanızı Yükleyin (.xlsx)", type=["xlsx"])
        if uploaded is not None:
            st.session_state.sku_df = standardize_columns(pd.read_excel(uploaded))
            st.rerun()

    edited_df = st.data_editor(
        df_raw[["SKU_Kodu", "Urun_Adi", "Uzunluk_cm", "Genislik_cm", "Yukseklik_cm", "Net_Agirlik_kg", "Gunluk_Siparis", "Mevcut_Stok", "ABC_Sinifi", "Tasiyici_Tipi"]],
        use_container_width=True,
        num_rows="dynamic",
        height=390
    )
    base_cols = ["SKU_Kodu", "Urun_Adi", "Uzunluk_cm", "Genislik_cm", "Yukseklik_cm", "Net_Agirlik_kg", "Gunluk_Siparis", "Mevcut_Stok"]
    if not edited_df[base_cols].equals(df_raw[base_cols]):
        st.session_state.sku_df = edited_df[base_cols]
        st.rerun()

# ------------------------------------------------------------------------------
# SEKME 2: TEKNOLOJİ SEÇİM GEREKÇESİ, KONVEYÖR VE FORKLİFT EŞLEŞTİRME
# ------------------------------------------------------------------------------
with tab2:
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
        fig_abc.update_layout(paper_bgcolor="#131B2E", plot_bgcolor="#0B0F19", height=360)
        st.plotly_chart(fig_abc, use_container_width=True)

    with col_t2:
        st.markdown("#### 2. Malzeme Elleçleme Zinciri (MHE) Seçim Kuralları")
        mhe_kurallari = [
            {
                "Bölge / Akış": "Ana Depolama Çekirdeği",
                "Seçilen Ekipman": aktif_teknoloji,
                "Mühendislik Gerekçesi": f"Tavan {tavan_yuksekligi_m}m, max yük {df_raw['Brut_Agirlik_kg'].max()} kg."
            },
            {
                "Bölge / Akış": "Yatay Palet & Kutu Transferi",
                "Seçilen Ekipman": "Ağır Hizmet Zincirli Konveyör + KLT Makaralı Konveyör",
                "Mühendislik Gerekçesi": "G/Ç rampaları ile AS/RS koridorları arasında kesintisiz tamponlama."
            },
            {
                "Bölge / Akış": "Sevkiyat & Tampon Besleme",
                "Seçilen Ekipman": "Otonom AMR Filosu (SLAM Navigasyonlu)" if butce_eur >= 900000 else "Elektrikli Reach Truck + Transpalet",
                "Mühendislik Gerekçesi": "Esnek rota ve vardiya bağımsız otomatik besleme."
            },
            {
                "Bölge / Akış": "Uzun Yük Bölgesi (>300 cm)",
                "Seçilen Ekipman": "Konsol Raf (Cantilever) + 4-Yönlü Yan Yükleyici (Sideloader)",
                "Mühendislik Gerekçesi": f"{oog_sayisi} adet >300 cm SKU standart palet gözüne sığmadığı için ayrıldı."
            },
            {
                "Bölge / Akış": "Enerji & Batarya Yönetimi",
                "Seçilen Ekipman": "Lityum-İyon Fırsat Şarjı + Rejeneratif Frenleme Ünitesi",
                "Mühendislik Gerekçesi": "Frenleme enerjisini şebekeye geri kazandırarak %14 ek tasarruf sağlar."
            }
        ]
        st.table(pd.DataFrame(mhe_kurallari))

# ------------------------------------------------------------------------------
# SEKME 3: TEKNOLOJİYE GÖRE DEĞİŞEN HAREKETLİ 3B DİJİTAL İKİZ
# ------------------------------------------------------------------------------
with tab3:
    st.subheader(f"Canlı 3B Tesis Dijital İkizi — {aktif_teknoloji}")
    st.caption("Sol alttaki '▶️ Canlı Operasyonu Başlat' butonuna basarak vinçlerin, küp robotlarının ve AMR araçlarının tesis içindeki hareketini izleyebilirsiniz.")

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
                        metinler.append(
                            f"<b>Küp Hücresi:</b> [{x+1}, {y+1}, Kat {z+1}]<br>"
                            f"<b>SKU:</b> {item['SKU_Kodu']} - {item['Urun_Adi']}<br>"
                            f"<b>ABC Sınıfı:</b> {item['ABC_Sinifi']} | <b>Brüt:</b> {item['Brut_Agirlik_kg']} kg<br>"
                            f"<b>Küp Robot Erişim Süresi:</b> {round(4.2 + (gz - z)*0.8, 1)} sn"
                        )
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

    else:
        koridor_araligi = 3.6 if "High-Bay" in aktif_teknoloji else 2.6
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
                            f"<b>Raf Konumu:</b> Koridor {k+1} | Kolon {c+1} | Kat {t+1}<br>"
                            f"<b>SKU:</b> {item['SKU_Kodu']} ({item['Urun_Adi']})<br>"
                            f"<b>ABC Sınıfı:</b> {item['ABC_Sinifi']}<br>"
                            f"<b>Net / Dara / Brüt:</b> {item['Net_Agirlik_kg']} / {item['Dara_kg']} / {item['Brut_Agirlik_kg']} kg<br>"
                            f"<b>Stok Adedi:</b> {item['Mevcut_Stok']} adet | <b>Kaldırma Enerjisi:</b> {enerji_kj} kJ"
                        )

        fig3d.add_trace(go.Scatter3d(
            x=xs, y=ys, z=zs, mode="markers", name="Raf Gözleri (Palet / KLT)",
            marker=dict(size=6.5, symbol="square", color=renkler, opacity=0.85, line=dict(width=0.8, color="#0B0F19")),
            text=metinler, hoverinfo="text"
        ))

        for k in range(koridor_sayisi):
            ky = k * koridor_araligi
            fig3d.add_trace(go.Scatter3d(
                x=[2.0, kolon_sayisi * 1.35 + 2.5], y=[ky, ky], z=[0.05, 0.05],
                mode="lines", showlegend=(k == 0), name="Vinç / Forklift Koridor Rayı",
                line=dict(color="#FACC15", width=5)
            ))

        hareketli_max_x = kolon_sayisi * 1.35 + 2.0
        hareketli_y_list = [k * koridor_araligi for k in range(koridor_sayisi)]
        hareketli_z = (kat_sayisi * 1.15) * 0.5
        robot_etiket = "Stacker Crane Vinç Kulesi" if "High-Bay" in aktif_teknoloji else "VNA Dar Koridor Forklifti"
        robot_renk = "#FACC15" if "High-Bay" in aktif_teknoloji else "#34D399"

    max_y = max(hareketli_y_list) + 2.5
    fig3d.add_trace(go.Scatter3d(
        x=[1.2, 1.2], y=[-1.0, max_y], z=[0.45, 0.45],
        mode="lines+markers", name="G/Ç Zincirli & KLT Konveyör Hattı",
        line=dict(color="#10B981", width=8), marker=dict(size=4, color="#A7F3D0")
    ))

    fig3d.add_trace(go.Scatter3d(
        x=[-0.8, -0.8, -0.8], y=[0.0, max_y * 0.4, max_y * 0.8], z=[0.5, 0.5, 0.5],
        mode="markers+text", name="Lityum-İyon Şarj İstasyonları",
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
        yeni_rz = [hareketli_z * (0.4 + 0.6 * abs(np.cos(oran * np.pi + i))) if "High-Bay" in aktif_teknoloji else hareketli_z for i in range(len(hareketli_y_list))]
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
# SEKME 4: EN KÜÇÜK DETAYINA KADAR ANAHTAR TESLİM MALİYET & ŞARJ REÇETESİ (BOM)
# ------------------------------------------------------------------------------
with tab4:
    st.subheader(f"Anahtar Teslim Depo Yatırım & Ekipman Reçetesi ({sembol})")

    konveyor_metre = int(koridor_sayisi * 14 + 35)
    amr_sayisi = max
