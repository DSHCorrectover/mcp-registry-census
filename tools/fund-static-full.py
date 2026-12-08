import json, urllib.request, os, subprocess, gzip, time
AUTH_PAT=('api_key','apiKey','apikey','token','secret','credential','password','access_key','private_key')
fund_kw=('payment','wallet','transfer','withdraw','invoice','billing','crypto','trade','checkout','refund','pay','purchase','charge')
def is_fund(d):
    txt=f"{d.get('category','')} {d.get('name','')} {d.get('description','')}".lower()
    return any(k in txt for k in fund_kw)
OUT='/home/z/my-project/mcp-registry-census/fund-static-full-20261204.jsonl'
done=set()
if os.path.exists(OUT):
    for ln in open(OUT):
        try: done.add(json.loads(ln)['pkg'])
        except Exception: pass
pk=[]
for ln in gzip.open('/tmp/atlas-servers.jsonl.gz','rt',encoding='utf-8'):
    d=json.loads(ln)
    if d.get('package_type') in ('npm','pypi','pip') and d.get('package_name') and is_fund(d) and d['package_name'] not in done:
        pk.append((d['package_type'], d['package_name'], d.get('tool_count') or 0, d.get('slug')))
pk.sort(key=lambda x:-x[2])
print('todo:', len(pk), 'done:', len(done), flush=True)
out=open(OUT,'a',encoding='utf-8')
for i,(ptype, name, tc, slug) in enumerate(pk):
    try:
        if ptype=='npm':
            enc=name.replace('/','%2F') if name.startswith('@') else name
            meta=json.load(urllib.request.urlopen(urllib.request.Request(f'https://registry.npmjs.org/{enc}/latest',headers={'User-Agent':'cc'}),timeout=20))
            tar=meta.get('dist',{}).get('tarball')
            if not tar: out.write(json.dumps({'pkg':name,'verdict':'no-tarball'})+'\n'); out.flush(); continue
        else:
            meta=json.load(urllib.request.urlopen(urllib.request.Request(f'https://pypi.org/pypi/{name}/json',headers={'User-Agent':'cc'}),timeout=20))
            tl=[x['url'] for x in meta.get('urls',[]) if x['packagetype']=='sdist']
            if not tl: out.write(json.dumps({'pkg':name,'verdict':'no-sdist'})+'\n'); out.flush(); continue
            tar=tl[0]
        subprocess.run(['curl','-fsSL','--max-time','30','-o','/tmp/pilot-pkg/p.tgz',tar],check=True,timeout=40)
        d=f'/tmp/full-pkg/{slug}'
        os.makedirs(d,exist_ok=True)
        subprocess.run(['tar','xf','/tmp/pilot-pkg/p.tgz','-C',d],check=True,timeout=30)
        pat='(name|description).{0,60}(payment|wallet|transfer|withdraw|invoice|billing|crypto|trade|checkout|refund|pay|purchase|charge)'
        r=subprocess.run(['rg','-i','--no-heading','-m','40',pat,d,'-g','*.js','-g','*.py','-g','*.ts','-g','*.go','-g','*.rs'],capture_output=True,text=True,timeout=30)
        fh=(r.stdout or '').strip()
        authn=0
        if fh:
            a=subprocess.run(['rg','-i','--no-heading','|'.join(AUTH_PAT),d,'-g','*.js','-g','*.py','-g','*.ts','-g','*.go','-g','*.rs'],capture_output=True,text=True,timeout=30)
            authn=len([l for l in (a.stdout or '').strip().split('\n') if l.strip()])
        out.write(json.dumps({'pkg':name,'type':ptype,'slug':slug,'declared_tools':tc,'fund_match_lines':len(fh.split(chr(10))) if fh else 0,'auth_ref_lines':authn,'verdict':'fund-tools-found' if fh else 'no-fund-tool-in-src'})+'\n')
        out.flush()
        subprocess.run(['rm','-rf',d])
    except Exception as e:
        out.write(json.dumps({'pkg':name,'verdict':'err','err':str(e)[:60]})+'\n'); out.flush()
    if (i+1)%50==0: print('prog', i+1, '/', len(pk), flush=True)
print('FULL DONE', flush=True)
