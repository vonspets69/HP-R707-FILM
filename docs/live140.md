# v14.5 Live View

LV45 adds chroma_candidate in bits 10 and 11 of the slot word. The
existing lane_candidate uses bits 8 and 9. On a colourful target the
second heuristic looks for alternating chroma at 80 sample sites,
rejecting weak and mixed evidence. Repetitive stripes can alias it.
The two tests can disagree. Neither result controls focus. The offline
eye_box145 test uses a synthetic 24 by 24 ROI and an assumed full-width
mapping to 358 by 240. The camera crop still needs validation.

# v14.4 Live View

LV44 uses the same sampling points as LV43. The slot word also stores a
candidate lane in bits 8 and 9. Two votes per slot are required across
all three slots. Weak samples clear that slot, opposing votes restart
the count. A diagnostic vote needs at least 320 units of detail and
a 1.5 ratio. These are experimental thresholds for a monochrome target.
The result only indicates a possible luminance lane. No frames are saved
and no focusing command uses the result. Inspect lane_candidate with
`python tests/lvprobe140.py D:/R94FILMA.DAT D:/R94FILMB.DAT`.

# v14.3 Live View byte order

LV43 replaces the extra word with two activity sums. After all slots have
appeared, the observer requires the measured descriptor, aligned base,
zero offset and 153692-byte span. At 80 locations it compares bytes two
pixels apart on even and odd lanes. No image or pointer is stored.
Use a textured monochrome target. Repeated stronger odd detail is
consistent with UYVY, stronger even detail with YUYV. Flat or mixed
responses are inconclusive. The separate ARM test uses synthetic frames
in emulator RAM. No detector output reaches the motor.

# v14.2 WAITDIAG

R94 records 401 and 402 report 320 x 240, pitch 640, span 153692,
flags 256, kind 1 and zero offset. Record 402 shows 101 to 107 crop
queries between S1 and S2. The full descriptor count stayed at one.
These counts do not establish which pixels the sensor supplied.
The offline ARM test at 0x596a0 checks descriptor changes, alignment,
length and offset before reading synthetic UYVY. The actual encoding
remains unknown. Only passive measurements ship.

# R707 Live View handoff on v14.1

Run `python tests/live140.py` from the repository with local
v14.1 builds. Addresses below are application file offsets.

* 0x1c31d8 handles the producer callback. Initialization calls 0x1b86d0
  at 0x1c32c4 for each LiveviewDisplayBuffer. Load mode from 0x0834d288.
  Object pointers start at mode+0x24c, status words at mode+0x258.
  Object+12 holds the base. The constructor sets pitch to 640 bytes.
* At 0x1c33e8 HP copies the current descriptor from the pointer at
  ROOT+0x1ac into object+0x14. Panorama can modify pixels afterwards.
  At 0x1c3438 r0 is the completed descriptor and [r0+4] the restored
  base. This is a synchronous observation point before display submission.
  Slot state is still 2 here. HP then marks it 1 and returns another
  producer pointer. Do not retain the pointer for an asynchronous worker.
* Emulator runs the real callback and descriptor copy. It replaces the
  display service with a test that routes the selected address into a
  separate Eye ARM emulator with generated pixels. Two rotations produce
  states 120, 012, 201 twice. A simulated height change to 216 rejects the frame and requires reacquisition. A suppressed presentation skips the service.
  The fixture supplies 320x240 UYVY, pitch, capacity and timing. None of
  these fixture values establish the camera's active geometry or format.

v14.1 uses 256 bytes at 0x56c58. The separate ARM tracker test starts
at 0x58558 after the menu and camera hooks. Only the passive probe ships. No pixel pointer is recorded.
The journal at offset 276 contains LV40 and 12 little-endian words
for slot, seen mask, producer offset, alignment, span, pitch, metadata,
kind, two geometry pairs, extra flags and presentation count. Geometry
and kind are hypotheses until checked against hardware. A mismatched
sequence leaves the record unmarked. Counters are per boot.
Run `python tests/lvprobe140.py D:/R94FILMA.DAT D:/R94FILMB.DAT`.

Camera v14.0 R94 sequences 391 and 392 reported all three slots, span 153692, 320 x 240 and stride 640. CCD calls changed from 98/3/5/1 to 104/5/7/1. This counts queries, not frames. CP14 at byte 504 identifies two groups at 464 and 484, each with four counters and one tick for the most recent S1 and S2. Compare only within one boot and account for overlapping saves.

## v14.6 Live View trial

The linked detector assumes odd luma on inconclusive frames based on v14.5 chroma evidence. A contradictory lane vote suppresses it. Every fourth valid presentation scans 63 by 44 points on a 320 by 240 grid, seeking two dark centres on one row 32 to 88 pixels apart. Two observations within eight pixels enable a white outline on full HP status repaints. It can miss tilted faces, false-trigger on texture or lag until repaint. S1 and focus lock take priority. No frame pointer survives the callback. HP lens control is unchanged. The separate offline eye140 classifier is not linked into the camera image.
