"""Experimental eye acquisition, tracking and focus sweep in simulated ARM code."""
from eye131 import *
obj=BUILD/'pair132.o'
subprocess.run(['zig','cc','-target','arm-freestanding-eabi','-mcpu=arm9tdmi','-marm','-Oz','-ffreestanding','-fno-stack-protector','-c','tests/pair132.c','-o',str(obj)],env=env,check=True)
with obj.open('rb') as f:
 elf=ELFFile(f)
 text=elf.get_section_by_name('.text').data()
 entry=elf.get_section_by_name('.symtab').get_symbol_by_name('pair132')[0]['st_value']
 assert not elf.get_section_by_name('.rel.text')
u.mem_write(0x14000,text)
def detect(a):
 packed=np.full((240,320,2),128,dtype='uint8')
 packed[:,:,1]=a
 u.mem_write(0x30000,packed.tobytes())
 u.reg_write(R,0x30000);u.reg_write(R+1,0x13000)
 u.reg_write(SP,0x1f000);u.reg_write(LR,0x18000)
 u.emu_start(0x14000+entry,0x18000,count=12000000)
 assert u.reg_read(PC)==0x18000
 if u.reg_read(R):return struct.unpack('<4i',u.mem_read(0x13000,16))
def scene(x,y,d,t):
 a=frame(x,y);b=frame(x+d,y+t)
 return np.where(b!=135,b,a)
rng=np.random.default_rng(132)
ok=0
for k in range(24):
 x,y,d,t=[int(rng.integers(a,b)) for a,b in [(40,200),(40,185),(38,83),(-3,4)]]
 a=np.clip(scene(x,y,d,t).astype(int)+rng.integers(-9,10,(240,320))+k-12,0,255).astype('uint8')
 pred=detect(a)
 if pred and max(abs(i-j) for i,j in zip(pred,(x,y,x+d,y+t)))<=3:ok+=1
print('Pair',len(text),'bytes, localized',ok,'/24 artificial pairs')
assert ok>=20
for a in [frame(130,100),np.full((240,320),130,dtype='uint8'),scene(40,100,150,0),scene(120,100,60,25)]:
 assert detect(a) is None
a=scene(130,110,60,0)
xy=detect(a)[:2]
ref=patch(a,*xy)
scores=[]
for k in range(-2,3):
 b=scene(130+k,110,60,0)
 for _ in range(abs(k)):
  z=b.astype('int32')
  b=((4*z+sum(np.roll(z,i,j) for i in [-1,1] for j in [0,1]))//8).astype('uint8')
 result=run(b,xy,ref)
 assert result
 xy,g=result
 scores.append(g)
assert scores.index(max(scores))==2
print('Five focus positions',scores,'correct peak; single, blank, separated and tilted rejects OK')
j,i=np.mgrid[:240,:320]
for name,img in [('stripes',np.where(i%12<6,40,180)),('checker',np.where((i//8+j//8)%2,30,210)),('noise',rng.integers(30,215,(240,320))),('two dots',np.where(((i-120)**2+(j-96)**2<13)|((i-182)**2+(j-96)**2<13),40,160))]:
 assert detect(img.astype('uint8')) is None,name
 print(name,'rejected')

for d,t in [(60,8),(60,-8),(80,12),(80,-12)]:
 pred=detect(scene(120,100,d,t))
 assert pred and abs(pred[3]-pred[1]-t)<=2,pred
assert detect(scene(120,100,32,12)) is None
print('Tilt limited by eye distance OK')
