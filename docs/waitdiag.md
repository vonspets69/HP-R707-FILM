# R129 timing and diagnostic build

Run from the repository root. The reader needs only Python 3.

    python tests/read_log129.py --series D:/R129LOG.BIN
    python tests/read_log129.py --json-series D:/R129LOG.BIN
    python tests/read_log129.py --series D:/R129LOG.BIN --wait D:/R141WAIT.BIN

Without flags the output remains one JSON object per image. The sidecar is optional
and exists only on the separate diagnostic build. With multiple input logs each is
a separate source. A sequence gap, changed tick rate or reversed S2 clock opens
a new inferred session. There is no boot ID. Long gaps (>=120 s) are reported
separately as possible pauses or restarts. A four-image run requires three
consecutive overlap flags and matching acceptance timestamps. The first interval
in a run can belong to a preceding shot outside the run.

S2 is the UI observation of a full press, not physical switch contact. The HP
exposure event is a software milestone. JPEG close and HP completion are separate
endpoints. Producer, writer and adjacent images can overlap. Do not sum durations.
? indicates unavailable or ambiguous. A missing tap is not evidence that the user
did not press. Taps are stored with the reservation alive at the time, so a forward
on row N can be the S2 of row N+1. Initial and forward are immediate, pending is
queued and blocked rejected. Merged repeats have no individual timing.

## Camera R129, sequences 359 to 392

32 CRC-valid records. Inferred groups 359, 360-370, 373-376, 377-385, 386-392.
No records for 371-372. All Fast Save on, quality index 2. Flash and card identity
are not in this log. No controlled comparison is possible.

|Seq|S2 to HP event (s)|HP event to JPEG close (s)|HP event to done (s)|HP event gap (s)|Previous event to S2 (s)|
|---|---:|---:|---:|---:|---:|
|382|1.683|7.571|7.700|outside run|outside run|
|383|3.133|7.392|7.662|7.571|4.438|
|384|1.704|6.333|6.338|7.146|5.442|
|385|1.642|7.454|7.667|4.579|2.938|

Shot 383 was forwarded at tick 47612, accepted at 47625 and reported at
48364, the exact close tick of 382. This coincidence does not prove a JPEG
barrier. Events 384 and 385 preceded the previous file close by 59 and 421
ticks at 240 Hz. Records 383 and 384 each show 8 waits for 9 parts.
There was one blocked tap on 367 at tick 62178 and no pending taps in
the sample. The longest raw interval 375 to 376 (223.492 s) is outside the
run and includes unobserved time. Do not interpret it as a save latency.

## v14.5 timing fields

For v14.5 (phase marker 0x45), the high halves of phase words 4, 19, 21
and 22 record ticks plus one from generator registration to entries at
0x217db4, 0x217e74, 0x217eb8 and 0x217f5c. Zero means missing. These
are milestones on the normal image path, associated by generator owner.
The final callback posts an HP preview event. It does not measure the
mechanical shutter opening. Compare registered_to_image_callback_ms
with registered_to_event_ms to estimate UI delivery time.

Four pending requests share the existing release checks and four HP
capture slots. Repeated edges within 12 ticks are coalesced. The oldest
pending tap keeps priority and each expires after 480 ticks. The R129
tap list includes queued tails. A WAIT interval starts when a tap becomes
head, using its original press timestamp. Cancelled tails may only appear
in the tap list. Inspect dropped and press_overflow before comparing runs.

## v14.4 timing fields

Run the plain reader for af_mode, focus_locked, reclaimed_grants and
exif_exposure_ms. The last field is the JPEG ExposureTime rational
in milliseconds, available for the measured HP APP1 layout only.
Unknown layouts return null. These fields are in the R129 phase words
3, 5 and 6. The high byte of the low half of word 3 is 0x44.
The new times accepted_to_197954_ms and accepted_to_197ab0_ms use
the same origin as the three WAITDIAG capture stages. The first is after
the HP synchronization call at 0x197930, the other is on the path into
the event queue. A path that was never reached reports null. Preserve
HP synchronization and its timeout. Compare the same film and light
before attributing timing differences to a firmware revision.

## v14.3 timing fields

Each shot retains its own S2 key. In the high halfword of JPEG wait tags
0 through 2, the firmware stores ticks since HP acceptance plus one at
the entry to calls at 0x1978ec, 0x197930 and 0x197adc. Zero means unknown.
The last call prepares the generator. Compare with accepted_to_registered_ms
and registered_to_event_ms in the ordinary reader. For parts 3 and later,
signal_to_resume_ms measures the gap from the observed HP signal to the
return of the wait when both occur in the same interval. Keep the native
JPEG protocol and timeout. No fixed 663 ms sleep has been established.

The queue drops stale requests on the next UI turn after 480 ticks.
A failed replay post may retry within that same deadline. The minimum
multishot age is now 96 ticks, still requiring the HP event and ownership
checks. A fifth frame can reuse a slot after verified completion.
The 48-part budget fits five nine-part JPEGs. Check dropped on longer runs.

## WAITDIAG

Inspired by https://github.com/overscanindustries/koma/blob/main/tools/koma/features/waitdiag.py
with independent R707 event keys and a bounded buffer. Run with the same Zig,
Unicorn and PYTHONPATH as the firmware tests.

    python tests/test_waitdiag.py

The test compiles a separate ARM overlay in build/test-waitdiag and assembles
it in memory. No updater is generated. The v14.2 release explicitly enables WAITDIAG and retains the R141WAIT.BIN filename.
The firmware holds five R129 sectors, up to 48 JPEG waits and 14 input/queue
observations. The per-shot R94 recovery journal remains enabled. R129 and the
diagnostic page are flushed only after the pipeline drains and no S2 is pending.
Test five shots using four capture slots, then wait for the storage LED to go out. Longer
continuous bursts can overflow. A power loss can discard RAM data.

R141WAIT.BIN stores 32 pages of 1024 bytes with CRC32. Each 16-byte event
contains the owner S2 tick, start, end and reason/part. Part numbers start at
zero. A pending request is identified by its batch, slot and queue tick. Match
the release tick with the replayed field on the target shot. The input event
uses its UI arrival as key. Multiple input edges before one UI event remain
ambiguous. Match a batch with the same card and last_sequence before comparing
ticks. Absence of an input event does not rule out an earlier hardware delay.

## v14.6

The RAM batch holds 48 JPEG waits and 48 input or queue records. The latter are shared, so one tap may use several entries. The raw edge ring holds 16 between UI drains. Above 62 total events a batch uses two independently checksummed pages sharing last_sequence. At ring capacity the first page uses the slot 16 positions opposite the final page. Check for overwrites and lost counts before interpreting missing presses. Five image rows fit before idle flush.

The optional HP LUT loop at 0x20dab4 now loads the base once and processes four halfwords per iteration. The release test compares against HP including tails and guards. For 1024 values the ARM count falls from 7170 to 5382. Execution of this conditional path and elapsed camera time need measurement.
