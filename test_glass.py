"""Exercise actual touch input and the AO 7.2.2 glass interface."""
from playwright.sync_api import sync_playwright
import sys

with sync_playwright() as pw:
    browser=pw.chromium.launch(args=['--no-sandbox'])
    for width in (390,430):
        p=browser.new_page(viewport={'width':width,'height':844},is_mobile=True,has_touch=True,
                           color_scheme='light',reduced_motion='reduce' if width==430 else 'no-preference')
        p.set_default_timeout(30000)
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        c=p.context.new_cdp_session(p)
        def touch(kind,*points):
            c.send('Input.dispatchTouchEvent',dict(type='touch'+kind,touchPoints=[dict(x=x,y=y,id=i) for i,(x,y) in enumerate(points)]))
        def wait(n):
            p.wait_for_function(f"document.querySelector('#pageSurface').dataset.pdfPage==='{n}' && !document.querySelector('#viewport').hasAttribute('aria-busy')")
        def bars(visible):
            p.wait_for_function("['header','footer'].every(s=>+getComputedStyle(document.querySelector(s)).opacity==="+str(int(visible))+")",timeout=3000)
        p.goto(sys.argv[1].rstrip('/')+'/#p=1')
        wait(1)
        assert p.locator('#workspace').count()==1
        assert p.locator('.count #printed').count()==1
        assert p.locator('header').evaluate("(e)=>getComputedStyle(e).position==='absolute' && getComputedStyle(e).backdropFilter.includes('blur')")
        assert p.locator('footer').bounding_box()['width']<=width
        start=p.locator('#paper').bounding_box()
        p.touchscreen.tap(width//2,420);bars(False)
        assert p.locator('#paper').bounding_box()==start
        p.touchscreen.tap(width//2,420);bars(True)
        touch('Start',(width-70,440))
        for i in range(1,7):touch('Move',(width-70-180*i/6,440))
        touch('End');wait(2)
        p.wait_for_timeout(300)
        touch('Start',(70,440))
        for i in range(1,7):touch('Move',(70+180*i/6,440))
        touch('End');wait(1)
        p.wait_for_timeout(300)
        touch('Start',(width/2-45,440),(width/2+45,440))
        for i in range(1,7):touch('Move',(width/2-45-i*9,440),(width/2+45+i*9,440))
        touch('End')
        p.wait_for_function(f"document.querySelector('#paper').offsetWidth>{width*1.5}")
        assert not errors,errors
        print('AO 7.2.2 glass and real touch PASS',width,flush=True)
        p.close()
    browser.close()
