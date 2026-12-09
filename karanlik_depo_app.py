# --- 5. SEKME: OPERASYONEL VERİMLİLİK & KRİZ TESTİ BLOĞU ---
st.subheader("🔥 Operasyonel Verimlilik & Kriz Testi")

# 1. Kriz Senaryoları Matematiksel Parametre Sözlüğü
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

# 2. Dinamik Kapasite Kullanım Hesabı
# (Not: Kendi kodundaki temel doluluk değişkeni 'base_utilization' farklı isimdeyse onu bağlayabilirsin)
base_utilization = 52.3  # Normal operasyon baz kapasite kullanım oranı (%)
etkin_kapasite_orani = 1.0 - param["kapasite_kaybi_orani"]
guncel_kullanim = (base_utilization * param["talep_carpani"]) / etkin_kapasite_orani

st.metric(
    label="Günlük Talep / Sistem Kapasite Kullanımı",
    value=f"%{guncel_kullanim:.1f}",
    delta=f"{guncel_kullanim - base_utilization:+.1f}% (Normal Güne Göre)" if param["sure_saat"] > 0 else None,
    delta_color="inverse"
)

# 3. Seçili Senaryonun Süre ve Teknik Varsayım Kartı
if param["sure_saat"] > 0:
    st.info(
        f"**⏱️ Simüle Edilen Etki Süresi:** {param['sure_saat']:.0f} Saat  \n"
        f"**⚙️ Devredeki Sistem Modu:** {param['aktif_mod']}  \n"
        f"**📌 Mühendislik Varsayımı:** {param['aciklama']}"
    )
else:
    st.caption(f"**⚙️ Aktif Mod:** {param['aktif_mod']} — {param['aciklama']}")

# 4. Darboğaz Durum Bildirimi
if guncel_kullanim <= 85.0:
    st.success("✅ Sistem darboğaza girmeden tüm siparişleri vardiya içinde eritiyor.")
elif guncel_kullanim <= 100.0:
    st.warning("⚠️ Sistem kritik sınırda çalışıyor; ara tampon (buffer) konveyörler tam kapasite devrede.")
else:
    st.error("🚨 Kapasite aşımı (%100+): Ek vardiya veya Faz-2 mekik ünitesi yatırımı gereklidir.")

# 5. Jüri & Müşteri Şeffaflığı İçin Tüm Varsayımlar Tablosu
with st.expander("📊 Kriz Senaryoları Matematiksel Parametre & Süre Varsayımları"):
    st.markdown("""
    | Senaryo | Simüle Edilen Süre | Etkin Kapasite Kaybı | Talep Çarpanı | Sistem Tepki Mekanizması |
    | :--- | :---: | :---: | :---: | :--- |
    | **Normal Operasyon** | 0 Saat | %0 | 1.00x | Nominal çift vardiya (16 saat) akışı |
    | **Pik Sezon / Kampanya** | 16 Saat | %0 | 1.60x | Dinamik rota optimizasyonu & buffer |
    | **1 Koridor Vinç Arızası** | 8 Saat (1 Vardiya) | %25 (1/4 Koridor) | 1.00x | Diğer 3 koridora yük dengeleme |
    | **Şebeke Elektrik Kesintisi** | 4 Saat | %25 (Hız Kısıtı) | 1.00x | UPS + Rejeneratif enerji ile kesintisiz akış |
    """)
