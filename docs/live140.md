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

## Development after v14.6

R94 snapshots 3888 and 3936 both voted UYVY by chroma. Neither had conclusive lane detail. They report no detector or paint counts. LV46 uses spare bytes 365 to 367 for scans, stable pairs and eye overlay draw calls. Each saturates at 255 per boot. A draw call does not confirm physical visibility. Both centres must stay within eight pixels between scans. Partial status repaints must contain the entire outline. S1 clears the last candidate immediately.

Use a short session after restart. Start with a blank wall, take a shot, then centre level eyes in good light for two seconds and shoot again. Compare the two latest R94 records with tests/lvprobe140.py. A stable count without a paint increment suggests checking HP status invalidation. The lens still follows HP.

### Tilt and motion, Eye AF development only

Run python tests/eye147.py from the project root using the existing test environment. This builds an ARM overlay in build/eye147-dev and runs the linked detector in memory. It does not write an updater or access the camera. The v14.6 comparison needs the original local release and symbols.

The scan keeps one strong candidate per sampled column. Match at 32 to 88 pixels horizontal separation with vertical difference at most 12 pixels and at most one fifth of the horizontal separation. Bright inner flanks and a dark neighbourhood reduce responses to dots. Only the screen-left target is outlined. Multiple faces, competing patterns, reflected light and real sensor noise remain unvalidated.

The generated fixtures use a 60 pixel separation, four sampling phases and seven vertical offsets. The moving pair shifts 4 pixels horizontally and 2 vertically per scan with small added noise. After tuning on these fixtures v14.6 and development respectively matched 6 and 28 of 28 static pairs, followed 0 and 12 of 12 motion steps after acquisition, and showed 2 and 0 false boxes in seven negative cases. These are regression checks, not estimates of accuracy on people.

### v14.7 experimental focus window

S1 takes a stable candidate up to 60 camera ticks old in Analog Live View with the normal HP selector, ready state and no lock. A missing pair clears the displayed candidate immediately. One missed scan retains the search reference. Two misses require a new acquisition.

At 0x2edcd8 the original mode 4 call must resolve to 0x2dffd4. With AF searching and the last observation within 120 ticks, the experiment moves only a centred 688-wide rectangle with height 1 to 960. It projects the screen-left eye about (160,120) at eight sensor units per pixel about (1304,984). Projection is provisional and has no digital zoom compensation. A window outside 2608 x 1968 falls back to HP. The original size, CCD readout and motor control stay with HP. The new path requests regional AF at half-press. It cannot guarantee iris-level precision or continuously refocus while held.

The ARM test sends a synthetic pair through the linked detector and S1, then executes HP Focus, the setter at 0x2d80c8 and the getter at 0x2d82bc with a centred 688 by 228 fixture. The origin moves from (960,870) to (800,630), and output remains 688 by 38. Camera v14.6 reported this output size. The input fixture and sensor alignment still need physical verification.

LV46 stores three additional per-boot counters modulo 256 above the low mask byte. eye_latched counts eligible half-presses, focus_calls counts entries through the verified HP function, and eye_windows counts submitted window changes before readback. These counters do not prove optical focus. Compare short tests and inspect sharpness. No changes to shutter scheduling.

### v14.8 Eye AF

The detector adds a brow and cheek contrast check. During S1 search the status painter uses the latched target when HP repaints a sufficient area. A white box indicates a candidate only.

When the third HP focus snapshot is empty, the R94 journal can store the most recent latched call before window validation. The EA18 marker at offset 456 identifies the trace. Run python tests/lvprobe140.py D:/R94FILMA.DAT D:/R94FILMB.DAT to inspect last_goal (Live View centre), hp_input (left, width, top, height), af_state and age_ticks. This snapshot can persist across shots. Compare counter changes before attributing it to a particular exposure. A missing trace or a draw count alone cannot establish focus.

### v14.9 Eye AF

The v14.8 camera trace recorded a goal at (152,118), age 35 ticks, state 101 and HP input (966,678,870,228). The previous guard rejected this width. The revised guard accepts the measured left and width pair as well as (960,688). The ARM test reads back (896,688,854,228) after HP alignment and still reports 688 by 38. Optical accuracy remains unverified.

When the verified 320 by 240 display handoff has a UYVY chroma vote and no conflicting detail vote, the new path writes two-pixel white corners after detection and before HP display submission. The UI overlay remains available. eye_paints counts both paths and saturates at 255. A count cannot establish LCD visibility. Run tests/live140.py to check the submitted pixels, guard bytes, focus lock and ambiguous format fallback.
