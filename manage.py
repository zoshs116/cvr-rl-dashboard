#!/usr/bin/env python3
"""Start/stop only this local application. Never manages training/robot processes."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import urllib.request
import webbrowser

ROOT=Path(__file__).resolve().parent
STATE=ROOT/'data'/'server.json'


def owned(state):
    try:
        pid=int(state['pid']);command=Path(f'/proc/{pid}/cmdline').read_bytes().replace(b'\0',b' ').decode()
        return 'backend.cli serve' in command and str(ROOT/'.venv/bin/python') in command
    except (FileNotFoundError,KeyError,ValueError,ProcessLookupError):return False


def main():
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['start','stop','status']);parser.add_argument('--port',type=int,default=8765);parser.add_argument('--open',action='store_true');args=parser.parse_args()
    state=json.loads(STATE.read_text()) if STATE.is_file() else {}
    running=owned(state)
    if args.command=='status':
        print(f'실행 중: http://127.0.0.1:{state["port"]}' if running else '중지됨');return
    if args.command=='stop':
        if running:
            os.kill(state['pid'],signal.SIGTERM)
            for _ in range(100):
                if not owned(state):break
                time.sleep(.05)
            if owned(state):raise SystemExit('서버가 아직 종료 중입니다. 잠시 후 상태를 확인하세요.')
            print('CVR Lab-RL DashBoard 서버를 종료했습니다.')
        else:print('관리 중인 서버가 없습니다.')
        STATE.unlink(missing_ok=True);return
    if not running:
        python=ROOT/'.venv/bin/python';index=ROOT/'frontend/dist/index.html'
        if not python.exists() or not index.exists():raise SystemExit('먼저 README의 설치·빌드 절차를 완료하세요.')
        STATE.parent.mkdir(exist_ok=True)
        with (STATE.parent/'server.log').open('ab') as logfile:
            proc=subprocess.Popen([str(python),'-m','backend.cli','serve','--port',str(args.port)],cwd=ROOT,stdout=logfile,stderr=logfile,start_new_session=True)
        state={'pid':proc.pid,'port':args.port};STATE.write_text(json.dumps(state))
        for _ in range(80):
            if proc.poll() is not None:raise SystemExit('서버 시작 실패: data/server.log를 확인하세요.')
            try:
                with urllib.request.urlopen(f'http://127.0.0.1:{args.port}/api/health',timeout=.3) as response:
                    if response.status==200 and json.load(response).get('pid')==proc.pid:break
            except OSError:time.sleep(.1)
        else:raise SystemExit('서버 준비 시간 초과: data/server.log를 확인하세요.')
    url=f'http://127.0.0.1:{state["port"]}'
    print(url)
    if args.open:webbrowser.open(url)


if __name__=='__main__':main()
