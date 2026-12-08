import json, urllib.request, os, subprocess
pkgs=json.load(open('/tmp/pilot-pkgs.json'))
AUTH_PAT=('api_key','apiKey','apikey','token','secret','credential','password','access_key','private_key')
results=[]
for ptype, name, tc, slug, cat in pkgs:
    try:
        if ptype=='npm':
            enc=name.replace('/','%2F') if name.startswith('@') else name
            u=f'https://registry.npmjs.org/{enc}/latest'
            meta=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'cc'}),timeout=20))
            tar=meta.get('dist',{}).get('tarball')
            if not tar: results.append({'pkg':name,'verdict':'no-tarball'}); continue
        else:
            u=f'https://pypi.org/pypi/{name}/json'
            meta=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'cc'}),timeout=20))
            tl=[x['url'] for x in meta.get('urls',[]) if x['packagetype']=='sdist']
            if not tl: results.append({'pkg':name,'verdict':'no-sdist'}); continue
            tar=tl[0]
        subprocess.run(['curl','-fsSL','--max-time','30','-o','/tmp/pilot-pkg/p.tgz',tar],check=True,timeout=40)
        d=f'/tmp/pilot-pkg/{slug}'
        os.makedirs(d,exist_ok=True)
        subprocess.run(['tar','xf','/tmp/pilot-pkg/p.tgz','-C',d],check=True,timeout=30)
        out=subprocess.run(['rg','-i','--no-heading','-m','40','(name|description).{0,60}(payment|wallet|transfer|withdraw|invoice|billing|crypto|trade|checkout|refund|pay|purchase|charge)',d,'-g','*.js','-g','*.py','-g','*.ts'],capture_output=True,text=True,timeout=30)
        fh=(out.stdout or '').strip()
        authn=0
        if fh:
            ah=subprocess.run(['rg','-i','--no-heading','|'.join(AUTH_PAT),d,'-g','*.js','-g','*.py','-g','*.ts'],capture_output=True,text=True,timeout=30)
            authn=len([l for l in (ah.stdout or '').strip().split('\n') if l.strip()])
        results.append({'pkg':name,'type':ptype,'slug':slug,'declared_tools':tc,'fund_match_lines':len(fh.split(chr(10))) if fh else 0,'auth_ref_lines':authn,'verdict':'fund-tools-found' if fh else 'no-fund-tool-in-src'})
    except Exception as e:
        results.append({'pkg':name,'verdict':'err','err':str(e)[:60]})
json.dump(results, open('/home/z/my-project/mcp-registry-census/pilot-t22-static-20261204.json','w'), ensure_ascii=False, indent=1)
ok=[r for r in results if r['verdict']=='fund-tools-found']
zero=[r for r in ok if r.get('auth_ref_lines',0)==0]
print('PILOT DONE: total=%d analyzed=%d fund_found=%d auth_zero=%d' % (len(results), len([r for r in results if r['verdict']!='err']), len(ok), len(zero)), flush=True)
