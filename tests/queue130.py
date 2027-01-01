from build_v129 import BUILD,digest
from probe_storage_budget import IMAGES
fw=next(BUILD.glob('*.fwi')).read_bytes()
import inspect, check_v9_review as m
from elftools.elf.elffile import ELFFile
with (BUILD/'v9.elf').open('rb') as h:sym={s.name:s['st_value'] for s in ELFFile(h).get_section_by_name('.symtab').iter_symbols() if s.name and not s.name.startswith('$')}
src=inspect.getsource(m.check).split('    def keys():')[0]+'''    def experiment():
        for route in [0x1c3720,0x1b93ec]:
            cycle=(1,2,-2,-1)
            for n in range(7):
                reset()
                put(u,sym["roll"]+6,"BB",1,2)
                put(u,sym["releases130"],"B",0)
                put(u, ROOT+0x1fc,'B',1)
                put(u, ROOT+0x1b4,'I',0x25000)
                got=[]
                def send(keys):
                    for key in keys:start(u,route,abs(key),int(key>0))
                if n<5:
                    send(cycle)
                    for _ in range(n):
                        start(u,0x1c61a4,Q,EVENT,0)
                        got.append(get(u,EVENT,'I'))
                    send(cycle)
                else:send(cycle*3 if n==5 else (1,2,-2,2,-2,2,-2,-1))
                got.extend(t[0] for t in drain())
                if n<5: assert got.count(0x28000002)==2
                print(hex(route),n,[v&255 if v>>24==0x28 else -(v&255) for v in got])
    simulate(u,services,experiment)
'''
exec(src,vars(m));m.check(fw,sym)
import speed129 as s
src=inspect.getsource(s.overlap).split(" def interleave(self):")[0]+''' def interleave(self):
  for i in range(4):
   self.clock+=240
   assert self.fire(model.PRESS)==(0 if i else model.PRESS)
   self.fire(model.RELEASE)
  assert self.fire(model.STILL)==model.STILL
  assert get(self.u,sym["flights"]+532+36,"I")==self.clock-720
  assert get(self.u,sym["waiting"],"B")==1
  print("Delayed STILL timestamp and pending tap OK")
 ctx=dict(vars(model),interleave=interleave)
 code=textwrap.dedent(inspect.getsource(model.Bench.jpeg))
 exec(code.replace("u.mem_write(BLOCK, BODY)","interleave(self)\\n    u.mem_write(BLOCK, BODY)"),ctx)
 c=make()
 ctx["jpeg"](c)
'''
exec(src,vars(s));s.overlap(fw,sym)
