"""Mobile browser smoke test; isolated from the production server."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import os, csv

PANELS = ['Ana kontrol merkezi','Coğrafi analiz','Akıllı navigasyon','Afet simülasyonu','Matematik laboratuvarı','Bilimsel deneyler','Rapor merkezi','Proje hakkında']
URL = os.environ.get('APP_URL','http://127.0.0.1:8501')
ENGINE = os.environ.get('ENGINE','chromium')
OUT = Path('mobile-evidence')
OUT.mkdir(exist_ok=True)
records = []
errors = []

def open_sidebar(page):
    radio = page.get_by_test_id('stSidebar').get_by_text('Ana kontrol merkezi',exact=True)
    if radio.is_visible():
        box = radio.bounding_box()
        if box and box['x'] >= 0 and box['x'] < page.viewport_size['width']:
            return
    for selector in ('[data-testid="stSidebarCollapsedControl"] button','[data-testid="stSidebarCollapsedControl"]','[data-testid="collapsedControl"] button','[data-testid="stExpandSidebarButton"]','button[aria-label="Open sidebar"]'):
        loc = page.locator(selector).first
        if loc.is_visible():
            loc.click()
            expect(radio).to_be_visible(timeout=10000)
            return
    raise AssertionError('Sidebar open control not found')

def close_sidebar(page):
    for selector in ('[data-testid="stSidebarCollapseButton"] button','[data-testid="stSidebarCollapseButton"]','[data-testid="stSidebar"] button[aria-label="Close sidebar"]'):
        loc = page.locator(selector).first
        if loc.is_visible():
            loc.click()
            return

def settled(page,panel):
    expect(page.get_by_role('heading',name=panel,exact=True)).to_be_visible(timeout=90000)
    expect(page.get_by_text('ISPARTA RESCUE AI / V36 · OpenStreetMap katkıcıları · Bilimsel eğitim prototipi',exact=True)).to_have_count(1,timeout=90000)
    page.wait_for_timeout(700)
    expect(page.get_by_test_id('stException')).to_have_count(0)

def select_panel(page,panel):
    open_sidebar(page)
    page.get_by_test_id('stSidebar').get_by_text(panel,exact=True).click()
    settled(page,panel)
    close_sidebar(page)
    page.wait_for_timeout(400)

def measure(page,w,panel):
    widths = page.evaluate("""() => {
      const root=document.documentElement, main=document.querySelector('[data-testid="stMain"]');
      return {viewport:innerWidth, root:root.scrollWidth,
              main:main?main.scrollWidth:0, mainClient:main?main.clientWidth:0};
    }""")
    assert widths['viewport'] <= w+2, f"Viewport mismatch: {widths}"
    assert widths['root'] <= w+2, f"Document overflow: {widths}"
    assert widths['main'] <= widths['mainClient']+3, f"Main horizontal overflow: {widths}"
    page.get_by_role('heading',name=panel,exact=True).scroll_into_view_if_needed()
    page.screenshot(path=OUT/f'{w}-{PANELS.index(panel)}.png')
    records.append([w,panel,'PASS',str(widths)])
    print(f'PASS {w}px {panel}: {widths}',flush=True)

def download(page,label,expected):
    with page.expect_download(timeout=30000) as info:
        page.get_by_role('button',name=label,exact=True).click()
    d=info.value
    assert d.suggested_filename == expected, (label,d.suggested_filename)
    path=OUT/expected
    d.save_as(path)
    assert path.stat().st_size > 50
    if expected.endswith('.pdf'):
        assert path.read_bytes().startswith(b'%PDF-')
    print(f'PASS download {expected} ({path.stat().st_size} bytes)',flush=True)

with sync_playwright() as p:
    browser=getattr(p,ENGINE).launch(headless=True)
    for w,h in ([(390,844),(375,667)] if ENGINE=='webkit' else [(390,844),(360,800)]):
        options=dict(p.devices['iPhone 13' if w==390 else 'iPhone SE']) if ENGINE=='webkit' else dict(device_scale_factor=2,is_mobile=True,has_touch=True)
        options.update(viewport={'width':w,'height':h},locale='tr-TR',accept_downloads=True)
        context=browser.new_context(**options)
        page=context.new_page()
        try:
            page.goto(URL,wait_until='domcontentloaded',timeout=90000)
            settled(page,PANELS[0])
            close_sidebar(page)
            measure(page,w,PANELS[0])
            expect(page.locator('iframe').first).to_be_visible()
            select_panel(page,PANELS[1])
            expect(page.get_by_role('heading',name='Resmî kurum kayıtları',exact=True)).to_be_visible()
            measure(page,w,PANELS[1])
            # Test remaining interactions on the deterministic model to avoid external
            # API requests and very long city-graph calculations on CI.
            open_sidebar(page)
            page.get_by_test_id('stSidebar').get_by_text('Model laboratuvarı',exact=True).click()
            expect(page.get_by_text('Kaynak: V35 temsili Merkez grafı',exact=False)).to_be_visible(timeout=90000)
            for panel in PANELS[2:]:
                select_panel(page,panel)
                measure(page,w,panel)
                if panel==PANELS[2]:
                    page.get_by_role('button',name='Simülasyon ekibini yola çıkar',exact=True).click()
                    expect(page.get_by_text('Animasyon son karesinde model varış bildirimi görünür',exact=False)).to_be_visible(timeout=90000)
                    print(f'PASS {w}px dispatch animation initiated',flush=True)
                if panel==PANELS[5]:
                    page.get_by_role('button',name='Monte Carlo deneyini çalıştır',exact=True).click()
                    expect(page.get_by_text('A*–Dijkstra eşleşmesi',exact=True)).to_be_visible(timeout=90000)
                    print(f'PASS {w}px 100-scenario Monte Carlo result displayed',flush=True)
                    page.get_by_text('AFAD kanıtları ve bağımsız risk doğrulaması',exact=True).click()
                    expect(page.get_by_text('İRAP maruz bölge kaydı',exact=True)).to_be_visible(timeout=30000)
                    expect(page.get_by_text('Sahada belirlenen heyelan alanı',exact=True)).to_be_visible(timeout=30000)
                    print(f'PASS {w}px sourced AFAD inventory and calibration panel',flush=True)
                if panel==PANELS[6]:
                    download(page,'Rota CSV','rota_v36.csv')
                    page.get_by_role('button',name='PDF raporunu hazırla',exact=True).click()
                    expect(page.get_by_role('button',name='PDF indir',exact=True)).to_be_visible(timeout=90000)
                    download(page,'PDF indir','isparta_v36.pdf')
        except Exception as exc:
            errors.append(f'{w}px: {exc}')
            print(f'FAIL {w}px: {exc}',flush=True)
            page.screenshot(path=OUT/f'{w}-failure.png')
        finally:
            context.close()
    browser.close()

with (OUT/'mobile-results.csv').open('w',encoding='utf-8',newline='') as f:
    writer=csv.writer(f);writer.writerow(['width','panel','result','details']);writer.writerows(records)
    for error in errors:writer.writerow(['','', 'FAIL',error])
assert not errors, '\n'.join(errors)
assert len(records)==16, f'Only {len(records)} panels passed'
print(f'16/16 mobile panel checks passed ({ENGINE} emulation; not physical phone)',flush=True)
