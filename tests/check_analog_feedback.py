"""Host-only model for a brief counter after one verified Analog JPEG."""

from check_analog_roll import Roll, recover, store

VISIBLE_MS = 2000


class Feedback:
    """One UI task owns this state. Storage and HP cleanup may finish in either order."""

    def __init__(self):
        self.epoch = 0
        self.cancel()

    def cancel(self):
        # On S1/S2, warning, menu, card change, sleep or shutdown: yield to HP.
        self.pending = None
        self.clean = False
        self.committed = None
        self.label = None
        self.deadline = None

    def begin(self, reserved):
        assert reserved.valid() and reserved.pending and self.pending is None
        self.epoch += 1
        self.pending = reserved
        return self.epoch

    def finished(self, epoch, now, *, clean=False, verified=None):
        # clean = HP released the capture and returned to an unobstructed DisplayOff.
        # verified = reread roll after independent JPEG verification and commit.
        if epoch != self.epoch or self.pending is None or self.label is not None:
            return
        if verified is not None:
            if verified != self.pending.resolve("matching complete JPEG"):
                self.cancel()
                return
            self.committed = verified
        self.clean |= clean
        if self.clean and self.committed:
            roll = self.committed
            self.label = (
                "END OF ROLL"
                if roll.done == roll.length
                else f"{roll.done + 1:02d}/{roll.length}"
            )
            self.deadline = now + VISIBLE_MS

    def expired(self, epoch, now):
        if epoch == self.epoch and self.deadline is not None and now >= self.deadline:
            self.cancel()
            return True
        return False


def check():
    for length in (12, 24):
        ready = Roll(0, 123, 0x01010106, length)
        slots = (ready.encode(), ready.step().encode())
        for done in range(length):
            slots = store(slots, recover(slots).reserve())
            reserved = recover(slots)
            slots = store(slots, reserved.resolve("matching complete JPEG"))
            committed = recover(slots)
            for first, second in [
                ({"clean": True}, {"verified": committed}),
                ({"verified": committed}, {"clean": True}),
            ]:
                ui = Feedback()
                key = ui.begin(reserved)
                ui.finished(key, 50, **first)
                assert ui.label is None
                ui.finished(key, 300, **second)
                want = (
                    "END OF ROLL" if done + 1 == length else f"{done + 2:02d}/{length}"
                )
                assert ui.label == want
                ui.finished(key, 500, **second)
                assert not ui.expired(key, 2299) and ui.label == want
                assert ui.expired(key, 2300) and ui.label is None
                ui.finished(key, 2400, clean=True, verified=committed)
                assert ui.label is None
                # A higher-priority HP event before, during or after drawing.
                for steps in range(3):
                    ui = Feedback()
                    key = ui.begin(reserved)
                    for args in (first, second)[:steps]:
                        ui.finished(key, 300, **args)
                    ui.cancel()
                    ui.finished(key, 400, clean=True, verified=committed)
                    assert ui.label is None
                    if done + 1 < length:
                        fresh = committed.reserve()
                        new = ui.begin(fresh)
                        ui.finished(
                            new,
                            500,
                            clean=True,
                            verified=fresh.resolve("matching complete JPEG"),
                        )
                        assert not ui.expired(key, 3000) and ui.label is not None
                for invalid in (reserved, reserved.resolve("confirmed abort")):
                    ui = Feedback()
                    key = ui.begin(reserved)
                    ui.finished(key, 500, verified=invalid, clean=True)
                    assert ui.label is None
            assert recover(slots) == committed
        print(
            f"{length} frames: both completion orders, interruptions, stale timers and roll end OK"
        )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    check()
