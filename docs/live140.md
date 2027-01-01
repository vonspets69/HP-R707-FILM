# R707 Live View handoff on v13.9.2

Run `python tests/live140.py` from the repository with local v13.9 and
v13.9.2 builds. Addresses below are application file offsets.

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

Next camera probe should record descriptor words +8 through +0x1b,
the allocation span, slot, tick and r7 offset at submission without reading
pixels. Validate the format independently and reject unknown layouts.
The 688 by 22 AF setup must remain separate. No tracker runs on camera yet.
