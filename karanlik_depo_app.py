    # --- YÖNETİCİ VE MÜŞTERİ ÖZET KARTI (2. SEKME EN ALTI) ---
    st.markdown("---")
    st.subheader("💡 Yönetici ve Müşteri Özeti: Neden Bu Sistemi Seçtik?")
    st.caption("Mühendislik terimlerine girmeden, tesisinizin özelliklerine ve iş yükünüze göre bu tasarımın size sağladığı 4 temel avantaj:")

    c1, c2 = st.columns(2)
    with c1:
        st.info(
            "**1. Bina Yüksekliğinden Maksimum Alan Kazancı**\n\n"
            "Depo tavan yüksekliğiniz klasik raflar için fazla yüksek. Koridor boşluklarını ortadan kaldıran "
            "dikey robotik mimari ile aynı taban alanında **%90'a varan hacim verimliliği** sağlıyoruz."
        )
        st.info(
            "**2. Standart Dışı Uzun Ürünlere Özel Çözüm**\n\n"
            "3 metreden uzun özel ürünlerin ana otomasyon hattını kilitlememesi için, bu ürünleri "
            "ayrı bir **Konsol Raf** bölgesinde güvenle depolayıp yönetiyoruz."
        )

    with c2:
        st.success(
            "**3. Yüksek Hız ve Ağır Yük Dengesi**\n\n"
            "Günlük yüksek sevkiyat hızınıza ve ağır palet yapınıza klasik forkliftler yetişemez. "
            "Seçilen otomasyon mimarisi, tıkanma yaşatmadan tüm siparişleri vardiya içinde eritir."
        )
        st.success(
            "**4. Faturada Doğrudan Elektrik Tasarrufu**\n\n"
            "Karanlık depo (insansız) çalışma prensibiyle aydınlatma giderlerini sıfırlıyor, "
            "robotların frenleme enerjisini geri kazanarak elektrik maliyetinizi üçte bir oranında düşürüyoruz."
        )
