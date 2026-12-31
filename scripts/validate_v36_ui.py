from pathlib import Path
import sys
from streamlit.testing.v1 import AppTest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=90).run()
assert not app.exception, app.exception
app.radio[1].set_value('Model laboratuvarı').run()
assert not app.exception, app.exception
for name in ['Ana kontrol merkezi','Coğrafi analiz','Akıllı navigasyon','Afet simülasyonu','Matematik laboratuvarı','Bilimsel deneyler','Rapor merkezi','Proje hakkında']:
    app.radio[0].set_value(name).run()
    assert not app.exception, (name, app.exception)
    print('PASS:',name)
print('V36 Streamlit 8 panels passed')
