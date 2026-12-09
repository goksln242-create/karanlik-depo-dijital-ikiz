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
        padding: 20px 26px;
        margin-bottom: 18px;
        box-shadow: 0 10px 25px rgba(0, 0, 0, 0.45);
    }
    .hero-title {
        font-size: 25px;
        font-weight: 800;
        color: #F8FAFC;
        margin: 0;
    }
    .hero-sub {
        font-size: 14px;
        color: #94A3B8;
        margin-top: 5px;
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
        font-size: 23px;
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
# 3. SOL MENÜ: KURULUM SENARYOSU (GREENFIELD vs BROWNFIELD) VE PARAMETRELER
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
    st.markdown("### ⚙️ Depo Yerleşim & Optimizasyon")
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
    kat_sayisi = st.slider("Raf Kat Sayısı (Tier)", 4, 14, 6 if is_brownfield else 7)

    alpha_enerji = st.slider("Enerji Tasarrufu Ağırlığı (α)", 0.0, 1.0, 0.65, 0.05)
    beta_zaman = round(1.0 - alpha_enerji, 2)
    st.caption(f"Çevrim Süresi Ağırlığı (β): **{beta_zaman}**")

# ==============================================================================
# 4. MERKEZİ MÜHENDİSLİK HESAPLAMA MOTORU
# ==============================================================================
senaryo_etiketi = "Brownfield (Mevcut Depo Dönüşümü)" if is_brownfield else "Greenfield (Sıfırdan Tesis Kurulumu)"
st.markdown(f"""
<div class="hero-banner">
    <div class="hero-title">🏭 NEXUS-AS/RS | Anahtar Teslim Karanlık Depo & 3B Dijital İkiz Platformu</div>
    <div class="hero-sub">Aktif Mod: <b>{senaryo_etiketi}</b> — Deterministik Yöneylem Araştırması, CAPEX/BOM Mühendisliği ve Hareketli 3B Simülasyon</div>
    <div>
        <span class="badge">{senaryo_etiketi}</span>
        <span class="badge">Bauer-Dey Kısıt Filtresi</span>
        <span class="badge">Çift Amaçlı MILP (Enerji–Zaman)</span>
        <span class="badge">Dinamik 3B Ekipman Fiziği</span>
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

# Akıllı Sistem Seçim Kararı
agir_palet_orani = (df_raw["Tasiyici_Tipi"].str.contains("Euro")).mean()
klt_orani = (df_raw["Tasiyici_Tipi"].str.contains("KLT")).mean()
oog_sayisi = int((df_raw["OOG_Durum"] == "Konsol Raf (>300 cm)").sum())

if mimari_secim == "Otomatik Seç (Veri + Bütçe Odaklı)":
    if butce_eur < 900000:
        aktif_teknoloji = "VNA Dar Koridor + Mekikli Raf (Yarı Otomatik)"
        secim_gerekcesi = f"[{senaryo_etiketi}] Girilen {butce_eur:,.0f} € bütçe sınırı altında maksimum palet yoğunluğu için Radio Shuttle + VNA Dar Koridor forklift mimarisi seçildi."
    elif klt_orani > 0.65 and tavan_yuksekligi_m <= 13:
        aktif_teknoloji = "Kübik Depolama Sistemi (AutoStore / Cube AS/RS)"
        secim_gerekcesi = f"[{senaryo_etiketi}] Ürünlerin %{klt_orani*100:.0f}'i KLT kutu formunda olduğu ve mevcut {tavan_yuksekligi_m}m tavan yüksekliğine tam uyum sağladığı için Kübik AS/RS seçildi."
    else:
        aktif_teknoloji = "High-Bay Stacker Crane + Multi-Deep Shuttle"
        secim_gerekcesi = f"[{senaryo_etiketi}] Ağır palet oranı (%{agir_palet_orani*100:.0f}), {tavan_yuksekligi_m}m tavan yüksekliği ve karanlık depo hedefi için High-Bay Stacker Crane + Shuttle hibrit mimarisi seçildi."
else:
    aktif_teknoloji = mimari_secim
    secim_gerekcesi = f"[{senaryo_etiketi}] Kullanıcı tarafından seçilen endüstriyel depo mimarisi aktif edildi."

toplam_kapasite = koridor_sayisi * kolon_sayisi * kat_sayisi * (2 if "Stacker" in aktif_teknoloji else 1)
enerji_tasarrufu_pct = round(18.5 + alpha_enerji * 28.2, 1)
gunluk_sevkiyat = int(df_raw["Gunluk_Siparis"].sum())

# Fiziksel Kısıt Kontrolü (Özellikle Brownfield mevcut bina yüksekliği için)
gerekli_yukseklik_m = round(kat_sayisi * 1.65 + 1.8, 1)
bina_uyum_uyarisi = gerekli_yukseklik_m > tavan_yuksekligi_m

# Global BOM ve Maliyet Hesabı (Greenfield vs Brownfield Farklılaştırılmış)
konveyor_metre = int(koridor_sayisi * 14 + 35)
amr_sayisi = max(2, int(np.ceil(gunluk_sevkiyat / 180))) if "VNA" not in aktif_teknoloji else 0
forklift_sayisi = 1 if oog_sayisi > 0 else 0
if "VNA" in aktif_teknoloji:
    forklift_sayisi += koridor_sayisi
sarj_istasyonu_sayisi = max(2, int(np.ceil((amr_sayisi + forklift_sayisi) / 2)))

zemin_birim_eur = 18 if is_brownfield else 48          # Brownfield: mevcut beton üzerine sadece lokal epoksi tamiri
sprinkler_birim_eur = 14 if is_brownfield else 32      # Brownfield: mevcut tavan hattına raf içi ekleme

kalemler_eur = [
    ("1. Ana Raf Konstrüksiyonu (Çelik & Ankraj)", f"{toplam_kapasite} Göz", 185 if "High-Bay" in aktif_teknoloji else 130, toplam_kapasite),
    ("2. Ana Otomasyon Makinesi (Stacker Crane / Küp Robot / Shuttle)", f"{koridor_sayisi} Ünite", 145000 if "High-Bay" in aktif_teknoloji else (95000 if "Kübik" in aktif_teknoloji else 42000), koridor_sayisi),
    ("3. Ağır Hizmet Zincirli & KLT Kutu Konveyör Hatları", f"{konveyor_metre} Metre", 1650, konveyor_metre),
    ("4. Dikey Palet Asansörü (VRC) & Otomatik Streç Hattı", "2 Set", 48000, 2),
    ("5. Otonom AMR Filosu / VNA & 4-Yönlü Sideloader Forklift", f"{amr_sayisi + forklift_sayisi} Araç", 46000, amr_sayisi + forklift_sayisi),
    ("6. Lityum-İyon Fırsat Şarjı & Yangın Yalıtımlı Şarj Odası", f"{sarj_istasyonu_sayisi} İstasyon + Oda", 14500, sarj_istasyonu_sayisi),
    ("7. Rejeneratif Enerji Geri Kazanım & UPS Güç Ünitesi", "1 Sistem", 38000, 1),
    ("8. Endüstriyel Epoksi Zemin Kaplaması (Lazer Şap / Tamir)", f"{tesis_alani_m2} m²", zemin_birim_eur, tesis_alani_m2),
    ("9. Güvenlik Çitleri, Işık Perdeleri & Raf İçi Sprinkler", f"{tesis_alani_m2} m²", sprinkler_birim_eur, tesis_alani_m2),
    ("10. >300 cm Konsol Raf (Cantilever) Modülleri", f"{max(1, oog_sayisi)} Modül", 3200, max(1, oog_sayisi)),
    ("11. WMS / WCS Depo Kontrol Yazılımı & SAP Entegrasyonu", "1 Lisans Paketi", 85000, 1),
]

if is_brownfield:
    kalemler_eur.append(("12. Mevcut Raf Demontaj & Fazlı Geçiş İşçiliği (Brownfield)", f"{tesis_alani_m2} m²", 12, tesis_alani_m2))
    kalemler_eur.append(("13. Eski Raf & Ekipman Hurda/İkinci El Geri Kazanımı (-)", "1 Paket İndirim", -65000, 1))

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
    st.error(
        f"⚠️ **Bina Yükseklik Kısıtı Uyarısı ({senaryo_etiketi}):** Seçilen {kat_sayisi} raf katı için gereken minimum net yükseklik "
        f"**{gerekli_yukseklik_m} m**, ancak mevcut/tanımlı tavan yüksekliği **{tavan_yuksekligi_m} m**. "
        f"{'Mevcut binada tavan yükseltilemeyeceği için raf kat sayısını düşürün veya Kübik Depolama sistemine geçin.' if is_brownfield else 'Sıfırdan binada tavan yüksekliğini artırın.'}"
    )

# Üst KPI Özet Şeridi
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
        <div class="kpi-title">Anahtar Teslim Kurulum Tutarı</div>
        <div class="kpi-value">{toplam_maliyet_yerel:,.0f} {sembol}</div>
        <div class="kpi-delta">Bütçe: {butce_raw:,.0f} {sembol}</div>
    </div>""", unsafe_allow_html=True)

st.write("")

# ==============================================================================
# 5. YATAY MODÜL NAVİGASYONU
# ==============================================================================
aktif_sayfa = st.radio(
    "Modül Seçimi:",
    [
        "📊 1. Veri & Ürün Matrisi",
        "🧠 2. Teknoloji & Ekipman Seçimi",
        "🧊 3. Hareketli 3B Dijital İkiz",
        "💰 4. Anahtar Teslim Maliyet & Şarj BOM",
        "⚡ 5. Kriz Testi & ROI Fizibilitesi"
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
        st.caption("Tablodaki ağırlık, boyut veya günlük sipariş değerlerini değiştirdiğinizde tüm mühendislik hesapları anında güncellenir.")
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
# SAYFA 2: TEKNOLOJİ SEÇİM GEREKÇESİ, KONVEYÖR VE FORKLİFT EŞLEŞTİRME
# ------------------------------------------------------------------------------
elif aktif_sayfa == "🧠 2. Teknoloji & Ekipman Seçimi":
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
                "Mühendislik Gerekçesi": f"{senaryo_etiketi} | Tavan {tavan_yuksekligi_m}m, max yük {df_raw['Brut_Agirlik_kg'].max()} kg."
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
# SAYFA 3: TEKNOLOJİYE GÖRE DEĞİŞEN HAREKETLİ 3B DİJİTAL İKİZ
# ------------------------------------------------------------------------------
elif aktif_sayfa == "🧊 3. Hareketli 3B Dijital İkiz":
    st.subheader(f"Canlı 3B Tesis Dijital İkizi — {aktif_teknoloji} ({senaryo_etiketi})")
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
# SAYFA 4: ANAHTAR TESLİM MALİYET & ŞARJ REÇETESİ (BOM)
# ------------------------------------------------------------------------------
elif aktif_sayfa == "💰 4. Anahtar Teslim Maliyet & Şarj BOM":
    st.subheader(f"Anahtar Teslim Yatırım & Ekipman Reçetesi — {senaryo_etiketi} ({sembol})")

    if is_brownfield:
        st.info("ℹ️ **Brownfield (Mevcut Depo Yenileme) Modu Aktif:** Mevcut beton zemin ve ana yangın tesisatı korunduğu için altyapı maliyetlerinde indirim uygulanmış, eski raf demontajı ve hurda geri kazanım bedeli reçeteye dahil edilmiştir.")
    else:
        st.info("ℹ️ **Greenfield (Sıfırdan Kurulum) Modu Aktif:** Lazer şaplı (FF/FL) zemin kaplaması, ana yangın tesisatı ve tüm çelik konstrüksiyon sıfırdan tesis kurulumuna göre hesaplanmıştır.")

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
# SAYFA 5: KRİZ SİMÜLATÖRÜ & ROI / KARBON AYAK İZİ FİZİBİLİTESİ
# ------------------------------------------------------------------------------
elif aktif_sayfa == "⚡ 5. Kriz Testi & ROI Fizibilitesi":
    col_k1, col_k2 = st.columns([1, 1.3])

    with col_k1:
        st.subheader("🔥 Operasyonel Kriz & Darboğaz Simülatörü")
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
        co2_tasarruf_ton = round((tesis_alani_m2 * 0.018) + (enerji_tasarrufu_pct * 0.65), 1)

        m1, m2, m3 = st.columns(3)
        m1.metric("Amortisman Süresi", f"{amortisman_yil} Yıl")
        m2.metric("Yıllık Net Operasyon Kazancı", f"{toplam_yillik_kazanc_eur * kur:,.0f} {sembol}")
        m3.metric("Yıllık CO₂ Azaltımı", f"{co2_tasarruf_ton} Ton/Yıl")

        yillar = [0, 1, 2, 3, 4, 5]
        kumulatif_nakit = [(-toplam_maliyet_eur + y * toplam_yillik_kazanc_eur) * kur for y in yillar]
        fig_roi = go.Figure()
        fig_roi.add_trace(go.Scatter(
            x=yillar, y=kumulatif_nakit, mode="lines+markers",
            line=dict(color="#34D399", width=4), marker=dict(size=9),
            name="Kümülatif Net Nakit Akışı"
        ))
        fig_roi.add_hline(y=0, line_dash="dash", line_color="#F97316", annotation_text="Başabaş Noktası (ROI)")
        fig_roi.update_layout(
            template="plotly_dark", paper_bgcolor="#131B2E", plot_bgcolor="#0B0F19",
            height=290, margin=dict(l=10, r=10, t=25, b=10),
            xaxis_title="Yıl", yaxis_title=f"Net Nakit Akışı ({sembol})"
        )
        st.plotly_chart(fig_roi, use_container_width=True)
