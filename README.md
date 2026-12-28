# ISPARTA RESCUE AI · V34
**Graf teorisiyle afet sonrası ulaşım ağlarının analizi — eğitim amaçlı matematik araştırma prototipi.**

Proje, OpenStreetMap verilerinden oluşturulan yönlü çoklu graf üzerinde varsayımsal afet etkilerini, erişilebilirliği, ekip yerleşimini, mesafe/süre/risk optimizasyonunu ve kapasite kısıtlı tahsisi inceler. Gerçek zamanlı afet sevk, navigasyon veya güvenlik sistemi değildir.

## Yerel olarak çalıştırma (Windows / macOS / Linux)
Python 3.11–3.12 önerilir.
```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```
Yerel ağ dosyaları 13 ilçe için araç ve yaya GraphML kayıtlarıdır; ilçe ağ kapsaması idari sınır değildir. Harita döşemeleri ve isteğe bağlı OSM tesis/koridor sorguları internet gerektirir.

## V33
- `graph_model.py`: aynı kenar kimliğini Dijkstra, mesafe, ETA, geometri, animasyon ve raporda korur. Paralel yollar ayrı değerlendirilir.
- `research_experiments.py`: eşleştirilmiş kapanmasız/kapanmalı şiddet deneyleri; CSV ve kritik yönlü kenar testleri.
- Bölgesel mod: sabit atanmış merkez ve aynı yerel il grafında dört merkez karşılaştırması. Yalnızca ağda erişilebilen adaylar önerilir; bağlantısızlık gerçek erişimsizlik iddiası değildir.
- Ortak α risk katsayısı, bilimsel mod (varış animasyonunu beklemeden analiz), matematiksel model sayfası.
- 2, 5, 10 km OSM tesis yarıçapı, tür filtreleri ve seçili senaryo ağı içinde erişim hesabı.

## V34
- OSM AFAD isim eşleşmesi, ambulans istasyonu ve toplanma alanı etiketleri; kayıtların resmî/operasyonel durumu doğrulanmaz.
- Tesis → olay / olay → tesis yönleri ayrı, mevcut graf içinde 300 m sınırı ve gerçek kenar anahtarları korunur. Kullanıcı tarafından devre dışı varsayılan tesisler dışlanır; alternatif OSM toplanma noktası yalnızca örnek başlangıç/hedeftir.
- Yerel modelde ETA sırasına göre 1–4 ekip, yalnızca onay sonrası hareket; varsayılan en hızlı tek ekip.
- Tesis rotaları harita, erişim tablosu ve PDF; matematik panelinde kenar silme, erişim, risk duyarlılığı ve kapasite kısıtları.

## Test
```sh
python scripts/validate_v33.py
python scripts/validate_facilities.py
python scripts/validate_v33_osm.py
python scripts/validate_v31.py
python scripts/validate_v32.py
```
V33 doğrulama ve deney protokolü: [docs/V33_VALIDATION.md](docs/V33_VALIDATION.md).
Ölçülmüş Aksu örnek model verisi: [experiments/aksu_v33_model_measurements.csv](experiments/aksu_v33_model_measurements.csv).

## Bilimsel sınırlar ve etik
Varsayımsal ekip konumları, hızlar, risk katsayıları, kapasite ve afet etkileri saha verisi değildir. Yol ağı gerçek OSM kaydı olsa da güncel yol durumu, tesis açıklığı, hasar ve gerçek trafik doğrulanmaz. Yol ve GPS erişim mesafeleri model ETA'sına dahil değildir. Sonuçlar simülasyon içi ölçümlerdir; çalıştırılmayan analizlere veri uydurulmaz. Proje öğrencilerinin yöntemleri anlaması, kendi deneylerini yürütmesi ve yararlanılan dış desteği yarışma kurallarına uygun şekilde beyan etmesi gerekir.

OpenStreetMap katkıcıları: https://www.openstreetmap.org/copyright
