from pathlib import Path
import subprocess as sp,time,urllib.request,json,tempfile
root=Path(__file__).resolve().parents[1]
processes=[]
def start(folder,*args):
    proc=sp.Popen(args,cwd=root/folder)
    processes.append(proc)
try:
    start('backend','.venv/bin/python','-m','uvicorn','app.main:app','--host','127.0.0.1','--port','18080')
    start('backend','.venv/bin/python','-m','app.worker')
    for _ in range(60):
        if processes[0].poll() is not None: raise RuntimeError('DP API exited')
        try:
            with urllib.request.urlopen('http://127.0.0.1:18080/api/dp/v1/health',timeout=1) as res:
                assert json.load(res)['service']=='iscp-dp'
            break
        except OSError:time.sleep(.25)
    else: raise RuntimeError('DP API not ready')
    start('frontend','node_modules/.bin/vite','--host','127.0.0.1','--strictPort','--port','15173')
    url='http://127.0.0.1:15173'
    for _ in range(60):
        assert all(p.poll() is None for p in processes)
        try:
            with urllib.request.urlopen(url+'/api/dp/v1/health',timeout=1) as res:
                assert json.load(res)['service']=='iscp-dp'
            break
        except OSError:time.sleep(.25)
    else:raise RuntimeError('DP startup failed')
    req=urllib.request.Request(url+'/api/dp/v1/demo/reviews',data=b'{"action":"list","model":"MBG-DEMO"}',
       headers={'Content-Type':'application/json','X-Demo-Actor':'reviewer'})
    assert json.load(urllib.request.urlopen(req,timeout=3))['items'][0]['state']=='published'
    print('PASS local API and Vite proxy',flush=True)
    import os
    if os.getenv("DP_PREVIEW") == "1":
        print("DP preview: "+url+"/#products  (Ctrl+C to stop)",flush=True)
        try:
            while all(p.poll() is None for p in processes):
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        raise SystemExit(0)
    chrome=Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
    if chrome.exists():
        with tempfile.TemporaryDirectory() as d:
            html=sp.check_output([str(chrome),'--headless','--disable-background-networking','--no-first-run',
                '--user-data-dir='+d,'--virtual-time-budget=5000','--dump-dom',url+'/#reviewer'],timeout=30).decode()
            assert '已发布' in html and '配置中心' in html
            print('PASS Chrome review view')
        sp.run(["node",str(root/"scripts/quality-browser.mjs"),str(chrome)],check=True,timeout=60)
        sp.run(["node",str(root/"scripts/audit-browser.mjs"),str(chrome)],check=True,timeout=60)
        sp.run(['node',str(root/'scripts/t06-browser.mjs'),str(chrome)],check=True,timeout=50)
        sp.run(['node',str(root/'scripts/t07-browser.mjs'),str(chrome)],check=True,timeout=50)
        fixtures=next((root/'docs/prd').glob('**/DP-01-001_*/assets/v02'))
        sp.run(['node',str(root/'scripts/t08-browser.mjs'),str(chrome),str(fixtures)],check=True,timeout=50)
        sp.run(['node',str(root/'scripts/t09-browser.mjs'),str(chrome)],check=True,timeout=50)
        sp.run(["node",str(root/"scripts/sales-browser.mjs"),str(chrome)],check=True,timeout=60)
        sp.run(["node",str(root/"scripts/channel-browser.mjs"),str(chrome)],check=True,timeout=60)
        sp.run(["node",str(root/"scripts/customer-browser.mjs"),str(chrome)],check=True,timeout=60)
        sp.run(["node",str(root/"scripts/demand-browser.mjs"),str(chrome)],check=True,timeout=60)
        sp.run(["node",str(root/"scripts/handover-browser.mjs"),str(chrome)],check=True,timeout=60)
        sp.run(["node",str(root/"scripts/calendar-browser.mjs"),str(chrome)],check=True,timeout=60)
        sp.run(["node",str(root/"scripts/cycle-browser.mjs"),str(chrome)],check=True,timeout=60)
        sp.run(["node",str(root/"scripts/freeze-browser.mjs"),str(chrome)],check=True,timeout=60)
        sp.run(["node",str(root/"scripts/template-browser.mjs"),str(chrome)],check=True,timeout=60)
        sp.run(["node",str(root/"scripts/submission-browser.mjs"),str(chrome)],check=True,timeout=60)
        sp.run(["node",str(root/"scripts/comparison-browser.mjs"),str(chrome)],check=True,timeout=60)
    else:print('SKIP Chrome unavailable')
finally:
    for p in processes[::-1]:
        if p.poll() is None:p.terminate()
    for p in processes:p.wait(timeout=10)
