s=open("detail_build.py",encoding="utf-8").read()
old='''                    if Q95_ is not None and (b.get("wing") or self.overlaps_building(Q95_, own=self._own_idx(P))):
                        Q95_ = None                           # v101: not into the neighbour (nor a wing out of its block)
                        self.notes["pushed_into_neighbour_dropped"] = self.notes.get("pushed_into_neighbour_dropped", 0) + 1
                    if Q95_ is not None:'''
new='''                    if Q95_ is not None and (b.get("wing") or self.overlaps_building(Q95_, own=self._own_idx(P))):
                        Q95_ = None                           # v101: not into the neighbour (nor a wing out of its block)
                        # v101b: and not dropped either (real OSM houses went missing in Veszprem's centre, box city1: 189
                        # dropped - section-builder): its front is clipped off the carriageway where it stands, a wing
                        # within its own rectangle
                        cl_ = []
                        if self.S is not None and self.S.get("net") is not None:
                            try:
                                cl_ = [q_ for q_ in WK.clip_off_roads(self, P, margin=0.3) if poly_area(q_) > 0.45 * area]
                            except Exception:  # noqa
                                cl_ = []
                        if cl_:
                            pieces = cl_
                            self.notes["buildings_front_clipped"] = self.notes.get("buildings_front_clipped", 0) + 1
                        else:
                            self.notes["pushed_into_neighbour_dropped"] = self.notes.get("pushed_into_neighbour_dropped", 0) + 1
                    if Q95_ is not None:'''
assert s.count(old)==1; s=s.replace(old,new)
open("detail_build.py","w",encoding="utf-8").write(s); print("ok")
