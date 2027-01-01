# Pre-AF experiments on v13.2

Run python tests/af_branch133.py against the pinned local release. Run python tests/pre133.py with the ARM build and Unicorn dependencies. Neither test sends camera events.

The dispatcher at FWI 0x2ca470 receives messages through the object field +0x94. In the simulated successful path, message 4 in state 1 switches +0x53 to 2 and passes the pointer from message +8 to 0x2cb23c. Message 5 in state 2 returns to 1. In the opposite states both go back to the event loop.

The sender at 0x2cac3c accesses synchronization objects on both Focus and exposure before posting message 4. The sender at 0x2cacc0 signals both before posting message 5. OS operations and device callbacks were simulated. Optical locking is untested.

Within the slice starting at 0x2cb388 and with configuration +0x928 zero, Focus +8 gates 0x2e91f4 and exposure +0x25 gates the branch to 0x2d1dcc. All four combinations passed. The test stops at that second routine or the bypass target. It does not execute the motor controller. Earlier configuration, cleanup, AE locks and buffer lifetime remain open. Next instrument normal S1 before considering any independent request.

Standalone pre133.c monitors a fixed central 48 by 48 Y patch at 240 ticks/s and 48 ticks per sample. It uses a median, a motion grid, 65 percent threshold and 96 stable ticks. It needs a textured reference first. A 480 tick cooldown, two failure cap, timeout and shutter priority are tested. This is a decision model only. No live frame access, CPU budget measurement or optical test.

Design references include [EOS M Auto Refocus](https://github.com/mgojkovic/crop-mood-eosm-slim-gui-af/blob/main/modules/crop_rec/crop_rec.c), [libcamera](https://github.com/raspberrypi/libcamera/blob/main/src/ipa/rpi/controller/rpi/af.cpp) and [CHDK](https://github.com/alfredopironti/chdk-scripts/blob/master/lapse.lua).
