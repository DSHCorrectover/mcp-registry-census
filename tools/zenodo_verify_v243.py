#!/usr/bin/env python3
"""verify DOI 25468988 metadata readback (no token needed)."""
import json, urllib.request
req=urllib.request.Request('https://zenodo.org/api/records/25468988',
 headers={'User-Agent':'Correctover-Audit/1.0 (+https://correctover.com)','Accept':'application/json'})
d=json.load(urllib.request.urlopen(req,timeout=60)); m=d['metadata']
print('DOI=',d['doi'])
print('TITLE=',m['title'][:80])
print('CREATORS=',[c['name'] for c in m['creators']])
print('LICENSE=',m['license']['id'])
print('FILES=',[(f['key'],f['size']) for f in d.get('files',[])])
print('RELATED=',[(r['identifier'][:45],r['relation']) for r in m.get('related_identifiers',[])])
print('OPEN_ACCESS=',m.get('access_right'))
