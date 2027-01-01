"""Read R707 v12.9 R129LOG.BIN without modifying it. Output JSON lines."""
import json, struct, sys, zlib
from pathlib import Path

def records(raw):
    shots=[]
    for off in range(0,len(raw),512):
        b=raw[off:off+512]
        if len(b)!=512 or b[:4]!=b'R129' or zlib.crc32(b[:508])!=struct.unpack_from('<I',b,508)[0]:
            if any(b):print('Invalid sector',off//512,file=sys.stderr)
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
                part[name+'_ms']=None if t>=65534 else ms(t)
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
        if ph[3]&0xff00==0x4500:
            ph=list(ph)
            for k,label in zip((4,19,21,22),('worker','preview','file_service','image_callback')):
                dt=ph[k]>>16
                row['registered_to_'+label+'_ms']=ms(dt-1) if dt else None
                ph[k]&=65535
            ph=tuple(ph)
        if ph[7]&0x8000 and ph[3]&0xff00==0x4500:
            row['eye_windows_at_start_mod128']=(ph[7]>>8)&127
        row.update(half_to_af_ms=elapsed(ph[1],ph[0]),film_word=ph[2],fast_save=bool(ph[3]&1),
            prior_commit_log_ms=ms(ph[4]),chrome=ph[5]&255,halation=ph[6]&255,flags=ph[7]&255,acros_filter=("Standard","Yellow","Red","Green")[(ph[7]>>16)&3] if ph[7]>>24==65 else None,
            press_to_pipeline_ms=elapsed(ph[8],w[6]),retinex_ms=elapsed(ph[10],ph[9]),
            preview_path_ms=elapsed(ph[12],ph[11]),film_tables_ms=elapsed(ph[14],ph[13]),
            pre_spatial_ms=elapsed(ph[16],ph[15]),spatial_ms=elapsed(ph[17],ph[16]),
            hp_jpeg_setup_ms=elapsed(ph[18],ph[15]),quality_index=ph[19]-1 if ph[19] else None,
            preview_callback_ms=ms((ph[23]&65535)-1) if ph[23]&65535 else None,
            optional_980_ms=ms((ph[23]>>16)-1) if ph[23]>>16 else None,
            journal_ms=elapsed(ph[20],w[12]),dimensions=ph[21:23],
            exposure_event_ms=elapsed(w[8],w[6]),press_to_accepted_ms=elapsed(w[7],w[6]))
        if ph[3]&0xff00 in (0x4400,0x4500):
            af=(ph[3]>>1)&7
            row.update(af_mode=('HP','Gate','Fast','Fine','Night')[af] if af<5 else None,
                focus_locked=bool(ph[3]&16),reclaimed_grants=(ph[6]>>8)&255,
                exif_exposure_ms=(ph[5]>>8)/100 if ph[5]>>8 else None,
                accepted_to_197954_ms=ms((ph[3]>>16)-1) if ph[3]>>16 else None,
                accepted_to_197ab0_ms=ms((ph[6]>>16)-1) if ph[6]>>16 else None)
        row["signal_gaps_ms"]=[round(b["signal_at_ms"]-a["signal_at_ms"],3)
            if a["signal_at_ms"] and b["signal_at_ms"] and b["signal_at_ms"]>=a["signal_at_ms"] else None
            for a,b in zip(row["parts"],row["parts"][1:])]
        row['accepted_to_registered_ms']=elapsed(w[16],w[7])
        row['registered_to_event_ms']=elapsed(w[8],w[16])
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

def duration(a,b,hz):
    if not a or not b or not hz:return None
    d=(b-a)&0xffffffff
    return round(d*1000/hz,3) if d<120*hz else None

def compare(shots):
    """Infer sessions conservatively. Only overlap edges establish continuous runs."""
    groups=[]
    prev=None
    for x in shots:
        hz=x['ticks_per_sec']
        s,_,event,_,_,close,done,*_=x['timing_ticks']
        if not prev or x['sequence']!=prev['sequence']+1 or hz!=prev['ticks_per_sec'] or (
                s and prev['timing_ticks'][0] and s<prev['timing_ticks'][0]):
            groups.append([])
            prev=None
        last=prev['timing_ticks'][2] if prev else None
        link=bool(prev and prev['overlap'] and x['timing_ticks'][1] and prev['accepted']==x['timing_ticks'][1])
        unreliable=x.get('time_origin') or x['replayed'] or not any(
            t['tick']==s and t['route'] in ('initial','forward')
            for owner in ([prev,x] if prev else [x]) for t in owner['presses'])
        row=dict(seq=x['sequence'],s2=None if unreliable else s,event=event or None,
                 jpeg_close=close or None,callback=done or None,
                 s2_event_ms=None if unreliable else duration(s,event,hz),
                 event_close_ms=duration(event,close,hz),event_done_ms=duration(event,done,hz),
                 interval_ms=duration(last,event,hz),long_gap_estimate_ms=round((event-last)*1000/hz,3) if last and event-last>=120*hz else None,previous_event_s2_ms=None if unreliable else duration(last,s,hz),
                 overlap_link=link,presses=x['presses'],merged=x['coalesced'],lost=x['press_overflow'],
                 fast=x['fast_save'],quality=x['quality_index'],recipe=x['recipe'],
                 uncertain=x.get('timing_warning'),replay=x['replayed'] or None)
        groups[-1].append(row)
        prev=x
    for g in groups:
        for i,r in enumerate(g):
            r['four']=i>=3 and all(t['overlap_link'] for t in g[i-2:i+1])
    return groups

def wait_records(raw):
    for i in range(0,len(raw),1024):
        b=raw[i:i+1024]
        if len(b)!=1024 or b[:4]!=b'WD14' or zlib.crc32(b[:1020])!=struct.unpack_from('<I',b,1020)[0]:
            raise ValueError('invalid wait sector at '+str(i))
        _,hz,n,dropped=struct.unpack_from('<4I',b)
        if n>62 or not hz:raise ValueError('invalid wait header')
        for k in range(n):
            key,a,z,tag=struct.unpack_from('<4I',b,16+16*k)
            reason={1:'jpeg_part',2:'S2_pending',3:'S2_cancelled',4:'S2_expired',5:'S2_replaced',6:'HP_input_to_UI',7:'ambiguous_HP_input'}.get(tag&255,'unknown')
            yield dict(reason=reason,shot_s2_tick=key,part=(tag>>8)&255 if tag&255==1 else None,
                       capture_stage=('still_setup','hp_2cade0','generator_setup')[(tag>>8)&255] if tag&255==1 and tag>>16 and ((tag>>8)&255)<3 else None,
                       signal_to_resume_ms=round(((tag>>16)-1)*1000/hz,3) if tag&255==1 and tag>>16 and ((tag>>8)&255)>=3 and tag>>16<65534 else None,
                       accepted_to_stage_ms=round(((tag>>16)-1)*1000/hz,3) if tag&255==1 and tag>>16 and ((tag>>8)&255)<3 else None,
                       request=k if tag&255!=1 else None,start=a,end=z or None,
                       duration_ms=duration(a,z,hz),dropped=dropped,batch=i//1024,last_sequence=struct.unpack_from("<I",b,1008)[0])

def summary(groups):
    def fmt(x):return '?' if x is None else f'{x/1000:.3f}'
    print('session seq S2->event event->JPEGclose event->done gap prev->S2 link taps (seconds)')
    for j,g in enumerate(groups,1):
        for r in g:
            taps=','.join(str(p['tick'] or '?')+':'+p['route'] for p in r['presses'])
            print(j,r['seq'],*(fmt(r[k]) for k in ('s2_event_ms','event_close_ms','event_done_ms','interval_ms','previous_event_s2_ms')),
                'overlap' if r['overlap_link'] else '-',taps or '-', 'four' if r['four'] else '',
                'uncertain-producer' if r['uncertain'] else '', 'merged='+str(r['merged']), 'missing='+str(r['lost']))
    for g in groups:
        for i,r in enumerate(g):
            if r['long_gap_estimate_ms']: print('long pause or restart?',r['seq'],fmt(r['long_gap_estimate_ms']))
            if r['four']:
                print('four',g[i-3]['seq'],r['seq'],[fmt(a['interval_ms']) for a in g[i-2:i+1]])

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('logs',nargs='+',type=Path)
    parser.add_argument('--series',action='store_true')
    parser.add_argument('--json-series',action='store_true')
    parser.add_argument('--wait',type=Path)
    args=parser.parse_args()
    for path in args.logs:
        rows=records(path.read_bytes())
        if args.json_series:print(json.dumps(dict(source=str(path),sessions=compare(rows))))
        elif args.series:
            print(path)
            summary(compare(rows))
        else:
            for item in rows:print(json.dumps(item))
    if args.wait:
        for item in wait_records(args.wait.read_bytes()):print(json.dumps(item))
