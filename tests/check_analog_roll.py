"""Offline Analog Mode state experiment. Bytes in memory only, no camera or card I/O."""

from dataclasses import dataclass, replace
from struct import Struct
from zlib import crc32

HEADER = Struct("<4sIIIBBBB")
CRC = Struct("<I")
SIZE = 512
MAGIC = b"R9A1"


class CheckRoll(Exception):
    """Stop shooting until the card and last capture can be reconciled."""


@dataclass(frozen=True)
class Roll:
    generation: int
    roll_id: int
    recipe: int  # frozen v8 state word, not a pointer
    length: int
    done: int = 0
    active: bool = True
    pending: bool = False

    def valid(self):
        profile, strength, wb, flags = self.recipe.to_bytes(4, "little")
        return (
            self.roll_id != 0
            and self.length in (12, 24)
            and 0 <= self.done <= self.length
            and 3 <= profile <= 15
            and strength <= 2
            and wb <= 2
            and not flags & 0xA0
            and flags & 3 < 3
            and (flags >> 2) & 3 < 3
            and (not self.pending or (self.active and self.done < self.length))
        )

    def step(self, **changes):
        if self.generation == 0xFFFFFFFF:
            raise CheckRoll
        return replace(self, generation=self.generation + 1, **changes)

    def toggle(self):
        if self.pending:
            raise CheckRoll
        return self.step(active=not self.active)

    def reserve(self):
        if not self.active or self.pending or self.done == self.length:
            raise CheckRoll
        return self.step(pending=True)

    def resolve(self, evidence):
        # The real verifier must check the card, roll, pending attempt and JPEG.
        # A missing file, close error or HP event alone is not sufficient.
        if not self.pending or evidence not in (
            "matching complete JPEG",
            "confirmed abort",
        ):
            raise CheckRoll
        return self.step(
            pending=False, done=self.done + int(evidence == "matching complete JPEG")
        )

    def encode(self):
        if not self.valid():
            raise CheckRoll
        body = HEADER.pack(
            MAGIC,
            self.generation,
            self.roll_id,
            self.recipe,
            self.length,
            self.done,
            self.active,
            self.pending,
        )
        body = body.ljust(SIZE - CRC.size, b"\0")
        return body + CRC.pack(crc32(body))

    @classmethod
    def decode(cls, raw):
        if len(raw) != SIZE or CRC.unpack_from(raw, SIZE - 4)[0] != crc32(raw[:-4]):
            return None
        magic, *fields = HEADER.unpack_from(raw)
        if magic != MAGIC or any(x > 1 for x in fields[-2:]):
            return None
        roll = cls(*fields)
        return roll if roll.valid() else None


def recover(slots):
    a, b = (Roll.decode(x) for x in slots)
    # A single intact pending record can be reconciled with the JPEG.
    # An isolated earlier ready record might have a lost reservation.
    if not a or not b:
        survivor = a or b
        if (
            survivor
            and survivor.pending
            and slots[survivor.generation % 2] == survivor.encode()
        ):
            return survivor
        raise CheckRoll
    if (
        a.generation % 2
        or not b.generation % 2
        or abs(a.generation - b.generation) != 1
    ):
        raise CheckRoll
    if (a.roll_id, a.length, a.recipe) != (b.roll_id, b.length, b.recipe):
        raise CheckRoll
    older, newer = sorted((a, b), key=lambda r: r.generation)
    if older.pending:
        if newer.pending or not newer.active or newer.done - older.done not in (0, 1):
            raise CheckRoll
    elif newer.done != older.done or (newer.pending and not older.active):
        raise CheckRoll
    return newer


def store(slots, state, cut=SIZE):
    i = state.generation % 2
    result = list(slots)
    result[i] = state.encode()[:cut] + slots[i][cut:]
    return tuple(result)


def blocked(fn, *args):
    try:
        fn(*args)
    except CheckRoll:
        return
    raise AssertionError("Expected CHECK ROLL or a blocked operation")


def test(length):
    base = Roll(0, 123, 0x01010106, length)
    slots = (base.encode(), base.step().encode())
    cuts = 0
    for done in range(length):
        ready = recover(slots)
        assert ready.active and ready.done == done and not ready.pending
        paused = ready.toggle()
        slots = store(slots, paused)
        assert recover(slots) == paused
        blocked(paused.reserve)
        slots = store(slots, paused.toggle())
        ready = recover(slots)
        assert ready.recipe == base.recipe and ready.done == done
        pending = ready.reserve()
        blocked(pending.reserve)
        blocked(pending.toggle)
        blocked(pending.resolve, "unknown")
        aborted = pending.resolve("confirmed abort")
        assert recover(store(store(slots, pending), aborted)) == aborted
        assert aborted.done == done
        assert recover(
            store(store(store(slots, pending), aborted), aborted.reserve())
        ).pending
        committed = pending.resolve("matching complete JPEG")
        for cut in range(SIZE + 1):
            # No shutter release until the reservation has been read back.
            try:
                current = recover(store(slots, pending, cut))
            except CheckRoll:
                current = None
            assert current in (None, ready, pending)
            cuts += 1
        slots = store(slots, pending)
        assert recover(slots) == pending
        for cut in range(SIZE + 1):
            # The JPEG is present. If the commit tore, replay the same proof.
            damaged = store(slots, committed, cut)
            latest = recover(damaged)
            if latest.pending:
                latest = latest.resolve("matching complete JPEG")
                damaged = store(damaged, latest)
            assert recover(damaged) == committed and committed.done == done + 1
            cuts += 1
        slots = store(slots, committed)
        blocked(committed.resolve, "matching complete JPEG")
    blocked(recover(slots).reserve)
    blocked(recover, (bytes(SIZE), bytes(SIZE)))
    blocked(recover, (slots[0], replace(Roll.decode(slots[1]), roll_id=456).encode()))
    print(f"{length} frames, {cuts} byte cuts, final shutter blocked")
    return cuts


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    print("Total simulated write cuts:", sum(test(n) for n in (12, 24)))
