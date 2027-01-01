from check_v129 import Camera,OFF,model,TOKEN,R,LR,PC,E,put,get,UC_HOOK_CODE
import struct
def check(fw,sym):
 class Bench145(Camera):
  probes=0
  def open(self,path,mode,*args):
   if path==E+0x201b70:
    self.probes+=1
    return 0
   return super().open(path,mode,*args)
 c=Bench145(fw,sym,{})
 c.fire(OFF)
 assert c.invoke('roll_load',6,1)
 put(c.u,sym["opt"]+2,"B",2)
 put(c.u,sym["focus_locked"],"I",1)
 c.start_capture()
 u=c.u
 put(u,sym['opt']+4,'B',0)
 for _ in range(2):assert not c.invoke(0x2018f4,E+0x201b70,E+0x201b6c)
 assert c.probes==1
 put(u,sym['opt']+4,'B',1)
 assert not c.invoke(0x2018f4,E+0x201b70,E+0x201b6c) and c.probes==2
 base,pipe,stream,ch,event,size,ptr=range(0x26000,0x26700,256)
 put(u,base+8,'I',pipe)
 put(u,pipe+12,'I',stream)
 put(u,stream+8,'I',ch)
 put(u,ch+24,'I',event)
 timer=0x8348db8
 u.mem_protect(timer&~4095,4096,3)
 def step(n):
  c.clock+=n
  put(u,timer,'I',c.clock)
 step(0)
 initial=c.clock
 def stub(cpu,pc,*_):
  addr=pc-E
  if addr==0x2b00c0:
   put(u,u.reg_read(R+1),'III',0x200000,0x4000000,0)
   u.reg_write(R,event)
   u.reg_write(R+1,10000)
   u.reg_write(PC,sym['wait121'])
   return
  if addr==0x348468:
   step(115)
   u.reg_write(PC,sym['signal121'])
   return
  if addr==0x348400:step(2)
  if addr==0x2857c:step(1)
  if addr==0x2b0084:step(2)
  u.reg_write(R,0);u.reg_write(PC,u.reg_read(LR))
 for addr in [0x2b00c0,0x348468,0x348400,0x2857c,0x2b0084]:
  u.hook_add(UC_HOOK_CODE,stub,None,E+addr,E+addr)
 def phase(cpu,pc,*_):
  assert [cpu.reg_read(R+j) for j in range(4)]==[1,2,3,4]
  cpu.reg_write(PC,cpu.reg_read(LR))
 for site,target in [(0x1978ec,0x1980b4),(0x197930,0x2cade0),(0x197954,0x2fb8f0),(0x197adc,0x197fb0)]:
  u.hook_add(UC_HOOK_CODE,phase,None,E+target,E+target)
  c.invoke(site,1,2,3,4)
 for k in range(4):
  assert c.invoke(0x218840,base,256,ptr,size)==0
  assert get(u,size,'I')==1024
 # The HP header can cross write boundaries. Test the live writer too.
 old=model.BODY
 body=bytearray(old)
 struct.pack_into('<III',body,468,0x5829a,1,1062)
 struct.pack_into('<II',body,1072,16315,100000)
 model.BODY=bytes(body)
 def observe(self):
  for site,target in [(0x217db4,0x201c40),(0x217e74,0x21eeac),(0x217eb8,0x1cfcfc),(0x217f5c,0x56138)]:
   handle=u.hook_add(UC_HOOK_CODE,phase,None,E+target,E+target)
   u.reg_write(R+5,model.GEN)
   step(3)
   c.invoke(site,1,2,3,4)
   u.hook_del(handle)
 import inspect,textwrap
 ctx=dict(vars(model),observe=observe)
 exec(textwrap.dedent(inspect.getsource(model.Bench.jpeg)).replace("u.mem_write(BLOCK, BODY)","observe(self)\n    u.mem_write(BLOCK, BODY)"),ctx)
 try:ctx["jpeg"](c)
 finally:model.BODY=old
 c.fire(0x4000c000,TOKEN)
 raw=c.card[rb"B:\R129LOG.BIN"]
 for k in range(2):
  data=struct.unpack_from('<I6H',raw,124+k*16)
  assert data==(1024,120,117,1,118+k*120,115+k*120,117),data
 if 'diag' in sym:
  from read_log129 import wait_records,records
  shot=records(raw)[0]
  assert shot["registered_to_worker_ms"]<shot["registered_to_preview_ms"]<shot["registered_to_file_service_ms"]<shot["registered_to_image_callback_ms"]
  assert shot["af_mode"]=="Fast" and shot["focus_locked"]
  assert shot["exif_exposure_ms"]==163.15 and shot["accepted_to_197954_ms"]==0,shot
  events=list(wait_records(c.card[rb"B:\R141WAIT.BIN"]))
  assert [x['capture_stage'] for x in events]==['still_setup','hp_2cade0','generator_setup',None],events
  assert abs(events[3]['signal_to_resume_ms']-2000/struct.unpack_from('<I',raw,20)[0])<0.001
 assert c.state()[2]==1
 c.fail='telemetry'
 c.start_capture();c.jpeg();c.fire(0x4000c000,TOKEN)
 assert c.state()[2]==2 and c.state()[-1]==1 and raw==c.card[rb"B:\R129LOG.BIN"]
 print('Linked JPEG part timing, event, reissue, bytes and missing log OK')
