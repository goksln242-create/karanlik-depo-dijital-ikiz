import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
import os

# SAYFA YAPILANDIRMASI
st.set_page_config(
    page_title="Karanlık Depo Karar Destek ve 3B Dijital İkiz Sistemi",
    page_icon="🏭",
    layout="wide"
)

st.title("🏭 Karanlık Depo Tasarımı, Teknoloji Seçimi ve 3B Dijital İkiz Platformu")
st.markdown("Endüstriyel intralojistik operasyonları için **Bauer-Dey Fiziksel Filtreleme**, **Otomatik ABC-Pareto Sınıflandırması**, **Çift Amaçlı MILP Optimizasyonu** ve **3B Slotting Simülasyonu**.")

# SOL MENÜ (PARAMETRE KONTROL PANELİ)
with st.sidebar:
    st.header("⚙️ Tesis ve Model Parametreleri")
    
    st.subheader("1. Veri Kaynağı")
    yuklenen_dosya = st.file_uploader("Yeni Excel Veri Seti Yükle (.xlsx)", type=["xlsx"])
    
    st.subheader("2. Depo Fiziksel Boyutları")
    koridor_sayisi = st.slider("Koridor Sayısı", min_value=2, max_value=12, value=6)
    kolon_sayisi = st.slider("Koridor Başına Kolon (Derinlik)", min_value=10, max_value=40, value=25)
    kat_sayisi = st.slider("Raf Kat Sayısı (Yükseklik)", min_value=6, max_value=18, value=12)
    
    st.subheader("3. Operasyon & Enerji Ayarları")
    vardiya_saat = st.slider("Günlük Aktif Çalışma Penceresi (Saat)", min_value=8, max_value=24, value=16)
    elektrik_birim_fiyat = st.number_input("Sanayi Elektrik Birim Fiyatı (TL/kWh)", value=4.85, step=0.10)
    
    st.subheader("4. 3B Yerleşim Optimizasyon Dengesi")
    alpha_secim = st.slider("Zaman Önceliği (α)", min_value=0.0, max_value=1.0, value=0.4, step=0.1)
    beta_secim = round(1.0 - alpha_secim, 1)
    st.info(f"Seçili Denge: **Zaman (α) = {alpha_secim}** | **Enerji (β) = {beta_secim}**")

# VERİ OKUMA VE ÖN İŞLEME FONKSİYONU
@st.cache_data
def veri_yukle(dosya):
    if dosya is not None:
        df_raw = pd.read_excel(dosya, sheet_name="Urun_Verileri", skiprows=2)
    elif os.path.exists("Karanlik_Depo_Veri_Modeli_v3.xlsx"):
        df_raw = pd.read_excel("Karanlik_Depo_Veri_Modeli_v3.xlsx", sheet_name="Urun_Verileri", skiprows=2)
    else:
        df_raw = pd.DataFrame({
            "SKU Kodu": ["BR-01", "BR-02", "BR-03", "BR-04"],
            "Ürün Adı": ["Eksenel Pistonlu Pompa", "Oransal Yön Valfi", "Lineer Ray 420cm", "Sensör Modülü"],
            "Uzunluk (cm)": [85, 45, 420, 30],
            "Net Ağırlık (kg)": [140, 28, 95, 4],
            "Taşıyıcı Darası (kg)": [25, 3, 40, 2],
            "Günlük Ort. Sipariş": [42, 85, 12, 110],
            "Pik Günlük Sipariş": [65, 130, 20, 175],
            "Mevcut Stok (Birim)": [180, 320, 60, 450]
        })
    df = df_raw[df_raw["SKU Kodu"].astype(str).str.startswith("BR-")].copy()
    return df

df_baslangic = veri_yukle(yuklenen_dosya)

# SEKMELER (TEK EKRANDA TÜM SÜREÇ)
tab1, tab2, tab3, tab4 = st.tabs([
    "📋 1. Veri Girişi & Canlı Tablo",
    "🧠 2. ABC Analizi & Teknoloji Seçim Motoru",
    "📈 3. MILP Pareto & Pik Talep Simülasyonu",
    "🧊 4. Etkileşimli 3B Dijital İkiz"
])

# --- SEKME 1: VERİ GİRİŞİ VE CANLI DÜZENLEME ---
with tab1:
    st.subheader("Depo Ürün Veri Seti (Tablo Üzerinden Doğrudan Düzenleyebilir veya Yeni Satır Ekleyebilirsin)")
    st.caption("Aşağıdaki hücrelere çift tıklayarak değerleri değiştirebilir veya en alt satırdan yeni SKU ekleyebilirsin. Tüm analizler anında güncellenir.")
    
    gerekli_sutunlar = [
        "SKU Kodu", df_baslangic.columns[1], "Uzunluk (cm)",
        "Net Ağırlık (kg)", "Taşıyıcı Darası (kg)",
        "Günlük Ort. Sipariş", "Pik Günlük Sipariş", "Mevcut Stok (Birim)"
    ]
    df_duzenlenen = st.data_editor(
        df_baslangic[gerekli_sutunlar],
        num_rows="dynamic",
        use_container_width=True
    )
    df_duzenlenen = df_duzenlenen.dropna(subset=["SKU Kodu"]).copy()
    
    for col in ["Uzunluk (cm)", "Net Ağırlık (kg)", "Taşıyıcı Darası (kg)", "Günlük Ort. Sipariş", "Pik Günlük Sipariş", "Mevcut Stok (Birim)"]:
        df_duzenlenen[col] = pd.to_numeric(df_duzenlenen[col], errors="coerce").fillna(0)
        
    df_duzenlenen["Brüt Ağırlık (kg)"] = df_duzenlenen["Net Ağırlık (kg)"] + df_duzenlenen["Taşıyıcı Darası (kg)"]
    
    def tasiyici_belirle(row):
        if row["Uzunluk (cm)"] > 300:
            return "Konsol Raf (Out-of-Gauge)"
        elif row["Uzunluk (cm)"] > 150:
            return "Uzun Kaset (Long Cassette)"
        elif row["Brüt Ağırlık (kg)"] > 50:
            return "Euro Palet (EPAL)"
        else:
            return "VDA KLT Kasa"
            
    df_duzenlenen["Taşıyıcı Tipi"] = df_duzenlenen.apply(tasiyici_belirle, axis=1)
    
    df_duzenlenen = df_duzenlenen.sort_values(by="Günlük Ort. Sipariş", ascending=False).reset_index(drop=True)
    toplam_siparis = max(1, df_duzenlenen["Günlük Ort. Sipariş"].sum())
    df_duzenlenen["Kümülatif Pay (%)"] = (df_duzenlenen["Günlük Ort. Sipariş"].cumsum() / toplam_siparis * 100).round(1)
    df_duzenlenen["ABC Sınıfı"] = df_duzenlenen["Kümülatif Pay (%)"].apply(
        lambda p: "A (Hızlı)" if p <= 80 else ("B (Orta)" if p <= 95 else "C (Yavaş)")
    )

df_oto = df_duzenlenen[df_duzenlenen["Uzunluk (cm)"] <= 300].copy().reset_index(drop=True)
df_konsol = df_duzenlenen[df_duzenlenen["Uzunluk (cm)"] > 300].copy().reset_index(drop=True)

# --- SEKME 2: OTOMATİK ABC ANALİZİ & TEKNOLOJİ SEÇİM KARAR MOTORU ---
with tab2:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Toplam SKU Çeşidi", f"{len(df_duzenlenen)} Kalem")
    c2.metric("Otomatik Sisteme Giren (≤300 cm)", f"{len(df_oto)} SKU", f"{int(df_oto['Mevcut Stok (Birim)'].sum())} Birim")
    c3.metric("Konsol Rafa Ayrılan (>300 cm)", f"{len(df_konsol)} SKU", "Bauer-Dey Filtresi")
    c4.metric("Toplam Raf Gözü Kapasitesi", f"{koridor_sayisi * kolon_sayisi * kat_sayisi} Göz")
    
    st.divider()
    col_sol, col_sag = st.columns([1.2, 1])
    
    with col_sol:
        st.subheader("📊 Otomatik ABC-Pareto & Taşıyıcı Dağılımı")
        st.dataframe(
            df_duzenlenen[["SKU Kodu", df_duzenlenen.columns[1], "Taşıyıcı Tipi", "Brüt Ağırlık (kg)", "Günlük Ort. Sipariş", "Kümülatif Pay (%)", "ABC Sınıfı"]],
            use_container_width=True,
            height=380
        )
        
    with col_sag:
        st.subheader("🤖 Mühendislik Teknoloji Seçim Gerekçesi")
        
        epal_sayisi = len(df_oto[df_oto["Taşıyıcı Tipi"] == "Euro Palet (EPAL)"])
        klt_sayisi = len(df_oto[df_oto["Taşıyıcı Tipi"] == "VDA KLT Kasa"])
        kaset_sayisi = len(df_oto[df_oto["Taşıyıcı Tipi"] == "Uzun Kaset (Long Cassette)"])
        maks_agirlik = df_oto["Brüt Ağırlık (kg)"].max() if len(df_oto) > 0 else 0
        
        st.success(f"""
        **1. Ana Depolama ve Çekme Sistemi: Hibrit High-Bay Stacker Crane + Multi-Deep Shuttle AS/RS**
        * **Neden Seçildi?** Otomatik sisteme giren **{len(df_oto)} ürün grubunun** maksimum brüt yükü **{maks_agirlik:.0f} kg** seviyesindedir. **{epal_sayisi} adet ağır Euro Palet** ve **{kaset_sayisi} adet Uzun Kaset** grubu yüksek kaldırma torku gerektirdiği için rejeneratif frenlemeli **High-Bay Stacker Crane** bölgesine; **{klt_sayisi} adet hızlı dönen VDA KLT Kasa** grubu ise yüksek çevrim hızı sağlayan **Multi-Deep Shuttle AS/RS** koridorlarına atanmıştır.
        """)
        
        st.info(f"""
        **2. Yatay İç Lojistik Transferi: AMR (Otonom Mobil Robot / ActiveShuttle)**
        * **Neden Seçildi?** A sınıfı hızlı ürünlerin günlük sipariş hacmi toplam hareketin **%80'ini** oluşturmaktadır. Sabit konveyör yerine filo ölçeklenebilirliği sunan **AMR filosu**, pik sipariş günlerinde darboğaz oluşmadan G/Ç istasyonlarını beslemek üzere seçilmiştir.
        """)
        
        if len(df_konsol) > 0:
            st.warning(f"""
            **3. Gabari Dışı (Out-of-Gauge) Bölgesi: Ağır Hizmet Konsol Raf (Cantilever Rack)**
            * **Neden Seçildi?** Bauer-Dey fiziksel kısıtı (>300 cm) gereği **{len(df_konsol)} adet uzun profil/ray SKU'su** standart AS/RS şasesine sığmadığından ayrı konsol raf zonuna ayrılmıştır.
            """)

# --- SEKME 3: MILP PARETO OPTİMİZASYONU & MONTE CARLO STRES TESTİ ---
with tab3:
    raf_gozleri = []
    for k in range(1, koridor_sayisi + 1):
        for x in range(1, kolon_sayisi + 1):
            for z in range(1, kat_sayisi + 1):
                yatay_m = (k * 3.2) + (x * 1.4)
                dikey_m = (z - 1) * 1.6
                t_cevrim = 12.0 + max(yatay_m / 2.2, dikey_m / 1.1) * 2.0
                e_baz = 0.8 + (dikey_m * 0.18) + (yatay_m * 0.04)
                raf_gozleri.append({"Koridor": k, "Kolon": x, "Kat": z, "Sure_sn": t_cevrim, "Enerji_Katsayi": e_baz})
    df_goz_sim = pd.DataFrame(raf_gozleri)
    
    def milp_hesapla(a_zaman, b_enerji):
        bolgeler = df_goz_sim.groupby(["Koridor", "Kat"]).agg(
            Sure_sn=("Sure_sn", "mean"),
            Enerji_Katsayi=("Enerji_Katsayi", "mean"),
            Goz_Sayisi=("Kolon", "count")
        ).reset_index()
        bolgeler["Kalan_Kap"] = (bolgeler["Goz_Sayisi"] * 2.5).astype(int)
        
        max_s = bolgeler["Sure_sn"].max()
        max_e = bolgeler["Enerji_Katsayi"].max() * max(1.0, df_oto["Brüt Ağırlık (kg)"].max() / 100.0)
        
        df_sira = df_oto.copy()
        df_sira["Oncelik"] = a_zaman * df_sira["Günlük Ort. Sipariş"] + b_enerji * df_sira["Günlük Ort. Sipariş"] * (df_sira["Brüt Ağırlık (kg)"] / 100.0)
        df_sira = df_sira.sort_values(by="Oncelik", ascending=False)
        
        atama = np.zeros((len(df_oto), len(bolgeler)), dtype=int)
        for i, urun in df_sira.iterrows():
            kalan = int(urun["Mevcut Stok (Birim)"])
            ag = urun["Brüt Ağırlık (kg)"]
            sip = urun["Günlük Ort. Sipariş"]
            maliyet = []
            for j, b in bolgeler.iterrows():
                if ag > 600 and b["Kat"] > 8:
                    maliyet.append((1e9, j))
                    continue
                c = a_zaman * (sip * (b["Sure_sn"] / max_s)) + b_enerji * (sip * (ag / 100.0) * (b["Enerji_Katsayi"] / max_e))
                maliyet.append((c, j))
            maliyet.sort(key=lambda t: t[0])
            for _, j in maliyet:
                if kalan <= 0:
                    break
                kap = bolgeler.loc[j, "Kalan_Kap"]
                if kap > 0:
                    atanan = min(kalan, kap)
                    atama[i, j] = atanan
                    bolgeler.loc[j, "Kalan_Kap"] -= atanan
                    kalan -= atanan
                    
        sure_dk = sum(
            (df_oto.loc[i, "Günlük Ort. Sipariş"] / max(1, df_oto.loc[i, "Mevcut Stok (Birim)"])) * atama[i, j] * bolgeler.loc[j, "Sure_sn"]
            for i in range(len(df_oto)) for j in range(len(bolgeler))
        ) / 60.0
        
        enerji_kwh = sum(
            (df_oto.loc[i, "Günlük Ort. Sipariş"] / max(1, df_oto.loc[i, "Mevcut Stok (Birim)"])) * atama[i, j] * (df_oto.loc[i, "Brüt Ağırlık (kg)"] / 100.0) * bolgeler.loc[j, "Enerji_Katsayi"] * 0.15
            for i in range(len(df_oto)) for j in range(len(bolgeler))
        )
        return round(sure_dk, 2), round(enerji_kwh, 2)

    agirliklar = [(1.0, 0.0), (0.8, 0.2), (0.6, 0.4), (0.5, 0.5), (0.4, 0.6), (0.2, 0.8), (0.0, 1.0)]
    pareto_list = []
    for a, b in agirliklar:
        s_dk, e_kwh = milp_hesapla(a, b)
        pareto_list.append({
            "Senaryo (α, β)": f"Zaman={a:.1f} | Enerji={b:.1f}",
            "Alpha": a, "Beta": b,
            "Günlük Çevrim Süresi (dk)": s_dk,
            "Günlük Ekipman Enerjisi (kWh)": e_kwh,
            "Yıllık Tahrik Elektrik Maliyeti (TL)": round(e_kwh * 300 * elektrik_birim_fiyat, 0)
        })
    df_pareto = pd.DataFrame(pareto_list)
    
    max_enerji_val = df_pareto["Günlük Ekipman Enerjisi (kWh)"].max()
    min_enerji_val = df_pareto["Günlük Ekipman Enerjisi (kWh)"].min()
    tasarruf_yuzde = ((max_enerji_val - min_enerji_val) / max(1, max_enerji_val)) * 100
    
    m1, m2, m3 = st.columns(3)
    m1.metric("Maksimum Ekipman Enerjisi Tasarrufu", f"%{tasarruf_yuzde:.1f}", f"-{max_enerji_val - min_enerji_val:.1f} kWh/gün")
    
    np.random.seed(42)
    sim_saatler = [(sum(np.random.poisson(df_oto["Pik Günlük Sipariş"])) * 28.5) / 3600.0 for _ in range(1000)]
    sim_saatler = np.array(sim_saatler)
    darbogaz_risk = np.mean(sim_saatler > vardiya_saat) * 100
    
    m2.metric("Pik Gün Ortalama İş Yükü", f"{sim_saatler.mean():.2f} saat/gün", f"Maks: {sim_saatler.max():.2f} saat")
    m3.metric(f"{vardiya_saat} Saatlik Vardiya Darboğaz Riski", f"%{darbogaz_risk:.2f}", "1.000 Gün Monte Carlo")
    
    col_p1, col_p2 = st.columns([1.2, 1])
    with col_p1:
        fig_pareto = px.line(
            df_pareto,
            x="Günlük Çevrim Süresi (dk)",
            y="Günlük Ekipman Enerjisi (kWh)",
            text="Senaryo (α, β)",
            markers=True,
            title="Çift Amaçlı MILP Pareto Öncüsü (Zaman vs. Enerji Ödünleşimi)"
        )
        fig_pareto.update_traces(textposition="top center", line=dict(color="#1B365D", width=3), marker=dict(size=10))
        st.plotly_chart(fig_pareto, use_container_width=True)
        
    with col_p2:
        st.subheader("Pareto Senaryo Karşılaştırma Tablosu")
        st.dataframe(df_pareto[["Senaryo (α, β)", "Günlük Çevrim Süresi (dk)", "Günlük Ekipman Enerjisi (kWh)", "Yıllık Tahrik Elektrik Maliyeti (TL)"]], use_container_width=True)

# --- SEKME 4: DETAYLI 3B KARANLIK DEPO DİJİTAL İKİZİ ---
with tab4:
    st.subheader(f"🧊 Etkileşimli 3B Karanlık Depo Yerleşimi (Zaman α={alpha_secim} | Enerji β={beta_secim})")
    st.caption("Fare ile 360° döndürebilir, yakınlaştırabilir ve herhangi bir paletin/kasanın üzerine gelerek Net Ağırlık, Brüt Ağırlık, Paletteki Stok Sayısı, ABC Sınıfı ve Enerji Maliyetini inceleyebilirsin.")
    
    gozler_3d = []
    for k in range(1, koridor_sayisi + 1):
        for x in range(1, kolon_sayisi + 1):
            for z in range(1, kat_sayisi + 1):
                yatay_m = (k * 3.2) + (x * 1.4)
                dikey_m = (z - 1) * 1.6
                t_cevrim = round(12.0 + max(yatay_m / 2.2, dikey_m / 1.1) * 2.0, 1)
                e_baz = round(0.8 + (dikey_m * 0.18) + (yatay_m * 0.04), 2)
                skor = alpha_secim * (yatay_m / 60.0) + beta_secim * (dikey_m / 18.0)
                gozler_3d.append({
                    "Koridor": k, "Kolon": x, "Kat": z,
                    "X_m": x * 1.4, "Y_m": k * 3.2, "Z_m": (z - 1) * 1.6,
                    "Mesafe_m": round(yatay_m + dikey_m, 1),
                    "Sure_sn": t_cevrim, "Enerji_Katsayi": e_baz,
                    "Skor": skor, "Grup": "Boş Göz",
                    "SKU_Baslik": "Boş Rezerv Göz",
                    "Tasiyici": "-", "ABC": "-",
                    "Net_Agirlik": 0.0, "Dara": 0.0, "Brut_Agirlik": 0.0,
                    "Paletteki_Stok": 0, "Gunluk_Siparis": 0, "Cevrim_Enerji_Wh": 0.0
                })
                
    df_3d = pd.DataFrame(gozler_3d).sort_values(by="Skor").reset_index(drop=True)
    
    df_oto_3d = df_oto.copy()
    df_oto_3d["Oncelik"] = df_oto_3d["Günlük Ort. Sipariş"] * (alpha_secim + beta_secim * (df_oto_3d["Brüt Ağırlık (kg)"] / 100.0))
    df_oto_3d = df_oto_3d.sort_values(by="Oncelik", ascending=False).reset_index(drop=True)
    
    g_idx = 0
    for _, urun in df_oto_3d.iterrows():
        toplam_stok = int(urun["Mevcut Stok (Birim)"])
        kac_goz = max(1, int(round(toplam_stok / 2.5)))
        goz_basi_stok = max(1, int(round(toplam_stok / kac_goz)))
        urun_adi = str(urun.iloc[1])
        
        yerlesen = 0
        while yerlesen < kac_goz and g_idx < len(df_3d):
            if urun["Brüt Ağırlık (kg)"] > 600 and df_3d.loc[g_idx, "Kat"] > 8:
                g_idx += 1
                continue
            df_3d.loc[g_idx, "Grup"] = urun["Taşıyıcı Tipi"]
            df_3d.loc[g_idx, "SKU_Baslik"] = f"{urun['SKU Kodu']} — {urun_adi}"
            df_3d.loc[g_idx, "Tasiyici"] = urun["Taşıyıcı Tipi"]
            df_3d.loc[g_idx, "ABC"] = urun["ABC Sınıfı"]
            df_3d.loc[g_idx, "Net_Agirlik"] = float(urun["Net Ağırlık (kg)"])
            df_3d.loc[g_idx, "Dara"] = float(urun["Taşıyıcı Darası (kg)"])
            df_3d.loc[g_idx, "Brut_Agirlik"] = float(urun["Brüt Ağırlık (kg)"])
            df_3d.loc[g_idx, "Paletteki_Stok"] = int(goz_basi_stok)
            df_3d.loc[g_idx, "Gunluk_Siparis"] = int(urun["Günlük Ort. Sipariş"])
            df_3d.loc[g_idx, "Cevrim_Enerji_Wh"] = round(float(df_3d.loc[g_idx, "Enerji_Katsayi"]) * (float(urun["Brüt Ağırlık (kg)"]) / 100.0) * 150.0, 1)
            yerlesen += 1
            g_idx += 1
            
    fig_3d = go.Figure()
    renk_paleti = {
        "Euro Palet (EPAL)": "#D9381E",
        "Uzun Kaset (Long Cassette)": "#FF8C00",
        "VDA KLT Kasa": "#1F77B4",
        "Boş Göz": "rgba(190, 190, 190, 0.18)"
    }
    
    for grup_adi, renk in renk_paleti.items():
        sub = df_3d[df_3d["Grup"] == grup_adi]
        if len(sub) == 0:
            continue
        fig_3d.add_trace(go.Scatter3d(
            x=sub["X_m"], y=sub["Y_m"], z=sub["Z_m"],
            mode="markers",
            name=f"{grup_adi} ({len(sub)} Göz)",
            marker=dict(
                size=6 if grup_adi != "Boş Göz" else 3,
                color=renk,
                symbol="square",
                opacity=0.90 if grup_adi != "Boş Göz" else 0.25
            ),
            text=sub.apply(lambda r: (
                f"<b>{r['SKU_Baslik']}</b><br>"
                f"──────────────────────────<br>"
                f"📍 <b>Konum:</b> Koridor {r['Koridor']} | Kolon {r['Kolon']} | Kat {r['Kat']} (G/Ç Mesafe: {r['Mesafe_m']} m)<br>"
                f"📦 <b>Taşıyıcı & Sınıf:</b> {r['Tasiyici']} | <b>{r['ABC']}</b><br>"
                f"🔢 <b>Bu Gözdeki Stok Sayısı:</b> {r['Paletteki_Stok']} adet (Günlük Sipariş: {r['Gunluk_Siparis']} adet/gün)<br>"
                f"⚖️ <b>Ağırlık Detayı:</b> Net: {r['Net_Agirlik']} kg + Dara: {r['Dara']} kg = <b>Brüt: {r['Brut_Agirlik']} kg</b><br>"
                f"⚡ <b>Operasyon Metriği:</b> Çevrim Süresi: {r['Sure_sn']} sn | Kaldırma Enerjisi: {r['Cevrim_Enerji_Wh']} Wh"
            ), axis=1),
            hoverinfo="text"
        ))
        
    fig_3d.add_trace(go.Scatter3d(
        x=[0], y=[3.2], z=[0],
        mode="markers+text",
        name="G/Ç Konveyör İstasyonu (I/O)",
        text=["G/Ç İSTASYONU"],
        textposition="top center",
        marker=dict(size=12, color="#2CA02C", symbol="diamond")
    ))
    
    fig_3d.update_layout(
        height=680,
        scene=dict(
            xaxis_title="Koridor Derinliği X (m)",
            yaxis_title="Koridor Genişliği Y (m)",
            zaxis_title="Raf Yüksekliği Z (m)",
            aspectmode="data"
        ),
        legend=dict(x=0.01, y=0.98),
        margin=dict(l=0, r=0, b=0, t=10)
    )
    st.plotly_chart(fig_3d, use_container_width=True)