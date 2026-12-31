"""Host-only proposal for Share and single-shot admission in Analog Mode."""

from itertools import permutations

from check_analog_feedback import Feedback
from check_analog_roll import Roll, recover, store


def share(roll, *, busy=False):
    """Normal UI press only. Never call this in boot, service or USB mode."""
    if busy or (roll and roll.pending):
        return "Busy", roll
    if not roll or roll.done == roll.length:
        return "Load Film", roll
    if roll.active:
        return "Analog Settings", roll
    return "Resume Film", roll.toggle()


class Shots:
    """One UI task consumes physical edges. HP replays are not new edges."""

    def __init__(self, length, done=0):
        initial = Roll(0, 123, 0x01010106, length, done)
        self.slots = (initial.encode(), initial.step().encode())
        self.ui = Feedback()
        self.down = False
        self.request = False
        self.blocked = False
        self.active = None
        self.clean = False
        self.count = 0

    def edge(self, down):
        if self.down == down:
            return
        self.down = down
        self.request = down and not self.blocked
        if down:
            self.ui.cancel()

    def admit(self):
        # One decision point. Requires a valid HP state for the next shot.
        if self.blocked or not self.request or self.active is not None:
            return False
        self.request = False
        ready = recover(self.slots)
        if ready.pending or not ready.active or ready.done == ready.length:
            return False
        self.slots = store(self.slots, ready.reserve())
        self.active = self.ui.begin(recover(self.slots))
        self.clean = False
        self.count += 1
        return True

    def complete(self, epoch, event, now):
        if epoch != self.active or self.blocked:
            return
        state = recover(self.slots)
        if event == "clean":
            self.clean = True
            self.ui.finished(epoch, now, clean=True)
        elif event == "verified" and state.pending:
            self.slots = store(self.slots, state.resolve("matching complete JPEG"))
            self.ui.finished(epoch, now, verified=recover(self.slots))
        elif event == "stop":
            # Simulate interruption, uncertain storage or changed card.
            self.blocked = True
            self.request = False
            self.ui.cancel()
            return
        if self.clean and not recover(self.slots).pending:
            self.active = None


def check():
    assert share(None) == ("Load Film", None)
    for length in (12, 24):
        r = Roll(0, 43, 0x01010106, length, 3)
        assert share(r.toggle()) == ("Resume Film", r.step().step())
        assert share(r) == ("Analog Settings", r)
        assert share(r, busy=True) == ("Busy", r)
        assert share(r.reserve())[0] == "Busy"
        assert share(r.step(done=length))[0] == "Load Film"
        for done in range(length):
            for order in permutations(("clean", "verified", "next")):
                s = Shots(length, done)
                s.edge(True)
                assert s.admit()
                epoch = s.active
                s.edge(True)
                assert not s.admit()
                for i, event in enumerate(order):
                    if event == "next":
                        s.edge(False)
                        s.edge(True)
                    else:
                        s.complete(epoch, event, 100 + i)
                    again = s.admit()
                    assert again == (i == 2 and done + 1 < length)
                    assert not s.admit()
                s.complete(epoch, "verified", 200)
                s.complete(epoch, "clean", 200)
                assert not s.ui.expired(epoch, 9999)
                last = recover(s.slots)
                assert last.done == done + 1
                assert last.pending == (done + 1 < length)
                assert s.count == 1 + int(last.pending)
        for stop in (True, False):
            s = Shots(length)
            s.edge(True)
            assert s.admit()
            s.edge(False)
            s.edge(True)
            if stop:
                s.complete(1, "stop", 50)
            else:
                s.edge(False)
            s.complete(1, "clean", 100)
            s.complete(1, "verified", 200)
            assert not s.admit() and s.count == 1
            assert recover(s.slots).pending == stop
        # A long first press cannot become a second shutter edge.
        s = Shots(length)
        s.edge(True)
        assert s.admit()
        s.complete(1, "verified", 200)
        s.complete(1, "clean", 201)
        s.edge(True)
        assert not s.admit()
        assert s.ui.label == f"02/{length}"
        s.edge(False)
        s.edge(True)
        assert s.ui.label is None and s.admit()
        print(
            f"{length} frames: Share, six event orders per frame, hold, release, interruption and roll end OK"
        )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    check()
