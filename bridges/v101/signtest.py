import sys,numpy as np; sys.path[:0]=['.']
import city as CT
class G:
    def __init__(s): s.boxes=[]; s.quads=[]
    def box(s,m,p,sz,**k): s.boxes.append((m,p,sz))
    def quad(s,m,*a,**k): s.quads.append((m,a[0][2],a[2][2]))
class B:
    def __init__(s): s.g=G(); s.notes={}; s.S={}
    def ground(s,x,y): return 100.0
B_=B()
CT._off_net=lambda B,p: p
CT.sign(B_, np.array([10.0,5.0]), (1,0), ["det_sg_nostop"], h_top=2.6, size=0.6)
CT.sign(B_, np.array([10.3,5.2]), (1,0.1), ["det_sg_w_ped"], h_top=2.5, size=0.7)
CT.sign(B_, np.array([10.2,4.9]), (-1,0), ["det_sg_yield"], h_top=2.4, size=0.65)
CT.sign(B_, np.array([30.0,5.0]), (1,0), ["det_sign_crossing"])
print(B_.notes); print(B_.g.boxes); print([q for q in B_.g.quads if q[0]!="det_signback"])
