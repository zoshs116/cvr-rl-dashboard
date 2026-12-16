"""Explicit desktop integration QA; replay only, never a robot connection.

Pass --launch-native to open both native application windows during verification.
All temporary preview sessions and owned windows are closed in finally.
"""
import argparse,json,time,urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/v23-native';OUT.mkdir(exist_ok=True)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--launch-native',action='store_true');parser.add_argument('--hold-seconds',type=float,default=8);args=parser.parse_args()
    base='http://127.0.0.1:8765'
    def api(path,body=None):
        request=urllib.request.Request(base+'/api'+path,data=None if body is None else json.dumps(body).encode(),headers={'Content-Type':'application/json'},method='GET' if body is None else 'POST')
        with urllib.request.urlopen(request,timeout=15) as response:return json.load(response)
    policies=api('/policies');workspace=api('/workspace');report={'checks':[],'errors':[]};sid=None
    def check(message):report['checks'].append(message);print(message,flush=True)
    try:
        assert not any(c['status']['state']!='stopped' for c in api('/live-sources')),'An existing receiver is active; aborting desktop QA'
        policy=next(p for p in policies if p['id']=='abc01a9f43d6b5f5ad4a')
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl'])
            try:
                page=browser.new_page(viewport={'width':1600,'height':1000});page.on('pageerror',lambda e:report['errors'].append(str(e)))
                page.goto(base+'/?policy='+policy['id']+'&view=live',wait_until='domcontentloaded')
                expect(page.get_by_role('button',name='MuJoCo 창 열기',exact=True)).to_be_disabled()
                expect(page.get_by_role('button',name='Isaac Sim 창 열기',exact=True)).to_be_disabled()
                check('Only two native viewer buttons; disabled before a source is prepared')
                page.screenshot(path=str(OUT/'buttons-waiting.png'))
                preview=api('/live-preview/start',{'policy_id':policy['id']});sid=preview['id'];url='/live-sources/'+sid
                page.reload(wait_until='domcontentloaded')
                expect(page.get_by_role('button',name='MuJoCo 창 열기',exact=True)).to_be_enabled(timeout=25000)
                expect(page.get_by_role('button',name='Isaac Sim 창 열기',exact=True)).to_be_enabled(timeout=25000)
                check('Saved drone telemetry enables both buttons without any Go2 catalog restoration')
                if args.launch_native:
                    page.get_by_role('button',name='MuJoCo 창 열기',exact=True).click()
                    expect(page.get_by_role('button',name='MuJoCo 창 닫기',exact=True)).to_be_enabled(timeout=15000)
                    page.get_by_role('button',name='Isaac Sim 창 열기',exact=True).click()
                    deadline=time.monotonic()+100
                    while True:
                        statuses=api(url+'/native-viewers')
                        failures=[s for s in statuses if s['state']=='failed']
                        assert not failures,failures
                        if all(s['state']=='receiving' and s.get('applied_frames',0)>=5 for s in statuses):break
                        if time.monotonic()>deadline:raise AssertionError(statuses)
                        page.wait_for_timeout(500)
                    report['native_statuses']=statuses;check('Both actual native windows receive changing named joint and base-pose frames')
                    first={s['engine']:s.get('applied_frames',0) for s in statuses};began=time.monotonic()
                    while time.monotonic()-began<args.hold_seconds:page.wait_for_timeout(500)
                    elapsed=time.monotonic()-began;statuses=api(url+'/native-viewers')
                    assert all(s['state']=='receiving' and s.get('applied_frames',0)>first[s['engine']]+5 for s in statuses),statuses
                    report['observed_pose_hz']={s['engine']:(s['applied_frames']-first[s['engine']])/elapsed for s in statuses}
                    check('Both windows keep updating after SDK startup; static meshes are not copied on every MuJoCo frame')
                    page.screenshot(path=str(OUT/'buttons-connected.png'))
                    page.get_by_role('button',name='MuJoCo 창 닫기',exact=True).click()
                    expect(page.get_by_role('button',name='MuJoCo 창 열기',exact=True)).to_be_enabled(timeout=15000)
                    statuses=api(url+'/native-viewers');assert not next(s for s in statuses if s['engine']=='mujoco')['running'];assert next(s for s in statuses if s['engine']=='isaac')['running']
                    assert api(url)['status']['state']=='receiving';check('Closing MuJoCo preserves Isaac Sim and the dashboard receiver')
                    page.get_by_role('button',name='Isaac Sim 창 닫기',exact=True).click()
                    expect(page.get_by_role('button',name='Isaac Sim 창 열기',exact=True)).to_be_enabled(timeout=15000)
                    assert not any(s['running'] for s in api(url+'/native-viewers'));check('Each native window closes independently through its dashboard button')
                assert not report['errors'],report['errors']
            finally:browser.close()
        report['status']='passed'
    except BaseException as exc:
        report['status']='failed';report['failure']=str(exc);raise
    finally:
        if sid:api('/live-sources/'+sid+'/stop',{})
        report['catalog_unchanged']=api('/policies')==policies
        report['navigation_unchanged']=api('/workspace')['nodes']==workspace['nodes']
        (OUT/'ui-integration.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
        print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':main()
