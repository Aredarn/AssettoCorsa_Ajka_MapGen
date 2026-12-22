"""undef.py files...: global names used but defined nowhere in the module (what a run would only find after an hour)"""
import symtable,builtins,sys
for f in sys.argv[1:]:
    s=open(f,encoding='utf-8').read(); t=symtable.symtable(s,f,'exec'); top={x.get_name() for x in t.get_symbols() if x.is_assigned() or x.is_imported() or x.is_namespace()}; bad={}
    def walk(q):
        for x in q.get_symbols():
            if x.is_global() and x.is_declared_global() and x.is_assigned(): top.add(x.get_name())
        for c in q.get_children(): walk(c)
    walk(t)
    def look(q):
        for x in q.get_symbols():
            if x.is_referenced() and (x.is_global() or q.get_type()=='module') and x.get_name() not in top and not hasattr(builtins,x.get_name()) and x.get_name() not in('__file__','__name__','__doc__'): bad.setdefault(x.get_name(),set()).add('%s:%d'%(q.get_name(),q.get_lineno()))
        for c in q.get_children(): look(c)
    look(t); print(f,'ok' if not bad else bad)
