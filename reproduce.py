"""Regenerate S1 in a NEW directory, keeping the archived results untouched."""
import csv, os, shutil, subprocess, sys
from pathlib import Path
from itertools import zip_longest

root=Path(__file__).resolve().parent
out=Path(sys.argv[1] if len(sys.argv)>1 else 'reproduction').resolve()
out.mkdir(parents=True,exist_ok=False)
for name in ['generate.py','scheduler.cpp','validate.py','crosscheck.py','analyze.py','figures.py','fixed_cases.py','recorded_schedules.csv']:
    shutil.copy2(root/name,out/name)
def run(*args,log=None):
    print('Running',*args,flush=True)
    if log:
        with (out/log).open('w') as f:subprocess.run(args,cwd=out,check=True,stdout=f)
    else:subprocess.run(args,cwd=out,check=True)
def same(name):
    if (root/name).read_bytes()!=(out/name).read_bytes():raise ValueError(name+' differs')
def rows(path):
    with path.open() as f:
        for r in csv.DictReader(f):
            yield {k:v for k,v in r.items() if k not in ('ns','filter_ns','naive_ns')}
run(sys.executable,'generate.py')
same('instances.txt')
run(os.environ.get('CXX','c++'),'-std=c++17','-O3','scheduler.cpp','-o','scheduler')
run(str(out/'scheduler'))
for f in ('events.csv',):
    for i,(a,b) in enumerate(zip_longest(rows(root/f),rows(out/f))):
        if a!=b:raise ValueError(f'Event mismatch at index {i}')
run(sys.executable,'validate.py',log='validation.txt')
same('tiny_optima.csv')
same('validation.txt')
run(sys.executable,'crosscheck.py',log='crosscheck.txt')  # several minutes on eight cores
same('crosscheck.txt')
run(sys.executable,'analyze.py',log='analysis.txt')
for f in ('per_frame.csv','summary.csv'):
    if list(rows(root/f))!=list(rows(out/f)):raise ValueError('Non-timing difference in '+f)
run(sys.executable,'figures.py')
# Six-node example of the paper: both serial passes fail and the joint search succeeds.
ex=out/'example'
ex.mkdir()
shutil.copy2(root/'example_frame.txt',ex/'instances.txt')
subprocess.run([str(out/'scheduler')],cwd=ex,check=True)
if list(rows(ex/'events.csv'))!=list(rows(root/'example_events.csv')):raise ValueError('Example differs')
last={r['policy']:r for r in rows(ex/'events.csv') if r['i']=='1'}
assert last['serial']['fresh']=='' and last['dual']['fresh']=='' and last['exact']['phase']=='3'
# Four fixed cases of Appendix A.
run(sys.executable,'fixed_cases.py',log='fixed_cases.txt')
same('fixed_cases.txt')
print('PASS: same inputs, decisions, optima, non-timing summaries, both sets of check totals, the example and the fixed cases.')
