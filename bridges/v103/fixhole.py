p='holefill.py'; s=open(p,encoding='utf8',newline='').read(); a="            if rd:\n                V = kn5r.xyz(A)"; a=a if a in s else a.replace('\n','\r\n'); assert s.count(a)==1
s=s.replace(a,a.replace("if rd:","if rd and os.environ.get(\"HOLE_ONLY\", \"\") in os.path.basename(f):      # (HOLE_ONLY: only where this file has roads)")); open(p,'w',encoding='utf8',newline='').write(s)
