"""Read R707 v12.1 R121LOG.BIN without modifying it. Output JSON lines."""
import json, struct, sys, zlib
from pathlib import Path

def records(raw):
    shots=[]
    for off in range(0,len(raw),512):
        b=raw[off:off+512]
        if len(b)!=512 or b[:4]!=b'R121' or zlib.crc32(b[:508])!=struct.unpack_from('<I',b,508)[0]:
            print('Invalid sector',off//512,file=sys.stderr)
            continue
        w=struct.unpack_from('<31I',b)
        if not w[5]:
            continue
        def ms(t):
            return round(1000*t/w[5],3)
        def elapsed(a,b):
            return ms((a-b)&0xffffffff) if a and b else None
        row=dict(sequence=w[1],shot=w[2],bytes=w[3],ticks_per_sec=w[5],timing_ticks=w[6:16],
                 full_press_to_done_ms=elapsed(w[12],w[6]),writer_span_ms=elapsed(w[14],w[13]),
                 writes_ms=ms(w[4]),close_ms=elapsed(w[11],w[15]),registered_tick=w[16],
                 producer_ms=ms(w[17]),part_count=w[18],receiver_ms=ms(w[19]),throttle_ms=ms(w[20]),
                 writes=w[21],max_gap_ms=ms(w[22]),requested=w[23],forwarded=w[24],accepted=w[25],
                 overlap=bool(w[26]),queued=w[27],replayed=w[28],recipe=w[29],
                 strength_pct=(w[30]-1)*10 if w[30] else 50,parts=[])
        for i in range(min(24,w[18])):
            size,*ticks=struct.unpack_from('<I6H',b,124+i*16)
            part=dict(bytes=size)
            for name,t in zip(('duration','event_wait','cache','next_request_at','signal_at','receive'),ticks):
                part[name+'_ms']=None if t==65535 else ms(t)
            row['parts'].append(part)
        shots.append(row)
    return sorted(shots,key=lambda x:x['sequence'])

if __name__=='__main__':
    for item in records(Path(sys.argv[1]).read_bytes()):
        print(json.dumps(item))
