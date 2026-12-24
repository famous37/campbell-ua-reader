from playwright.sync_api import sync_playwright
import sys
base=sys.argv[1].rstrip('/')+'/'
with sync_playwright() as pw:
    browser=pw.chromium.launch(args=['--no-sandbox'])
    for w in (390,430,1280):
        p=browser.new_page(viewport={'width':w,'height':860})
        p.set_default_timeout(30000)
        def check(n):
            p.wait_for_selector(f'#paper.surface-ready #pageSurface[data-pdf-page="{n}"]')
            p.wait_for_function(f'document.querySelector("#page").value==="{n}"&&!document.querySelector("#viewport").hasAttribute("aria-busy")')
            assert '707' in p.inner_text('#total')
        p.goto(base+'#p=1');check(1)
        p.locator('#next').click();check(2)
        p.locator('#page').fill('3');p.locator('#page').press('Enter');check(3)
        p.locator('#next').click();check(4)
        assert 'Копірайт' in p.inner_text('#printed')
        p.locator('#next').click();check(5)
        p.locator('#page').fill('25');p.locator('#page').press('Enter');check(25)
        p.locator('#prev').click();check(24)
        p.locator('#next').click();check(25)
        p.locator('#page').fill('74');p.locator('#page').press('Enter');check(74)
        p.locator('#mark').click();assert p.get_attribute('#mark','aria-pressed')=='true'
        p.locator('#toc').click();p.locator('#search').fill('ОСНОВИ ВНУТРІШНЬОЇ ФІКСАЦІЇ');p.get_by_text('1. ОСНОВИ ВНУТРІШНЬОЇ ФІКСАЦІЇ',exact=False).first.wait_for()
        p.locator('#close').click()
        p.locator('#viewSettingsOpen').click()
        if w<=600:
            old=float(p.get_attribute('#pageSurface','data-pdf-scale'))
            p.locator('#plus').click()
            p.locator('#viewSettingsClose').click()
            p.wait_for_function(f'Number(document.querySelector("#pageSurface").dataset.pdfScale)>{old}')
        else:
            p.locator('#viewSettingsClose').click()
            old=float(p.get_attribute('#pageSurface','data-pdf-scale'))
            p.locator('#plus').click()
            p.wait_for_function(f'Number(document.querySelector("#pageSurface").dataset.pdfScale)>{old}')
        p.locator('#full').click();p.wait_for_selector('body.reading')
        p.locator('#exitRead').click();p.wait_for_selector('body:not(.reading)')
        p.locator('#page').fill('707');p.locator('#page').press('Enter');check(707)
        assert 'Вкладка-18' in p.inner_text('#printed')
        print('Manual AO native PASS',w,flush=True)
        p.close()
    browser.close()
