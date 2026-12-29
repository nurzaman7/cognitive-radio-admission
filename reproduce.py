"""Regenerate S1 in a NEW directory, keeping the archived results untouched."""
import csv, os, shutil, subprocess, sys
from pathlib import Path
from itertools import zip_longest

root=Path(__file__).resolve().parent
out=Path(sys.argv[1] if len(sys.argv)>1 else 'reproduction').resolve()
out.mkdir(parents=True,exist_ok=False)
for name in ['generate.py','scheduler.cpp','validate.py','analyze.py','figures.py']:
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
run(sys.executable,'analyze.py',log='analysis.txt')
for f in ('per_frame.csv','summary.csv'):
    if list(rows(root/f))!=list(rows(out/f)):raise ValueError('Non-timing difference in '+f)
run(sys.executable,'figures.py')
print('PASS: same inputs, decisions, optima, non-timing summaries and validation totals.')
