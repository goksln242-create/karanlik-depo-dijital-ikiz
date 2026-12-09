import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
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
# 2. SOL KONSOL (PARAMETRE YÖNETİMİ & DOSYA YÜKLEME)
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
    musteri_butcesi = st.number_input("Müşteri Yatırım Bütçesi (€)", min_value=500000, max_value=10000000, value=1850000, step=50000)
    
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
        # İlk 11 SKU standart dışı uzun yük (>300 cm)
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
# 4. MÜHENDİSLİK KARAR MOTORU & HESAPLAMALAR
# -----------------------------------------------------------------------------
alan_m2 = depo_en * depo_boy
uzun_sku_sayisi = int((df_sku["Uzunluk_cm"] > 300).sum())
max_agirlik = df_sku[df_sku["Uzunluk_cm"] <= 300]["Net_Agirlik_kg"].max()
max_yukseklik_cm = df_sku[df_sku["Uzunluk_cm"] <= 300]["Yukseklik_cm"].max()

if tavan_yukseklik >= 18 and max_agirlik > 400:
    secilen_teknoloji = "High-Bay AS/RS İstif Vinci"
    tech_kod = "ASRS-HB"
elif alan_m2 >= 3000 and tavan_yukseklik >= 12:
    secilen_teknoloji = "4-Yönlü Palet Mekik Sistemi"
    tech_kod = "4W-SHUTTLE"
else:
    secilen_teknoloji = "Otonom AMR + Yüksek Yoğunluklu Mobil Raf"
    tech_kod = "AMR-DENSE"

hucre_kapasitesi = int((alan_m2 * (tavan_yukseklik / 2.2)) / 46.5)
hucre_kapasitesi = max(hucre_kapasitesi, 480)

# Enerji tasarruf oranı
tasarruf_orani = 14.2
if karanlik_mod:
    tasarruf_orani += 13.4
if rejeneratif_mod:
    tasarruf_orani += 9.2

# CAPEX & BOM Kalemleri
bom_items = [
    {"Kalem": "1. Ana Depolama Yapısı (Çelik Raf / Kızgara / Kule)", "Miktar": f"{hucre_kapasitesi} Göz", "Birim": 185, "Toplam": hucre_kapasitesi * 185},
    {"Kalem": f"2. Ana Otomasyon Ekipmanı ({secilen_teknoloji})", "Miktar": "4 Ünite", "Birim": 128000, "Toplam": 512000},
    {"Kalem": "3. Ağır Hizmet Zincirli & KLT Kutu Konveyör Hatları", "Miktar": f"{int(depo_boy + 5)} Metre", "Birim": 1650, "Toplam": int(depo_boy + 5) * 1650},
    {"Kalem": "4. Dikey Palet/Kutu Asansörü (VRC) & Otomatik Streç Hattı", "Miktar": "2 Set", "Birim": 48000, "Toplam": 96000},
    {"Kalem": "5. Otonom AMR Filosu / VNA & 4 Yönlü Sideloader Forklift", "Miktar": "12 Araç", "Birim": 46000, "Toplam": 552000},
    {"Kalem": "6. Lityum-İyon Fırsat Şarjı & Yangın Yalıtımlı Şarj Odası", "Miktar": "6 İstasyon + Oda", "Birim": 14500, "Toplam": 87000},
    {"Kalem": "7. Yeşil Enerji Rejeneratif Frenleme & UPS Güç Ünitesi", "Miktar": "1 Sistem", "Birim": 38000, "Toplam": 38000},
    {"Kalem": "8. Endüstriyel Epoksi Zemin Kaplaması (Lazer Şap / Tamir)", "Miktar": f"{alan_m2} m²", "Birim": 48, "Toplam": alan_m2 * 48},
    {"Kalem": "9. Güvenlik Çitleri, Işık Perdeleri & Raf İçi Sprinkler", "Miktar": f"{alan_m2} m²", "Birim": 32, "Toplam": alan_m2 * 32},
    {"Kalem": f"10. >300 cm Konsol Raf (Cantilever) Modülleri", "Miktar": f"{uzun_sku_sayisi} Modül", "Birim": 3200, "Toplam": uzun_sku_sayisi * 3200},
    {"Kalem": "11. WMS / WCS Depo Kontrol Yazılımı & SAP Entegrasyonu", "Miktar": "1 Lisans Paketi", "Birim": 85000, "Toplam": 85000},
]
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
        <span class="badge badge-amber">⚡ Çift Amaçlı MILP (Enerji-Zaman)</span>
        <span class="badge badge-purple">🤖 7 Farklı Global AS/RS Mimarisi</span>
    </div>
</div>
""", unsafe_allow_html=True)

kpi1, kpi2, kpi3, kpi4 = st.columns(4)
with kpi1:
    st.metric(
        label="SEÇİLEN DEPO TEKNOLOJİSİ",
        value=secilen_teknoloji,
        delta=f"{hucre_kapasitesi} Raf Gözü Kapasitesi"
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
    "⚙️ 2. Teknoloji & Verimlilik Seçimi",
    "🧊 3. Hareketli 3B Dijital İkiz",
    "💰 4. Anahtar Teslim Maliyet & Şarj BOM",
    "🌱 5. Yeşil Depo (ESG), Kriz & ROI"
])

# --- TAB 1: VERİ & ÜRÜN MATRİSİ ---
with tab1:
    st.subheader("📊 Depo Ürün & SKU Envanter Matrisi")
    c1, c2, c3 = st.columns(3)
    c1.info(f"**Toplam Aktif SKU:** {len(df_sku)} Çeşit Ürün")
    c2.warning(f"**Standart Dışı Uzun Yük (>300 cm):** {uzun_sku_sayisi} SKU (Özel Konsol Bölgesi)")
    c3.success(f"**Günlük Toplam Sipariş Talebi:** {df_sku['Gunluk_Siparis'].sum():,} Adet/Gün")
    st.dataframe(df_sku, use_container_width=True, height=400)

# --- TAB 2: TEKNOLOJİ & VERİMLİLİK SEÇİMİ ---
with tab2:
    st.success(
        f"**Mühendislik Karar Motoru Sonucu:** [{kurulum_tipi}] Ağır paletlerin koridorlar arası çok yönlü robotlarla esnek erişimi için **{secilen_teknoloji} AS/RS** seçildi."
    )
    col_t2_1, col_t2_2 = st.columns([1.05, 1.15])
    
    with col_t2_1:
        st.subheader("1. ABC-Pareto Hız & Ağırlık Dağılımı")
        fig_abc = px.scatter(
            df_sku[df_sku["Uzunluk_cm"] <= 300],
            x="Net_Agirlik_kg",
            y="Gunluk_Siparis",
            color="ABC_Sinifi",
            size="Stok_Adedi",
            hover_name="Urun_Adi",
            color_discrete_map={"A (Hızlı)": "#f97316", "B (Orta)": "#38bdf8", "C (Yavaş)": "#64748b"},
            template="plotly_dark"
        )
        fig_abc.update_layout(height=420, margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig_abc, use_container_width=True)
        
    with col_t2_2:
        st.subheader("2. Malzeme Elleçleme Zinciri (MHE) Seçim Kuralları")
        mhe_rules = pd.DataFrame([
            {"Bölge / Akış": "Ana Depolama Çekirdeği", "Seçilen Ekipman": f"{secilen_teknoloji} (4-Way Pallet Shuttle AS/RS)", "Verimlilik & Yeşil Gerekçe": f"{kurulum_tipi} | Tavan {tavan_yukseklik}m, max yük {max_agirlik:.1f} kg."},
            {"Bölge / Akış": "Yatay Palet & Kutu Transferi", "Seçilen Ekipman": "Ağır Hizmet Zincirli Konveyör + KLT Makaralı Konveyör", "Verimlilik & Yeşil Gerekçe": "Boşta çalışma sensörlü (uyku modlu) akıllı konveyör tamponlaması."},
            {"Bölge / Akış": "Sevkiyat & Tampon Besleme", "Seçilen Ekipman": "Otonom AMR Filosu (SLAM Navigasyonlu)", "Verimlilik & Yeşil Gerekçe": "Esnek rota ve vardiya bağımsız otomatik besleme."},
            {"Bölge / Akış": "Uzun Yük Bölgesi (>300 cm)", "Seçilen Ekipman": "Konsol Raf (Cantilever) + 4-Yönlü Yan Yükleyici (Sideloader)", "Verimlilik & Yeşil Gerekçe": f"{uzun_sku_sayisi} adet >300 cm SKU standart palet gözüne sığmadığı için ayrıldı."},
            {"Bölge / Akış": "Yeşil Enerji & Batarya Yönetimi", "Seçilen Ekipman": "Lityum-İyon Fırsat Şarjı & Rejeneratif Frenleme Ünitesi", "Verimlilik & Yeşil Gerekçe": "Frenleme enerjisini şebekeye geri kazandırarak %9.4 ek elektrik tasarrufu sağlar."}
        ])
        st.table(mhe_rules)

    # --- YÖNETİCİ VE MÜŞTERİ ÖZET KARTI (2. SEKME EN ALTI) ---
    st.markdown("---")
    st.subheader("💡 Yönetici ve Müşteri Özeti: Neden Bu Sistemi Seçtik?")
    st.caption("Mühendislik terimlerine girmeden, tesisinizin fiziksel özelliklerine ve günlük iş yükünüze göre bu tasarımın size sağladığı 4 temel avantaj:")

    ozet_col1, ozet_col2 = st.columns(2)
    with ozet_col1:
        st.info(
            f"**1. Bina Yüksekliğinden Maksimum Alan Kazancı**\n\n"
            f"Depo tavan yüksekliğiniz (**{tavan_yukseklik} m**) klasik raflar için fazla yüksek. "
            f"Koridor boşluklarını ortadan kaldıran dikey robotik mimari ile aynı taban alanında "
            f"**%90'a varan hacim verimliliği** sağlıyoruz."
        )
        st.info(
            f"**2. Standart Dışı Uzun Ürünlere Özel Çözüm**\n\n"
            f"Portföyünüzdeki 3 metreden uzun (**{uzun_sku_sayisi} çeşit**) özel ürünlerin ana otomasyon "
            f"hattını kilitlememesi için, bu ürünleri ayrı bir **Konsol Raf (Cantilever)** bölgesinde güvenle depolayıp yönetiyoruz."
        )

    with ozet_col2:
        st.success(
            f"**3. Yüksek Hız ve Ağır Yük Dengesi**\n\n"
            f"Günlük yüksek sevkiyat hızınıza (**{gunluk_siparis_hedefi:,} ünite/gün**) ve ağır palet yapınıza (**{max_agirlik:.1f} kg'a kadar**) "
            f"klasik forkliftler yetişemez. Seçilen otomasyon mimarisi, tıkanma yaşatmadan tüm siparişleri vardiya içinde eritir."
        )
        st.success(
            f"**4. Faturada Doğrudan Elektrik Tasarrufu**\n\n"
            f"Karanlık depo (insansız) çalışma prensibiyle aydınlatma giderlerini sıfırlıyor, "
            f"robotların frenleme enerjisini geri kazanarak toplam elektrik tüketiminizde **%{tasarruf_orani:.1f}** net tasarruf sağlıyoruz."
        )

# --- TAB 3: HAREKETLİ 3B DİJİTAL İKİZ ---
with tab3:
    st.subheader(f"🧊 Canlı 3B Tesis Dijital İkizi — {secilen_teknoloji} (4-Way Pallet Shuttle AS/RS)")
    btn_col1, btn_col2, _ = st.columns([1.2, 1, 4])
    run_sim = btn_col1.button("▶️ Canlı Operasyonu Başlat", type="primary")
    btn_col2.button("⏹️ Durdur")
    
    np.random.seed(10)
    n_cells = 320
    x_vals = np.random.randint(2, depo_en - 2, n_cells)
    y_vals = np.random.randint(10, depo_boy - 5, n_cells)
    z_vals = np.random.randint(1, tavan_yukseklik - 1, n_cells)
    classes = np.random.choice(["A (Hızlı)", "B (Orta)", "C (Yavaş)"], n_cells, p=[0.35, 0.40, 0.25])
    
    fig_3d = go.Figure()
    for cls_name, color_hex in [("A (Hızlı)", "#f97316"), ("B (Orta)", "#38bdf8"), ("C (Yavaş)", "#64748b")]:
        mask = classes == cls_name
        fig_3d.add_trace(go.Scatter3d(
            x=x_vals[mask], y=y_vals[mask], z=z_vals[mask],
            mode="markers",
            name=f"Depolama Hücreleri — {cls_name}",
            marker=dict(size=4.5, color=color_hex, symbol="square", opacity=0.85)
        ))
        
    # Konveyör & AMR Hatları
    fig_3d.add_trace(go.Scatter3d(
        x=[2, depo_en-2], y=[8, 8], z=[0.5, 0.5],
        mode="lines", name="Ağır Zincirli & KLT Konveyör Hattı",
        line=dict(color="#22c55e", width=6)
    ))
    fig_3d.add_trace(go.Scatter3d(
        x=[depo_en/2, depo_en/2], y=[8, depo_boy-4], z=[0.8, 0.8],
        mode="lines", name="Otomasyon / AMR Hareket Hattı",
        line=dict(color="#eab308", width=5)
    ))
    
    # Aktif Mekik & AMR Noktaları
    shuttle_offset = 12 if run_sim else 0
    fig_3d.add_trace(go.Scatter3d(
        x=[depo_en*0.35, depo_en*0.65], y=[25 + shuttle_offset, 48 - shuttle_offset], z=[4, 9],
        mode="markers+text", text=["4-Yönlü Mekik #1", "4-Yönlü Mekik #2"],
        name="4-Yönlü Palet Mekik Sistemi Üniteleri",
        marker=dict(size=8, color="#ec4899", symbol="diamond")
    ))
    fig_3d.add_trace(go.Scatter3d(
        x=[depo_en*0.25, depo_en*0.75], y=[4, 4], z=[0.5, 0.5],
        mode="markers+text", text=["AMR-01", "AMR-02"],
        name="Otonom AMR Transfer Aracı",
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
    st.info(f"**{kurulum_tipi} Modu Aktif:** Lazer şaplı (FF/FL) zemin kaplaması, ana yangın tesisatı ve tüm çelik konstrüksiyon sıfırdan tesis kurulumuna göre hesaplanmıştır.")
    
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
        st.warning(f"**Faz-1 / Faz-2 Yatırım Planı:** Mevcut bütçe toplam tesisin **%{faz1_orani}**'ini hemen kurmaya yeterlidir. Faz-1'de altyapı, zemin, WMS ve 3 koridor devreye alınıp kalan koridorlar 12 ay içinde Faz-2 olarak eklenebilir.")
        
    st.dataframe(df_bom, use_container_width=True, hide_index=True)
    
    # Excel İndirme Butonu
    output_excel = io.BytesIO()
    with pd.ExcelWriter(output_excel, engine="openpyxl") as writer:
        df_bom.to_excel(writer, index=False, sheet_name="Maliyet_BOM_Recetesi")
        df_sku.to_excel(writer, index=False, sheet_name="SKU_Analiz_Sonuclari")
    st.download_button(
        label="📥 Müşteri Anahtar Teslim Teklif & BOM Dosyasını İndir (.xlsx)",
        data=output_excel.getvalue(),
        file_name="Karanlik_Depo_Teklif_Greenfield.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

# --- TAB 5: YEŞİL DEPO (ESG), KRİZ & ROI ---
with tab5:
    st.subheader("🌱 Yeşil Depo (Green Warehousing) & Sürdürülebilirlik Karnesi")
    
    yillik_kwh_tasarruf = int(alan_m2 * 54.4)
    onlenen_co2_ton = round(yillik_kwh_tasarruf * 0.00044, 1)
    esdeger_agac = int(onlenen_co2_ton * 45)
    
    g1, g2, g3, g4 = st.columns(4)
    g1.metric("Yıllık Elektrik Tasarrufu", f"{yillik_kwh_tasarruf:,} kWh/Yıl", delta="Karanlık Mod + Rejeneratif")
    g2.metric("Önlenen Karbon Emisyonu", f"{onlenen_co2_ton} Ton CO₂e", delta="Scope 2 Emisyon Azaltımı")
    g3.metric("Eşdeğer Yetişkin Ağaç", f"{esdeger_agac:,} Ağaç", delta="Yıllık Karbon Tutumu")
    g4.metric("Klasik Depoya Göre Karbon Azaltımı", f"%{tasarruf_orani - 2.9:.1f}", delta="Yeşil Lojistik Skoru")
    
    st.divider()
    
    col_kriz, col_roi = st.columns([1.05, 1.15])
    
    # SOL SÜTUN: OPERASYONEL VERİMLİLİK & KRİZ TESTİ (GÜNCELLENMİŞ ŞEFFAF PARAMETRELİ BLOK)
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
        base_utilization = round((gunluk_siparis_hedefi / 3782) * 100, 1)
        etkin_kapasite_orani = 1.0 - param["kapasite_kaybi_orani"]
        guncel_kullanim = (base_utilization * param["talep_carpani"]) / etkin_kapasite_orani
        
        st.metric(
            label="Günlük Talep / Sistem Kapasite Kullanımı",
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

    # SAĞ SÜTUN: 5 YILLIK ROI & NAKİT AKIŞI
    with col_roi:
        st.subheader(f"📈 5 Yıllık Yatırım Geri Dönüş (ROI) — {kurulum_tipi}")
        yillik_net_kazanc = 496960
        amortisman_yili = round(toplam_capex / yillik_net_kazanc, 1)
        
        r1, r2 = st.columns(2)
        r1.metric("Amortisman Süresi", f"{amortisman_yili} Yıl")
        r2.metric("Yıllık Net Operasyon Kazancı", f"{yillik_net_kazanc:,.0f} €")
        
        yillar = [0, 1, 2, 3, 4, 5]
        nakit_akisi = [-toplam_capex + (y * yillik_net_kazanc) for y in yillar]
        
        fig_roi = go.Figure()
        fig_roi.add_trace(go.Scatter(
            x=yillar,
            y=[val / 1_000_000 for val in nakit_akisi],
            mode="lines+markers",
            name="Kümülatif Net Nakit Akışı (M €)",
            line=dict(color="#10b981", width=3),
            marker=dict(size=8)
        ))
        fig_roi.add_hline(y=0, line_dash="dash", line_color="#f97316", annotation_text="Başabaş Noktası (ROI)")
        fig_roi.update_layout(
            template="plotly_dark",
            height=300,
            xaxis_title="Yıl",
            yaxis_title="Net Nakit Akışı (€)",
            margin=dict(l=10, r=10, t=20, b=10)
        )
        st.plotly_chart(fig_roi, use_container_width=True)
