# conda.py REPODATA SUBDIR OUT: download python 3.13 and what it needs from conda-forge (newest build that fits); needs zstandard
import json,sys,zstandard,urllib.request,os,subprocess,re,zipfile,io,tarfile
rep,sub,out=sys.argv[1:4]
d=json.loads(zstandard.ZstdDecompressor().stream_reader(open(rep,'rb')).read())
P={**d['packages'],**d['packages.conda']}
want={'python':lambda r:r['version'].startswith('3.13.') and r['build'].endswith('_cp313') ,'openssl':lambda r:r['version'].startswith('3.5.'),'tk':None}
base=[f for f,r in P.items() if r['name']=='python' and want['python'](r)]
b=max(base,key=lambda f:P[f].get('timestamp',0)); r=P[b]; get={'python':b}
skip={'tk','python_abi','tzdata','ncurses','readline','__osx','__glibc','ld_impl_linux-aarch64','ca-certificates','_openmp_mutex','libgomp','__unix','libuuid','libxcrypt','icu'}
def ver(v): return [int(x) for x in re.findall(r'\d+',v)]
def ok(v,spec):
    for alt in spec.split(','):
        m=re.match(r'(>=|<|==|=)?([\w.*]+)',alt)
        op,x=m[1],m[2]; x=x.replace('.0a0','').replace('a0','')
        a,c=ver(v),ver(x)
        if op=='>=' and not a>=c: return False
        if op=='<' and not a<c: return False
        if op is None and x!='*' and not v.startswith(x.rstrip('.*')): return False
    return True
todo=list(r['depends'])
while todo:
    s=todo.pop().split(); n=s[0]
    if n in skip or n in get or n.startswith('__'): continue
    c=[f for f,q in P.items() if q['name']==n and (len(s)<2 or ok(q['version'],s[1])) and (len(s)<3 or q['build']==s[2] or '*' in s[2]) and not any(x.startswith('icu') for x in q['depends'])]
    f=max(c,key=lambda f:P[f].get('timestamp',0)); get[n]=f; todo+=P[f]['depends']
os.makedirs(out,exist_ok=True)
for n,f in get.items():
    print(f,P[f].get('license'))
    data=urllib.request.urlopen(f'https://conda.anaconda.org/conda-forge/{sub}/{f}').read()
    import hashlib; assert hashlib.sha256(data).hexdigest()==P[f]['sha256']
    z=zipfile.ZipFile(io.BytesIO(data))
    for m in z.namelist():
        if m.endswith('.tar.zst'):
            t=tarfile.open(fileobj=io.BytesIO(zstandard.ZstdDecompressor().stream_reader(io.BytesIO(z.read(m))).read()))
            t.extractall(out if m.startswith('pkg-') else os.path.join(out,'info',n),filter='tar')
