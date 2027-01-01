from check_v128 import Camera,OFF,model,get,put,E,PC,LR,R,UC_HOOK_CODE
from build_v128 import BUILD,digest
from probe_storage_budget import IMAGES
import json,inspect,textwrap
def check(fw,sym):
 c=Camera(fw,sym,{})
 c.fire(OFF)
 assert c.invoke('roll_load',6,1)
 u=c.u
 timer=0x8348db8
 u.mem_protect(timer&~4095,4096,3)
 def callback(cpu,pc,*_):
  assert [cpu.reg_read(R+j) for j in range(4)]==[1,2,3,result]
  if pc==E+0x2aff9c:put(u,timer,'I',511)
  cpu.reg_write(R,99)
  cpu.reg_write(PC,cpu.reg_read(LR))
 for site in [0x2aff9c,0x2caf70]:
  u.hook_add(UC_HOOK_CODE,callback,None,E+site,E+site)
 for result in (0,1,6,16):
  assert c.invoke(0x2cb85c,1,2,3,result,999)==99
  assert get(u,sym['af122'],'I')==result
 c.start_capture()
 c.fire(0x40002040)
 def early(self):
  trace=sym['flights']+240
  put(u,sym['sample121'],'I',trace+124)
  put(u,timer,'I',500)
  assert c.invoke(0x219240,1,2,3,result)==99
  assert get(u,trace+480,'I')==500 and get(u,trace+484,'I')==511
  assert self.fire(model.PRESS)==model.PRESS
  assert self.fire(model.STILL)==model.STILL
  assert self.fire(model.STILL)==0
  assert get(u,sym['count'],'I')==2
 ctx=dict(vars(model),early=early)
 code=textwrap.dedent(inspect.getsource(model.Bench.jpeg))
 exec(code.replace("u.mem_write(BLOCK, BODY)","early(self)\n    u.mem_write(BLOCK, BODY)"),ctx)
 ctx["jpeg"](c)
 assert get(u,sym['count'],'I')==2
 print("AF result passthrough, command timestamps, early second shot and third blocked OK")
if __name__=="__main__":
 fw=next(BUILD.glob("*.fwi")).read_bytes()
 IMAGES[digest(fw)]="12.8"
 check(fw,json.loads((BUILD/"symbols.json").read_text()))
