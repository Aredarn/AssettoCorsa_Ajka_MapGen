"""what the user themself typed about something: usermsg.py regex  (user turns of the project's transcripts, without tool results)"""
import sys,json,glob,re; rx=re.compile(sys.argv[1],re.I); seen=set()
for f in sorted(glob.glob('C:/Users/mesza/.claude/projects/G--SteamLibrary-steamapps-common-Blender/*.jsonl')):
    for l in open(f,encoding='utf8'):
        if '"type":"user"' not in l: continue
        try: d=json.loads(l)
        except Exception: continue
        if d.get('type')!='user': continue
        c=d['message']['content']; T=[c] if isinstance(c,str) else [q.get('text','') for q in c if q.get('type')=='text']
        for t in T:
            if len(t)>6000 or t in seen or not rx.search(t): continue
            seen.add(t); print(d.get('timestamp','')[:16],f[-41:-33],'|',t[:900].replace('\n',' / ')); print()
