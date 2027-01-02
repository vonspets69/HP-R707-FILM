"""Build the RAM overlay for the pinned R707 v8.2 image. No device I/O."""

import hashlib
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

from elftools.elf.elffile import ELFFile

E = 0x8000000 - 0x2984
V82 = "6675540db396034174c0110cb91a5e3a0d0eee69d8e25196b730b43b2411af59"
BUILD = Path("build/film-v15-4-eye")
BOUNDS = {
    '.pre153':(0x56b70,0x56c58),
    ".lv":(0x56c58,0x5ade0),
    ".speed":(0x495c0,0x4cdf0),
    ".nav":(0x5ade0,0x5b3d0),
    ".extra": (0x142918,0x142b18),
    ".menu": (0x142C18, 0x1448A8),
    ".lcd": (0x25D374, 0x25E1E4),
    ".roll": (0x28F7D4, 0x291224),
}
HOOKS = {
    0x17451c:(0xeb0141f0,'flash_key153'),
    0x2cc6cc:(0xe1a05001,'flash_guard153'),
    0x1be814:(0xeb004f33,"usb151"),
    0x2edcd8:(0xebf5a116,"focus147"),
    0x2d8320:(0xe59400e4,"ccd_crop"),
    0x2d853c:(0xe59010f0,"ccd_line"),
    0x2d85ec:(0xe59010fc,"ccd_alt"),
    0x2d8640:(0xe5901108,"ccd_full"),
    0x1c3438:(0xebf90d4b,"lv140"),
    0x2e91b8:(0xeb001376,"eye_a138"),
    0x2ec204:(0xeb000763,"eye_b138"),
    0x2f7ebc:(0xebffd835,"eye_c138"),
    0x2924a8:(0xe355002e,"movie_filter"),
    0x21ef54:(0xe5990000,"preview_start"),
    0x21ef70:(0xe5941000,"thumb_start"),
    0x21efa0:(0xe28d0008,"thumb_end"),
    0x219214:(0xe1a00005,"stage125_18"),
    0x218e58:(0xe58d00c4,"stage125_15"),
    0x9f124:(0xe3a01000,"stage125_14"),
    0x9ef50:(0xe28dc024,"stage125_13"),
    0x218680:(0xe3a02bc2,"stage125_12"),
    0x2185e4:(0xe28d1068,"stage125_11"),
    0x218410:(0xe59a2a84,"stage125_10"),
    0x218194:(0xe28d00f4,"stage125_9"),
    0x21800c:(0xe28d0f59,"stage125_8"),
    0x22e660:(0xe1a0c00d,"filter_brackets"),
    0x262340:(0xe9950006,"tab_position"),
    0x264220:(0xe3a02003,"tab_previous"),
    0x264284:(0xe3a02000,"tab_following"),
    0x264198:(0xe5941100,"enter_rows"),
    0x26398c:(0xe1a0200a,"initial_tab"),
    0x285654:(0xe1a05001,"list_open"),
    0x286134:(0xe1c507bc,"list_save"),
    0x263a68:(0xe2461001,"restore_cursor"),
    0x26416c:(0xe1a01005,"remember_cursor"),
    0x26177C: (0xE59D002C, "mk_tab"),
    0x263410: (0xE59502EC, "refresh_tab"),
    0x264590: (0xE5946110, "select_tab"),
    0x264248: (0xE3500001, "tab_back"),
    0x264294: (0xE3500001, "tab_next"),
    0x264B48: (0xE5910034, "tab_hint"),
    0x263B30: (0xE3A06064, "tab_command"),
    0x262254: (0xEB008342, "tab_title"),
    0x197438: (0xE594A008, "review_a"),
    0x198528: (0xE594A00C, "review_b"),
    0x17F700: (0xE5845000, "dark_entry"),
    0x1964E8: (0xEA000295, "status_timeout"),
    0x1BF7D0: (0xEB000000 | (((0x2F1C - 0x1BF7D8) // 4) & 0xFFFFFF), "guard_timer"),
}


def play139():
    """Neutral UYVY, white PLAY on black. No font dependencies."""
    text=[(30,17,17,30,16,16,16),(16,16,16,16,16,16,31),
          (14,17,17,31,17,17,17),(17,17,10,4,4,4,4)]
    frame=bytearray([128,16])*76800
    for j,glyph in enumerate(text):
        for row,pattern in enumerate(glyph):
            for col in range(5):
                if pattern&(16>>col):
                    for y in range(106+4*row,110+4*row):
                        i=2*(320*y+108+j*28+col*4)+1
                        frame[i:i+8:2]=bytes([235])*4
    return bytes(frame)


def replace_demo139(fw):
    """Replace the 15 demo photographs with one baseline JPEG title.
    Keep the TahitiPP D record and all following offsets unchanged."""
    from io import BytesIO
    from PIL import Image
    first,end=0x3c3438,0x3f9810
    assert fw[first:first+8]==b"demo.xml" and fw[first:end].count(b"\xff\xd8\xff")==15
    def entry(name,body):
        return struct.pack(">20sI",name,len(body))+body
    xml=b'<show>\r\n<slide jpg="01intro.img" wav="" volume="0" ms="2500" />\r\n</show>\r\n'
    letters=[(30,17,17,30,20,18,17),(31,1,2,4,8,8,8),(14,17,17,17,17,17,14),
             (31,1,2,4,8,8,8),(0,)*7,(31,16,16,30,16,16,16),(31,4,4,4,4,4,31),
             (16,16,16,16,16,16,31),(17,27,21,21,17,17,17)]
    title=Image.new("RGB",(320,240))
    for j,glyph in enumerate(letters):
        for y,bits in enumerate(glyph):
            for x in range(5):
                if bits&(16>>x):
                    a,b=55+24*j+x*4,106+y*4
                    title.paste((255,255,255),(a,b,a+4,b+4))
    jpg=BytesIO()
    title.save(jpg,"JPEG",quality=80,subsampling=2,dpi=(300,300))
    data=entry(b"demo.xml",xml)+entry(b"01intro.img",jpg.getvalue())
    assert len(data)<6144
    fw[first:end]=data.ljust(end-first,b"\0")


def digest(b):
    return hashlib.sha256(b).hexdigest()


def compile_arm(zig="zig",waitdiag=False):
    BUILD.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    for setting, name in [
        ("ZIG_GLOBAL_CACHE_DIR", "zg"),
        ("ZIG_LOCAL_CACHE_DIR", "zl"),
    ]:
        env.setdefault(setting, str(BUILD.absolute() / name))
    env.update(TEMP=str(BUILD.absolute()), TMP=str(BUILD.absolute()))
    objects = []
    for src in ["v9_menu.c", "v9_lcd.c", "v9_hooks.S", "v9_roll.c"]:
        obj = BUILD / (Path(src).stem + ".o")
        subprocess.run(
            [
                zig,
                "cc",
                "-target",
                "arm-freestanding-eabi",
                "-mcpu=arm9tdmi",
                "-marm",
                *(["-DWAITDIAG"] if waitdiag else []),
                "-Oz",
                "-ffreestanding",
                "-fno-stack-protector",
                "-fno-strict-aliasing",
                "-fno-unwind-tables",
                "-fno-asynchronous-unwind-tables",
                "-fomit-frame-pointer",
                "-Wall",
                "-Werror",
                "-c",
                "demo/v129/" + src,
                "-o",
                str(obj),
            ],
            check=True,
            env=env,
        )
        objects.append(str(obj))
    subprocess.run(
        [zig, "ld.lld", "-T", "demo/v129/v9.ld", "-o", str(BUILD / "v9.elf"), *objects],
        check=True,
        env=env,
    )


def apply_arm(fw):
    with (BUILD / "v9.elf").open("rb") as f:
        elf = ELFFile(f)
        assert (
            elf["e_machine"] == "EM_ARM"
            and elf.little_endian
            and elf["e_type"] == "ET_EXEC"
        )
        sym = {
            s.name: s["st_value"]
            for s in elf.get_section_by_name(".symtab").iter_symbols()
            if s.name and not s.name.startswith("$")
        }
        seen = set()
        ranges = []
        for sec in elf.iter_sections():
            if not (sec["sh_flags"] & 2 and sec["sh_size"]):
                continue
            lo, hi = BOUNDS[sec.name]
            assert (
                sec.name not in seen
                and sec["sh_addr"] == E + lo + (0x14c if sec.name==".speed" else 0)
                and sec["sh_size"] <= hi - lo
            )
            seen.add(sec.name)
            if sec.name not in (".speed",".lv",".pre153"): ranges.append([lo + ((sec["sh_size"] + 3) & ~3), hi])
            data=sec.data().ljust(hi-lo,bytes(1))
            if sec.name==".nav": nav_image=data
            elif sec.name==".lv": lv_image=data
            elif sec.name==".pre153": pre153=data
            else: fw[lo:hi]=data
            print(sec.name, sec["sh_size"], "of", hi - lo)
        assert seen == set(BOUNDS)
    from v118_icons import install

    # 0x142518..0x142918 is the paired record/read buffer. The last
    # 512 bytes of the retired sound slot end before the retained CLICK.

    # HP's fixed-size zlib input also covers the existing navigation code.
    # Keep a complete stream at its original address and clear the old art.
    import zlib
    start, stop = 0x56A58, 0x5B4AF
    assert len(zlib.decompress(fw[start:stop]))==153600
    raw=play139()
    packed=zlib.compress(raw,9)
    end=start+len(packed)
    assert end<=0x56b70
    fw[start:stop]=packed.ljust(stop-start,b"\0")
    fw[0x56b70:0x56c58]=pre153
    fw[0x56c58:0x5ade0]=lv_image
    fw[0x5ade0:0x5b3d0]=nav_image
    ranges.append([0x5b3d0, stop & ~3])
    install(fw, sym, ranges)
    assert zlib.decompress(fw[start:stop]) == raw

    # Four revision bytes in HP's standard INQUIRY response.
    assert fw[0x135da4:0x135da8]==b'A001'
    assert struct.unpack_from('<I',fw,0x301b98)[0]==E+0x135da4
    struct.pack_into('<I',fw,0x301b98,sym['rev151'])
    hooks=HOOKS.copy()
    if "acros141" in sym:
        hooks[0x9ef98]=(0xe28d4048,"acros141")
        hooks[0x9f068]=(0xe282200e,"curve141")
    for off, (want, name) in hooks.items():
        assert struct.unpack_from("<I", fw, off)[0] == want, (hex(off), name)
        delta = sym[name] - E - off - 8
        assert delta % 4 == 0 and abs(delta) < (1 << 25)
        op = 0xEB000000 if name in ("flash_key153","usb151","focus147","lv140","tab_title","eye_a138","eye_b138","eye_c138") else 0xEA000000
        struct.pack_into("<I", fw, off, op | ((delta // 4) & 0xFFFFFF))
    assert struct.unpack_from("<I", fw, 0x16211C)[0] == 0x8234770
    struct.pack_into("<I", fw, 0x16211C, sym["analog_paint"])
    assert struct.unpack_from("<I", fw, 0x264B7C)[0] == 0xE1A0C00D
    struct.pack_into("<I", fw, 0x264B7C, 0xE12FFF1E)  # no Share All window
    return sym


def load_base(path):
    if not __debug__:
        raise RuntimeError("Run without -O")
    raw = Path(path).read_bytes()
    if digest(raw) != V82 or len(raw) != 4504812:
        raise ValueError("Expected R707 FILM v8.2")
    return raw


def assemble(path):
    from v9_cut import apply as cut
    from v9_roll import apply as journal
    from v9_trim import apply as trim

    raw = load_base(path)
    fw = bytearray(raw)
    trim(fw)
    # Keep HP's original 16 Capture rows. No allocation of the 17th.
    def patch(off,was,now):
        assert struct.unpack_from("<I",fw,off)[0]==was,hex(off)
        struct.pack_into("<I",fw,off,now)
    # Set runtime values after HP loads valid NV records too. Keep Setup
    # setters, power-state handling and persistent store format unchanged.
    patch(0x18474-0x14c,0xe59d0024,0xe3a00001)
    patch(0x18494-0x14c,0xe59d0030,0xe3a00002)
    patch(0x1cdb4-0x14c,0xe5992000,0xe3a02001)
    patch(0x1d0c8-0x14c,0xe5921000,0xe3a01002)
    # Setup, NV 0x1c. Default index 2 (High), preserve zero flags.
    patch(0x19be8-0x14c,0xe3a01000,0xe3a01002)
    patch(0x19bec-0x14c,0xe1a02001,0xe3a02000)
    # Image Quality NV: Custom 5, resolution index 0 (5 MP), compression index 3 (four stars).
    patch(0x1ab1c-0x14c,0xe3a01001,0xe3a01005)
    patch(0x1ab20-0x14c,0xe1a02001,0xe3a02001)
    patch(0x1ac9c-0x14c,0xe3a01001,0xe3a01003)
    patch(0x1aca0-0x14c,0xe1a02001,0xe3a02001)
    assert struct.unpack_from('<I',fw,0x1abe0-0x14c)[0]==0xe3a01000
    # HP creates the flash ring before applying startup preferences.
    # Rotate its head to Off for both normal and alternate mode nodes.
    # Preserve the circular order and HP key 17 selection.
    for address,old,new in [(0x1a24c0,0,1),(0x1a24d8,2,6),
                            (0x1a24f4,3,0),(0x1a2510,1,2),(0x1a252c,6,3)]:
        patch(address,0x13a00000|old,0x13a00000|new)
    # USB configuration at settings+0x32c. Nonzero selects HP drive
    # enumeration (1be804) and USB class 1. Leave Setup edits intact.
    patch(0x1844c-0x14c,0xe59d001c,0xe3a00001)
    patch(0x1cdc0-0x14c,0xe5992000,0xe3a02001)
    patch(0x176620,0xe1d018b0,0xe3a01001)
    patch(0x261400,0xeaf7aed1,0xe5945020)
    patch(0x260c44,0xe3a00044,0xe3a00040)
    # Truncate the copy used by Color, never the film profile table.
    assert fw[0x4d0c4:0x4d104]==fw[0x9f638:0x9f678]
    fw[0x4d0d0:0x4d0d4]=bytes(4)
    patch(0x9f154,0x1a06eb56,0xea06eb56)

    assert struct.unpack_from("<I", fw, 0x175640)[0] == 0x0A000002
    struct.pack_into("<I", fw, 0x175640, 0x0A000006)
    cut(fw)
    sym = apply_arm(fw)
    # Later bytes in the original startup slot contain executable code.
    import zlib,zopfli.zlib,numpy as np
    from PIL import Image
    from check_boot_logo import replay
    from demo.boot_logo import to_uyvy
    with Image.open("demo/v129/fuji.png") as im:
        frame=to_uyvy(np.asarray(im))
    frame=bytes(x&(224) for i,x in enumerate(frame))
    stream=zopfli.zlib.compress(frame,numiterations=30)
    lo,hi=0x481bc,0x495c0
    assert len(stream)<=hi-lo
    fw[lo:hi]=stream.ljust(hi-lo,bytes(1))
    assert zlib.decompress(fw[lo:hi])==frame
    patch(0x15ed10,E+0x242450,sym["live_paint"])
    for off, old, key in [
        (0x4D960,0xe5942004,"histogram"),
        (0x2eac24,0xe1510000,"fast_af"),
        (0x2eabcc,0xe1580000,"af_gate"),
        (0x4D9A0, 0x23A07000, "radial10"),
        (0x9f1c4,0xeafeb98c,"exif_mix"),
        (0x196C8, 0xE88D0308, "volume_default"),
        (0x4D7AC, 0xE18480B6, "tone10"),
        (0x9EFE0, 0xE048800B, "color10"),
        (0x4D874, 0x1A000008, "route10"),
        (0x4D904, 0xE5952004, "pixels10"),
    ]:
        assert struct.unpack_from("<I", fw, off)[0] == old, hex(off)
        pc = E + off + (0x14C if off < 0x560EC else 0)
        struct.pack_into(
            "<I", fw, off, 0xEA000000 | (((sym[key] - pc - 8) // 4) & 0xFFFFFF)
        )
    site=0x21ef60
    patch(site,0xea000000|(((0x4da58-site-8)//4)&0xffffff),0xea000000|(((sym["preview_end"]-E-site-8)//4)&0xffffff))
    journal(fw, sym)
    # Copy all 192 quantizer bytes as ordered halfword stores to DSP RAM.
    # No change to table, addresses, channel protocol or buffer ownership.
    assert fw[0x2199dc:0x219a10]==bytes.fromhex("0010a0e30020a0e3013382e083c0a0e10330d0e728409fe5b4308ce1012082e2400052e3f7ffffba011081e2030051e3f3ffffba")
    assert struct.unpack_from('<I',fw,0x219a20)[0]==0x108b7c
    struct.pack_into('<10I',fw,0x2199dc,0xe59f403c,0xe3a01060,0xe4d02001,0xe4d03001,
        0xe0c420b2,0xe0c430b2,0xe2511001,0x1afffff9,0xea000003,0xe1a00000)

    assert fw[0x201b70:0x201b7c]==b"B:\\ENRAW.XYZ"
    # Keep HP's literal load, entry guard, halfword order and exit flags.
    assert struct.unpack_from('<7I',fw,0x20dab4)==(0xe1d020b0,0xe59fc388,0xe1a02082,0xe19c20b2,0xe0c020b2,0xe1500003,0x3afffff8)
    patch(0x20dab4,0xe1d020b0,0xe1a00000)
    patch(0x20dabc,0xe1a02082,0xea000000|(((sym['lut146']-E-0x20dabc-8)//4)&0xffffff))
    for site,target,key in [(0x2018f4,0x33464,"raw145"),
        (0x217db4,0x201c40,"worker_a145"),(0x217e74,0x21eeac,"worker_b145"),
        (0x217eb8,0x1cfcfc,"worker_c145"),(0x217f5c,0x56138,"worker_d145"),
        (0x197954,0x2fb8f0,"phase_d144"),(0x197ab0,0x1c5e00,"phase_e144"),(0x1978ec,0x1980b4,"phase_a143"),(0x197930,0x2cade0,"phase_b143"),(0x197adc,0x197fb0,"phase_c143"),(0x273090,0x56138,"af_widget128"),(0x238e20,0x56138,"af_optional128"),(0x2199d8,0x2226a8,"quality125"),(0x2641a0,0x262c3c,"setup_down"),(0x2cb85c,0x2caf70,"af_result122"),(0x219240,0x2aff9c,"command122"),(0x2192a8,0x2b00c0,"desc121"),(0x2192ac,0x2857c,"cache121"),(0x2192f0,0x2b0084,"request121"),(0x3341ac,0x348468,"wait121"),(0x330210,0x348400,"signal121"),(0x218840,0x21926c,"produce121"),(0x218cac,0x4880,"receive121"),(0x2188a0,0x2ee8,"throttle121")]:
        patch(site,0xeb000000|(((target-site-8)//4)&0xffffff),0xeb000000|(((sym[key]-E-site-8)//4)&0xffffff))
    for off, target, name in [
        (0x1c3790,0x1bf5a0,"shutter130"),
        (0x2d33ac,0x2d3e54,"smart_iso"),
        (0x2ea8ac,0x2ef75c,"recover_fit"),
        (0x245584, 0x282F64, "mode_text"),
        (0x2565B4, 0x282F64, "mode_text"),
        (0x1745C0, 0x1C4AD4, "mode_right"),
        (0x174604, 0x1C4BD4, "mode_left"),
    ]:

        def bl(addr):
            return 0xEB000000 | (((addr - off - 8) // 4) & 0xFFFFFF)

        assert struct.unpack_from("<I", fw, off)[0] == bl(target)
        struct.pack_into("<I", fw, off, bl(sym[name] - E))
    replace_demo139(fw)
    assert (
        len(fw) == len(raw)
        and fw[:0x2838] == raw[:0x2838]
        and fw[0x348A10:0x3c3438] == raw[0x348A10:0x3c3438]
        and fw[0x3f9810:] == raw[0x3f9810:]
    )
    return bytes(fw), sym


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Supply the original FILM v8.2 FWI path")
    compile_arm(waitdiag=True)
    fw, sym = assemble(sys.argv[1])
    (BUILD / "symbols.json").write_text(json.dumps(sym, indent=2))
    print("RAM overlay assembled in memory:", digest(fw))
