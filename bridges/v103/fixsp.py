p='bridges/v103/mkspots.py'; s=open(p,encoding='utf8').read(); a='"bus shelter\'s front over the lane",-0.9,0.9]]}'; assert s.count(a)==1
s=s.replace(a,a[:-1]+''',
'veszprem':[
 [32491.1,-3399.3,115.0,"cut","cycle path's slab over the side road's lane"],[31309.7,126.4,1.8,"cut","cycle path's edge on the junction"],
 [30988.8,-315.1,3.0,"post","wooden fence over the road's end"],[30988.8,-315.1,6.0,"cut","the rails of the same fence"],
 [29086.5,207.6,2.5,"cut","fence rail end in the lane"],[32313.8,-4354.3,2.5,"cut","fence rail end in the lane"],[32355.3,-4336.9,2.5,"cut","fence rail end in the lane"]]}''')
open(p,'w',encoding='utf8').write(s)
