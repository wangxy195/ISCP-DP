"""DP-01-001 G1. Check the retained evidence and index each AC to a passing regression."""
import csv
from pathlib import Path
import re
import sys

root = Path(__file__).resolve().parents[1]
book = root/'docs/runbooks'
folder = book/'G1'
log = (book/'T11-results.txt').read_text().splitlines()
matrix = list(csv.reader((book/'P02-P11/S01-AC.csv').open(encoding='utf-8-sig')))
assert [r[0] for r in matrix[1:]] == [f'AC{i:02}' for i in range(1,41)]
assert all(r[4]=='模拟通过' and (book/'P02-P11'/r[5]).is_file() for r in matrix[1:])
assert 'server stopped' in log and any('PASS isolated database' in line for line in log)
audit = list(csv.DictReader((folder/'audit.csv').open()))
assert len({r['request_id'] for r in audit})==len(audit)
for action,result in [('approve','403'),('publish','200'),('resolve','422'),('resolve','200')]:
    assert any(r['action']=='DP-01-001.'+action and r['result']==result for r in audit)
for name in ['P05','P06','P07','P08-live','P08-history']:
    assert (folder/(name+'.png')).read_bytes().startswith(b'\x89PNG\r\n\x1a\n')
tests = ['t06_read','t07_write','t08_import','t09_review','t10_reports','t11_resolve']
index = [['编号','核验内容','隔离回归脚本','T11-results.txt 行号','补充证据']]
files = {3:'P06.png',15:'audit.csv',18:'audit.csv',20:'P08-live.png',22:'P07.png',23:'audit.csv',
         24:'audit.csv',34:'P06.png',35:'P07.png',36:'P08-history.png / P08-live.png',38:'audit.csv'}
for i,r in enumerate(matrix[1:],1):
    hits = []
    for j,line in enumerate(log,1):
        if line.startswith('PASS ') and any(r[0][2:] in group.split('/') for group in re.findall(r'AC(\d\d(?:/\d\d)*)',line)):
            hits.append(str(j))
    assert hits,r[0]
    t = next(n for n,nums in enumerate(([2],[9,10,14,27,28,29],[1,3,4,5,6,7,8,11,12,13],
        [15,16,17,18,19,21,25,30,31,32,33],[20,22,26,34,35,36,37,38,39],[23,24],[40])) if i in nums)
    script = 'scripts/t06-browser.mjs' if i==40 else 'backend/tests/'+tests[t]+'.py'
    assert (root/script).is_file()
    index.append([r[0],r[3],script,','.join(hits),files.get(i,'')])
dest = folder/'AC-index.csv'
if '--write' in sys.argv:
    with dest.open('w',encoding='utf-8-sig',newline='') as f:
        csv.writer(f).writerows(index)
assert list(csv.reader(dest.open(encoding='utf-8-sig')))==index
print(f'DP-01-001 G1: 40 indexed ACs, {len(audit)} demo audit rows, 5 screenshots')
