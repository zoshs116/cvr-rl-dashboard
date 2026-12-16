"""Actual orange material, cancellation, clearing, and recording switch regression."""
from pathlib import Path
from io import BytesIO
import json,time
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/v16-after';report={'checks':[],'errors':[],'api_errors':[]}
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl']);page=b.new_page(viewport={'width':1600,'height':1050});page.on('pageerror',lambda e:report['errors'].append(str(e)));page.on('response',lambda r:report['api_errors'].append([r.status,r.url]) if '/api/' in r.url and r.status>=400 else None)
 def choose(name):
  page.locator('select[aria-label="확인할 부위"]:visible').select_option(name);expect(page.locator('.robot-viewer')).to_have_attribute('data-highlight-joint',name);page.wait_for_timeout(450)
 def mask(name):
  data=page.locator('.robot-viewer canvas').screenshot();(OUT/(name+'.png')).write_bytes(data);a=np.array(Image.open(BytesIO(data)).convert('RGB')).astype(float)
  # Ignore the caption/badge outside canvas and Rerun native selection outlines.
  return (a[:,:,0]>140)&(a[:,:,0]>a[:,:,1]*1.35)&(a[:,:,1]>55)&(a[:,:,1]>a[:,:,2]*1.4)
 def check(s):report['checks'].append(s);print(s,flush=True)
 try:
  page.goto('http://127.0.0.1:8765/?policy=8d619640cc193b9110cb&view=signals',wait_until='networkidle');page.get_by_role('button',name='3D · 영상',exact=True).click();page.locator('.robot-viewer canvas').wait_for(timeout=90000);page.locator('.viewer-loading').wait_for(state='hidden',timeout=90000);page.wait_for_timeout(400)
  choose('FR_calf_joint');first=mask('right-calf');choose('FL_calf_joint');second=mask('left-calf');assert first.sum()>20 and second.sum()>20,(first.sum(),second.sum());overlap=(first&second).sum()/max(1,first.sum());assert overlap<.4,overlap;check('Switching calf restores old orange pixels and colors only the new calf')
  choose('');clear=mask('cleared');assert clear.sum()<max(20,second.sum()*.1),clear.sum();check('Clearing a selection restores the original materials')
  choose('FR_calf_joint');baseline=mask('settled-right')
  for name in ['FL_thigh_joint','FR_thigh_joint','FL_calf_joint','FR_calf_joint']:page.locator('select[aria-label="확인할 부위"]:visible').select_option(name);page.wait_for_timeout(12)
  expect(page.locator('.robot-viewer')).to_have_attribute('data-highlight-joint','FR_calf_joint');page.wait_for_timeout(600);rapid=mask('rapid-final');assert np.logical_xor(baseline,rapid).sum()<max(30,baseline.sum()*.2),(baseline.sum(),rapid.sum());check('Rapid changes and aborted requests leave the final joint with no stale orange parts')
  page.locator('.robot-viewer canvas').evaluate('(e)=>e.dataset.persistV16="same"');page.get_by_role('button',name='확대해서 분석',exact=True).click();d=page.get_by_role('dialog',name='3D 확대 분석',exact=True);expect(d.locator('.robot-viewer canvas')).to_have_attribute('data-persist-v16','same');choose('__body__');assert mask('body').sum()>100;choose('FR_calf_joint');d.get_by_label('실행 선택',exact=True).select_option('556d9cadd5aa58013d7b');page.locator('.robot-viewer canvas').wait_for(timeout=90000);page.locator('.viewer-loading').wait_for(state='hidden',timeout=90000);expect(page.locator('.robot-viewer')).to_have_attribute('data-highlight-joint','FR_calf_joint');page.wait_for_timeout(500);assert mask('failure-right').sum()>20;check('Body, expanded view and new recording keep correct selected material')
  page.screenshot(path=str(OUT/'expanded-selection.png'));assert not report['errors'],report['errors'];assert not report['api_errors'],report['api_errors'];report['status']='passed'
 except Exception as exc:report.update(status='failed',failure=str(exc));page.screenshot(path=str(OUT/'failure.png'));raise
 finally:(OUT/'selection-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));b.close()
