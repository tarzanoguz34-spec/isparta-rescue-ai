# V33: Matematiksel model ve doğrulama protokolü

## Araştırma sorusu
Aynı yönlü yol grafında senaryo şiddeti ve yol kapanmaları değiştiğinde erişilebilirlik, en kısa rota, en düşük model ETA ve risk ağırlıklı rota nasıl değişir?

## Model
- G=(V,E); kenar e=(u,v,k). Aynı düğüm çifti arasında birden fazla gerçek yol olabilir.
- Mesafe maliyeti d_e, süre maliyeti d_e/(v_e/3.6) × trafik faktörü × (1+δx_e).
- x_e: kenar geometrisi boyunca örneklenen, yarıçap dışına çıkınca sıfırlanan normalize maruziyet; r_e = x_e × profil riski.
- Risk maliyeti d_e(1+αr_e), α varsayılan 4 ve kullanıcı seçimi 0–10.
- Dijkstra'nın öncül bilgisi kenar anahtarını içerir. Mesafe ve ETA aynı kenarların toplamıdır.
- Kapanmalar olay koordinatı ve düğüm çiftinden türetilen deterministik örnekleme ile uygulanır; şiddet 1–2 için kapanma olasılığı sıfırdır.
- Kısıtlı veri kapsaması ve 300 m olay-ağ eşiği ayrı değerlendirilir. Merkezler varsayımsal olup 1 km içinde gerçek yol düğümüne bağlanır.

## Eşleştirilmiş deney
Üç adede kadar gerçek ağ noktası; her birinde 1–5 şiddeti için kapanma kapalı (kontrol) ve açık (deney). 10–30 satır. Ağ, ekip konumları, trafik ve α aynıdır. Her satırda gerçek hesaplanan erişim, kenar sayısı, ETA, risk, hesap süresi ve kaynak bulunur. ETA bulunmayan durumlar ETA ortalamasından çıkarılır fakat erişim oranında yer alır. Farklı olay noktaları veya farklı ilçeler için sonuçlar ayrıca raporlanmalıdır.

### İlk gerçek GraphML örneğinin koşulları
- Veri: repository data/aksu_drive.graphml, 5 km ilçe merkezi yarıçapında düğüm altgrafı.
- Hedef OSM düğümü 1298764382; 37.798, 31.071 yaklaşık merkezine en yakın düğüm.
- Örnek dört ekip düğümü: 1298763699, 1298764836, 1298763508, 1298764512. Varsayımsal konumlardır.
- Kontrol edilen değişkenler: deprem profili, araç, trafik faktörü 1.25, α=4.
- 198 düğüm ve 520 yönlü kenar; kapanma açıkken şiddet 1–5 için 0, 0, 20, 34, 74 yönlü kenar çıkarıldı.
- Erişilebilir ekip sayısı: kapanmasız kontrollerde 4; kapanmalı deneylerde sırasıyla 4, 4, 3, 3, 0.
- Bu **gerçek yol ağı üzerine yapılan varsayımsal model deneyi**, gerçek deprem veya saha verisi değildir. Bu örneğin sonuçları tüm Isparta'ya genellenemez.
- İlk koşum, GraphML XML'ini doğrudan okuyan hafif bir yerel test adaptörü ile ortak model kodunda yapıldı. CI'da OSMnx ile aynı sonuçları yeniden doğrulayan scripts/validate_v33_osm.py bulunur; CI geçmeden yayın doğrulanmış sayılmaz.
- Etiketler: "Kapanma Açık" = simüle kapanma etkin; "Kapalı" = kontrol. "Kapanan düğüm çifti" fiziksel yol adedi değildir.
- Veri üretim tarihi dosyada kayıtlı değilse bilinmiyor olarak işaretlenir. Birlikte gelen CSV'nin donanıma bağlı ölçüm süreleri karşılaştırılabilir saha süreleri değildir.

## Sonraki araştırma işi
Öğrencilerin farklı ilçe ve olay noktalarında bağımsız deneyler gerçekleştirmesi; risk parametre duyarlılığını incelemesi; gerçek alan/ekip kapasitesi varsayımlarını gerekçelendirmesi; karşılaştırmaları rapora doğrulanmış sonuçlar olarak aktarması gerekir. Sabit bölgesel gruplama bir hipotezdir, optimum yerleşim kanıtı değildir. 3D görünüm ve telefon sensörü yardımcı görselleştirmedir. Gerçek operasyonlarda kullanılmaz.
