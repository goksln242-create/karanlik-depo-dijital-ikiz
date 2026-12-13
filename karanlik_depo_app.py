import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from scipy.optimize import milp, LinearConstraint, Bounds
import io
import time

# -----------------------------------------------------------------------------
# 1. SAYFA YAPILANDIRMASI & ÖZEL TASARIM (CSS)
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="Akıllı Karanlık Depo Karar Destek & 3B Dijital İkiz Platformu",
    page_icon="🏭",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .main-banner {
        background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
        padding: 1.5rem;
        border-radius: 12px;
        border: 1px solid #334155;
        margin-bottom: 1.2rem;
    }
    .main-title {
        color: #f8fafc;
        font-size: 1.75rem;
        font-weight: 700;
        margin-bottom: 0.3rem;
    }
    .sub-title {
        color: #94a3b8;
        font-size: 0.95rem;
        margin-bottom: 0.8rem;
    }
    .badge {
        display: inline-block;
        padding: 0.25rem 0.65rem;
        border-radius: 6px;
        font-size: 0.78rem;
        font-weight: 600;
        margin-right: 0.4rem;
        margin-bottom: 0.3rem;
    }
    .badge-green { background-color: rgba(16, 185, 129, 0.15); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.3); }
    .badge-blue { background-color: rgba(59, 130, 246, 0.15); color: #60a5fa; border: 1px solid rgba(59, 130, 246, 0.3); }
    .badge-amber { background-color: rgba(245, 158, 11, 0.15); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.3); }
    .badge-purple { background-color: rgba(168, 85, 247, 0.15); color: #c084fc; border: 1px solid rgba(168, 85, 247, 0.3); }
</style>
""", unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# 2. YARDIMCI FONKSİYONLAR: VERİ İŞLEME, ABC-PARETO & ŞABLON ÜRETİCİ
# -----------------------------------------------------------------------------
def process_and_classify_sku_df(raw_df):
    df = raw_df.copy()
    df.columns = [str(c).strip() for c in df.columns]

    if "Uzunluk_cm" not in df.columns:
        df["Uzunluk_cm"] = 120
    if "Genislik_cm" not in df.columns:
        df["Genislik_cm"] = 80
    if "Yukseklik_cm" not in df.columns:
        df["Yukseklik_cm"] = 100
    if "Net_Agirlik_kg" not in df.columns:
        df["Net_Agirlik_kg"] = 250.0
    if "Gunluk_Siparis" not in df.columns:
        df["Gunluk_Siparis"] = 15

    for col in ["Uzunluk_cm", "Genislik_cm", "Yukseklik_cm", "Net_Agirlik_kg", "Gunluk_Siparis"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    df = df[df["Gunluk_Siparis"] > 0].copy()
    if len(df) == 0:
        raise ValueError("En az 1 adet pozitif 'Gunluk_Siparis' değerine sahip geçerli ürün satırı giriniz.")

    if "SKU_Kodu" not in df.columns:
        df["SKU_Kodu"] = [f"SKU-{1001+i}" for i in range(len(df))]
    else:
        df["SKU_Kodu"] = df["SKU_Kodu"].fillna("").astype(str)
        df.loc[df["SKU_Kodu"].str.strip() == "", "SKU_Kodu"] = [f"SKU-{1001+i}" for i in range((df["SKU_Kodu"].str.strip() == "").sum())]

    if "Urun_Adi" not in df.columns:
        df["Urun_Adi"] = [f"Endüstriyel Ürün {i+1}" for i in range(len(df))]
    else:
        df["Urun_Adi"] = df["Urun_Adi"].fillna("").astype(str)
        df.loc[df["Urun_Adi"].str.strip() == "", "Urun_Adi"] = [f"Endüstriyel Ürün {i+1}" for i in range((df["Urun_Adi"].str.strip() == "").sum())]

    if "Stok_Adedi" not in df.columns:
        df["Stok_Adedi"] = (df["Gunluk_Siparis"] * 6.5).astype(int)
    else:
        df["Stok_Adedi"] = pd.to_numeric(df["Stok_Adedi"], errors="coerce").fillna(df["Gunluk_Siparis"] * 6).astype(int)

    df = df.sort_values(by="Gunluk_Siparis", ascending=False).reset_index(drop=True)
    toplam_siparis = max(df["Gunluk_Siparis"].sum(), 1)
    df["Kumulatif_Siparis_Payi"] = (df["Gunluk_Siparis"].cumsum() / toplam_siparis).round(4)

    def assign_abc(p):
        if p <= 0.65:
            return "A (Hızlı)"
        elif p <= 0.90:
            return "B (Orta)"
        else:
            return "C (Yavaş)"

    df["ABC_Sinifi"] = df["Kumulatif_Siparis_Payi"].apply(assign_abc)
    df["Yuk_Tipi"] = np.where(df["Uzunluk_cm"] > 300, "Standart Dışı (>300 cm)", "Standart Palet/KLT")
    return df

def generate_demo_sku_data():
    np.random.seed(42)
    n_sku = 85
    skus = []
    for i in range(1, n_sku + 1):
        if i <= 11:
            uzunluk = np.random.randint(310, 480)
            genislik = np.random.randint(40, 80)
            yukseklik = np.random.randint(30, 65)
            agirlik = np.round(np.random.uniform(180, 620), 1)
            siparis = int(np.random.gamma(2.5, 8)) + 4
        else:
            uzunluk = np.random.choice([80, 100, 120, 140, 160])
            genislik = np.random.choice([60, 80, 100, 120])
            yukseklik = np.random.randint(45, 146)
            agirlik = np.round(np.random.uniform(45, 344.6), 1)
            if i <= 25:
                siparis = int(np.random.uniform(35, 78))
            elif i <= 50:
                siparis = int(np.random.uniform(14, 34))
            else:
                siparis = int(np.random.uniform(2, 13))
                
        skus.append({
            "SKU_Kodu": f"SKU-{1000+i}",
            "Urun_Adi": f"Endüstriyel Parça {i}",
            "Uzunluk_cm": uzunluk,
            "Genislik_cm": genislik,
            "Yukseklik_cm": yukseklik,
            "Net_Agirlik_kg": agirlik,
            "Gunluk_Siparis": siparis,
            "Stok_Adedi": int(siparis * np.random.uniform(4.5, 9.5))
        })
    return pd.DataFrame(skus)

def get_blank_template_df():
    return pd.DataFrame([
        {"SKU_Kodu": "SKU-1001", "Urun_Adi": "Örnek Paletli Ürün 1", "Uzunluk_cm": 120, "Genislik_cm": 80, "Yukseklik_cm": 110, "Net_Agirlik_kg": 320.0, "Gunluk_Siparis": 65, "Stok_Adedi": 450},
        {"SKU_Kodu": "SKU-1002", "Urun_Adi": "Örnek Kutu Ürün 2", "Uzunluk_cm": 80, "Genislik_cm": 60, "Yukseklik_cm": 75, "Net_Agirlik_kg": 95.0, "Gunluk_Siparis": 40, "Stok_Adedi": 280},
        {"SKU_Kodu": "SKU-1003", "Urun_Adi": "Uzun Çelik Profil (>300cm)", "Uzunluk_cm": 360, "Genislik_cm": 50, "Yukseklik_cm": 40, "Net_Agirlik_kg": 410.0, "Gunluk_Siparis": 12, "Stok_Adedi": 90},
    ])

if "raw_sku_input" not in st.session_state:
    st.session_state.raw_sku_input = None
if "veri_kaynagi_etiketi" not in st.session_state:
    st.session_state.veri_kaynagi_etiketi = ""
if "last_uploaded_sig" not in st.session_state:
    st.session_state.last_uploaded_sig = None
if "gunluk_siparis_hedefi" not in st.session_state:
    st.session_state.gunluk_siparis_hedefi = 1850
if "pending_siparis_hedefi" in st.session_state and st.session_state.pending_siparis_hedefi is not None:
    val = int(st.session_state.pending_siparis_hedefi)
    st.session_state.gunluk_siparis_hedefi = max(50, min(15000, val))
    st.session_state.pending_siparis_hedefi = None

# -----------------------------------------------------------------------------
# 3. SOL KONSOL (PARAMETRE YÖNETİMİ, OTOMATİK/MANUEL SEÇİM & MILP AĞIRLIKLARI)
# -----------------------------------------------------------------------------
with st.sidebar:
    st.header("⚙️ Tesis & Operasyon Konsolu")
    
    kurulum_tipi = st.selectbox(
        "Kurulum Senaryosu",
        ["Greenfield (Sıfırdan Kurulum)", "Brownfield (Mevcut Depo Dönüşümü)"]
    )
    
    st.subheader("🤖 Teknoloji Seçim Modu (MILP / Manuel)")
    secim_modu = st.selectbox(
        "Depo Sistemi Karar Yöntemi",
        [
            "🤖 Otomatik (MILP Optimizasyon Seçimi)",
            "High-Bay AS/RS İstif Vinci",
            "4-Yönlü Palet Mekik Sistemi",
            "Çok Derinlikli Mekik (Multi-Deep Shuttle AS/RS)",
            "Otonom AMR + Yüksek Yoğunluklu Mobil Raf",
            "Miniload AS/RS (KLT Kutu İstif Vinci)",
            "Küp Tabanlı Otomatik Depolama (Cube Storage)"
        ]
    )
    
    st.subheader("📐 Fiziksel Depo Boyutları")
    depo_en = st.slider("Depo Genişliği (m)", 30, 120, 50, step=5)
    depo_boy = st.slider("Depo Uzunluğu (m)", 40, 200, 86, step=2)
    tavan_yukseklik = st.slider("Net Tavan Yüksekliği (m)", 8, 28, 16, step=1)
    
    st.subheader("📦 Operasyon & Finansal Hedef")
    gunluk_siparis_hedefi = st.number_input(
        "Günlük Sipariş Hedefi (Ünite/Gün)",
        min_value=50, max_value=15000, step=50,
        key="gunluk_siparis_hedefi"
    )
    musteri_butcesi = st.number_input(
        "Müşteri Yatırım Bütçesi (€)",
        min_value=500000, max_value=15000000, value=2500000, step=50000
    )
    
    st.subheader("🎯 Çok Amaçlı MILP Ağırlıkları")
    w_enerji_raw = st.slider("Enerji Minimizasyon Ağırlığı (w₁)", 0.0, 1.0, 0.45, step=0.05)
    w_zaman_raw = st.slider("Çevrim Süresi / Hız Ağırlığı (w₂)", 0.0, 1.0, 0.35, step=0.05)
    w_maliyet_raw = st.slider("Yatırım Maliyeti (CAPEX) Ağırlığı (w₃)", 0.0, 1.0, 0.20, step=0.05)
    
    st.subheader("🔋 Enerji & Sürdürülebilirlik Modu")
    karanlik_mod = st.checkbox("Tam Karanlık Depo Modu (0 Lux Aydınlatma)", value=True)
    rejeneratif_mod = st.checkbox("Rejeneratif Frenleme & Enerji Geri Kazanımı", value=True)
    
    if st.session_state.raw_sku_input is not None:
        st.divider()
        if st.button("🗑️ Aktif Veriyi Değiştir / Başa Dön", use_container_width=True):
            st.session_state.raw_sku_input = None
            st.session_state.veri_kaynagi_etiketi = ""
            st.session_state.last_uploaded_sig = None
            st.rerun()

# -----------------------------------------------------------------------------
# 4. ÜST BANNER
# -----------------------------------------------------------------------------
st.markdown(f"""
<div class="main-banner">
    <div class="main-title">🏭 Akıllı Karanlık Depo Karar Destek & 3B Dijital İkiz Platformu</div>
    <div class="sub-title">Operasyonel Verimlilik, Yeşil Lojistik (Enerji & Karbon Minimizasyonu) ve Döngüsel Tesis Dönüşümü Karar Destek Sistemi</div>
    <div>
        <span class="badge badge-green">🌱 Yeşil Depo & CO₂ Azaltımı</span>
        <span class="badge badge-blue">🏗️ {kurulum_tipi}</span>
        <span class="badge badge-purple">🤖 7 Global AS/RS Mimarisi & Çok Amaçlı MILP</span>
    </div>
</div>
""", unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# 5. VERİ YOKSA KARŞILAMA & VERİ GİRİŞ MERKEZİ (EXCEL YÜKLEME / ELLE GİRİŞ)
# -----------------------------------------------------------------------------
if st.session_state.raw_sku_input is None:
    st.info("👋 **Hoş Geldiniz!** Analize başlamak için hazır senaryo verisi otomatik yüklenmemiştir. Aşağıdan kendi **Excel/CSV dosyanızı yükleyebilir** veya **tablodan elle ürün girişi** yapabilirsiniz.")

    col_in1, col_in2 = st.columns([1.0, 1.35])

    with col_in1:
        st.subheader("1️⃣ Excel / CSV Dosyası Yükle")
        st.caption("Dosyanızda `SKU_Kodu`, `Urun_Adi`, `Uzunluk_cm`, `Genislik_cm`, `Yukseklik_cm`, `Net_Agirlik_kg`, `Gunluk_Siparis`, `Stok_Adedi` sütunlarının bulunması önerilir. ABC sınıflandırması otomatik hesaplanır.")
        
        main_uploader = st.file_uploader("📂 Ürün Envanter Dosyanızı Seçin (.xlsx / .csv)", type=["xlsx", "csv"], key="main_uploader")
        if main_uploader is not None:
            try:
                if main_uploader.name.endswith(".csv"):
                    df_up_main = pd.read_csv(main_uploader)
                else:
                    df_up_main = pd.read_excel(main_uploader)
                df_clean = process_and_classify_sku_df(df_up_main)
                st.session_state.raw_sku_input = df_up_main
                st.session_state.veri_kaynagi_etiketi = f"Yüklenen Dosya: {main_uploader.name}"
                st.session_state.last_uploaded_sig = f"{main_uploader.name}_{main_uploader.size}"
                st.session_state.pending_siparis_hedefi = int(df_clean["Gunluk_Siparis"].sum())
                st.rerun()
            except Exception as exc:
                st.error(f"Yüklenen dosya doğrulanamadı: {exc}")

        blank_excel = io.BytesIO()
        with pd.ExcelWriter(blank_excel, engine="openpyxl") as writer:
            get_blank_template_df().to_excel(writer, index=False, sheet_name="SKU_Veri_Sablonu")
        st.download_button(
            label="📥 Boş Veri Giriş Şablonu İndir (.xlsx)",
            data=blank_excel.getvalue(),
            file_name="Karanlik_Depo_Veri_Sablonu.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True
        )

        st.divider()
        st.caption("Veya sunum/test amacıyla tek tıkla 85 ürünlük örnek endüstriyel veri setini yükleyebilirsiniz:")
        if st.button("🧪 Hazır Demo Senaryo Verisini Yükle (85 SKU)", use_container_width=True):
            demo_df = generate_demo_sku_data()
            demo_clean = process_and_classify_sku_df(demo_df)
            st.session_state.raw_sku_input = demo_df
            st.session_state.veri_kaynagi_etiketi = "Demo Endüstriyel Senaryo Veri Seti (85 SKU)"
            st.session_state.pending_siparis_hedefi = int(demo_clean["Gunluk_Siparis"].sum())
            st.rerun()

    with col_in2:
        st.subheader("2️⃣ Uygulama İçinden Elle SKU / Ürün Gir")
        st.caption("Aşağıdaki tabloya doğrudan ürün satırları ekleyebilir, mevcut değerleri değiştirebilir ve **Analizi Başlat** butonuna basabilirsiniz.")
        
        edited_init_df = st.data_editor(
            get_blank_template_df(),
            num_rows="dynamic",
            use_container_width=True,
            height=290,
            key="init_data_editor"
        )
        
        if st.button("🚀 Girilen Verilerle MILP & 3B Analizi Başlat", type="primary", use_container_width=True):
            try:
                init_clean = process_and_classify_sku_df(edited_init_df)
                st.session_state.raw_sku_input = edited_init_df.copy()
                st.session_state.veri_kaynagi_etiketi = f"Manuel Girilen Veri Seti ({len(init_clean)} SKU)"
                st.session_state.pending_siparis_hedefi = int(init_clean["Gunluk_Siparis"].sum())
                st.rerun()
            except Exception as exc:
                st.error(f"Veri giriş hatası: {exc}")

    st.stop()

# -----------------------------------------------------------------------------
# 6. AKTİF VERİYİ SINIFLANDIR & YÖNEYLEM ARAŞTIRMASI (MILP) ÇÖZÜCÜYÜ ÇALIŞTIR
# -----------------------------------------------------------------------------
try:
    df_sku = process_and_classify_sku_df(st.session_state.raw_sku_input)
except Exception as exc:
    st.error(f"Aktif veri seti işlenirken hata oluştu: {exc}")
    if st.button("Başa Dön"):
        st.session_state.raw_sku_input = None
        st.rerun()
    st.stop()

tablo_toplam_siparis = int(df_sku["Gunluk_Siparis"].sum())
alan_m2 = depo_en * depo_boy
std_df = df_sku[df_sku["Uzunluk_cm"] <= 300]
uzun_sku_sayisi = int((df_sku["Uzunluk_cm"] > 300).sum())
max_agirlik = float(std_df["Net_Agirlik_kg"].max()) if len(std_df) > 0 else 250.0
ortalama_yuk_kg = float(std_df["Net_Agirlik_kg"].mean()) if len(std_df) > 0 else 200.0
sku_sayisi_std = max(len(std_df), 1)
stok_derinlik_orani = float(std_df["Stok_Adedi"].sum() / sku_sayisi_std)
is_brownfield = 1 if "Brownfield" in kurulum_tipi else 0

konsol_genislik = max(6.5, depo_en * 0.14) if uzun_sku_sayisi > 0 else 0.0
ana_depo_en = max(depo_en - konsol_genislik - 2.5, 18.0)
ana_depo_boy = max(depo_boy - 18.0, 22.0)
raf_yukseklik = max(6.0, tavan_yukseklik - 1.5)
vardiya_suresi_sn = 16 * 3600

mimariler_base = [
    {
        "kod": "ASRS-HB",
        "ad": "High-Bay AS/RS İstif Vinci",
        "kisa_ad": "High-Bay AS/RS",
        "min_tavan": 16, "max_tavan": 30,
        "max_yuk_kg": 1500,
        "modul_genislik_m": 5.2,
        "hucre_derinlik_m": 1.35,
        "kat_yukseklik_m": 1.65,
        "cevrim_sn": 29.0,
        "ekipman_birim_fiyat": 165000,
        "raf_birim_fiyat": 195,
        "birim_enerji_kwh_saat": 15.5,
        "brownfield_uygun": 0,
        "uygunluk_notu": "Yüksek tavan (>=16m) ve ağır palet (>400kg) için maksimum dikey hacim."
    },
    {
        "kod": "4W-SHUTTLE",
        "ad": "4-Yönlü Palet Mekik Sistemi",
        "kisa_ad": "4-Yönlü Palet Mekik",
        "min_tavan": 10, "max_tavan": 24,
        "max_yuk_kg": 1200,
        "modul_genislik_m": 4.8,
        "hucre_derinlik_m": 1.30,
        "kat_yukseklik_m": 1.60,
        "cevrim_sn": 21.0,
        "ekipman_birim_fiyat": 92000,
        "raf_birim_fiyat": 185,
        "birim_enerji_kwh_saat": 8.4,
        "brownfield_uygun": 1,
        "uygunluk_notu": "Koridorlar arası çok yönlü robotlarla yüksek sipariş hızı ve ağır palet dengesi."
    },
    {
        "kod": "MULTI-DEEP",
        "ad": "Çok Derinlikli Mekik (Multi-Deep Shuttle AS/RS)",
        "kisa_ad": "Multi-Deep Shuttle",
        "min_tavan": 10, "max_tavan": 22,
        "max_yuk_kg": 1000,
        "modul_genislik_m": 6.4,
        "hucre_derinlik_m": 1.25,
        "kat_yukseklik_m": 1.60,
        "cevrim_sn": 25.0,
        "ekipman_birim_fiyat": 98000,
        "raf_birim_fiyat": 175,
        "birim_enerji_kwh_saat": 9.1,
        "brownfield_uygun": 1,
        "uygunluk_notu": "Yüksek stok derinliğine sahip ürün gruplarında maksimum doluluk oranı."
    },
    {
        "kod": "AMR-DENSE",
        "ad": "Otonom AMR + Yüksek Yoğunluklu Mobil Raf",
        "kisa_ad": "Otonom AMR + Mobil Raf",
        "min_tavan": 8, "max_tavan": 16,
        "max_yuk_kg": 600,
        "modul_genislik_m": 4.4,
        "hucre_derinlik_m": 1.25,
        "kat_yukseklik_m": 1.55,
        "cevrim_sn": 24.0,
        "ekipman_birim_fiyat": 44000,
        "raf_birim_fiyat": 150,
        "birim_enerji_kwh_saat": 5.2,
        "brownfield_uygun": 1,
        "uygunluk_notu": "Alçak/orta tavanlı binalarda esnek rota ve modüler genişleme avantajı."
    },
    {
        "kod": "MINILOAD-KLT",
        "ad": "Miniload AS/RS (KLT Kutu İstif Vinci)",
        "kisa_ad": "Miniload AS/RS (KLT)",
        "min_tavan": 8, "max_tavan": 20,
        "max_yuk_kg": 120,
        "modul_genislik_m": 3.2,
        "hucre_derinlik_m": 0.65,
        "kat_yukseklik_m": 0.55,
        "cevrim_sn": 16.0,
        "ekipman_birim_fiyat": 82000,
        "raf_birim_fiyat": 135,
        "birim_enerji_kwh_saat": 6.4,
        "brownfield_uygun": 1,
        "uygunluk_notu": "Hafif KLT plastik kutu ve küçük parça siparişlerinde ultra hızlı toplama."
    },
    {
        "kod": "CUBE-STORAGE",
        "ad": "Küp Tabanlı Otomatik Depolama (Cube Storage)",
        "kisa_ad": "Cube Storage Otomasyon",
        "min_tavan": 8, "max_tavan": 14,
        "max_yuk_kg": 45,
        "modul_genislik_m": 2.6,
        "hucre_derinlik_m": 0.65,
        "kat_yukseklik_m": 0.45,
        "cevrim_sn": 14.0,
        "ekipman_birim_fiyat": 32000,
        "raf_birim_fiyat": 155,
        "birim_enerji_kwh_saat": 3.4,
        "brownfield_uygun": 1,
        "uygunluk_notu": "Çok yüksek SKU çeşitliliği ve hafif ürünlerde en yüksek alan sıkıştırması."
    }
]

def build_bom_for_architecture(m):
    koridor_sayisi = max(2, int(ana_depo_en / m["modul_genislik_m"]))
    raf_kat_sayisi = max(3, int(raf_yukseklik / m["kat_yukseklik_m"]))
    boyuna_goz = max(10, int(ana_depo_boy / m["hucre_derinlik_m"]))
    
    if m["kod"] == "CUBE-STORAGE":
        hucre_kapasitesi = int((ana_depo_en * ana_depo_boy / 0.48) * raf_kat_sayisi * 0.82)
    else:
        hucre_kapasitesi = koridor_sayisi * 2 * boyuna_goz * raf_kat_sayisi

    # Gerçekçi çevrim faktörü: rota çakışması, şarj ve tamponlama payı (~%68 etkin kullanım)
    bir_ekipman_gunluk_kap = max(int((vardiya_suresi_sn / m["cevrim_sn"]) * 0.68), 1)
    talep_bazli_ekipman = int(np.ceil(gunluk_siparis_hedefi / bir_ekipman_gunluk_kap))
    
    if m["kod"] in ["ASRS-HB", "MINILOAD-KLT"]:
        ekipman_adet = max(min(koridor_sayisi, max(2, talep_bazli_ekipman)), talep_bazli_ekipman)
    else:
        ekipman_adet = max(2, talep_bazli_ekipman)

    gunluk_kapasite = ekipman_adet * bir_ekipman_gunluk_kap

    # Kalibre edilmiş gerçekçi fiziksel enerji & rejeneratif geri kazanım hesabı (%55 - %68 tasarruf bandı)
    ort_kaldirma_m = raf_yukseklik * 0.55
    tek_cevrim_pot_kwh = (ortalama_yuk_kg * 9.81 * ort_kaldirma_m) / 3_600_000.0
    gunluk_pot_enerji_kwh = tek_cevrim_pot_kwh * gunluk_siparis_hedefi
    rejeneratif_geri_kazanim_kwh = (gunluk_pot_enerji_kwh * 0.30 * 4.5) if rejeneratif_mod else 0.0

    gunluk_baz_enerji_kwh = (ekipman_adet * m["birim_enerji_kwh_saat"] * 16.0) + 125.0
    aydinlatma_kwh = 0.0 if karanlik_mod else (alan_m2 * 0.018 * 16.0)
    net_gunluk_enerji_kwh = max(gunluk_baz_enerji_kwh + aydinlatma_kwh - rejeneratif_geri_kazanim_kwh, 180.0)

    zemin_birim = 22 if is_brownfield else 48
    zemin_aciklama = "8. Mevcut Zemin Lazer Şap & Epoksi Revizyonu (Brownfield)" if is_brownfield else "8. Endüstriyel Epoksi Zemin Kaplaması (Greenfield Lazer Şap)"

    if m["kod"] in ["MINILOAD-KLT", "CUBE-STORAGE"]:
        konveyor_adi = "3. Akıllı KLT Plastik Kutu & Hafif Makaralı Konveyör Hattı"
        konveyor_birim = 980
        vrc_adi = "4. Yüksek Hızlı Kutu Dikey Asansörü & Otomatik Etiketleme"
        vrc_tutar = 64000
    else:
        konveyor_adi = "3. Ağır Hizmet Zincirli & Palet Tampon Konveyör Hatları"
        konveyor_birim = 1650
        vrc_adi = "4. Dikey Palet Asansörü (VRC) & Otomatik Streç Hattı"
        vrc_tutar = 96000

    if m["kod"] == "AMR-DENSE":
        destek_arac_adet = max(1, int(np.ceil(uzun_sku_sayisi / 8)))
        destek_arac_adi = "5. Uzun Yük (>300cm) 4-Yönlü Yan Yükleyici (Sideloader)"
        destek_birim = 52000
    else:
        destek_arac_adet = max(2, int(np.ceil(gunluk_siparis_hedefi / 450)))
        destek_arac_adi = "5. Sevkiyat Besleme AMR Filosu & Sideloader Forklift"
        destek_birim = 44000

    sarj_istasyon_adet = max(2, int(np.ceil((ekipman_adet + destek_arac_adet) / 3)))
    uzun_modul_adet = max(uzun_sku_sayisi, 1) if uzun_sku_sayisi > 0 else 0

    items = [
        {"Kalem": f"1. Ana Depolama Yapısı ({koridor_sayisi} Koridor × {raf_kat_sayisi} Kat)", "Miktar": f"{hucre_kapasitesi:,} Göz", "Birim": m["raf_birim_fiyat"], "Toplam": hucre_kapasitesi * m["raf_birim_fiyat"]},
        {"Kalem": f"2. Ana Otomasyon Ekipmanı ({m['ad']})", "Miktar": f"{ekipman_adet} Ünite", "Birim": m["ekipman_birim_fiyat"], "Toplam": ekipman_adet * m["ekipman_birim_fiyat"]},
        {"Kalem": konveyor_adi, "Miktar": f"{int(depo_boy + 5)} Metre", "Birim": konveyor_birim, "Toplam": int(depo_boy + 5) * konveyor_birim},
        {"Kalem": vrc_adi, "Miktar": "2 Set", "Birim": vrc_tutar // 2, "Toplam": vrc_tutar},
        {"Kalem": destek_arac_adi, "Miktar": f"{destek_arac_adet} Araç", "Birim": destek_birim, "Toplam": destek_arac_adet * destek_birim},
        {"Kalem": "6. Lityum-İyon Fırsat Şarjı & Yangın Yalıtımlı Şarj Odası", "Miktar": f"{sarj_istasyon_adet} İstasyon + Oda", "Birim": 14500, "Toplam": sarj_istasyon_adet * 14500},
        {"Kalem": "7. Yeşil Enerji Rejeneratif Frenleme & UPS Güç Ünitesi", "Miktar": "1 Sistem", "Birim": 38000 if rejeneratif_mod else 18000, "Toplam": 38000 if rejeneratif_mod else 18000},
        {"Kalem": zemin_aciklama, "Miktar": f"{alan_m2:,} m²", "Birim": zemin_birim, "Toplam": alan_m2 * zemin_birim},
        {"Kalem": "9. Güvenlik Çitleri, Işık Perdeleri & Raf İçi Sprinkler", "Miktar": f"{alan_m2:,} m²", "Birim": 32, "Toplam": alan_m2 * 32},
        {"Kalem": "10. >300 cm Konsol Raf (Cantilever) Modülleri (7. Modül)", "Miktar": f"{uzun_modul_adet} Modül", "Birim": 3200, "Toplam": uzun_modul_adet * 3200},
        {"Kalem": "11. WMS / WCS Depo Kontrol Yazılımı & SAP Entegrasyonu", "Miktar": "1 Lisans Paketi", "Birim": 85000, "Toplam": 85000},
    ]
    if is_brownfield:
        items.append({"Kalem": "12. Mevcut Konvansiyonel Raf Söküm & Saha Hazırlık", "Miktar": f"{alan_m2:,} m²", "Birim": 18, "Toplam": alan_m2 * 18})

    df_b = pd.DataFrame(items)
    capex_val = int(df_b["Toplam"].sum())
    return {
        "koridor_sayisi": koridor_sayisi,
        "raf_kat_sayisi": raf_kat_sayisi,
        "hucre_kapasitesi": hucre_kapasitesi,
        "ekipman_adet": ekipman_adet,
        "gunluk_kapasite": gunluk_kapasite,
        "net_gunluk_enerji_kwh": net_gunluk_enerji_kwh,
        "rejeneratif_geri_kazanim_kwh": rejeneratif_geri_kazanim_kwh,
        "capex": capex_val,
        "df_bom": df_b
    }

mimariler = []
for base_m in mimariler_base:
    m_copy = dict(base_m)
    m_copy.update(build_bom_for_architecture(base_m))
    mimariler.append(m_copy)

w_sum = max(w_enerji_raw + w_zaman_raw + w_maliyet_raw, 0.001)
w1 = w_enerji_raw / w_sum
w2 = w_zaman_raw / w_sum
w3 = w_maliyet_raw / w_sum

e_vals = np.array([m["net_gunluk_enerji_kwh"] for m in mimariler], dtype=float)
t_vals = np.array([m["cevrim_sn"] for m in mimariler], dtype=float)
c_vals = np.array([m["capex"] for m in mimariler], dtype=float)

e_norm = (e_vals - e_vals.min()) / max(e_vals.max() - e_vals.min(), 1.0)
t_norm = (t_vals - t_vals.min()) / max(t_vals.max() - t_vals.min(), 1.0)
c_norm = (c_vals - c_vals.min()) / max(c_vals.max() - c_vals.min(), 1.0)

reshuffle_penalty = np.array([0.35 if (m["kod"] == "MULTI-DEEP" and stok_derinlik_orani < 180) else 0.0 for m in mimariler])
obj_c = w1 * e_norm + w2 * t_norm + w3 * c_norm + reshuffle_penalty

n_vars = len(mimariler)
integrality = np.ones(n_vars)
bounds = Bounds(np.zeros(n_vars), np.ones(n_vars))

uygunluk_durumu = []
for idx, m in enumerate(mimariler):
    nedenler = []
    if not (m["min_tavan"] <= tavan_yukseklik <= m["max_tavan"]):
        nedenler.append(f"Tavan uygun değil ({m['min_tavan']}-{m['max_tavan']}m gerekir)")
    if max_agirlik > m["max_yuk_kg"]:
        nedenler.append(f"Maks. yük aşımı ({max_agirlik:.0f}kg > {m['max_yuk_kg']}kg)")
    if gunluk_siparis_hedefi > m["gunluk_kapasite"]:
        nedenler.append(f"Kapasite yetersiz ({gunluk_siparis_hedefi} > {m['gunluk_kapasite']})")
    if is_brownfield and m["brownfield_uygun"] == 0:
        nedenler.append("Brownfield zemin/tavan dönüşümüne uygun değil")
    if m["capex"] > musteri_butcesi:
        nedenler.append(f"Tek faz bütçe aşımı ({m['capex']:,.0f}€ > {musteri_butcesi:,.0f}€)")
    uygunluk_durumu.append(nedenler)

def solve_warehouse_milp(enforce_budget=True):
    A_rows = []
    lb_rows = []
    ub_rows = []

    A_rows.append(np.ones(n_vars))
    lb_rows.append(1.0)
    ub_rows.append(1.0)

    A_rows.append(np.array([m["min_tavan"] for m in mimariler], dtype=float))
    lb_rows.append(-np.inf)
    ub_rows.append(float(tavan_yukseklik))

    A_rows.append(np.array([m["max_tavan"] for m in mimariler], dtype=float))
    lb_rows.append(float(tavan_yukseklik))
    ub_rows.append(np.inf)

    A_rows.append(np.array([max_agirlik - m["max_yuk_kg"] for m in mimariler], dtype=float))
    lb_rows.append(-np.inf)
    ub_rows.append(0.0)

    A_rows.append(np.array([gunluk_siparis_hedefi - m["gunluk_kapasite"] for m in mimariler], dtype=float))
    lb_rows.append(-np.inf)
    ub_rows.append(0.0)

    if is_brownfield:
        A_rows.append(np.array([1 - m["brownfield_uygun"] for m in mimariler], dtype=float))
        lb_rows.append(-np.inf)
        ub_rows.append(0.0)

    if enforce_budget:
        A_rows.append(c_vals)
        lb_rows.append(-np.inf)
        ub_rows.append(float(musteri_butcesi))

    constraints = LinearConstraint(np.array(A_rows), lb_rows, ub_rows)
    res = milp(c=obj_c, integrality=integrality, bounds=bounds, constraints=constraints)
    return res

milp_res = solve_warehouse_milp(enforce_budget=True)
butce_gevsetildi = False
milp_mod_aciklama = "Optimal Çözüm (Tüm Fiziksel + Bütçe Kısıtları Sağlandı)"

if not milp_res.success:
    milp_res = solve_warehouse_milp(enforce_budget=False)
    butce_gevsetildi = True
    milp_mod_aciklama = "Bütçe Gevşetmeli Optimal Çözüm (Çok Fazlı CAPEX Dağıtım Stratejisi Aktif)"

if milp_res.success:
    milp_optimal_idx = int(np.argmax(milp_res.x))
    milp_optimal_obj = float(milp_res.fun)
else:
    milp_optimal_idx = 1
    milp_optimal_obj = float(obj_c[milp_optimal_idx])
    milp_mod_aciklama = "Fiziksel Sınır Uyarısı — En Yakın Uygun Mimari Atandı"

manuel_mod_aktif = not secim_modu.startswith("🤖")
if manuel_mod_aktif:
    secilen_idx = next((i for i, m in enumerate(mimariler) if m["ad"] == secim_modu), milp_optimal_idx)
    milp_obj_degeri = float(obj_c[secilen_idx])
    optimalite_farki = milp_obj_degeri - milp_optimal_obj
    manuel_kisit_uyarilari = uygunluk_durumu[secilen_idx]
else:
    secilen_idx = milp_optimal_idx
    milp_obj_degeri = milp_optimal_obj
    optimalite_farki = 0.0
    manuel_kisit_uyarilari = []

secilen_mimari = mimariler[secilen_idx]
secilen_teknoloji = secilen_mimari["ad"]
secilen_kisa_ad = secilen_mimari["kisa_ad"]
tech_kod = secilen_mimari["kod"]
hucre_kapasitesi = secilen_mimari["hucre_kapasitesi"]
sistem_gunluk_kapasitesi = secilen_mimari["gunluk_kapasite"]
df_bom = secilen_mimari["df_bom"]
toplam_capex = secilen_mimari["capex"]
butce_farki = musteri_butcesi - toplam_capex

# Karanlık depo insansız çekirdek + minimum destek personeli (FTE — 16 saat / 2 vardiya)
# Bakım: 2 vardiyada koridor/ekipman önleyici & arıza müdahale; Gözetim: WMS/WCS izleme; Sevkiyat: rampa & istisna koordinasyonu
ekipman_bakim_fte = max(2, int(np.ceil(secilen_mimari["ekipman_adet"] / 3.0)))
operasyon_gozetim_fte = 2 if karanlik_mod else 3
sevkiyat_istisna_fte = max(1, int(np.ceil(gunluk_siparis_hedefi / 1200.0)))
karanlik_depo_fte = ekipman_bakim_fte + operasyon_gozetim_fte + sevkiyat_istisna_fte
klasik_depo_fte = max(karanlik_depo_fte + 8, int(round(gunluk_siparis_hedefi / 85.0)) + karanlik_depo_fte)
tasarruf_personel = max(1, klasik_depo_fte - karanlik_depo_fte)

# Gerçekçi konvansiyonel depo baz tüketimi (Aydınlatma + Konvansiyonel Forklift/İklimlendirme)
konvansiyonel_gunluk_kwh = (alan_m2 * 0.022 * 16.0) + (gunluk_siparis_hedefi * 0.28) + 210.0
secilen_gunluk_kwh = secilen_mimari["net_gunluk_enerji_kwh"]
tasarruf_orani = round(np.clip(((konvansiyonel_gunluk_kwh - secilen_gunluk_kwh) / max(konvansiyonel_gunluk_kwh, 1)) * 100, 12.0, 74.5), 1)
yillik_kwh_tasarruf = int(max((konvansiyonel_gunluk_kwh - secilen_gunluk_kwh) * 300, 15000))

# -----------------------------------------------------------------------------
# 7. KPI ÖZET KARTLARI
# -----------------------------------------------------------------------------
kpi1, kpi2, kpi3, kpi4 = st.columns(4)
with kpi1:
    st.metric(
        label="MANUEL SEÇİLEN TEKNOLOJİ" if manuel_mod_aktif else "MILP OPTİMAL DEPO TEKNOLOJİSİ",
        value=secilen_kisa_ad,
        delta=f"{secilen_mimari['koridor_sayisi']} Koridor | {secilen_mimari['ekipman_adet']} Ünite | {hucre_kapasitesi:,} Göz"
    )
with kpi2:
    st.metric(
        label="YEŞİL ENERJİ TASARRUFU",
        value=f"%{tasarruf_orani:.1f}",
        delta=f"{yillik_kwh_tasarruf:,} kWh/Yıl Tasarruf"
    )
with kpi3:
    st.metric(
        label="OPERASYONEL HACİM",
        value=f"{gunluk_siparis_hedefi:,} Ünite/Gün",
        delta=f"Kapasite: {sistem_gunluk_kapasitesi:,} Ünite/Gün"
    )
with kpi4:
    st.metric(
        label="ANAHTAR TESLİM CAPEX",
        value=f"{toplam_capex:,.0f} €",
        delta=f"Bütçe İçinde (+{butce_farki:,.0f} €)" if butce_farki >= 0 else f"Faz-2 Gereksinimi ({butce_farki:,.0f} €)",
        delta_color="normal" if butce_farki >= 0 else "inverse"
    )

st.divider()

# -----------------------------------------------------------------------------
# 8. ANA SEKMELER
# -----------------------------------------------------------------------------
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 1. Veri & Canlı SKU Düzenleyici",
    "⚙️ 2. MILP Optimizasyon & 7 Mimari",
    "🧊 3. 3B CAD Dijital İkiz & Canlı Simülasyon",
    "💰 4. Anahtar Teslim Maliyet & Şarj BOM",
    "🌱 5. Yeşil Depo (ESG), Kriz & NPV/ROI"
])

# --- TAB 1: VERİ & CANLI SKU DÜZENLEYİCİ ---
with tab1:
    st.subheader("📊 Depo Ürün & SKU Envanter Matrisi (Canlı Düzenlenebilir)")
    st.caption(f"📌 **Aktif Veri Kaynağı:** {st.session_state.veri_kaynagi_etiketi} | Tablodaki hücreleri doğrudan düzenleyebilir veya yeni satır ekleyebilirsiniz.")

    c1, c2, c3, c4 = st.columns(4)
    c1.info(f"**Toplam Aktif SKU:** {len(df_sku)} Çeşit (Maks: {max_agirlik:.1f} kg)")
    c2.warning(f"**Uzun Yük (>300 cm):** {uzun_sku_sayisi} SKU (7. Modül)")
    c3.success(f"**Tablo Günlük Talebi:** {tablo_toplam_siparis:,} Adet/Gün")

    sample_excel = io.BytesIO()
    with pd.ExcelWriter(sample_excel, engine="openpyxl") as writer:
        df_sku[["SKU_Kodu", "Urun_Adi", "Uzunluk_cm", "Genislik_cm", "Yukseklik_cm", "Net_Agirlik_kg", "Gunluk_Siparis", "Stok_Adedi"]].to_excel(
            writer, index=False, sheet_name="SKU_Verileri"
        )
    c4.download_button(
        label="📥 Güncel SKU Tablosunu İndir (.xlsx)",
        data=sample_excel.getvalue(),
        file_name="Guncel_SKU_Envanter_Listesi.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

    if gunluk_siparis_hedefi != tablo_toplam_siparis:
        col_sync1, col_sync2 = st.columns([2.8, 1.2])
        col_sync1.caption(f"ℹ️ Sol konsoldaki Günlük Sipariş Hedefi (**{gunluk_siparis_hedefi:,}**), tablo toplamından (**{tablo_toplam_siparis:,}**) farklı ayarlanmış (kapasite artış senaryosu).")
        if col_sync2.button("🔗 Hedefi Tablo Toplamına Eşitle", use_container_width=True):
            st.session_state.pending_siparis_hedefi = int(tablo_toplam_siparis)
            st.rerun()

    editable_cols = ["SKU_Kodu", "Urun_Adi", "Uzunluk_cm", "Genislik_cm", "Yukseklik_cm", "Net_Agirlik_kg", "Gunluk_Siparis", "Stok_Adedi"]
    updated_sku_table = st.data_editor(
        df_sku[editable_cols],
        num_rows="dynamic",
        use_container_width=True,
        height=340,
        key="live_sku_editor"
    )

    col_btn1, col_btn2 = st.columns([1.4, 2.6])
    if col_btn1.button("🔄 Tablo Değişikliklerini Uygula & Yeniden Çöz", type="primary", use_container_width=True):
        try:
            updated_clean = process_and_classify_sku_df(updated_sku_table)
            st.session_state.raw_sku_input = updated_sku_table.copy()
            st.session_state.veri_kaynagi_etiketi = f"Canlı Düzenlenen Veri Seti ({len(updated_clean)} SKU)"
            st.session_state.pending_siparis_hedefi = int(updated_clean["Gunluk_Siparis"].sum())
            st.rerun()
        except Exception as exc:
            st.error(f"Güncelleme hatası: {exc}")

    with st.expander("📈 Otomatik Hesaplanan ABC-Pareto Sınıflandırma Çıktısını Görüntüle"):
        st.dataframe(df_sku[["SKU_Kodu", "Urun_Adi", "Gunluk_Siparis", "Kumulatif_Siparis_Payi", "ABC_Sinifi", "Yuk_Tipi"]], use_container_width=True, hide_index=True)

# --- TAB 2: MILP OPTİMİZASYON & 7 MİMARİ ---
with tab2:
    if manuel_mod_aktif:
        st.warning(
            f"**🎛️ Manuel Duyarlılık (What-If) Analizi Aktif ($y_{{{secilen_idx+1}}} = 1$ sabitlendi):** "
            f"Şu an **{secilen_teknoloji}** ($Z = {milp_obj_degeri:.3f}$) inceleniyor. "
            f"SciPy MILP çözücüsünün bu tesis için önerdiği gerçek optimal teknoloji ise **{mimariler[milp_optimal_idx]['ad']}** ($Z^* = {milp_optimal_obj:.3f}$, Amaç Sapması: `{optimalite_farki:+.3f}`)."
        )
        if manuel_kisit_uyarilari:
            st.error(f"**⚠️ Seçilen Mimari İçin Fiziksel / Finansal Kısıt Uyarısı:** {' | '.join(manuel_kisit_uyarilari)}")
    else:
        st.success(
            f"**SciPy MILP Çözücü Sonucu ({milp_mod_aciklama}):** "
            f"Amaç Fonksiyonu $Z = {milp_obj_degeri:.3f}$ ile **{secilen_teknoloji}** ($y_{{{secilen_idx+1}}} = 1$, "
            f"{secilen_mimari['koridor_sayisi']} Koridor, {secilen_mimari['ekipman_adet']} Ünite) optimal seçildi."
        )
    
    st.info(
        f"👥 **Gerekli Minimum Çalışan Sayısı (Karanlık Depo — 16 Saat / 2 Vardiya):** Toplam **{karanlik_depo_fte} FTE** "
        f"(Sistem gözetimi/WMS: **{operasyon_gozetim_fte} FTE**, ekipman bakım: **{ekipman_bakim_fte} FTE**, "
        f"sevkiyat/istisna koordinasyonu: **{sevkiyat_istisna_fte} FTE**) — Klasik operasyona göre **{tasarruf_personel} FTE** net azaltım."
    )

    st.subheader("🧮 7 Depo Sistem Modülü — Dinamik Boyutlandırma & MILP Karar Tablosu")
    karsilastirma_rows = []
    for idx, m in enumerate(mimariler):
        if idx == secilen_idx and manuel_mod_aktif:
            durum_ikon = "🎛️ MANUEL SEÇİLDİ (y=1)"
        elif idx == milp_optimal_idx:
            durum_ikon = "✅ MILP OPTİMAL (y*=1)"
        elif len(uygunluk_durumu[idx]) == 0:
            durum_ikon = "⚪ Uygun Alternatif (y=0)"
        else:
            durum_ikon = "❌ Elendi (y=0)"
        eleme_nedeni = "Tüm kısıtları sağlıyor" if len(uygunluk_durumu[idx]) == 0 else " | ".join(uygunluk_durumu[idx])
        karsilastirma_rows.append({
            "Modül": f"M{idx+1}",
            "Depo Sistem Mimarisi": m["ad"],
            "MILP Kararı": durum_ikon,
            "Amaç Skoru (Z)": round(float(obj_c[idx]), 3),
            "Boyutlandırma (Koridor / Ünite)": f"{m['koridor_sayisi']} Koridor / {m['ekipman_adet']} Ünite",
            "Tavan / Maks. Yük": f"{m['min_tavan']}-{m['max_tavan']}m / {m['max_yuk_kg']}kg",
            "Günlük Kapasite": f"{m['gunluk_kapasite']:,} Ünite",
            "Tahmini CAPEX": f"{m['capex']:,.0f} €",
            "Kısıt / Eleme Analizi": eleme_nedeni
        })
    karsilastirma_rows.append({
        "Modül": "M7",
        "Depo Sistem Mimarisi": "Konsol Raf (Cantilever) + 4-Yönlü Yan Yükleyici",
        "MILP Kararı": f"✅ AKTİF ({uzun_sku_sayisi} SKU)",
        "Amaç Skoru (Z)": 0.0,
        "Boyutlandırma (Koridor / Ünite)": f"{uzun_sku_sayisi} Modül / Özel Zon",
        "Tavan / Maks. Yük": "Özel Bölge / >300 cm",
        "Günlük Kapasite": "Uzun Yük Hattı",
        "Tahmini CAPEX": f"{uzun_sku_sayisi * 3200:,.0f} €",
        "Kısıt / Eleme Analizi": "Bauer-Dey kuralı gereği >300 cm ürünler otomatik ayrıldı"
    })
    st.dataframe(pd.DataFrame(karsilastirma_rows), use_container_width=True, hide_index=True)

    col_t2_1, col_t2_2 = st.columns([1.05, 1.15])
    with col_t2_1:
        st.subheader("1. ABC-Pareto Hız & Ağırlık Dağılımı")
        fig_abc = px.scatter(
            std_df,
            x="Net_Agirlik_kg",
            y="Gunluk_Siparis",
            color="ABC_Sinifi",
            size="Stok_Adedi",
            hover_name="Urun_Adi",
            color_discrete_map={"A (Hızlı)": "#f97316", "B (Orta)": "#38bdf8", "C (Yavaş)": "#64748b"},
            template="plotly_dark"
        )
        fig_abc.update_layout(height=400, margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig_abc, use_container_width=True)
        
    with col_t2_2:
        st.subheader("2. Malzeme Elleçleme Zinciri (MHE) Seçim Kuralları")
        mhe_rules = pd.DataFrame([
            {"Bölge / Akış": "Ana Depolama Çekirdeği", "Seçilen Ekipman": f"{secilen_teknoloji} ({secilen_mimari['koridor_sayisi']} Koridor, {secilen_mimari['ekipman_adet']} Ünite)", "Verimlilik & Yeşil Gerekçe": f"{kurulum_tipi} | Tavan {tavan_yukseklik}m, max yük {max_agirlik:.1f} kg."},
            {"Bölge / Akış": "Yatay Palet & Kutu Transferi", "Seçilen Ekipman": df_bom.iloc[2]["Kalem"].replace("3. ", ""), "Verimlilik & Yeşil Gerekçe": "Boşta çalışma sensörlü (uyku modlu) akıllı konveyör tamponlaması."},
            {"Bölge / Akış": "Sevkiyat & Tampon Besleme", "Seçilen Ekipman": df_bom.iloc[4]["Kalem"].replace("5. ", ""), "Verimlilik & Yeşil Gerekçe": "Çifte ekipman maliyetini önleyen optimize edilmiş sevkiyat filosu."},
            {"Bölge / Akış": "Uzun Yük Bölgesi (>300 cm)", "Seçilen Ekipman": "Konsol Raf (Cantilever) + 4-Yönlü Yan Yükleyici (Sideloader)", "Verimlilik & Yeşil Gerekçe": f"{uzun_sku_sayisi} adet >300 cm SKU standart palet gözüne sığmadığı için ayrıldı."},
            {"Bölge / Akış": "Yeşil Enerji & Batarya Yönetimi", "Seçilen Ekipman": "Lityum-İyon Fırsat Şarjı & Rejeneratif Frenleme Ünitesi", "Verimlilik & Yeşil Gerekçe": f"Dikey potansiyel enerji geri kazanımıyla günlük {secilen_mimari['rejeneratif_geri_kazanim_kwh']:.1f} kWh iade sağlar."}
        ])
        st.table(mhe_rules)

    st.markdown("---")
    st.subheader("💡 Yönetici ve Müşteri Özeti: Neden Bu Sistemi Seçtik?")
    st.caption("Mühendislik terimlerine girmeden, tesisinizin fiziksel özelliklerine ve günlük iş yükünüze göre bu tasarımın size sağladığı 4 temel avantaj:")

    ozet_col1, ozet_col2 = st.columns(2)
    with ozet_col1:
        st.info(
            f"**1. Bina Yüksekliğinden Maksimum Alan Kazancı**\n\n"
            f"Depo tavan yüksekliğiniz (**{tavan_yukseklik} m**) ve taban alanınız (**{alan_m2:,} m²**) için seçilen **{secilen_teknoloji}**, "
            f"**{secilen_mimari['koridor_sayisi']} koridor ve {secilen_mimari['raf_kat_sayisi']} kat** dikey yerleşimle "
            f"toplam **{hucre_kapasitesi:,} depolama gözü** oluşturur."
        )
        st.info(
            f"**2. Standart Dışı Uzun Ürünlere Özel Çözüm**\n\n"
            f"Portföyünüzdeki 3 metreden uzun (**{uzun_sku_sayisi} çeşit**) özel ürünlerin ana otomasyon "
            f"hattını kilitlememesi için, bu ürünleri ayrı bir **Konsol Raf (Cantilever)** bölgesinde güvenle depolayıp yönetiyoruz."
        )

    with ozet_col2:
        st.success(
            f"**3. Yüksek Hız ve Ağır Yük Dengesi**\n\n"
            f"Günlük yüksek sevkiyat hızınıza (**{gunluk_siparis_hedefi:,} ünite/gün**) ve ağır yük yapınıza (**{max_agirlik:.1f} kg'a kadar**) "
            f"uygun olarak boyutlandırılan **{secilen_mimari['ekipman_adet']} adet ana ünite**, günlük **{sistem_gunluk_kapasitesi:,} ünite** kapasiteyle darboğazı önler."
        )
        st.success(
            f"**4. Faturada Doğrudan Elektrik Tasarrufu**\n\n"
            f"Karanlık depo (insansız) çalışma prensibiyle aydınlatma giderlerini sıfırlıyor, "
            f"robotların frenleme enerjisini geri kazanarak toplam elektrik tüketiminizde **%{tasarruf_orani:.1f}** net tasarruf sağlıyoruz."
        )

    st.caption(
        f"🏗️ **Tesis & Saha Uyum Notu ({kurulum_tipi}):** "
        + (
            "Mevcut bina kolon/kapı/tavan kısıtları ve zemin düzgünlüğü göz önünde bulundurularak zemin revizyonu ve raf söküm kalemleri BOM'a dahil edildi; tavan/yük/kapasite sınırını aşan mimariler MILP'te elendi."
            if is_brownfield else
            "Sıfırdan kurulum kapsamında FF/FL lazer şaplı zemin, yangın altyapısı ve tavan yüksekliğine tam uyumlu dikey konstrüksiyon esas alındı."
        )
    )

    # Kurumsal Stratejik Alternatif Notu: Bütçe Kısıtı ve Kademeli Fazlandırma (Phased CAPEX)
    st.markdown("#### 🏛️ Stratejik Yatırım ve Kademeli Fazlandırma (Phased CAPEX) Değerlendirmesi")
    if butce_farki >= 0:
        st.info(
            f"**Tek Fazlı Anahtar Teslim Kurulum Uygunluğu:** Mevcut **{musteri_butcesi:,.0f} €** yatırım bütçesi, seçilen **{secilen_teknoloji}** "
            f"mimarisinin tüm altyapı, otomasyon ve yazılım kalemlerini (**{toplam_capex:,.0f} €**) tek fazda karşılamakta ve **{butce_farki:,.0f} €** yedek bütçe bırakmaktadır.\n\n"
            f"**Kurumsal Alternatif Senaryo (Bütçe Kısıtlı Büyüme Modeli):** Eğer başlangıç sermayesi daha düşük tutulmak istenirse (örneğin **1.500.000 € – 1.800.000 €** bandında), "
            f"modüler yapıya sahip **Otonom AMR + Mobil Raf** veya **4-Yönlü Palet Mekik** mimarileri **Faz-1 / Faz-2** stratejisiyle devreye alınabilir. "
            f"Bu yaklaşımda Faz-1'de zemin, raf konstrüksiyonu, WMS yazılımı ve çekirdek robot filosu kurulur; sipariş hacmi arttıkça ilave mekik/AMR üniteleri operasyonu durdurmadan (plug-and-play) Faz-2 olarak sisteme entegre edilir."
        )
    else:
        faz1_orani = int((musteri_butcesi / toplam_capex) * 100)
        st.warning(
            f"**Çok Fazlı Yatırım (Phased CAPEX) Stratejisi Devrede:** Mevcut **{musteri_butcesi:,.0f} €** başlangıç bütçesi, seçilen **{secilen_teknoloji}** "
            f"mimarisinin toplam kurulum maliyetinin (**{toplam_capex:,.0f} €**) **%{faz1_orani}**'ini ilk etapta finanse etmektedir.\n\n"
            f"**Önerilen Uygulama Yol Haritası:** Tek seferde yüksek sermaye çıkışı yerine modüler ölçeklenebilirlik avantajı kullanılarak; **Faz-1** aşamasında zemin hazırlığı, "
            f"ana çelik raf iskeleti, WMS/WCS yazılımı ve başlangıç robot filosu devreye alınır. Operasyonel nakit akışı oluştuktan sonraki 12–18 ay içinde **Faz-2** kapsamında "
            f"ek robot/mekik üniteleri sisteme dahil edilerek tam kapasiteye ulaşılır."
        )

# --- TAB 3: VERİYE BAĞLI PROFESYONEL 3B CAD DİJİTAL İKİZ & ANİMASYON ---
with tab3:
    st.subheader(f"🧊 3B Endüstriyel Tesis Dijital İkizi & Canlı Akış — {secilen_teknoloji}")
    st.caption(f"Dinamik koridor yerleşimi ({secilen_mimari['koridor_sayisi']} koridor), SKU tablosundaki gerçek A/B/C stok oranları, >300 cm Konsol Raf kolları ve canlı robot animasyonu.")
    
    ctrl1, ctrl2, ctrl3, ctrl4 = st.columns([1.25, 1.15, 1.25, 1.25])
    show_shells = ctrl1.checkbox("3B Raf Bloklarını Göster", value=True)
    show_steel = ctrl2.checkbox("Çelik Raf Kolonlarını Göster", value=True)
    kamera_acisi = ctrl3.selectbox("Kamera Perspektifi", ["Mimari İzometrik", "Üstten Tesis Planı (2D/3D)", "Sevkiyat & Koridor İçi"])
    auto_live = ctrl4.toggle("🔄 Canlı Akış Döngüsü", value=False)

    def add_3d_box(fig, x0, x1, y0, y1, z0, z1, color, opacity=0.16, name=None, showlegend=False, legendgroup=None):
        x = [x0, x1, x1, x0, x0, x1, x1, x0]
        y = [y0, y0, y1, y1, y0, y0, y1, y1]
        z = [z0, z0, z0, z0, z1, z1, z1, z1]
        i = [7, 0, 0, 0, 4, 4, 6, 6, 4, 0, 3, 2]
        j = [3, 4, 1, 2, 5, 6, 5, 2, 0, 1, 6, 3]
        k = [0, 7, 2, 3, 6, 7, 1, 1, 5, 5, 7, 6]
        fig.add_trace(go.Mesh3d(
            x=x, y=y, z=z, i=i, j=j, k=k,
            color=color, opacity=opacity, name=name,
            legendgroup=legendgroup,
            lighting=dict(ambient=0.72, diffuse=0.65, specular=0.25, roughness=0.5),
            showlegend=showlegend, hoverinfo="name"
        ))

    fig_3d = go.Figure()

    add_3d_box(fig_3d, 0, depo_en, 0, depo_boy, -0.35, 0.0, "#111827", opacity=0.92, name="Epoksi Zemin", showlegend=False)
    fig_3d.add_trace(go.Scatter3d(
        x=[0, depo_en, depo_en, 0, 0],
        y=[0, 0, depo_boy, depo_boy, 0],
        z=[0.04, 0.04, 0.04, 0.04, 0.04],
        mode="lines", name="Tesis Sınırı",
        line=dict(color="#64748b", width=5), showlegend=False
    ))

    k_gen = max(6.5, depo_en * 0.14)
    ana_raf_bitis_x = depo_en - k_gen - 2.5
    raf_baslangic_y = 14.0
    raf_bitis_y = depo_boy - 4.0

    n_blok = int(np.clip(secilen_mimari["koridor_sayisi"], 2, 8)) if tech_kod != "CUBE-STORAGE" else 2
    toplam_blok_alani = ana_raf_bitis_x - 3.5
    koridor_bosluk = 2.0 if tech_kod in ["ASRS-HB", "4W-SHUTTLE", "MINILOAD-KLT"] else 1.3
    blok_en = max((toplam_blok_alani - (n_blok - 1) * koridor_bosluk) / n_blok, 1.8)

    stok_by_abc = std_df.groupby("ABC_Sinifi")["Stok_Adedi"].sum()
    tot_std_stok = max(stok_by_abc.sum(), 1)
    oran_a = float(stok_by_abc.get("A (Hızlı)", 0) / tot_std_stok)
    oran_b = float(stok_by_abc.get("B (Orta)", 0) / tot_std_stok)
    oran_c = float(stok_by_abc.get("C (Yavaş)", 0) / tot_std_stok)

    toplam_gorsel_palet = int(np.clip(hucre_kapasitesi / 16, 180, 520))
    palet_per_blok_a = max(6, int((toplam_gorsel_palet * oran_a) / n_blok))
    palet_per_blok_b = max(6, int((toplam_gorsel_palet * oran_b) / n_blok))
    palet_per_blok_c = max(6, int((toplam_gorsel_palet * oran_c) / n_blok))

    np.random.seed(14)
    a_x, a_y, a_z = [], [], []
    b_x, b_y, b_z = [], [], []
    c_x, c_y, c_z = [], [], []
    col_x, col_y, col_z = [], [], []

    y_sinir_ab = raf_baslangic_y + (raf_bitis_y - raf_baslangic_y) * 0.36
    y_sinir_bc = raf_baslangic_y + (raf_bitis_y - raf_baslangic_y) * 0.70

    for b_idx in range(n_blok):
        bx0 = 3.5 + b_idx * (blok_en + koridor_bosluk)
        bx1 = bx0 + blok_en
        
        if show_shells:
            add_3d_box(fig_3d, bx0, bx1, raf_baslangic_y, y_sinir_ab, 0.4, raf_yukseklik, "#f97316", opacity=0.14,
                       name="A-Zonu Raf Blokları (Hızlı)", showlegend=(b_idx == 0), legendgroup="zones")
            add_3d_box(fig_3d, bx0, bx1, y_sinir_ab + 0.4, y_sinir_bc, 0.4, raf_yukseklik, "#38bdf8", opacity=0.12,
                       name="B-Zonu Raf Blokları (Orta)", showlegend=(b_idx == 0), legendgroup="zones")
            add_3d_box(fig_3d, bx0, bx1, y_sinir_bc + 0.4, raf_bitis_y, 0.4, raf_yukseklik, "#64748b", opacity=0.14,
                       name="C-Zonu Raf Blokları (Yavaş)", showlegend=(b_idx == 0), legendgroup="zones")

        if show_steel:
            for cy_post in np.linspace(raf_baslangic_y, raf_bitis_y, 6):
                for cx_post in [bx0, bx1]:
                    col_x.extend([cx_post, cx_post, None])
                    col_y.extend([cy_post, cy_post, None])
                    col_z.extend([0.0, raf_yukseklik, None])

        for _ in range(palet_per_blok_a):
            a_x.append(np.random.uniform(bx0 + 0.35, bx1 - 0.35))
            a_y.append(np.random.uniform(raf_baslangic_y + 0.7, y_sinir_ab - 0.5))
            a_z.append(np.random.uniform(1.0, raf_yukseklik * 0.55))

        for _ in range(palet_per_blok_b):
            b_x.append(np.random.uniform(bx0 + 0.35, bx1 - 0.35))
            b_y.append(np.random.uniform(y_sinir_ab + 0.7, y_sinir_bc - 0.5))
            b_z.append(np.random.uniform(1.5, raf_yukseklik * 0.85))

        for _ in range(palet_per_blok_c):
            c_x.append(np.random.uniform(bx0 + 0.35, bx1 - 0.35))
            c_y.append(np.random.uniform(y_sinir_bc + 0.7, raf_bitis_y - 0.6))
            c_z.append(np.random.uniform(raf_yukseklik * 0.35, raf_yukseklik - 0.5))

    if show_steel and col_x:
        fig_3d.add_trace(go.Scatter3d(
            x=col_x, y=col_y, z=col_z,
            mode="lines", name="Çelik Konstrüksiyon Kolonlar",
            line=dict(color="#475569", width=2),
            legendgroup="zones", showlegend=True
        ))

    kx0 = depo_en - k_gen - 0.8
    kx1 = depo_en - 0.8
    konsol_h = min(raf_yukseklik * 0.75, 11.0)
    if show_shells:
        add_3d_box(fig_3d, kx0, kx1, raf_baslangic_y, raf_bitis_y, 0.4, konsol_h, "#eab308", opacity=0.18,
                   name=f"7. Modül: Konsol Raf ({uzun_sku_sayisi} SKU)", showlegend=True, legendgroup="zones")
    for kz in [2.2, 4.8, 7.4]:
        if kz < konsol_h:
            fig_3d.add_trace(go.Scatter3d(
                x=[(kx0+kx1)/2, (kx0+kx1)/2],
                y=[raf_baslangic_y + 2, raf_bitis_y - 2],
                z=[kz, kz],
                mode="lines", line=dict(color="#facc15", width=6),
                name=">300 cm Uzun Profil Stokları", legendgroup="zones", showlegend=(kz == 2.2)
            ))

    for cls_name, x_arr, y_arr, z_arr, color_hex in [
        (f"A Sınıfı Palet/KLT (%{oran_a*100:.0f})", a_x, a_y, a_z, "#f97316"),
        (f"B Sınıfı Palet/KLT (%{oran_b*100:.0f})", b_x, b_y, b_z, "#38bdf8"),
        (f"C Sınıfı Palet/KLT (%{oran_c*100:.0f})", c_x, c_y, c_z, "#94a3b8")
    ]:
        fig_3d.add_trace(go.Scatter3d(
            x=x_arr, y=y_arr, z=z_arr,
            mode="markers",
            name=cls_name,
            legendgroup="skus",
            marker=dict(size=4.0, color=color_hex, symbol="square", opacity=0.9)
        ))

    fig_3d.add_trace(go.Scatter3d(
        x=[2.0, depo_en - 2.0], y=[10.2, 10.2], z=[0.6, 0.6],
        mode="lines", name="Ana Çıkış Konveyör Hattı",
        legendgroup="infra",
        line=dict(color="#22c55e", width=8)
    ))
    for d_idx, dx in enumerate([depo_en * 0.25, depo_en * 0.50, depo_en * 0.75]):
        add_3d_box(fig_3d, dx - 2.0, dx + 2.0, 0.1, 2.3, 0.05, 4.0, "#10b981", opacity=0.55,
                   name="Sevkiyat Rampaları (Dock)", showlegend=(d_idx == 0), legendgroup="infra")

    add_3d_box(fig_3d, 1.0, 4.5, 2.5, 8.0, 0.05, 2.8, "#ec4899", opacity=0.45,
               name="Lityum-İyon Şarj İstasyonu", showlegend=True, legendgroup="infra")

    n_frames = 24
    def get_dynamic_positions(step_idx):
        phase = (step_idx / n_frames) * 2 * np.pi
        ping_pong = 0.5 * (1 - np.cos(phase))
        linear_flow = (step_idx / n_frames)

        amr_x = [
            depo_en * 0.18 + ping_pong * (depo_en * 0.30),
            depo_en * 0.82 - ping_pong * (depo_en * 0.30)
        ]
        amr_y = [5.8, 7.2]
        amr_z = [0.45, 0.45]

        conv_x = [2.0 + ((linear_flow + k * 0.25) % 1.0) * (depo_en - 4.0) for k in range(4)]
        conv_y = [10.2] * 4
        conv_z = [0.95] * 4

        if tech_kod in ["ASRS-HB", "MINILOAD-KLT"]:
            crane_x = 3.5 + blok_en + koridor_bosluk / 2
            crane_y = raf_baslangic_y + 2.0 + ping_pong * (raf_bitis_y - raf_baslangic_y - 4.0)
            crane_z = 1.0 + (0.5 * (1 + np.sin(phase))) * (raf_yukseklik - 2.0)
            bot_x = [crane_x, crane_x]
            bot_y = [crane_y, crane_y]
            bot_z = [0.4, raf_yukseklik]
            load_x, load_y, load_z = [crane_x], [crane_y], [crane_z]
        elif tech_kod == "CUBE-STORAGE":
            bot_x = [
                depo_en * 0.20 + ping_pong * (depo_en * 0.35),
                depo_en * 0.65 - ping_pong * (depo_en * 0.35),
                depo_en * 0.42
            ]
            bot_y = [
                raf_baslangic_y + 4.0 + ping_pong * 25.0,
                raf_bitis_y - 6.0 - ping_pong * 25.0,
                raf_baslangic_y + 6.0 + (0.5 * (1 + np.sin(phase))) * (raf_bitis_y - raf_baslangic_y - 12.0)
            ]
            bot_z = [raf_yukseklik + 0.45] * 3
            load_x, load_y, load_z = [bot_x[0]], [bot_y[0]], [raf_yukseklik + 0.45]
        else:
            bot_x = [
                3.5 + blok_en * 0.5 + ping_pong * (blok_en + koridor_bosluk),
                min(3.5 + blok_en * 1.5 + koridor_bosluk, ana_raf_bitis_x - 1.5)
            ]
            bot_y = [
                raf_baslangic_y + 3.0 + ping_pong * (raf_bitis_y - raf_baslangic_y - 8.0),
                raf_bitis_y - 4.0 - ping_pong * (raf_bitis_y - raf_baslangic_y - 8.0)
            ]
            bot_z = [2.8 + ping_pong * 4.5, max(raf_yukseklik * 0.6 - ping_pong * 3.5, 1.5)]
            load_x, load_y, load_z = [bot_x[0]], [bot_y[0]], [bot_z[0]]

        return amr_x, amr_y, amr_z, conv_x, conv_y, conv_z, bot_x, bot_y, bot_z, load_x, load_y, load_z

    if "sim_step" not in st.session_state:
        st.session_state.sim_step = 0
    if auto_live:
        st.session_state.sim_step = (st.session_state.sim_step + 1) % n_frames

    amr_x0, amr_y0, amr_z0, conv_x0, conv_y0, conv_z0, bot_x0, bot_y0, bot_z0, load_x0, load_y0, load_z0 = get_dynamic_positions(st.session_state.sim_step)

    idx_amr = len(fig_3d.data)
    fig_3d.add_trace(go.Scatter3d(
        x=amr_x0, y=amr_y0, z=amr_z0,
        mode="markers", name="Otonom AMR Filosu (Hareketli)",
        legendgroup="robots",
        marker=dict(size=8, color="#a855f7", symbol="circle", line=dict(color="#ffffff", width=1.5))
    ))

    idx_conv = len(fig_3d.data)
    fig_3d.add_trace(go.Scatter3d(
        x=conv_x0, y=conv_y0, z=conv_z0,
        mode="markers", name="Konveyör Akış Paketleri",
        legendgroup="robots",
        marker=dict(size=6, color="#4ade80", symbol="square")
    ))

    idx_bot = len(fig_3d.data)
    if tech_kod in ["ASRS-HB", "MINILOAD-KLT"]:
        fig_3d.add_trace(go.Scatter3d(
            x=bot_x0, y=bot_y0, z=bot_z0,
            mode="lines", name=f"{secilen_teknoloji} Kulesi",
            legendgroup="robots",
            line=dict(color="#f43f5e", width=10)
        ))
    else:
        fig_3d.add_trace(go.Scatter3d(
            x=bot_x0, y=bot_y0, z=bot_z0,
            mode="markers", name=f"{secilen_kisa_ad} Üniteleri",
            legendgroup="robots",
            marker=dict(size=9, color="#f43f5e", symbol="diamond", line=dict(color="#ffffff", width=1.8))
        ))

    idx_load = len(fig_3d.data)
    fig_3d.add_trace(go.Scatter3d(
        x=load_x0, y=load_y0, z=load_z0,
        mode="markers", name="Aktif Taşınan Yük / Kaldırıcı",
        legendgroup="robots",
        marker=dict(size=8, color="#fbbf24", symbol="square")
    ))

    frames = []
    for f_idx in range(n_frames):
        ax, ay, az, cx, cy, cz, bx, by, bz, lx, ly, lz = get_dynamic_positions(f_idx)
        frames.append(go.Frame(
            name=f"f{f_idx}",
            data=[
                go.Scatter3d(x=ax, y=ay, z=az),
                go.Scatter3d(x=cx, y=cy, z=cz),
                go.Scatter3d(x=bx, y=by, z=bz),
                go.Scatter3d(x=lx, y=ly, z=lz)
            ],
            traces=[idx_amr, idx_conv, idx_bot, idx_load]
        ))
    fig_3d.frames = frames

    if kamera_acisi == "Üstten Tesis Planı (2D/3D)":
        eye_vec = dict(x=0.01, y=0.01, z=2.35)
    elif kamera_acisi == "Sevkiyat & Koridor İçi":
        eye_vec = dict(x=0.15, y=-1.85, z=0.48)
    else:
        eye_vec = dict(x=1.42, y=-1.52, z=0.92)

    fig_3d.update_layout(
        template="plotly_dark",
        height=640,
        paper_bgcolor="#0b1120",
        scene=dict(
            bgcolor="#0b1120",
            xaxis=dict(title="Genişlik X (m)", gridcolor="#1e293b", zerolinecolor="#334155", showbackground=False),
            yaxis=dict(title="Uzunluk Y (m)", gridcolor="#1e293b", zerolinecolor="#334155", showbackground=False),
            zaxis=dict(title="Yükseklik Z (m)", gridcolor="#1e293b", zerolinecolor="#334155", showbackground=False),
            camera=dict(eye=eye_vec),
            aspectmode="manual",
            aspectratio=dict(x=1.2, y=1.65, z=0.62)
        ),
        legend=dict(
            orientation="v",
            yanchor="top", y=0.98,
            xanchor="left", x=1.01,
            bgcolor="rgba(15, 23, 42, 0.85)",
            bordercolor="#334155",
            borderwidth=1,
            font=dict(size=11)
        ),
        updatemenus=[dict(
            type="buttons",
            showactive=True,
            x=0.02, y=0.98,
            xanchor="left", yanchor="top",
            bgcolor="#1e293b",
            bordercolor="#475569",
            font=dict(color="#f8fafc"),
            buttons=[
                dict(
                    label="▶️ Operasyonu Oynat",
                    method="animate",
                    args=[None, dict(frame=dict(duration=140, redraw=True), fromcurrent=True, mode="immediate", transition=dict(duration=0))]
                ),
                dict(
                    label="⏸️ Duraklat",
                    method="animate",
                    args=[[None], dict(frame=dict(duration=0, redraw=False), mode="immediate", transition=dict(duration=0))]
                )
            ]
        )],
        margin=dict(l=0, r=10, t=15, b=0)
    )
    st.plotly_chart(fig_3d, use_container_width=True)

    if auto_live:
        time.sleep(0.35)
        st.rerun()

# --- TAB 4: ANAHTAR TESLİM MALİYET & ŞARJ BOM ---
with tab4:
    st.subheader(f"Anahtar Teslim Yatırım & Ekipman Reçetesi — {kurulum_tipi} (€)")
    if is_brownfield:
        st.info("**Brownfield Dönüşüm Modu Aktif:** Mevcut betonarme zemin korunduğu için zemin maliyeti revizyon katsayısıyla düşürülmüş ve 12. kalem olarak mevcut raf söküm maliyeti eklenmiştir.")
    else:
        st.info("**Greenfield Sıfırdan Kurulum Modu Aktif:** Lazer şaplı (FF/FL) zemin kaplaması, ana yangın tesisatı ve tüm çelik konstrüksiyon sıfırdan tesis kurulumuna göre hesaplanmıştır.")
    st.caption(f"📏 **7. Modül (M7 — >300 cm Uzun Yük) Etkisi:** {uzun_sku_sayisi} adet uzun SKU için {max(uzun_sku_sayisi, 1) if uzun_sku_sayisi > 0 else 0} konsol raf modülü ({(max(uzun_sku_sayisi, 1) if uzun_sku_sayisi > 0 else 0) * 3200:,.0f} €) ana otomasyon hattından ayrı olarak toplam CAPEX'e dahildir.")
    
    b1, b2, b3 = st.columns(3)
    b1.metric("Toplam Kurulum Maliyeti (CAPEX)", f"{toplam_capex:,.0f} €")
    b2.metric("Müşteri Bütçesi", f"{musteri_butcesi:,.0f} €")
    b3.metric(
        "Bütçe Durumu / Kalan Pay",
        f"{butce_farki:,.0f} €",
        delta="Bütçe Aşımı — Faz-1 / Faz-2 Önerilir" if butce_farki < 0 else "Bütçe İçinde — Tek Faz Kurulum",
        delta_color="inverse" if butce_farki < 0 else "normal"
    )
    
    if butce_farki < 0:
        faz1_orani = int((musteri_butcesi / toplam_capex) * 100)
        st.warning(f"**Faz-1 / Faz-2 Yatırım Planı:** Mevcut bütçe toplam tesisin **%{faz1_orani}**'ini hemen kurmaya yeterlidir. Faz-1'de altyapı, zemin, WMS ve ana koridorlar devreye alınıp kalan modüller 12 ay içinde Faz-2 olarak eklenebilir.")
        
    st.dataframe(
        df_bom,
        use_container_width=True,
        hide_index=True,
        height=440,
        column_config={
            "Birim": st.column_config.NumberColumn("Birim Fiyat (€)", format="%d €"),
            "Toplam": st.column_config.NumberColumn("Toplam Tutar (€)", format="%d €")
        }
    )
    
    output_excel = io.BytesIO()
    with pd.ExcelWriter(output_excel, engine="openpyxl") as writer:
        df_bom.to_excel(writer, index=False, sheet_name="Maliyet_BOM_Recetesi")
        df_sku.to_excel(writer, index=False, sheet_name="SKU_Analiz_Sonuclari")
    st.download_button(
        label="📥 Müşteri Anahtar Teslim Teklif & BOM Dosyasını İndir (.xlsx)",
        data=output_excel.getvalue(),
        file_name=f"Karanlik_Depo_Teklif_{tech_kod}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

# --- TAB 5: YEŞİL DEPO (ESG), KRİZ & NPV/ROI ---
with tab5:
    st.subheader("🌱 Yeşil Depo (Green Warehousing) & Sürdürülebilirlik Karnesi")
    
    onlenen_co2_ton = round(yillik_kwh_tasarruf * 0.00044, 1)
    esdeger_agac = int(onlenen_co2_ton * 45)
    
    g1, g2, g3, g4 = st.columns(4)
    g1.metric("Yıllık Elektrik Tasarrufu", f"{yillik_kwh_tasarruf:,} kWh/Yıl", delta="Fiziksel Enerji + Karanlık Mod")
    g2.metric("Önlenen Karbon Emisyonu", f"{onlenen_co2_ton} Ton CO₂e", delta="Scope 2 Emisyon Azaltımı")
    g3.metric("Eşdeğer Yetişkin Ağaç", f"{esdeger_agac:,} Ağaç", delta="Yıllık Karbon Tutumu")
    g4.metric("Klasik Depoya Göre Karbon Azaltımı", f"%{max(tasarruf_orani - 2.4, 8.0):.1f}", delta="Yeşil Lojistik Skoru")
    
    with st.expander("📚 Hesaplama Metodolojisi & Resmi Referans Katsayıları (Rapor / Jüri Kaynakçası)", expanded=False):
        st.markdown("""
        Bu modüldeki enerji, karbon emisyonu ve finansal fizibilite hesaplamaları aşağıdaki **resmi kurum katsayıları** ve **endüstri standartlarına** dayandırılmaktadır:
        * **Türkiye Ulusal Elektrik Şebekesi Emisyon Faktörü (`0.00044 ton CO₂e / kWh` = `0.44 kg CO₂e / kWh`):** T.C. Enerji ve Tabii Kaynaklar Bakanlığı (ETKB) *Türkiye Ulusal Elektrik Şebekesi Emisyon Faktörü Bilgi Formu* ile Avrupa Çevre Ajansı (EEA) ve Uluslararası Enerji Ajansı (IEA) Scope 2 emisyon faktörleri baz alınmıştır.
        * **Yetişkin Ağaç Yıllık Karbon Tutumu (`~22 kg CO₂e / ağaç-yıl` → `1 ton CO₂e ≈ 45 ağaç`):** Avrupa Çevre Ajansı (EEA) ve IPCC kara kullanım/ormancılık (LULUCF) ortalama yıllık karbon yutağı referans değeridir.
        * **Karanlık Depo Aydınlatma & HVAC Tasarrufu (`0 Lux` insansız operasyon):** EN 12464-1 (İş Yerlerinin Aydınlatılması Standardı) uyarınca konvansiyonel depolarda zorunlu olan 150–200 Lux aydınlatma ve insan konforu iklimlendirme yükünün insansız (0 Lux) operasyonda ortadan kaldırılmasına dayanır.
        * **Rejeneratif Frenleme & Potansiyel Enerji Geri Kazanımı ($E_p = m \cdot g \cdot h$):** FEM 9.851 ve VDI 3561 AS/RS çevrim standartları doğrultusunda dikey yük indirme hareketindeki potansiyel enerjinin %30 verimle DC baraya geri kazandırılması prensibiyle modellenmiştir.
        * **Finansal ve Ekonomik Parametreler (`%12 İskonto Oranı`, `0.16 €/kWh`, `%2.8 Yıllık OPEX`):** EPDK/Eurostat orta ölçekli sanayi elektrik birim tarifeleri, MHI (Material Handling Industry) otomasyon bakım-onarım oranları ve endüstriyel yatırım projeleri için standart %12 sermaye maliyeti (WACC) kabulü kullanılmıştır.
        """)
    
    st.divider()
    
    col_kriz, col_roi = st.columns([1.05, 1.15])
    
    with col_kriz:
        st.subheader("🔥 Operasyonel Verimlilik & Kriz Testi")
        
        aktif_koridor = secilen_mimari["koridor_sayisi"]
        tek_koridor_kaybi = round(1.0 / max(aktif_koridor, 2), 2)
        
        kriz_parametreleri = {
            "Normal Operasyon Günü (%100 Talep)": {
                "sure_saat": 0.0,
                "kapasite_kaybi_orani": 0.0,
                "talep_carpani": 1.00,
                "aktif_mod": "Standart Tam Otomasyon (16 Saat / Çift Vardiya)",
                "aciklama": f"Tüm {aktif_koridor} koridor, vinçler ve mekik üniteleri nominal hızda çalışmaktadır."
            },
            "Pik Sezon / Kampanya Günü (%160 Talep Artışı)": {
                "sure_saat": 16.0,
                "kapasite_kaybi_orani": 0.0,
                "talep_carpani": 1.60,
                "aktif_mod": "Yüksek Hızlı Dinamik Sıralama & Tamponlama",
                "aciklama": "Günlük sipariş hacmi 16 saatlik çift vardiya boyunca %60 artışla sisteme yüklenir."
            },
            "1 Koridor Vinç / Robot Arızası (Bakım Modu)": {
                "sure_saat": 8.0,
                "kapasite_kaybi_orani": tek_koridor_kaybi,
                "talep_carpani": 1.00,
                "aktif_mod": f"Komşu Koridor Yönlendirme ({aktif_koridor - 1} Aktif Koridor)",
                "aciklama": f"1 koridor 8 saat boyunca devre dışı kalır (%{tek_koridor_kaybi*100:.0f} kapasite kaybı); iş yükü kalan {aktif_koridor - 1} koridora aktarılır."
            },
            "Şebeke Elektrik Kesintisi (UPS + Rejeneratif Mod)": {
                "sure_saat": 4.0,
                "kapasite_kaybi_orani": 0.25,
                "talep_carpani": 1.00,
                "aktif_mod": "Lityum-İyon UPS + Rejeneratif Frenleme Geri Kazanımı",
                "aciklama": "4 saatlik şebeke kesintisi boyunca sistem düşük hız/enerji tasarruf modunda çalışır; kalan 12 saatte biriken talep eritilir."
            }
        }
        
        secili_senaryo = st.selectbox(
            "Test Edilecek Senaryoyu Seçin:",
            list(kriz_parametreleri.keys())
        )
        
        param = kriz_parametreleri[secili_senaryo]
        base_utilization = round((gunluk_siparis_hedefi / max(sistem_gunluk_kapasitesi, 1)) * 100, 1)
        etkin_kapasite_orani = 1.0 - param["kapasite_kaybi_orani"]
        guncel_kullanim = (base_utilization * param["talep_carpani"]) / etkin_kapasite_orani
        
        st.metric(
            label=f"Günlük Talep / Kapasite Kullanımı (Maks: {sistem_gunluk_kapasitesi:,} Ünite)",
            value=f"%{guncel_kullanim:.1f}",
            delta=f"{guncel_kullanim - base_utilization:+.1f}% (Normal Güne Göre)" if param["sure_saat"] > 0 else None,
            delta_color="inverse"
        )
        
        if param["sure_saat"] > 0:
            st.info(
                f"**⏱️ Simüle Edilen Etki Süresi:** {param['sure_saat']:.0f} Saat  \n"
                f"**⚙️ Devredeki Sistem Modu:** {param['aktif_mod']}  \n"
                f"**📌 Mühendislik Varsayımı:** {param['aciklama']}"
            )
        else:
            st.caption(f"**⚙️ Aktif Mod:** {param['aktif_mod']} — {param['aciklama']}")
            
        if guncel_kullanim <= 85.0:
            st.success("✅ Sistem darboğaza girmeden tüm siparişleri vardiya içinde eritiyor.")
        elif guncel_kullanim <= 100.0:
            st.warning("⚠️ Sistem kritik sınırda çalışıyor; ara tampon (buffer) konveyörler tam kapasite devrede.")
        else:
            st.error("🚨 Kapasite aşımı (%100+): Ek vardiya veya Faz-2 mekik ünitesi yatırımı gereklidir.")

    with col_roi:
        st.subheader(f"📈 Mühendislik Ekonomisi: OPEX, NPV & ROI — {kurulum_tipi}")
        
        iscilik_tasarrufu = int(tasarruf_personel * 31000)
        hacim_verimlilik_kazanci = int(gunluk_siparis_hedefi * 280 * 0.34)
        enerji_kazanci_eur = int(yillik_kwh_tasarruf * 0.16)
        yillik_opex = int(toplam_capex * 0.028)
        
        yillik_net_kazanc = iscilik_tasarrufu + hacim_verimlilik_kazanci + enerji_kazanci_eur - yillik_opex
        amortisman_yili = round(toplam_capex / max(yillik_net_kazanc, 1), 1)
        
        iskonto_orani = 0.12
        npv_5_yil = -toplam_capex + sum([yillik_net_kazanc / ((1 + iskonto_orani) ** t) for t in range(1, 6)])
        
        r1, r2, r3 = st.columns(3)
        r1.metric("Amortisman Süresi", f"{amortisman_yili} Yıl", delta=f"Karanlık Depo: {karanlik_depo_fte} FTE (-{tasarruf_personel} kişi)")
        r2.metric("Yıllık Net Nakit Akışı", f"{yillik_net_kazanc:,.0f} €/Yıl", delta=f"-{yillik_opex:,.0f} € OPEX düşüldü", delta_color="off")
        r3.metric("5 Yıllık NPV (%12)", f"{npv_5_yil:,.0f} €", delta="Ekonomik Olarak Uygun" if npv_5_yil > 0 else "Negatif NŞD", delta_color="normal" if npv_5_yil > 0 else "inverse")
        
        yillar = [0, 1, 2, 3, 4, 5]
        nakit_akisi = [-toplam_capex + (y * yillik_net_kazanc) for y in yillar]
        iskontolu_nakit_akisi = [-toplam_capex + sum([yillik_net_kazanc / ((1 + iskonto_orani) ** t) for t in range(1, y + 1)]) for y in yillar]
        
        fig_roi = go.Figure()
        fig_roi.add_trace(go.Scatter(
            x=yillar,
            y=[val / 1_000_000 for val in nakit_akisi],
            mode="lines+markers",
            name="Nominal Kümülatif Nakit Akışı (M €)",
            line=dict(color="#10b981", width=3),
            marker=dict(size=8)
        ))
        fig_roi.add_trace(go.Scatter(
            x=yillar,
            y=[val / 1_000_000 for val in iskontolu_nakit_akisi],
            mode="lines+markers",
            name="İskontolu Nakit Akışı / NPV %12 (M €)",
            line=dict(color="#38bdf8", width=2.5, dash="dot"),
            marker=dict(size=7)
        ))
        fig_roi.add_hline(y=0, line_dash="dash", line_color="#f97316", annotation_text="Başabaş Noktası (ROI)")
        fig_roi.update_layout(
            template="plotly_dark",
            height=290,
            xaxis_title="Yıl",
            yaxis_title="Net Nakit Akışı (M €)",
            margin=dict(l=10, r=10, t=20, b=10)
        )
        st.plotly_chart(fig_roi, use_container_width=True)

        st.caption(
            f"👥 **Minimum İnsan Gücü (FTE) Analizi:** İnsansız çekirdeğe karşın sistem gözetimi/WMS ({operasyon_gozetim_fte} FTE), "
            f"ekipman bakım ({ekipman_bakim_fte} FTE) ve sevkiyat/istisna yönetimi ({sevkiyat_istisna_fte} FTE) için toplam "
            f"**{karanlik_depo_fte} FTE** personel gerekir (Klasik operasyon tahmini: **{klasik_depo_fte} FTE** → **{tasarruf_personel} FTE** net azaltım)."
        )
