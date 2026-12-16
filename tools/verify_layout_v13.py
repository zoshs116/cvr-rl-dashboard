"""Final selector labels, native bookmark deletion and narrow full-screen layout."""
from pathlib import Path
import json,time,re
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1];rid=json.loads((ROOT/'artifacts/v11-final-recordings.json').read_text())['runs'][0]['run_id'];name='검증V13-final-'+str(int(time.time()));mid=None
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl']);page=b.new_page(viewport={'width':1280,'height':900})
 try:
  page.goto('http://127.0.0.1:8765/?policy=8d619640cc193b9110cb&view=signals',wait_until='networkidle');r=page.request.post(f'http://127.0.0.1:8765/api/runs/{rid}/marks',data={'step':470,'label':name});assert r.ok;mid=r.json()['id'];page.reload(wait_until='networkidle');page.get_by_role('button',name='3D · 영상',exact=True).click();page.locator('.robot-viewer .viewer-loading').wait_for(state='hidden',timeout=90000);page.get_by_role('button',name='확대해서 분석',exact=True).click();d=page.get_by_role('dialog',name='3D 확대 분석',exact=True)
  expect(d.get_by_text('페이지 선택',exact=True)).to_be_visible();expect(d.get_by_text('실행 선택',exact=True)).to_be_visible();d.locator('.bookmark-tools').get_by_role('button',name=re.compile(r'^북마크 \d+$')).click();d.get_by_role('button',name=name+' 북마크 삭제',exact=True).click();expect(d.get_by_role('button',name=name+' 북마크 삭제',exact=True)).to_have_count(0);assert not any(m.get('id')==mid for m in page.request.get(f'http://127.0.0.1:8765/api/runs/{rid}/marks?env=0&episode=0').json());page.screenshot(path=str(ROOT/'artifacts/v13-final-expanded.png'))
  page.set_viewport_size({'width':390,'height':900});page.wait_for_timeout(150);box=d.bounding_box();assert box['x']>=0 and box['x']+box['width']<=390;assert not d.locator('.presentation-navigation').evaluate('(e)=>e.scrollWidth>e.clientWidth');(ROOT/'artifacts/v13-final-layout-and-delete.json').write_text(json.dumps({'status':'passed','visible_page_and_execution_labels':True,'delete_bookmark_via_ui':True,'expanded_mobile_width':box['width']}));print('북마크 UI 삭제·확대 선택기 라벨·390px 배치 확인')
 finally:
  if mid:page.request.delete(f'http://127.0.0.1:8765/api/runs/{rid}/marks/{mid}')
  b.close()
