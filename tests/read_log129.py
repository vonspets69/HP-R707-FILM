"""Read R707 v12.9 R129LOG.BIN without modifying it. Output JSON lines."""
import json, struct, sys, zlib
from pathlib import Path

def records(raw):
    shots=[]
    for off in range(0,len(raw),512):
        b=raw[off:off+512]
        if len(b)!=512 or b[:4]!=b'R129' or zlib.crc32(b[:508])!=struct.unpack_from('<I',b,508)[0]:
            print('Invalid sector',off//512,file=sys.stderr)
            continue
        w=struct.unpack_from('<31I',b)
        if not w[5]:
            continue
        def ms(t):
            return round(1000*t/w[5],3)
        def elapsed(a,b):
            return ms((a-b)&0xffffffff) if a and b and ((a-b)&0xffffffff)<0x80000000 else None
        row=dict(sequence=w[1],shot=w[2],bytes=w[3],ticks_per_sec=w[5],timing_ticks=w[6:16],
                 full_press_to_done_ms=elapsed(w[12],w[6]),writer_span_ms=elapsed(w[14],w[13]),
                 writes_ms=ms(w[4]),close_ms=elapsed(w[11],w[15]),registered_tick=w[16],
                 producer_ms=ms(w[17]),part_count=w[18],receiver_ms=ms(w[19]),throttle_ms=ms(w[20]),
                 writes=w[21],max_gap_ms=ms(w[22]),requested=w[23],forwarded=w[24],accepted=w[25],
                 overlap=bool(w[26]),queued=w[27],replayed=w[28],recipe=w[29],
                 strength_pct=(w[30]-1)*10 if w[30] else 50,parts=[])
        for i in range(min(12,w[18])):
            size,*ticks=struct.unpack_from('<I6H',b,124+i*16)
            part=dict(bytes=size)
            for name,t in zip(('duration','event_wait','cache','next_request_at','signal_at','receive'),ticks):
                part[name+'_ms']=None if t==65535 else ms(t)
            row['parts'].append(part)
        start,cmd,ack,timeout,first,events,finish,attempts=struct.unpack_from('<8I',b,476)
        row.update(native_burst=bool(events&65536),depth=events>>24,
                   finder=("unknown","live","counter","blank")[(events>>17)&3],coalesced=(events>>8)&255,
                   physical_s2_count=events&255,press_overflow=max(0,(events&255)-32),
                   presses=[dict(tick=(w[6]+(v&16383))&0xffffffff if (v&16383)!=16383 else None,
                                 route=['initial','forward','pending','blocked'][v>>14])
                            for v in struct.unpack_from('<32H',b,316)[:events&255]],
                   accepted_to_event_ms=elapsed(w[8],w[7]),event_to_writer_ms=elapsed(w[10],w[8]),
                   close_to_callback_ms=elapsed(w[12],w[11]),writer_open_to_write_ms=elapsed(w[13],w[10]))
        row.update(press_to_start_ms=elapsed(start,w[6]),setup_ms=elapsed(cmd,start),
            command_ms=elapsed(ack,cmd),ack_to_wait_ms=elapsed(first,ack),
            wait_timeout_raw=timeout,wait_calls=attempts)
        # Overlap can switch writer ownership while a producer call is in flight.
        # Retain the raw data, but never report a wrapped timestamp as an interval.
        if not start or not first or not cmd or not ack or attempts!=w[18] or row['overlap'] or (
                ((first-start)&0xffffffff) > ((w[12]-start)&0xffffffff) or
                ((ack-start)&0xffffffff) > ((first-start)&0xffffffff) or
                ((cmd-start)&0xffffffff) > ((ack-start)&0xffffffff)):
            row['timing_warning']='Incomplete or overlapping producer trace'
            for key in ('setup_ms','command_ms','ack_to_wait_ms','press_to_start_ms'):
                row[key]=None
        # Intersection of producer and writer time windows, including waits.
        if start and finish and w[13] and w[14] and not row.get("timing_warning"):
            a,end,c,d=[(v-w[6])&0xffffffff for v in (start,finish,w[13],w[14])]
            if a<=end<120*w[5] and c<=d<120*w[5]:
                row["producer_writer_window_overlap_ms"]=ms(max(0,min(end,d)-max(a,c)))
        ph=struct.unpack_from('<24I',b,380)
        row.update(half_to_af_ms=elapsed(ph[1],ph[0]),film_word=ph[2],fast_save=bool(ph[3]),
            prior_commit_log_ms=ms(ph[4]),chrome=ph[5],halation=ph[6],flags=ph[7]&255,acros_filter=("Standard","Yellow","Red","Green")[(ph[7]>>16)&3] if ph[7]>>24==65 else None,
            press_to_pipeline_ms=elapsed(ph[8],w[6]),retinex_ms=elapsed(ph[10],ph[9]),
            preview_path_ms=elapsed(ph[12],ph[11]),film_tables_ms=elapsed(ph[14],ph[13]),
            pre_spatial_ms=elapsed(ph[16],ph[15]),spatial_ms=elapsed(ph[17],ph[16]),
            hp_jpeg_setup_ms=elapsed(ph[18],ph[15]),quality_index=ph[19]-1 if ph[19] else None,
            preview_callback_ms=ms((ph[23]&65535)-1) if ph[23]&65535 else None,
            optional_980_ms=ms((ph[23]>>16)-1) if ph[23]>>16 else None,
            journal_ms=elapsed(ph[20],w[12]),dimensions=ph[21:23],
            exposure_event_ms=elapsed(w[8],w[6]),press_to_accepted_ms=elapsed(w[7],w[6]))
        row["signal_gaps_ms"]=[round(b["signal_at_ms"]-a["signal_at_ms"],3)
            if a["signal_at_ms"] and b["signal_at_ms"] and b["signal_at_ms"]>=a["signal_at_ms"] else None
            for a,b in zip(row["parts"],row["parts"][1:])]
        row['registered_to_writer_ms']=elapsed(w[10],w[16])
        row['event_to_first_write_ms']=elapsed(w[13],w[8])
        row['save_tail_ms']=elapsed(w[12],w[14])
        if row['native_burst'] and row['depth']>1:
            row['time_origin']='generator_registration'
            for key in list(row):
                if 'press_to_' in key: row[key]=None
        shots.append(row)
    shots.sort(key=lambda x:x['sequence'])
    for a,b in zip(shots,shots[1:]):
        if b['sequence']==a['sequence']+1 and a['ticks_per_sec']==b['ticks_per_sec']:
            for key,idx in [('press_interval_ms',0),('exposure_event_interval_ms',2)]:
                if idx==0 and (a.get('time_origin') or b.get('time_origin') or a['replayed'] or b['replayed']):continue
                delta=b['timing_ticks'][idx]-a['timing_ticks'][idx]
                if 0<delta<120*b['ticks_per_sec'] and a['timing_ticks'][idx]:
                    b[key]=round(delta*1000/b['ticks_per_sec'],3)
    return shots

if __name__=='__main__':
    for item in records(Path(sys.argv[1]).read_bytes()):
        print(json.dumps(item))
