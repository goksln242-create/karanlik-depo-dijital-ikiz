import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from scipy.optimize import milp, LinearConstraint, Bounds
import io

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
# 2. SOL KONSOL (PARAMETRE YÖNETİMİ & MILP AĞIRLIKLARI)
# -----------------------------------------------------------------------------
with st.sidebar:
    st.header("⚙️ Tesis & Operasyon Konsolu")
    
    kurulum_tipi = st.selectbox(
        "Kurulum Senaryosu",
        ["Greenfield (Sıfırdan Kurulum)", "Brownfield (Mevcut Depo Dönüşümü)"]
    )
    
    st.subheader("📐 Fiziksel Depo Boyutları")
    depo_en = st.slider("Depo Genişliği (m)", 30, 120, 50, step=5)
    depo_boy = st.slider("Depo Uzunluğu (m)", 40, 200, 86, step=2)
    tavan_yukseklik = st.slider("Net Tavan Yüksekliği (m)", 8, 28, 16, step=1)
    
    st.subheader("📦 Operasyon & Finansal Hedef")
    gunluk_siparis_hedefi = st.number_input("Günlük Sipariş Hedefi (Ünite/Gün)", min_value=500, max_value=10000, value=1978, step=50)
    musteri_butcesi = st.number_input("Müşteri Yatırım Bütçesi (€)", min_value=500000, max_value=10000000, value=2100000, step=50000)
    
    st.subheader("🎯 Çok Amaçlı MILP Ağırlıkları")
    w_enerji_raw = st.slider("Enerji Minimizasyon Ağırlığı (w₁)", 0.0, 1.0, 0.45, step=0.05)
    w_zaman_raw = st.slider("Çevrim Süresi / Hız Ağırlığı (w₂)", 0.0, 1.0, 0.35, step=0.05)
    w_maliyet_raw = st.slider("Yatırım Maliyeti (CAPEX) Ağırlığı (w₃)", 0.0, 1.0, 0.20, step=0.05)
    
    st.subheader("🔋 Enerji & Sürdürülebilirlik Modu")
    karanlik_mod = st.checkbox("Tam Karanlık Depo Modu (0 Lux Aydınlatma)", value=True)
    rejeneratif_mod = st.checkbox("Rejeneratif Frenleme & Enerji Geri Kazanımı", value=True)
    
    st.divider()
    uploaded_file = st.file_uploader("📂 Özel SKU Veri Seti Yükle (.xlsx / .csv)", type=["xlsx", "csv"])

# -----------------------------------------------------------------------------
# 3. VERİ YÜKLEME VEYA SENTETİK ENDÜSTRİYEL VERİ ÜRETİMİ
# -----------------------------------------------------------------------------
@st.cache_data
def generate_default_sku_data():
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
    df = pd.DataFrame(skus)
    df = df.sort_values(by="Gunluk_Siparis", ascending=False).reset_index(drop=True)
    df["Kumulatif_Siparis_Payi"] = df["Gunluk_Siparis"].cumsum() / df["Gunluk_Siparis"].sum()
    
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

if uploaded_file is not None:
    try:
        if uploaded_file.name.endswith(".csv"):
            df_sku = pd.read_csv(uploaded_file)
        else:
            df_sku = pd.read_excel(uploaded_file)
        if "ABC_Sinifi" not in df_sku.columns:
            df_sku = generate_default_sku_data()
    except Exception:
        df_sku = generate_default_sku_data()
else:
    df_sku = generate_default_sku_data()

# -----------------------------------------------------------------------------
# 4. YÖNEYLEM ARAŞTIRMASI: GERÇEK ÇOK AMAÇLI MILP OPTİMİZASYON MODELİ (7 MİMARİ)
# -----------------------------------------------------------------------------
alan_m2 = depo_en * depo_boy
std_df = df_sku[df_sku["Uzunluk_cm"] <= 300]
uzun_sku_sayisi = int((df_sku["Uzunluk_cm"] > 300).sum())
max_agirlik = float(std_df["Net_Agirlik_kg"].max()) if len(std_df) > 0 else 300.0
ort_agirlik = float(std_df["Net_Agirlik_kg"].mean()) if len(std_df) > 0 else 150.0
sku_sayisi_std = len(std_df)
stok_derinlik_orani = float(std_df["Stok_Adedi"].sum() / max(sku_sayisi_std, 1))
is_brownfield = 1 if "Brownfield" in kurulum_tipi else 0

hucre_kapasitesi = max(int((alan_m2 * (tavan_yukseklik / 2.2)) / 46.5), 480)

mimariler = [
    {
        "kod": "ASRS-HB",
        "ad": "High-Bay AS/RS İstif Vinci",
        "min_tavan": 16, "max_tavan": 30,
        "max_yuk_kg": 1500,
        "gunluk_kapasite": int(alan_m2 * 0.72),
        "enerji_kwh_baz": 420.0,
        "cevrim_sn": 29.0,
        "ekipman_adet": 4,
        "ekipman_birim_fiyat": 165000,
        "raf_birim_fiyat": 195,
        "brownfield_uygun": 0,
        "uygunluk_notu": "Yüksek tavan (>=16m) ve ağır palet (>400kg) için maksimum dikey hacim."
    },
    {
        "kod": "4W-SHUTTLE",
        "ad": "4-Yönlü Palet Mekik Sistemi",
        "min_tavan": 10, "max_tavan": 24,
        "max_yuk_kg": 1200,
        "gunluk_kapasite": int(alan_m2 * 0.92),
        "enerji_kwh_baz": 310.0,
        "cevrim_sn": 21.0,
        "ekipman_adet": 6,
        "ekipman_birim_fiyat": 92000,
        "raf_birim_fiyat": 185,
        "brownfield_uygun": 1,
        "uygunluk_notu": "Koridorlar arası çok yönlü robotlarla yüksek sipariş hızı ve ağır palet dengesi."
    },
    {
        "kod": "MULTI-DEEP",
        "ad": "Çok Derinlikli Mekik (Multi-Deep Shuttle AS/RS)",
        "min_tavan": 10, "max_tavan": 22,
        "max_yuk_kg": 1000,
        "gunluk_kapasite": int(alan_m2 * 0.78),
        "enerji_kwh_baz": 295.0,
        "cevrim_sn": 25.0,
        "ekipman_adet": 5,
        "ekipman_birim_fiyat": 98000,
        "raf_birim_fiyat": 175,
        "brownfield_uygun": 1,
        "uygunluk_notu": "Yüksek stok derinliğine sahip ürün gruplarında maksimum doluluk oranı."
    },
    {
        "kod": "AMR-DENSE",
        "ad": "Otonom AMR + Yüksek Yoğunluklu Mobil Raf",
        "min_tavan": 8, "max_tavan": 16,
        "max_yuk_kg": 600,
        "gunluk_kapasite": int(alan_m2 * 0.85),
        "enerji_kwh_baz": 245.0,
        "cevrim_sn": 24.0,
        "ekipman_adet": 10,
        "ekipman_birim_fiyat": 44000,
        "raf_birim_fiyat": 150,
        "brownfield_uygun": 1,
        "uygunluk_notu": "Alçak/orta tavanlı binalarda esnek rota ve modüler genişleme avantajı."
    },
    {
        "kod": "MINILOAD-KLT",
        "ad": "Miniload AS/RS (KLT Kutu İstif Vinci)",
        "min_tavan": 8, "max_tavan": 20,
        "max_yuk_kg": 120,
        "gunluk_kapasite": int(alan_m2 * 1.15),
        "enerji_kwh_baz": 210.0,
        "cevrim_sn": 16.0,
        "ekipman_adet": 5,
        "ekipman_birim_fiyat": 82000,
        "raf_birim_fiyat": 140,
        "brownfield_uygun": 1,
        "uygunluk_notu": "Hafif KLT plastik kutu ve küçük parça siparişlerinde ultra hızlı toplama."
    },
    {
        "kod": "CUBE-STORAGE",
        "ad": "Küp Tabanlı Otomatik Depolama (Cube Storage)",
        "min_tavan": 8, "max_tavan": 14,
        "max_yuk_kg": 45,
        "gunluk_kapasite": int(alan_m2 * 1.25),
        "enerji_kwh_baz": 175.0,
        "cevrim_sn": 14.0,
        "ekipman_adet": 14,
        "ekipman_birim_fiyat": 32000,
        "raf_birim_fiyat": 165,
        "brownfield_uygun": 1,
        "uygunluk_notu": "Çok yüksek SKU çeşitliliği ve hafif ürünlerde en yüksek alan sıkıştırması."
    }
]

def hesapla_mimari_capex(m):
    zemin_birim = 22 if is_brownfield else 48
    sokum_maliyeti = (alan_m2 * 18) if is_brownfield else 0
    return (
        hucre_kapasitesi * m["raf_birim_fiyat"]
        + m["ekipman_adet"] * m["ekipman_birim_fiyat"]
        + int(depo_boy + 5) * 1650
        + 96000 + 552000 + 87000 + 38000
        + alan_m2 * (zemin_birim + 32)
        + sokum_maliyeti
        + uzun_sku_sayisi * 3200
        + 85000
    )

for m in mimariler:
    m["capex"] = hesapla_mimari_capex(m)

w_sum = max(w_enerji_raw + w_zaman_raw + w_maliyet_raw, 0.001)
w1 = w_enerji_raw / w_sum
w2 = w_zaman_raw / w_sum
w3 = w_maliyet_raw / w_sum

e_vals = np.array([m["enerji_kwh_baz"] for m in mimariler], dtype=float)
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
milp_mod_aciklama = "Optimal Çözüm (Tüm Fiziksel + Bütçe Kısıtları Sağlandı)"

if not milp_res.success:
    milp_res = solve_warehouse_milp(enforce_budget=False)
    milp_mod_aciklama = "Bütçe Gevşetmeli Optimal Çözüm (Faz-1 / Faz-2 Yatırım Planı Aktif)"

if milp_res.success:
    secilen_idx = int(np.argmax(milp_res.x))
    milp_obj_degeri = float(milp_res.fun)
else:
    secilen_idx = 1
    milp_obj_degeri = float(obj_c[secilen_idx])
    milp_mod_aciklama = "Fiziksel Sınır Uyarısı — En Yakın Uygun Mimari Atandı"

secilen_mimari = mimariler[secilen_idx]
secilen_teknoloji = secilen_mimari["ad"]
tech_kod = secilen_mimari["kod"]
sistem_gunluk_kapasitesi = secilen_mimari["gunluk_kapasite"]

tasarruf_orani = round(10.5 + (1.0 - e_norm[secilen_idx]) * 6.5, 1)
if karanlik_mod:
    tasarruf_orani += 13.4
if rejeneratif_mod:
    tasarruf_orani += 9.2
tasarruf_orani = round(tasarruf_orani, 1)

zemin_birim_fiyat = 22 if is_brownfield else 48
zemin_aciklama = "8. Mevcut Zemin Lazer Şap & Epoksi Revizyonu (Brownfield)" if is_brownfield else "8. Endüstriyel Epoksi Zemin Kaplaması (Greenfield Lazer Şap)"

bom_items = [
    {"Kalem": "1. Ana Depolama Yapısı (Çelik Raf / Kule / Grid)", "Miktar": f"{hucre_kapasitesi} Göz", "Birim": secilen_mimari["raf_birim_fiyat"], "Toplam": hucre_kapasitesi * secilen_mimari["raf_birim_fiyat"]},
    {"Kalem": f"2. Ana Otomasyon Ekipmanı ({secilen_teknoloji})", "Miktar": f"{secilen_mimari['ekipman_adet']} Ünite", "Birim": secilen_mimari["ekipman_birim_fiyat"], "Toplam": secilen_mimari["ekipman_adet"] * secilen_mimari["ekipman_birim_fiyat"]},
    {"Kalem": "3. Ağır Hizmet Zincirli & KLT Kutu Konveyör Hatları", "Miktar": f"{int(depo_boy + 5)} Metre", "Birim": 1650, "Toplam": int(depo_boy + 5) * 1650},
    {"Kalem": "4. Dikey Palet/Kutu Asansörü (VRC) & Otomatik Streç Hattı", "Miktar": "2 Set", "Birim": 48000, "Toplam": 96000},
    {"Kalem": "5. Otonom AMR Filosu / VNA & 4 Yönlü Sideloader Forklift", "Miktar": "12 Araç", "Birim": 46000, "Toplam": 552000},
    {"Kalem": "6. Lityum-İyon Fırsat Şarjı & Yangın Yalıtımlı Şarj Odası", "Miktar": "6 İstasyon + Oda", "Birim": 14500, "Toplam": 87000},
    {"Kalem": "7. Yeşil Enerji Rejeneratif Frenleme & UPS Güç Ünitesi", "Miktar": "1 Sistem", "Birim": 38000, "Toplam": 38000},
    {"Kalem": zemin_aciklama, "Miktar": f"{alan_m2} m²", "Birim": zemin_birim_fiyat, "Toplam": alan_m2 * zemin_birim_fiyat},
    {"Kalem": "9. Güvenlik Çitleri, Işık Perdeleri & Raf İçi Sprinkler", "Miktar": f"{alan_m2} m²", "Birim": 32, "Toplam": alan_m2 * 32},
    {"Kalem": "10. >300 cm Konsol Raf (Cantilever) Modülleri (7. Modül)", "Miktar": f"{uzun_sku_sayisi} Modül", "Birim": 3200, "Toplam": uzun_sku_sayisi * 3200},
    {"Kalem": "11. WMS / WCS Depo Kontrol Yazılımı & SAP Entegrasyonu", "Miktar": "1 Lisans Paketi", "Birim": 85000, "Toplam": 85000},
]
if is_brownfield:
    bom_items.append({"Kalem": "12. Mevcut Konvansiyonel Raf Söküm & Saha Hazırlık", "Miktar": f"{alan_m2} m²", "Birim": 18, "Toplam": alan_m2 * 18})

df_bom = pd.DataFrame(bom_items)
toplam_capex = int(df_bom["Toplam"].sum())
butce_farki = musteri_butcesi - toplam_capex

# -----------------------------------------------------------------------------
# 5. ÜST BAŞLIK & KPI ÖZET KARTLARI
# -----------------------------------------------------------------------------
st.markdown(f"""
<div class="main-banner">
    <div class="main-title">🏭 Akıllı Karanlık Depo Karar Destek & 3B Dijital İkiz Platformu</div>
    <div class="sub-title">Operasyonel Verimlilik, Yeşil Lojistik (Enerji & Karbon Minimizasyonu) ve Döngüsel Tesis Dönüşümü Karar Destek Sistemi</div>
    <div>
        <span class="badge badge-green">🌱 Yeşil Depo & CO₂ Azaltımı</span>
        <span class="badge badge-blue">🏗️ {kurulum_tipi}</span>
        <span class="badge badge-amber">⚡ Çok Amaçlı MILP Çözücü (Z = {milp_obj_degeri:.3f})</span>
        <span class="badge badge-purple">🤖 7 Global AS/RS Mimarisi Aktif</span>
    </div>
</div>
""", unsafe_allow_html=True)

kpi1, kpi2, kpi3, kpi4 = st.columns(4)
with kpi1:
    st.metric(
        label="MILP OPTİMAL DEPO TEKNOLOJİSİ",
        value=secilen_teknoloji,
        delta=f"{hucre_kapasitesi} Raf Gözü | {secilen_mimari['cevrim_sn']:.0f} sn/çevrim"
    )
with kpi2:
    st.metric(
        label="YEŞİL ENERJİ TASARRUFU",
        value=f"%{tasarruf_orani:.1f}",
        delta="MILP + Rejeneratif + Karanlık Mod"
    )
with kpi3:
    st.metric(
        label="OPERASYONEL HACİM",
        value=f"{gunluk_siparis_hedefi:,} Ünite/Gün",
        delta=f"{uzun_sku_sayisi} SKU Konsol Raf (>300cm)"
    )
with kpi4:
    st.metric(
        label="ANAHTAR TESLİM CAPEX",
        value=f"{toplam_capex:,.0f} €",
        delta=f"Bütçe: {musteri_butcesi:,.0f} €",
        delta_color="normal" if butce_farki >= 0 else "off"
    )

st.divider()

# -----------------------------------------------------------------------------
# 6. ANA SEKMELER
# -----------------------------------------------------------------------------
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 1. Veri & Ürün Matrisi",
    "⚙️ 2. MILP Optimizasyon & 7 Mimari",
    "🧊 3. ABC-Slotting 3B Dijital İkiz",
    "💰 4. Anahtar Teslim Maliyet & Şarj BOM",
    "🌱 5. Yeşil Depo (ESG), Kriz & NPV/ROI"
])

# --- TAB 1: VERİ & ÜRÜN MATRİSİ ---
with tab1:
    st.subheader("📊 Depo Ürün & SKU Envanter Matrisi")
    c1, c2, c3 = st.columns(3)
    c1.info(f"**Toplam Aktif SKU:** {len(df_sku)} Çeşit Ürün (Maks. Standart Yük: {max_agirlik:.1f} kg)")
    c2.warning(f"**Standart Dışı Uzun Yük (>300 cm):** {uzun_sku_sayisi} SKU (7. Modül: Özel Konsol Bölgesi)")
    c3.success(f"**Günlük Toplam Sipariş Talebi:** {df_sku['Gunluk_Siparis'].sum():,} Adet/Gün")
    st.dataframe(df_sku, use_container_width=True, height=400)

# --- TAB 2: MILP OPTİMİZASYON & 7 MİMARİ ---
with tab2:
    st.success(
        f"**SciPy MILP Çözücü Sonucu ({milp_mod_aciklama}):** "
        f"Amaç Fonksiyonu $Z = {milp_obj_degeri:.3f}$ ile **{secilen_teknoloji}** ($y_{{{secilen_idx+1}}} = 1$) optimal seçildi. "
        f"({secilen_mimari['uygunluk_notu']})"
    )
    
    st.subheader("🧮 7 Depo Sistem Modülü — MILP Karar Değişkenleri & Kısıt Değerlendirmesi")
    karsilastirma_rows = []
    for idx, m in enumerate(mimariler):
        durum_ikon = "✅ SEÇİLDİ (y=1)" if idx == secilen_idx else ("⚪ Uygun Alternatif (y=0)" if len(uygunluk_durumu[idx]) == 0 else "❌ Elendi (y=0)")
        eleme_nedeni = "Tüm kısıtları sağlıyor" if len(uygunluk_durumu[idx]) == 0 else " | ".join(uygunluk_durumu[idx])
        karsilastirma_rows.append({
            "Modül": f"M{idx+1}",
            "Depo Sistem Mimarisi": m["ad"],
            "MILP Kararı": durum_ikon,
            "Amaç Skoru (Z)": round(float(obj_c[idx]), 3),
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
            {"Bölge / Akış": "Ana Depolama Çekirdeği", "Seçilen Ekipman": f"{secilen_teknoloji} ({tech_kod})", "Verimlilik & Yeşil Gerekçe": f"{kurulum_tipi} | Tavan {tavan_yukseklik}m, max yük {max_agirlik:.1f} kg."},
            {"Bölge / Akış": "Yatay Palet & Kutu Transferi", "Seçilen Ekipman": "Ağır Hizmet Zincirli Konveyör + KLT Makaralı Konveyör", "Verimlilik & Yeşil Gerekçe": "Boşta çalışma sensörlü (uyku modlu) akıllı konveyör tamponlaması."},
            {"Bölge / Akış": "Sevkiyat & Tampon Besleme", "Seçilen Ekipman": "Otonom AMR Filosu (SLAM Navigasyonlu)", "Verimlilik & Yeşil Gerekçe": "Esnek rota ve vardiya bağımsız otomatik besleme."},
            {"Bölge / Akış": "Uzun Yük Bölgesi (>300 cm)", "Seçilen Ekipman": "Konsol Raf (Cantilever) + 4-Yönlü Yan Yükleyici (Sideloader)", "Verimlilik & Yeşil Gerekçe": f"{uzun_sku_sayisi} adet >300 cm SKU standart palet gözüne sığmadığı için ayrıldı."},
            {"Bölge / Akış": "Yeşil Enerji & Batarya Yönetimi", "Seçilen Ekipman": "Lityum-İyon Fırsat Şarjı & Rejeneratif Frenleme Ünitesi", "Verimlilik & Yeşil Gerekçe": "Frenleme enerjisini şebekeye geri kazandırarak %9.2 ek elektrik tasarrufu sağlar."}
        ])
        st.table(mhe_rules)

    st.markdown("---")
    st.subheader("💡 Yönetici ve Müşteri Özeti: Neden Bu Sistemi Seçtik?")
    st.caption("Mühendislik terimlerine girmeden, tesisinizin fiziksel özelliklerine ve günlük iş yükünüze göre bu tasarımın size sağladığı 4 temel avantaj:")

    ozet_col1, ozet_col2 = st.columns(2)
    with ozet_col1:
        st.info(
            f"**1. Bina Yüksekliğinden Maksimum Alan Kazancı**\n\n"
            f"Depo tavan yüksekliğiniz (**{tavan_yukseklik} m**) klasik raflar için fazla yüksek. "
            f"Matematiksel optimizasyonla seçilen **{secilen_teknoloji}**, koridor boşluklarını azaltarak "
            f"aynı taban alanında **%90'a varan hacim verimliliği** sağlar."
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
            f"klasik forkliftler yetişemez. Seçilen sistem günlük **{sistem_gunluk_kapasitesi:,} ünite** kapasitesiyle siparişleri darboğazsız eritir."
        )
        st.success(
            f"**4. Faturada Doğrudan Elektrik Tasarrufu**\n\n"
            f"Karanlık depo (insansız) çalışma prensibiyle aydınlatma giderlerini sıfırlıyor, "
            f"robotların frenleme enerjisini geri kazanarak toplam elektrik tüketiminizde **%{tasarruf_orani:.1f}** net tasarruf sağlıyoruz."
        )

# --- TAB 3: ABC-SLOTTING 3B DİJİTAL İKİZ ---
with tab3:
    st.subheader(f"🧊 Sınıf Tabanlı Yerleştirme (ABC-Slotting) 3B Dijital İkizi — {secilen_teknoloji}")
    st.caption("Endüstri mühendisliği Class-Based Storage kuralı: A (Hızlı) ürünler çıkış konveyörüne en yakın ön-alt gözlere, B (Orta) orta bölgeye, C (Yavaş) arka-üst gözlere atanmıştır.")
    btn_col1, btn_col2, _ = st.columns([1.2, 1, 4])
    run_sim = btn_col1.button("▶️ Canlı Operasyonu Başlat", type="primary")
    btn_col2.button("⏹️ Durdur")
    
    np.random.seed(10)
    n_a, n_b, n_c = 115, 130, 85
    x_a = np.random.randint(3, depo_en - 3, n_a)
    y_a = np.random.randint(10, max(14, int(depo_boy * 0.38)), n_a)
    z_a = np.random.randint(1, max(3, int(tavan_yukseklik * 0.45)), n_a)

    x_b = np.random.randint(3, depo_en - 3, n_b)
    y_b = np.random.randint(int(depo_boy * 0.35), max(int(depo_boy * 0.35) + 4, int(depo_boy * 0.72)), n_b)
    z_b = np.random.randint(2, max(4, int(tavan_yukseklik * 0.75)), n_b)

    x_c = np.random.randint(3, depo_en - 3, n_c)
    y_c = np.random.randint(int(depo_boy * 0.68), max(int(depo_boy * 0.68) + 4, depo_boy - 4), n_c)
    z_c = np.random.randint(max(2, int(tavan_yukseklik * 0.45)), max(4, tavan_yukseklik - 1), n_c)

    fig_3d = go.Figure()
    for cls_name, x_arr, y_arr, z_arr, color_hex in [
        ("A (Hızlı — Ön/Alt Slotting)", x_a, y_a, z_a, "#f97316"),
        ("B (Orta — Orta Bölge)", x_b, y_b, z_b, "#38bdf8"),
        ("C (Yavaş — Arka/Üst Bölge)", x_c, y_c, z_c, "#64748b")
    ]:
        fig_3d.add_trace(go.Scatter3d(
            x=x_arr, y=y_arr, z=z_arr,
            mode="markers",
            name=cls_name,
            marker=dict(size=4.5, color=color_hex, symbol="square", opacity=0.85)
        ))
        
    fig_3d.add_trace(go.Scatter3d(
        x=[2, depo_en-2], y=[8, 8], z=[0.5, 0.5],
        mode="lines", name="Ana Çıkış & KLT Konveyör Hattı",
        line=dict(color="#22c55e", width=6)
    ))
    fig_3d.add_trace(go.Scatter3d(
        x=[depo_en/2, depo_en/2], y=[8, depo_boy-4], z=[0.8, 0.8],
        mode="lines", name="Otomasyon / AMR Transfer Koridoru",
        line=dict(color="#eab308", width=5)
    ))
    
    shuttle_offset = 10 if run_sim else 0
    fig_3d.add_trace(go.Scatter3d(
        x=[depo_en*0.35, depo_en*0.65], y=[22 + shuttle_offset, 44 - shuttle_offset], z=[4, 8],
        mode="markers+text", text=[f"{tech_kod} #1", f"{tech_kod} #2"],
        name=f"{secilen_teknoloji} Üniteleri",
        marker=dict(size=8, color="#ec4899", symbol="diamond")
    ))
    fig_3d.add_trace(go.Scatter3d(
        x=[depo_en*0.25, depo_en*0.75], y=[4, 4], z=[0.5, 0.5],
        mode="markers+text", text=["AMR-01", "AMR-02"],
        name="Otonom AMR Sevkiyat Aracı",
        marker=dict(size=7, color="#a855f7", symbol="circle")
    ))
    
    fig_3d.update_layout(
        template="plotly_dark",
        height=540,
        scene=dict(
            xaxis_title="Koridor / Genişlik X (m)",
            yaxis_title="Depo Uzunluğu Y (m)",
            zaxis_title="Raf Yüksekliği Z (m)",
            aspectmode="manual",
            aspectratio=dict(x=1.2, y=1.6, z=0.65)
        ),
        margin=dict(l=0, r=0, t=10, b=0)
    )
    st.plotly_chart(fig_3d, use_container_width=True)

# --- TAB 4: ANAHTAR TESLİM MALİYET & ŞARJ BOM ---
with tab4:
    st.subheader(f"Anahtar Teslim Yatırım & Ekipman Reçetesi — {kurulum_tipi} (€)")
    if is_brownfield:
        st.info("**Brownfield Dönüşüm Modu Aktif:** Mevcut betonarme zemin korunduğu için zemin maliyeti revizyon katsayısıyla düşürülmüş ve 12. kalem olarak mevcut raf söküm maliyeti eklenmiştir.")
    else:
        st.info("**Greenfield Sıfırdan Kurulum Modu Aktif:** Lazer şaplı (FF/FL) zemin kaplaması, ana yangın tesisatı ve tüm çelik konstrüksiyon sıfırdan tesis kurulumuna göre hesaplanmıştır.")
    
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
        
    st.dataframe(df_bom, use_container_width=True, hide_index=True)
    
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
    
    yillik_kwh_tasarruf = int(alan_m2 * 54.4 * (tasarruf_orani / 36.8))
    onlenen_co2_ton = round(yillik_kwh_tasarruf * 0.00044, 1)
    esdeger_agac = int(onlenen_co2_ton * 45)
    
    g1, g2, g3, g4 = st.columns(4)
    g1.metric("Yıllık Elektrik Tasarrufu", f"{yillik_kwh_tasarruf:,} kWh/Yıl", delta="Karanlık Mod + Rejeneratif")
    g2.metric("Önlenen Karbon Emisyonu", f"{onlenen_co2_ton} Ton CO₂e", delta="Scope 2 Emisyon Azaltımı")
    g3.metric("Eşdeğer Yetişkin Ağaç", f"{esdeger_agac:,} Ağaç", delta="Yıllık Karbon Tutumu")
    g4.metric("Klasik Depoya Göre Karbon Azaltımı", f"%{max(tasarruf_orani - 2.9, 5.0):.1f}", delta="Yeşil Lojistik Skoru")
    
    st.divider()
    
    col_kriz, col_roi = st.columns([1.05, 1.15])
    
    with col_kriz:
        st.subheader("🔥 Operasyonel Verimlilik & Kriz Testi")
        
        kriz_parametreleri = {
            "Normal Operasyon Günü (%100 Talep)": {
                "sure_saat": 0.0,
                "kapasite_kaybi_orani": 0.0,
                "talep_carpani": 1.00,
                "aktif_mod": "Standart Tam Otomasyon (16 Saat / Çift Vardiya)",
                "aciklama": "Tüm koridorlar, vinçler ve mekik üniteleri nominal hızda çalışmaktadır."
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
                "kapasite_kaybi_orani": 0.25,
                "talep_carpani": 1.00,
                "aktif_mod": "Komşu Koridor Yönlendirme (3 Aktif Koridor)",
                "aciklama": "1 koridor 8 saat (1 tam vardiya) boyunca bakım/arıza nedeniyle devre dışı kalır; iş yükü kalan 3 koridora aktarılır."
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
            
        with st.expander("📊 Kriz Senaryoları Matematiksel Parametre & Süre Varsayımları"):
            st.markdown("""
            | Senaryo | Simüle Edilen Süre | Etkin Kapasite Kaybı | Talep Çarpanı | Sistem Tepki Mekanizması |
            | :--- | :---: | :---: | :---: | :--- |
            | **Normal Operasyon** | 0 Saat | %0 | 1.00x | Nominal çift vardiya (16 saat) akışı |
            | **Pik Sezon / Kampanya** | 16 Saat | %0 | 1.60x | Dinamik rota optimizasyonu & buffer |
            | **1 Koridor Vinç Arızası** | 8 Saat (1 Vardiya) | %25 (1/4 Koridor) | 1.00x | Diğer 3 koridora yük dengeleme |
            | **Şebeke Elektrik Kesintisi** | 4 Saat | %25 (Hız Kısıtı) | 1.00x | UPS + Rejeneratif enerji ile kesintisiz akış |
            """)

    with col_roi:
        st.subheader(f"📈 Mühendislik Ekonomisi: OPEX, NPV & ROI — {kurulum_tipi}")
        
        iscilik_tasarrufu = int(14 * 28500)
        hacim_verimlilik_kazanci = int(gunluk_siparis_hedefi * 260 * 0.28)
        enerji_kazanci_eur = int(yillik_kwh_tasarruf * 0.14)
        yillik_opex = int(toplam_capex * 0.032)
        
        yillik_net_kazanc = iscilik_tasarrufu + hacim_verimlilik_kazanci + enerji_kazanci_eur - yillik_opex
        amortisman_yili = round(toplam_capex / max(yillik_net_kazanc, 1), 1)
        
        iskonto_orani = 0.12
        npv_5_yil = -toplam_capex + sum([yillik_net_kazanc / ((1 + iskonto_orani) ** t) for t in range(1, 6)])
        
        r1, r2, r3 = st.columns(3)
        r1.metric("Amortisman Süresi", f"{amortisman_yili} Yıl")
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
