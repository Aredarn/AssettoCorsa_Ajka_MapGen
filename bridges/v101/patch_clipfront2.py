s=open("detail_build.py",encoding="utf-8").read()
a=s.index('                        # v101b: and not dropped either')
b=s.index('                    if Q95_ is not None:\n                        pieces = [Q95_]')
s=s[:a]+'''                        self.notes["pushed_into_neighbour"] = self.notes.get("pushed_into_neighbour", 0) + 1
'''+s[b:]
old='''                if not pieces:
                    self.notes["buildings_on_streets_skipped"] = self.notes.get("buildings_on_streets_skipped", 0) + 1
                    continue'''
new='''                if not pieces and self.S is not None and self.S.get("net") is not None:
                    # v101b: not dropped (real OSM houses went missing in Veszprem's centre, box city1: 189 pushed into
                    # the neighbour + 204 on streets - section-builder): the part off the carriageway stays where OSM
                    # has it (its front clipped at the street; a wing within its own outline), if that is most of it
                    try:
                        pieces = [q_ for q_ in WK.clip_off_roads(self, P, margin=0.3) if poly_area(q_) > 0.45 * area]
                    except Exception:  # noqa
                        pieces = []
                    if pieces:
                        self.notes["buildings_front_clipped"] = self.notes.get("buildings_front_clipped", 0) + 1
                if not pieces:
                    self.notes["buildings_on_streets_skipped"] = self.notes.get("buildings_on_streets_skipped", 0) + 1
                    continue'''
assert s.count(old)==1; s=s.replace(old,new)
open("detail_build.py","w",encoding="utf-8").write(s); print("ok")
