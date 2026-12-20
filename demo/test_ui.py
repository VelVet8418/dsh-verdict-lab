"""Offline UI regression. Requires playwright with installed browsers. No DSH or external network."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import argparse
import json

def check(value, why):
    if not value:
        raise RuntimeError(why)


def run(surface, path, capture):
    browser=surface.launch(headless=True)
    rows=[]
    try:
        for w,h in [(1440,900),(390,844)]:
            page=browser.new_page(viewport=dict(width=w,height=h), device_scale_factor=1, offline=surface.name!='webkit')
            # Playwright WebKit on Windows rejects file: navigation in offline mode. Block HTTP(S) explicitly.
            page.route('http://**/*',lambda route:route.abort())
            page.route('https://**/*',lambda route:route.abort())
            page.set_default_timeout(8000)
            issues=[]
            page.on("pageerror",lambda e: issues.append(str(e)))
            page.on("request",lambda r: issues.append("nonlocal request") if r.url.startswith(("https:","http:")) else None)
            page.goto(path.resolve().as_uri())
            loc=page.locator
            def snap(name):
                if capture and surface.name=='chromium':
                    capture.mkdir(exist_ok=True,parents=True)
                    page.screenshot(path=capture/f'{name}-{w}.png',full_page=True)
            def layout():
                check(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth+1"),f"overflow {surface.name} {w}")
            def goto(tag):
                loc(f'[data-page="{tag}"]').click()
                loc('#'+tag).wait_for()
                layout()
            def details(key):
                loc(f'[data-source="{key}"]').first.click()
                check(loc('dialog').is_visible(), "missing source")
                page.keyboard.press('Escape')
                loc('dialog').wait_for(state='hidden')
            layout()
            check(loc('.slip').count()==2 and loc('.mask').count()==2,'tickets')
            snap('case')
            details('cases')
            for choice in ['left','right']:
                loc('[data-answer="'+choice+'"]').click()
                check(loc('.opened').count()==2 and '保留违规项' in loc('.opened').first.inner_text(),'reveal')
                loc('#reset').click()
            page.keyboard.press("c")
            check('证据找对了' in loc('#response').inner_text(),"hotkey")
            snap('answered')
            loc('.primary').click()
            loc('#chain').wait_for()
            snap('chain')
            for key in ('R12','R03','R07','R14','R17','R16','R08','R13'):
                loc(f'[data-preset="{key}"]').click()
                check(loc('.miss').count() == int(key=='R03'), 'model mismatch')
                check(('暂缓' in loc('#chainVerdict').inner_text()) == (key!='R12'), 'hold')
                layout()
            details('chain')
            goto('grid')
            snap('grid')
            for key,score in dict(exit=117,externalBudget=117,counts=250,exitAndBudget=167,exitAndTime=214,both=270).items():
                loc(f'[data-feature="{key}"]').click()
                check(loc('.dot.missed').count()==270-score and loc('.dot').count()==270,key)
                check(loc('.frac').inner_text().startswith(str(score)), 'wrong score')
            loc('#twin').click()
            before=loc('#histogram').inner_text()
            check('预算满足 · 时间违反' in loc('#pairInfo').inner_text(),'time violation')
            loc('#twin').click()
            check('预算违反 · 时间满足' in loc('#pairInfo').inner_text() and before==loc('#histogram').inner_text(),'budget violation')
            snap('twins')
            loc('[data-i="1"]').click()
            page.keyboard.press('ArrowRight')
            check(loc('[data-i="2"]').get_attribute("aria-pressed")=="true","arrow navigation")
            for i in range(4):
                loc(f'[data-axis="{i}"]').select_option(index=0)
            check(loc('[data-i="0"]').get_attribute("aria-pressed")=="true",'input selectors')
            details('grid')
            goto('notes')
            for key in ('plugin','skills','text','bmk','bench','community'):
                loc(f'[data-note="{key}"]').click()
                check(loc('#notePaper h3').inner_text().strip(),'empty note')
                if key=='bench':
                    check('113.03 ms' in loc('#notePaper').inner_text(),'missing five-process run')
                layout()
            snap('notes')
            details('how')
            goto('case')
            check(not issues,issues)
            rows.append(dict(browser=surface.name,version=browser.version,width=w,height=h,choices=3,events=8,
                             signals=6,notes=6,sources=4,jsErrors=0,remoteRequests=0))
            page.close()
    finally:
        browser.close()
    return rows


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('html',type=Path)
    ap.add_argument('--shots',type=Path)
    ap.add_argument('--save',type=Path)
    args=ap.parse_args()
    data=[]
    with sync_playwright() as p:
        for surface in (p.chromium,p.firefox,p.webkit):
            data.extend(run(surface,args.html,args.shots))
            print(data[-2:],flush=True)
    if args.save:
        with args.save.open('x',encoding='utf8') as fp:
            json.dump(data,fp,indent=2);fp.write('\n')
