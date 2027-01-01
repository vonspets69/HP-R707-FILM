"""Offline only. Exercise a synthetic tracker output through HP's ARM filter setup.
The buffer layout and coordinate transform still require camera measurements.
"""
import joint134 as eye
from probe_af_ae import *
from build_v129 import BUILD,digest
fw=next((BUILD.parent/'film-v13-8-eye').glob('*.fwi')).read_bytes()
assert digest(fw)=='466a2b7adda913ea66daccde2f361ff757f8f16dcb3eaedad1cd5cd401b72451'
IMAGES[digest(fw)]='13.8'
u=machine(fw)
u.mem_map(0x108000,4096)
def hook(cpu,pc,*args):
    if pc==E+0x2ee210:cpu.reg_write(PC,STOP)
    if pc-E in (0x2b08f4,0x2b07b0,0x2b0990):
        cpu.reg_write(R,0)
        cpu.reg_write(PC,cpu.reg_read(LR))
u.hook_add(UC_HOOK_CODE,hook)
def probe():
    x,y,locked,sharp=eye.state()[:4]
    # No motion or target inference from a predicted-only match.
    rect=(0,0,320,240)
    if locked and sharp and 12<=x<=308 and 12<=y<=228:
        rect=((x-12)&~1,(y-12)&~1,24,24)
    put(u,OBJ+0x24,'I',1)
    start(u,0x2edf98,OBJ,0,640,0,*rect,4)
    head=struct.unpack('<6H',u.mem_read(0x108010,12))
    assert head==(16,640,*rect),head
    return head[2:]
eye.reset()
full=(0,0,320,240)
assert not eye.step(140) and probe()==full
assert not eye.step(140) and probe()==(128,78,24,24)
for x in (144,148,152):
    assert not eye.step(x) and probe()==(x-12,78,24,24)
assert not eye.step(0) and probe()==full
assert not eye.step(152) and probe()==(140,78,24,24)
assert not eye.step(mode=0) and probe()==full
print('Synthetic eye to HP focus header: acquisition, movement, blink, return, cancellation OK')
