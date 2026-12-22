s=open("bridges/v100b/view.py",encoding="utf-8").read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:70]); s=s.replace(a,b)
r('RP=np.vstack([V[F].mean(1) for r,V,F in roads if r]+[V for r,V,F in roads if r]); GP=np.vstack([V for r,V,F in roads if not r]+[RP])',
  'CF=os.environ["CAMS"]; CAM=json.load(open(CF)) if os.path.exists(CF) else {}; first=not CAM      # (the second track is seen from the first one\'s cameras)\n'
  'if first: RP=np.vstack([V[F].mean(1) for r,V,F in roads if r]+[V for r,V,F in roads if r]); GP=np.vstack([V for r,V,F in roads if not r]+[RP])')
r('if how[0]=="cam": p=how[1:4]','if not first: p,t,c.lens=CAM[k]\n    elif how[0]=="cam": p=how[1:4]')
r('    co.location=p;','    if first: CAM[k]=[[float(a) for a in p],[float(a) for a in t],float(c.lens)]\n    co.location=p;')
r("file_format='JPEG'","file_format='PNG'"); r('OUT+k+".jpg"','OUT+k+".png"')
s+='\nif first: json.dump(CAM,open(CF,"w"))\n'
import ast; ast.parse(s); open("bridges/v101/view2.py","w",encoding="utf-8",newline="\n").write(s); print("ok")
