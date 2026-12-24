import sys,json
from pathlib import Path
from playwright.sync_api import sync_playwright
base=sys.argv[1].rstrip('/')+'/'
books=json.loads(Path(sys.argv[2]).read_text())
with sync_playwright() as pw:
    browser=pw.chromium.launch(args=['--no-sandbox'])
    for b in books:
        N=b['pages']; route=base+b['slug']+'/ao/'
        for w in (390,1280):
            p=browser.new_page(viewport={'width':w,'height':860},has_touch=w<600,is_mobile=w<600)
            p.set_default_timeout(45000)
            def check(n):
                p.wait_for_selector(f'#paper.surface-ready #pageSurface[data-pdf-page="{n}"]')
                p.wait_for_function(f'document.querySelector("#page").value==="{n}"&&!document.querySelector("#viewport").hasAttribute("aria-busy")')
                assert str(N) in p.inner_text('#total')
            def goto(n):
                p.locator('#page').fill(str(n));p.locator('#page').press('Enter');check(n)
            p.goto(route+'#p=1');check(1);p.locator('#next').click();check(2)
            goto(b['cp']);assert 'Копірайт' in p.inner_text('#printed')
            goto(min(25,N));p.locator('#mark').click();assert p.get_attribute('#mark','aria-pressed')=='true'
            p.locator('#toc').click();p.locator('#panel[open]').wait_for()
            p.locator('#tabToc').click();p.locator('#search').fill('Від перекладача')
            hit=p.locator('#entries button:visible').filter(has_text='Від перекладача').first
            hit.wait_for();hit.click();check(2)
            p.locator('#toc').click();p.locator('#tabSearch').click();p.locator('#search').fill('перекладача');p.locator('#search').press('Enter')
            p.wait_for_function("document.querySelector('#note').textContent.includes('Знайдено сторінок:')")
            assert p.locator('#entries button:visible').count()>0
            p.locator('#close').click();goto(min(25,N))
            p.locator('#viewSettingsOpen').click()
            if w<600:
                old=float(p.get_attribute('#pageSurface','data-pdf-scale'));p.locator('#plus').click();p.locator('#viewSettingsClose').click()
            else:
                p.locator('#viewSettingsClose').click();old=float(p.get_attribute('#pageSurface','data-pdf-scale'));p.locator('#plus').click()
            p.wait_for_function(f'Number(document.querySelector("#pageSurface").dataset.pdfScale)>{old}')
            p.locator('#full').click();p.wait_for_selector('body.reading');p.locator('#exitRead').click();p.wait_for_selector('body:not(.reading)')
            # Auto-hidden controls can be explicitly restored by Escape, as in the actual reader.
            goto(N);p.keyboard.press('Escape');p.locator('#prev').wait_for(state='visible');p.locator('#prev').click();check(N-1)
            if b['slug']=='solomin':
                for corrected_page in (17,18,26,27,189):
                    p.keyboard.press('Escape');goto(corrected_page)
            print('READER PASS',b['slug'],w,N,flush=True);p.close()
    browser.close()
