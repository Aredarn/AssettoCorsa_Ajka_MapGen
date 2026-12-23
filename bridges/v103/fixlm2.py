p='bridges/v102/addpatch_lm.py'; s=open(p,encoding='utf-8',newline='').read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a); s=s.replace(a,b)
r("def _meshes(path):\n","""class _Rim(str):                                              # the real name (new meshes must not get it again), but not ground to seam_fill._ground
    def __contains__(self, k):
        return k == 'FAR' or str.__contains__(self, k)


def _meshes(path):
""")
r("(q[0], 'rim_patch_elsewhere', q[2], q[3])","(_Rim(q[0]), 'rim_patch_elsewhere', q[2], q[3])")
open(p,'w',encoding='utf-8',newline='').write(s)
