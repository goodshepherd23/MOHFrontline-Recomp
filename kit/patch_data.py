"""Game-data fixes for Medal of Honor: Frontline (USA, GMFE69), applied to YOUR extracted disc files.

usage: python -I patch_data.py <game\\files folder> [--revert] [--check]

Nothing from the game is shipped: each fix is a set of edits computed here and applied only to a
file whose SHA-256 matches the original disc's, so a different or already-patched file is left alone.
The original file is kept in <game>\\data-patch-backup\\ (outside files\\, so the game never sees it);
--revert puts it back.

Fix 1 -- Gerritt waits for the player (Operation Rapunzel, issue #7)
  DATA\\2\\2_3\\level.viv, script class Prisoner_Buddy. In the original game Gerritt walks his whole
  spline path to the balcony as soon as he is freed, wherever the player is; a player who leaves him
  to look for the painting or the clocks comes back to find him gone. This adds a "wait" state
  (state 9) to his logic machine 0, using the game's own buddy line-of-sight check
  (RegisterBuddyPlayerCheck, the one AlliedBuddy uses in mission 2_1):
    state 3 (walking), on entry:  StopBuddyPlayerCheck(0)
                                  RegisterBuddyPlayerCheck(1, 15.0, player, 235, 1)
                                  -> event 235 when the player is more than 15 units away or out of sight
    state 3, on event 235:        go to state 9
    state 9 (new), on entry:      AIStopSplinePathWalk(); SendEventSelf(36, 31)  (the same stop-and-
                                  idle animation as his "heard a noise" pause, state 6)
                                  StopBuddyPlayerCheck(0)
                                  RegisterBuddyPlayerCheck(0, 10.0, player, 234, 1)
                                  -> event 234 once the player is within 10 units and in sight
    state 9, on event 234:        go back to state 3 (which resumes the walk: AIContinueSplinePathWalk)
  StopBuddyPlayerCheck(0) removes this object's one pending check (BSSchedule::Unregister(BSObject)),
  so at most one is ever registered for him; the checks are one-shot. Everything else in his script
  (the balcony, the objectives check, the jump) is unchanged.

Fix 2 -- "EXIT TO DESKTOP" in the pause menu
  PauseScr.scr (the same 14719-byte file in all 27 DATA\\<n>\\<n_m>\\level.viv). Adds a third entry to
  CONTINUE / QUIT. It opens the game's own YES/NO box, asking "Are you sure?" instead of QUIT's
  "Abort Mission?"; YES then sends UI message 0x7F01, which kit\\inject.txt turns into closing the game window. See patch_pause_screen below.

Fix 3 -- "ADVANCED VIDEO" in the Options screen
  Options_Main.SCR in DATA\\SHELL\\shell.viv gets a seventh entry and a settings panel. The panel only
  forwards the buttons as UI message 0x7F02; kit\\inject.txt fills in its text and the runtime
  (MOHF_VideoMenu) holds the settings. See patch_options_screen below.

Fix 4 -- Xbox button prompts
  The button pictures in every level.viv and in shell.viv, drawn here for an Xbox controller with the
  kit's mapping (kit\\user\\Config\\GCPadNew.ini): the GameCube's A, B, X, Y are A, X, B, Y there. The
  control pad keeps its shape and loses its GameCube tint. "B Button" in the Memory Card messages
  becomes "X Button". Originals are kept in data-patch-backup\\prompts\\, named by their SHA-256.

Unlike fix 1, fixes 2 to 4 are checked and undone per archive member, so they stack with other fixes.
"""
import glob, hashlib, os, shutil, struct, sys, time

# ------------------------------------------------------------------ BSScript bytecode
OP_JMP, OP_PUSH, OP_POP, OP_BREAK, OP_NEXTSTATE, OP_BIF = 1, 17, 18, 22, 23, 26
BIF_STOP_BUDDY_CHECK, BIF_REGISTER_BUDDY_CHECK, BIF_GET_OBJ_INFO = 16, 10, 99
BIF_STOP_SPLINE_WALK, BIF_SEND_EVENT_SELF = 37, 89


def w(op, arg=0): return ((arg & 0xffff) << 16) | op
def push(v): return [w(OP_PUSH), v & 0xffffffff]
def pushf(f): return [w(OP_PUSH), struct.unpack('<I', struct.pack('<f', f))[0]]
def bif(i): return [w(OP_BIF, i)]
def nextstate(s): return push(s) + [w(OP_NEXTSTATE)]
BREAK = [w(OP_BREAK, 0)]


def buddy_check(invert, rng, event):
    """StopBuddyPlayerCheck(0); RegisterBuddyPlayerCheck(invert, rng, GetObjInfo(1,0,0), event, 1)"""
    return (push(0) + bif(BIF_STOP_BUDDY_CHECK) +
            push(invert) + pushf(rng) + push(1) + push(0) + push(0) + bif(BIF_GET_OBJ_INFO) +
            push(event) + push(1) + bif(BIF_REGISTER_BUDDY_CHECK) + [w(OP_POP, 1)])


AWAY_EVENT, BACK_EVENT = 235, 234
AWAY_RANGE, BACK_RANGE = 15.0, 10.0
WAIT_STATE, WALK_STATE = 9, 3


def patch_prisoner_buddy(sin, cbs):
    sin, cbs = bytearray(sin), bytearray(cbs)
    u32 = lambda b, o: struct.unpack_from('<I', b, o)[0]
    # --- layout checks (this exact class: 3 machines, machine 0 has 9 states and 324 code words)
    assert sin[:15] == b'BSSCRIPTFILETAG' and cbs[:15] == b'BSSCRIPTFILETAG'
    M0 = 0xC8                                   # machine 0 record
    assert struct.unpack_from('<H', sin, 0xBC)[0] == 3 and u32(cbs, 100) == 3
    assert u32(sin, M0 + 4) == 324 and struct.unpack_from('<H', sin, M0 + 12)[0] == 9
    assert u32(cbs, 104) == 324
    nwords = 324
    code = [u32(cbs, 108 + 4 * i) for i in range(nwords)]
    assert code[0xa0] == w(OP_BREAK, 0)         # end of state 3's entry
    assert code[0x9f] == w(OP_BIF, BIF_SEND_EVENT_SELF)

    # --- new code, appended to machine 0's block
    new = []
    tail3 = nwords + len(new); new += buddy_check(1, AWAY_RANGE, AWAY_EVENT) + BREAK
    on_away = nwords + len(new); new += nextstate(WAIT_STATE) + BREAK
    entry9 = nwords + len(new)
    new += (bif(BIF_STOP_SPLINE_WALK) + push(36) + push(31) + bif(BIF_SEND_EVENT_SELF) +
            buddy_check(0, BACK_RANGE, BACK_EVENT) + BREAK)
    on_back = nwords + len(new); new += nextstate(WALK_STATE) + BREAK
    code[0xa0] = w(OP_JMP, tail3 - 0xa0)        # state 3 entry now ends in the check registration
    code += new

    # --- cbs: machine 0 word count, its code, then machines 1 and 2 as they were
    cbs = cbs[:104] + struct.pack('<I', len(code)) + b''.join(struct.pack('<I', x) for x in code) + cbs[108 + 4 * nwords:]

    # --- sin: machine 0 (ninh 0): 1 inherited-block word at 0x11C, 9 state offsets at 0x120,
    # 9 state records (20 bytes) at 0x144, then event entries (8 bytes): state 0 x2, state 3 x3,
    # state 6 x1, then message entries. The loader (BSFileReadClass) walks these in order from the
    # counts; the stored offsets/pointers are only checked for -1/-2.
    REC, EVT = 0x144, 0x1F8
    rec3 = REC + 3 * 20
    assert sin[rec3 + 16] == 3 and sin[REC + 6 * 20 + 16] == 1
    assert struct.unpack_from('<IHBB', sin, EVT + 5 * 8)[1] == 77      # state 6's event 77 entry
    assert struct.unpack_from('<I', sin, EVT + 6 * 8 + 4)[0] == 0x10001  # first message entry
    s = sin
    struct.pack_into('<I', s, M0 + 4, len(code))
    struct.pack_into('<H', s, M0 + 12, 10)
    s[rec3 + 16] = 4
    evt = lambda code_off, ev: struct.pack('<IHBB', code_off, ev, 1, 3)      # flags as state 3's
    rec9 = struct.pack('<IIIhBBB3x', entry9, 0, 0, 0, 1, 0, 1)
    # insert from the back so earlier offsets stay valid
    s[EVT + 6 * 8:EVT + 6 * 8] = evt(on_back, BACK_EVENT)    # state 9's events (after state 6's)
    s[EVT + 5 * 8:EVT + 5 * 8] = evt(on_away, AWAY_EVENT)    # 4th event of state 3
    s[EVT:EVT] = rec9                                        # state 9 record
    s[REC:REC] = struct.pack('<I', 9 * 20)                   # state 9 offset
    return bytes(s), bytes(cbs)


# ------------------------------------------------------------------ EA C0FB .viv archives
def viv_read(d):
    assert d[:2] == b'\xc0\xfb'
    hs, cnt = struct.unpack('>HH', d[2:6]); p = 6; ents = []
    for _ in range(cnt):
        off = int.from_bytes(d[p:p + 3], 'big'); sz = int.from_bytes(d[p + 3:p + 6], 'big'); p += 6
        e = d.index(b'\0', p); ents.append([d[p:e], d[off:off + sz], off]); p = e + 1
    return hs, ents


def viv_write(hs, ents, align=64):
    head = bytearray(b'\xc0\xfb' + struct.pack('>HH', hs, len(ents)))
    for name, _, _ in ents: head += bytes(6) + name + b'\0'
    off = -(-len(head) // align) * align; out = bytearray(head) + bytes(off - len(head)); p = 6
    for name, data, _ in ents:
        assert off < 1 << 24 and len(data) < 1 << 24
        out[p:p + 6] = off.to_bytes(3, 'big') + len(data).to_bytes(3, 'big'); p += 6 + len(name) + 1
        out += data; off += len(data)
        pad = -off % align
        if name != ents[-1][0]: out += bytes(pad); off += pad
    return bytes(out)


# ------------------------------------------------------------------ menu screens (EA "Siren" .scr)
# Big-endian. Header: control count/offset, object count/offset. A control is {data, nSubs, subs,
# nEvents, events}; its data block doubles as its script variables. Scripts address the blocks of the
# other controls by their distance from their own, so the new control can sit at the end of the file.
EXIT_LABEL, EXIT_MESSAGE = b'EXIT TO DESKTOP', 0x7F01
EXIT_QUESTION = b'Are you sure?'            # at most 14 characters, like the box's own "Abort Mission?"
BOX_TITLE = 0x1150 - 0x74                   # the box's title text, as SET_TEXT wants it
QUIT_STRING, EXIT_STRING = 2, 10            # string objects: "Abort Mission?", and an empty, unused one
QUIT_X, EXIT_X = 222.0, 346.0               # CONTINUE is at x 37; QUIT was at 511 (640 wide, left-aligned)
C1, C2, C3, C5 = 0xbfc, 0xcd4, 0xd98, 0xed4  # data of: menu, CONTINUE, QUIT, the YES/NO box
SET_TEXT, SET_COLOR, PULSE, STOP_PULSE = 0x1972, 0x1993, 0x19c9, 0x1a02    # the file's own subroutines
SEL, PREV, PLAYERS = 0x74, 0x78, 0x80        # menu variables


class Siren:
    """Assembles Siren UI bytecode at a fixed file offset. Variables are addressed relative to a
    control pointer already on the stack; `base` is how many slots below the top that pointer is."""
    def __init__(self, org): self.org, self.b, self.labels, self.fix = org, bytearray(), {}, []
    def raw(self, *ops): self.b += bytes(ops); return self
    def push(self, v): self.b += b'\x10' + struct.pack('>I', v & 0xffffffff); return self
    def pick(self, n): return self.push(-n).raw(0x1a)
    def var(self, op, off, base): self.b += bytes([op]) + struct.pack('>Ih', off & 0xffffffff, -base); return self
    def load(self, off, base): return self.var(0x55, off, base)
    def store(self, off, base): return self.var(0x56, off, base)     # base counted with the value on top
    def lea(self, off, base): return self.var(0x57, off, base)
    def label(self, n): self.labels[n] = self.org + len(self.b); return self
    def jump(self, op, to): self.fix.append((len(self.b) + 1, to)); self.b += b'\x10' + bytes(4) + bytes([op]); return self
    def jz(self, to): return self.jump(0x3f, to)
    def jmp(self, to): return self.jump(0x40, to)
    def call(self, to, pops): self.b += b'\x43' + struct.pack('>I', to) + b'\x42' * pops; return self
    def native(self, msg, *args):            # send a message to the game
        self.raw(0x41).push(msg)
        for a in args: self.push(a)
        return self.push(len(args)).raw(0x0b, *[0x42] * (len(args) + 1))
    def color(self, item, c): return self.raw(0x41).push(c).push(c).push(c).push(0xc8).lea(item, 7).call(SET_COLOR, 6)
    def item(self, sub, item): return self.raw(0x41).lea(item, 3).call(sub, 2)
    def if_pressed(self, to): return self.pick(3).raw(0x11, 0, 0, 0, 0, 0x3a).jz(to)
    def done(self):
        for at, to in self.fix:
            to = self.labels.get(to, to); self.b[at:at + 4] = struct.pack('>i', to - (self.org + at + 5))
        return bytes(self.b)


RET, EQ, NE, GT, LT, LE = 0x44, 0x36, 0x37, 0x34, 0x35, 0x33


def u32s(*v): return struct.pack('>%dI' % len(v), *[x & 0xffffffff for x in v])


class Screen:
    """A .scr file being changed: edits in place, everything new at the end."""
    def __init__(self, d): self.b = bytearray(d)
    def put(self, off, b): self.b[off:off + len(b)] = b
    def add(self, b):
        self.b.extend(bytes(-len(self.b) % 4)); at = len(self.b); self.b.extend(b); return at
    def code(self, build):
        self.b.extend(bytes(-len(self.b) % 4)); a = Siren(len(self.b)); build(a); return self.add(a.done())


def patch_pause_screen(d):
    orig, s = d, Screen(d); put, add, code = s.put, s.add, s.code

    # --- the new control: a copy of QUIT (0xc4 bytes) with its own text buffer
    new = add(orig[C3:C3 + 0xc4]); rel = new - C1
    put(C3 + 8, struct.pack('>f', QUIT_X)); put(new + 8, struct.pack('>f', EXIT_X))
    label, size = EXIT_LABEL + b'\0', len(EXIT_LABEL) + 1
    OBJ = 0x16bc                                              # objects 8 and 9 are empty and unused
    put(OBJ + 8 * 12, u32s(1, size - 1, add(label))); put(OBJ + 9 * 12, u32s(1, size, add(bytes(size))))
    put(new + 0x74, u32s(OBJ + 9 * 12 - (new + 0x74)))
    put(OBJ + EXIT_STRING * 12, u32s(1, len(EXIT_QUESTION), add(EXIT_QUESTION + b'\0')))
    aux = add(u32s(0xffffffff, 0, new, 0, new)); put(new + 0x64, u32s(aux, aux + 12, aux + 4))
    sub = add(u32s(new + 0x70, 1, add(u32s(0x00070000, new + 0x74))))
    record = u32s(new, 1, add(u32s(sub)), 2, add(u32s(0x8000fffb, 0x1910, 0x8000fffc, 0x1950)))

    # --- menu script
    items = (C2 - C1, C3 - C1, rel)
    def init(a):                                              # 0x1aa5, plus the third label
        a.raw(*orig[0x1aa5:0x1af2]).raw(0x41).push(8).raw(0x6f).lea(rel, 4).call(SET_TEXT, 3)
        a.raw(*orig[0x1af2:0x1b00])
    def dim(a):                                               # 0x1c6e: color one item by index
        a.pick(7).push(2).raw(EQ).jz(0x1c6e).raw(0x41)
        for _ in range(4): a.pick(7)
        a.lea(rel, 7).call(SET_COLOR, 6).raw(RET)
    def refresh(a):                                           # 0x1cf2: clamp, then highlight
        a.load(SEL, 2).push(2).raw(GT).jz('lo').push(2).store(SEL, 3)
        a.label('lo').load(SEL, 2).push(0).raw(LT).jz('ok').push(0).store(SEL, 3)
        a.label('ok').load(SEL, 2).load(PREV, 3).raw(NE).jz('end')
        for i, it in enumerate(items):
            a.load(SEL, 2).push(i).raw(EQ).jz('off%d' % i)
            a.color(it, 0x7f).item(PULSE, it).jmp('next%d' % i)
            a.label('off%d' % i).color(it, 0x40).item(STOP_PULSE, it)
            a.label('next%d' % i)
        a.label('end').load(SEL, 2).store(PREV, 3).raw(RET)
    def layout(a):                                            # 0x2244: split screen places the items
        x, y = 8, 12
        a.raw(0x41).pick(3).call(0x2244, 2)
        a.load(PLAYERS, 2).push(2).raw(LE).jz('column')
        a.load(items[1] + y, 2).store(rel + y, 3).raw(RET)    # 2 players: same row
        a.label('column').load(items[1] + x, 2).store(rel + x, 3)
        a.load(items[1] + y, 2).load(items[1] + y, 3).raw(0x2a).load(items[0] + y, 3).raw(0x2b)
        a.store(rel + y, 3).raw(RET)                          # 3-4 players: one step below QUIT
    def question(a, string):                                  # the box's title
        return a.raw(0x41).push(string).raw(0x6f).lea(BOX_TITLE - C1, 4).call(SET_TEXT, 3)
    def select(a):                                            # 0x2159: as QUIT does, for the new item
        a.load(SEL, 2).push(2).raw(EQ).jz('quit').if_pressed('end'); question(a, EXIT_STRING)
        a.push(0).store(4, 3).native(0x212, 0).item(STOP_PULSE, rel).color(rel, 0x40)
        a.push(0).raw(0x41).var(0x59, 0, 4).raw(10).store(0, 3)                     # hide the menu
        a.raw(0x41).push(0).raw(0x41).pick(5).push(0x6c).raw(0x25, 0x46)            # leave it ...
        a.pick(4).push(0x6c).raw(0x25).push(1).raw(0x47, 0x42)                      # ... for the box
        a.label('end').raw(RET)
        question(a.label('quit'), QUIT_STRING).jmp(0x2159)
    def answer(a):                                            # 0x2d39: the box's YES / NO
        a.load(C1 + SEL - C5, 2).push(2).raw(EQ).jz(0x2d39)   # opened by QUIT: unchanged
        a.load(0x70, 2).push(0).raw(EQ).jz(0x2d39)            # NO: back to the menu, unchanged
        a.if_pressed('end').native(EXIT_MESSAGE).label('end').raw(RET)
    f_init, f_dim, f_refresh, f_layout, f_select, f_answer = map(code, (init, dim, refresh, layout, select, answer))

    put(0x1c20, b'\x10' + u32s(3)); put(0x1c4d, b'\x43' + u32s(f_dim))
    put(0x1b28, b'\x43' + u32s(f_layout))
    put(0x1cf2, Siren(0x1cf2).jmp(f_refresh).done())

    # --- tables: the menu's children and events, the box's select events, the control list
    put(0x188 + 4, u32s(4, add(orig[0x3c0:0x3d8] + u32s(0xffffffff, 16))))
    events = bytearray(orig[0x328:0x3a8]); swap = {0x1aa5: f_init, 0x2159: f_select}
    for o in range(4, len(events), 8):
        v = struct.unpack_from('>I', events, o)[0]; struct.pack_into('>I', events, o, swap.get(v, v))
    ev1 = add(u32s(0xc000ffff, 16) + bytes(events))
    for o in range(0x4d8, 0x4d8 + 14 * 8, 8):
        if struct.unpack_from('>I', s.b, o + 4)[0] == 0x2d39: put(o + 4, u32s(f_answer))
    controls = bytearray(orig[0x30:0x170]); controls[0x20:0x28] = u32s(17, ev1)
    put(0, u32s(17, add(bytes(controls) + record)))
    return bytes(s.b)


# ---- the Options screen
VIDEO_MESSAGE = 0x7F02
OPEN, UP, DOWN, LEFT, RIGHT, ACCEPT, CLOSE = range(7)         # its first argument (kit\\inject.txt)
VIDEO_ROWS = 10                                               # text objects: title, help, then label, value per row
GOLD, GRAY = (0x7f, 0x62, 0x1c, 0x6e), (0x5a, 0x5a, 0x5a, 0x6e)      # alpha also brightens: with 0xc8 both come out white


def patch_options_screen(d):
    orig, s = d, Screen(d); put, add, code = s.put, s.add, s.code
    C0, OBJ, SEL = 0x1308, 0x20e0, 0x74                       # root control data, object table, selection
    OLD_LEFT, OLD_RIGHT, OLD_BACK = 0x3ae5, 0x3b68, 0x3cda
    f32 = lambda *v: struct.pack('>%df' % len(v), *v)

    header = bytearray(orig[0x1eb8:0x1eb8 + 0x70])            # a plain control at 0, 0
    header[8:0x10] = f32(0, 0)
    def text(x, y, color=GRAY):                               # like the BROWSE / SELECT texts (same font)
        o = bytearray(orig[0x1d38:0x1d88]); o[0x10:0x14] = u32s(0)
        o[0x14:0x24] = f32(*color); o[0x34:0x3c] = f32(x, y); return bytes(o)
    def control(visible, kinds, objects):
        """Add a control whose one group holds `objects`; returns its data offset and table record."""
        h = bytearray(header); h[0:4] = u32s(visible)
        at = add(bytes(h) + u32s(1) + b''.join(objects)); o = at + 0x74; ents = b''
        for k, b in zip(kinds, objects): ents += u32s(k << 16, o); o += len(b)
        aux = add(u32s(0xffffffff, 0, at, 0, at)); put(at + 0x64, u32s(aux, aux + 12, aux + 4))
        sub = add(u32s(at + 0x70, len(kinds), add(ents)))
        return at, u32s(at, 1, add(u32s(sub)), 0, add(u32s(0, 0)))

    # --- the sign on the wall: the seventh entry. Object 3 of the table is empty and unused.
    sign, sign_rec = control(1, [7], [text(340, 34)])
    label = b'ADVANCED VIDEO\0'
    put(OBJ + 3 * 12, u32s(1, len(label) - 1, add(label)))
    put(sign + 0x74, u32s(OBJ + 3 * 12 - (sign + 0x74)))

    # --- the panel: the desk picture, darkened, and its texts. Every text has its own string record
    # with the characters right behind it; the module sets the record's pointer when the panel opens.
    back = bytearray(orig[0x1388:0x13f8]); back[4:8] = u32s(0x00030000)        # textured, and use the vertex colors
    for v in range(4): back[0x10 + 24 * v + 12:0x10 + 24 * v + 16] = bytes.fromhex('303030ff')
    texts = [text(60, 34, GOLD), text(60, 378)]
    for r in range(VIDEO_ROWS): texts += [text(60, 76 + 30 * r), text(370, 76 + 30 * r)]
    panel, panel_rec = control(0, [0] + [7] * len(texts), [bytes(back)] + texts)
    for i in range(len(texts)):
        words = (b'ADVANCED VIDEO', b'LEFT / RIGHT   CHANGE THE SETTING')[i] if i < 2 else b''
        o = panel + 0x74 + 0x70 + 0x50 * i; rec = add(u32s(1, 63, 0) + words.ljust(64, b'\0'))
        put(o, u32s(rec - o))
    latch = add(u32s(0))

    # --- script. Seen from the root control's pointer:
    P, S, L = panel - C0, sign - C0, latch - C0
    def send(a, what):                                        # 0x7F02(what, panel)
        return a.raw(0x41).push(VIDEO_MESSAGE).push(what).lea(P, 5).push(2).raw(0x0b, 0x42, 0x42, 0x42)
    def show(a, on):                                          # the panel, and the sign while it is closed
        for at, v in (P, on), (S, 1 - on): a.push(v).raw(0x41).var(0x59, at, 4).raw(10).store(at, 3)
        return a
    def button(what, old):                                    # goes to the panel while it is open
        def build(a):
            a.load(P, 2).jz(old or 'end').if_pressed('end'); send(a, what).push(1).store(4, 3)
            a.label('end').raw(RET)
        return build
    def accept(a):                                            # the other entries handle A themselves
        a.load(P, 2).jz('closed').if_pressed('end'); send(a, ACCEPT).raw(RET)
        a.label('closed').load(SEL, 2).push(6).raw(EQ).jz('end').if_pressed('end')
        show(send(a, OPEN), 1).native(0x212, 0x16).label('end').raw(RET)
    def back_button(a):
        a.load(P, 2).jz(OLD_BACK).if_pressed('end')
        show(send(a, CLOSE), 0).native(0x212, 2).label('end').raw(RET)
    def release(a):                                           # the stick may repeat (as 0x3beb)
        a.raw(0x41).push(0x268).pick(4).raw(0x07, 0x42).push(0).store(L, 3).raw(RET)
    f_release = code(release)
    def stick(a):                                             # vertical, as 0x3c06 does horizontal
        a.load(P, 2).jz('end').load(L, 2).jz('free').jmp('end')
        a.label('free').pick(3).push(0x41f00000).raw(0x3a).jz('up'); send(a, DOWN).jmp('hold')
        a.label('up').pick(3).push(0x41f00000).raw(0x29, 0x3b).jz('end'); send(a, UP)
        a.label('hold').push(1).store(L, 3)
        a.raw(0x41).push(0x268).push(f_release).push(250).pick(6).raw(0x06, 0x42).label('end').raw(RET)
    def highlight(a):                                         # 0x3947(on): light the selected entry
        a.load(SEL, 2).push(6).raw(EQ).jz('old').pick(3).jz('off')
        def color(c):
            a.raw(0x41)
            for x in c: a.push(x)
            a.lea(S + 0x74, 7).push(0).push(7).push(4).raw(0x0a, *[0x42] * 5).raw(RET)
        color(GOLD); a.label('off'); color(GRAY); a.label('old').load(SEL, 2).jmp(0x394e)
    left, right = code(button(LEFT, OLD_LEFT)), code(button(RIGHT, OLD_RIGHT))
    put(0x3c4b, b'\x43' + u32s(right)); put(0x3cb8, b'\x43' + u32s(left))    # the horizontal stick
    put(0x391b, b'\x10' + u32s(6)); put(0x392e, b'\x10' + u32s(6))           # entries 0..6
    put(0x3947, Siren(0x3947).jmp(code(highlight)).done())
    f_accept = code(accept)
    new = {4: left, 5: right, 6: code(back_button)}
    more = {2: code(button(UP, 0)), 3: code(button(DOWN, 0)), 0x11: code(stick), 0xe: f_accept, 7: f_accept}

    # --- tables: the root's children and events, the control list
    ents, events = add(u32s(0xffffffff, 23, 0xffffffff, 24)), b''
    subs = add(orig[0x3a0:0x3c4] + u32s(add(u32s(add(u32s(1)), 2, ents))))
    for o in range(0x3c4, 0x3c4 + 17 * 8, 8):
        k, v = struct.unpack_from('>II', orig, o)
        if k == 0x8000fffe: events += u32s(0xc000ffff, 23, 0xc000ffff, 24)
        events += u32s(k, new.get(k & 0xffff, v) if k >> 16 == 0x8000 else v)
    for k, v in more.items(): events += u32s(0x80000000 | k, v)
    controls = bytearray(orig[0x30:0x30 + 23 * 20])
    controls[4:20] = u32s(10, subs, len(events) // 8, add(events))
    put(0, u32s(25, add(bytes(controls) + sign_rec + panel_rec)))
    return bytes(s.b)


# ------------------------------------------------------------------ fixes to one archive member
class MemberFix:
    """`undo` holds the original bytes of the in-place edits, so reverting needs no copy of the file.
    `older` are the hashes earlier kit versions left; those are undone first (`undo` covers them too)."""
    def __init__(self, name, files, member, size, orig, done, build, undo, older=()):
        self.name, self.files, self.member, self.size = name, files, member, size
        self.orig, self.done, self.build, self.undo = orig, done, build, undo
        self.older = older

    def original(self, d):
        b = bytearray(d[:self.size])
        for off, x in self.undo: b[off:off + len(x) // 2] = bytes.fromhex(x)
        return bytes(b)

    def apply(self, viv, want):
        """viv with the member patched (want) or original; None if it is some other file."""
        hs, ents = viv_read(viv)
        e = next((e for e in ents if e[0] == self.member), None)
        if e is None: return None
        h, goal = sha(e[1]), self.done if want else self.orig
        if h == goal: return viv
        if h not in (self.orig, self.done, *self.older) or viv_write(hs, ents) != viv: return None
        if h != self.orig: e[1] = self.original(e[1])
        if want: e[1] = self.build(e[1]) if sha(e[1]) == self.orig else b''
        return viv_write(hs, ents) if sha(e[1]) == goal else None


PAUSE_FIX = MemberFix(
    'EXIT TO DESKTOP in the pause menu', r'DATA\*\*\level.viv', b'PauseScr.scr', 14719,
    '56bb72d5c8e21e4a61fc019b55e4e58d00fd5fd70e67eb98abef30ad0735e03e', '86666a8d7e1cac10e759973b1cf303586b5964a278d3749b72cc2186d628596e', patch_pause_screen, [(0x3, '1000000030'), (0x18f, '03000003c0'), (0x536, '2d39'), (0x53e, '2d39'), (0xda1, 'ff80'), (0x1723, '0000001848'), (0x172f, '000000184c'), (0x1738, '0000000000001850'), (0x1b2b, '2244'), (0x1c24, '02'), (0x1c50, '1c6e'), (0x1cf2, '5500000074ff')],
    older=('4b8e20e390792fc1bbd53bb1ec27280643859f7daca70b42296e6c9e6acad74d',))     # v0.3.0 to v0.3.7: asked "Abort Mission?"
OPTIONS_FIX = MemberFix(
    'ADVANCED VIDEO in the Options screen', r'DATA\SHELL\shell.viv', b'Options_Main.SCR', 15657,
    '6b64c6244d7b12503fc9a7e7f116d781f292173f5deab11da85c70761703d365', '9ac472caf60be5926d3d15a41b3dc64baa39c263715d2a9881ed3e3f0b7ace18', patch_options_screen, [(0x3, '1700000030'), (0x210b, '00000021a4'), (0x391f, '05'), (0x3932, '05'), (0x3947, '5500000074ff'), (0x3c4e, '3b68'), (0x3cbb, '3ae5')])


# ------------------------------------------------------------------ button pictures
# A .gsh holds one picture: pixels from 0x40, in the GameCube's CMPR format (8x8 tiles of four 4x4
# blocks; a block is two RGB565 colors and 2 bits per pixel, and color 3 is transparent when the
# first color is not the greater one).
PIXELS, BUTTON_SIZE = 0x40, 40
LETTERS = {  # strokes, as (x0, y0, x1, y1) around the middle of the button, y down; the B has its bows too
    'A': [(-6.5, 8, 0, -8), (0, -8, 6.5, 8), (-4, 3, 4, 3)],
    'B': [(-4.5, -8, -4.5, 8), (-4.5, -8, 1, -8), (-4.5, -.5, 1.5, -.5), (-4.5, 8, 1.5, 8)],
    'X': [(-6, -8, 6, 8), (-6, 8, 6, -8)],
    'Y': [(-6.5, -8, 0, 0), (6.5, -8, 0, 0), (0, 0, 0, 8)],
}
BOWS = {'B': [(1, -4.25, 3.75), (1.5, 3.75, 4.25)]}             # right halves of circles: x, y, radius
BUTTONS = {'A': (22, 136, 40), 'B': (200, 30, 36), 'X': (24, 92, 190), 'Y': (222, 160, 16)}


def to565(c): return (c[0] * 31 + 127) // 255 << 11 | (c[1] * 63 + 127) // 255 << 5 | (c[2] * 31 + 127) // 255
def from565(v):
    r, g, b = v >> 11, v >> 5 & 63, v & 31
    return r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2


def draw_button(letter):
    """40x40 pixels, None where transparent; 4x4 samples per pixel."""
    def white(x, y):
        for x0, y0, x1, y1 in LETTERS[letter]:
            dx, dy = x1 - x0, y1 - y0
            t = max(0, min(1, ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy)))
            if (x - x0 - t * dx) ** 2 + (y - y0 - t * dy) ** 2 <= 3.2: return True
        return any(x >= bx and (r - 1.8) ** 2 <= (x - bx) ** 2 + (y - by) ** 2 <= (r + 1.8) ** 2
                   for bx, by, r in BOWS.get(letter, ()))
    base, out = BUTTONS[letter], []
    for py in range(BUTTON_SIZE):
        for px in range(BUTTON_SIZE):
            total, n = [0, 0, 0], 0
            for s in range(16):
                x, y = px - 19.5 + (s % 4 - 1.5) / 4, py - 19.5 + (s // 4 - 1.5) / 4
                d = x * x + y * y
                if d > 19.6 * 19.6: continue
                if white(x, y): c = (255, 255, 255)
                elif d > 17.6 * 17.6: c = [v * 45 // 100 for v in base]                  # dark rim
                else: c = [min(255, int(v * (1.12 - y * 0.014))) for v in base]          # lit from above
                n += 1; total = [a + b for a, b in zip(total, c)]
            out.append(tuple(v // n for v in total) if n >= 8 else None)
    return out


def encode_block(px):
    solid = [p for p in px if p is not None]
    if not solid: return struct.pack('>HHI', 0, 1, 0xffffffff)
    clear, colors, best = len(solid) < 16, sorted({to565(p) for p in solid}), None
    if len(colors) == 1: colors = sorted((colors[0], colors[0] ^ 1))
    for i, lo in enumerate(colors):
        for hi in colors[i + 1:]:
            a, b = (lo, hi) if clear else (hi, lo)
            ca, cb = from565(a), from565(b)
            if clear: pal = [ca, cb, tuple((x + y) // 2 for x, y in zip(ca, cb))]
            else: pal = [ca, cb] + [tuple((x * k + y * (3 - k)) // 3 for x, y in zip(ca, cb)) for k in (2, 1)]
            err = bits = 0
            for p in px:
                e, k = (0, 3) if p is None else min((sum((x - y) ** 2 for x, y in zip(p, c)), k) for k, c in enumerate(pal))
                err += e; bits = bits << 2 | k
            if best is None or err < best[0]: best = err, struct.pack('>HHI', a, b, bits)
    return best[1]


def button_picture(letter):
    def build(d):
        assert struct.unpack_from('>HH', d, 0x34) == (BUTTON_SIZE, BUTTON_SIZE) and d[0x30] == 0x1e
        px, out = draw_button(letter), b''
        for ty in range(0, BUTTON_SIZE, 8):
            for tx in range(0, BUTTON_SIZE, 8):
                for by, bx in ((0, 0), (0, 4), (4, 0), (4, 4)):
                    out += encode_block([px[(ty + by + i // 4) * BUTTON_SIZE + tx + bx + i % 4] for i in range(16)])
        return d[:PIXELS] + out + d[PIXELS + len(out):]
    return build


def without_tint(d):
    """The same picture in grays."""
    assert d[0x30] == 0x1e
    w_, h_ = struct.unpack_from('>HH', d, 0x34); b = bytearray(d)
    for o in range(PIXELS, PIXELS + (-(-w_ // 8) * -(-h_ // 8)) * 32, 8):
        c0, c1, bits = struct.unpack_from('>HHI', b, o)
        gray = lambda v: to565([(54 * v[0] + 183 * v[1] + 19 * v[2]) >> 8] * 3)
        g0, g1 = gray(from565(c0)), gray(from565(c1))
        if c0 > c1 and g0 <= g1:                              # keep the block's kind: no transparent pixels
            if g0 == g1: g0, g1, bits = (g0, g0 - 1, 0) if g0 else (1, 0, 0x55555555)
            else: g0, g1, bits = g1, g0, bits ^ 0x55555555
        elif c0 <= c1 and g0 > g1:                            # ... or keep them (3 stays 3, 2 stays 2)
            swap = ~(bits >> 1) & 0x55555555; g0, g1, bits = g1, g0, bits ^ swap
        struct.pack_into('>HHI', b, o, g0, g1, bits)
    return bytes(b)


def card_messages(d):
    for old, new in ((b'the B Button', b'the X Button'), (b'press the B\0', b'press the X\0'), (b'\0B Button to delete', b'\0X Button to delete')):
        assert old in d; d = d.replace(old, new)
    return d


class PromptFix:
    """Whole members of the archives; `members` maps an original's SHA-256 to its name, the new SHA-256
    and how to make it. The sizes stay the same. Two originals (the A button of the levels and the one
    of shell.viv) become the same picture; SHELL_A says which one shell.viv gets back."""
    SHELL_A = '257e6cd8840ba6e82e9263c16f44c4d8d7be199ed9c7efe11dac38ee235b99b9'
    def __init__(self, name, files, members):
        self.name, self.files, self.members = name, files, members
        self.done = {m[1]: h for h, m in members.items() if h != self.SHELL_A}

    def apply(self, viv, want, backup, save=False):
        """As MemberFix.apply; also None when an original to put back is missing."""
        single = viv[:2] != b'\xc0\xfb'                        # DATA\chars.bum is also there by itself
        hs, ents = (0, [[b'chars.bum', viv, 0]]) if single else viv_read(viv)
        names = {m[0] for m in self.members.values()}; changed = False
        shell = any(e[0] == b'Options_Main.SCR' for e in ents)
        for e in ents:
            if e[0] not in names: continue
            h = sha(e[1]); m = self.members.get(h)
            if want and m:
                new = m[2](e[1])
                if sha(new) != m[1] or len(new) != len(e[1]): return None
                f = os.path.join(backup, h)
                if save and not os.path.exists(f): os.makedirs(backup, exist_ok=True); write(f, e[1])
            elif not want and h in self.done:
                old = self.SHELL_A if shell and e[0] == b'X_button.gsh' else self.done[h]
                f = os.path.join(backup, old)
                if not os.path.exists(f): return None
                new = open(f, 'rb').read()
                if sha(new) != old: return None
            elif m or h in self.done: continue
            else: return None
            e[1] = new; changed = True
        if not changed: return viv
        out = ents[0][1] if single else viv_write(hs, ents)
        return out if len(out) == len(viv) else None


PROMPT_FIX = PromptFix('Xbox button prompts', (r'DATA\*\*\level.viv', r'DATA\SHELL\shell.viv', r'DATA\chars.bum'), {
    '9be01c159cf0e34f0874bd9de7b1c5ac163d1871b7f89e9373e5f379b18926d1': (
        b'Cir_button.gsh', 'fd9804d6706d90555003a228323631dc4c8d0cd8cd15aae91bd4fd9c0484fb1a', button_picture('B')),
    'b8da0c2ff7493d93c032689dd0ce9b4431c8fb8fb6379eff61177e793c2cd5f3': (
        b'Tri_button.gsh', '374a49af2b9829816c1a777a551bdec4aacb335446df0a0a9798cce5934dfb09', button_picture('X')),
    '18e4ed8fcdf72c3f25d8c6da406363fd4ce67a35334391445673e0f396bdbc84': (
        b'Squ_button.gsh', '9691ae6aaad16af0a8c1fed94e5afd9a0bf07a0445e244b6a5ce5d6fc014979d', button_picture('Y')),
    '257e6cd8840ba6e82e9263c16f44c4d8d7be199ed9c7efe11dac38ee235b99b9': (
        b'X_button.gsh', 'beb06cf5f277c8d09c002d0682a10f5f6c9f33cb8824f4cfb05f4e6107f0174d', button_picture('A')),
    '422ea63d6c512acc12cfd20d4db5757a754e3d54f2d995d3f1f8ea7dea0a8de5': (
        b'X_button.gsh', 'beb06cf5f277c8d09c002d0682a10f5f6c9f33cb8824f4cfb05f4e6107f0174d', button_picture('A')),
    'e37fa0461de8468dd592fc9196a5a49b63fe476cb966addd842e408a2e4ca04a': (
        b'DPad_blank.gsh', '4dba55358891758e7a6357fffcd8ac12d3edea190a3e3fbbc357b4751275036a', without_tint),
    'e36b94298efe5cc36f5f6aee8da5d60ea7cb2e32dd50480dcd6795b93ec9511b': (
        b'DPad_UpHL.gsh', '32aabad462bddfd482c7b637b71f8619a180d7499d32b37aeaedf237b1faacaf', without_tint),
    '01aa4aabe93867efade2616d12b0135666c96e679ed43a1867f06098b1dfe711': (
        b'DPad_DownHL.gsh', 'f54f1e25f6912a3ee1afaf7bb9b036117777457a0058df4f61386b57849d2bec', without_tint),
    '5a8f8b0c565237d93471a16ef12eda0d380a58349a294b1c2ad90ee625656423': (
        b'DPad_LeftHL.gsh', '60272c4b6e7108ae0942bcda861f122c9064bf6d5c616b8a2274906674287579', without_tint),
    '9e4a35bfe01c941bd318b749312f6db02e686ac81279d0efc0788af226ca1733': (
        b'DPad_RightHL.gsh', '68907a1e23d146ea09dff9148b3a124d1f1c206e7298e416701c01322fbdcea3', without_tint),
    '71a4cc9261630569ea50271358f68165c8d58f2a5633d1d13541fa3cd40e7b8e': (
        b'DPad_Up.gsh', 'd36433d4479d41a671164ff66b513c6c5b860a733cbc7ba054cf208980f37386', without_tint),
    'c61e4abbee23da5b38700d8b877e24f6f1106c69b996d3f93cf5e266e0e6393f': (
        b'DPad_Down.gsh', '4f5e10ee5092b12bb022e27be3a788edce03d2040eb5d4c266569e5ddf0a7ee4', without_tint),
    '1a246af0aba70f84f0d89ba4050050d5dbaaa7dd7d79219c4568ee615c74f522': (
        b'DPad_Left.gsh', '016aa5994f35ae7b226c1e006de5a8d7d736056a227d8186ec0422cc712c9953', without_tint),
    'ae7863d13a5f7fe5e9840d52a9fb7c3f7d64797fe1f0f03d19157e3d1e886c90': (
        b'DPad_Right.gsh', '88d9acf8758bcdfc3d7239c6f6d2bcedeca961fda3fcdfa79da95c6557c20519', without_tint),
    'd87fb242e96fd390b10742cebecae9a153da7b4e2be19b3345327f4957b2ac2f': (
        b'chars.bum', 'c399f4dcdb8d153c5c1c5aef2192c9e86bce9bdc5a5a2e62b94be82287ab5ab4', card_messages),
})


# ------------------------------------------------------------------ the fixes
def fix_gerritt(viv):
    hs, ents = viv_read(viv)
    assert viv_write(hs, ents) == viv, 'level.viv layout not understood'
    byname = {e[0]: e for e in ents}
    sin, cbs = byname[b'Prisoner_Buddy.sin'], byname[b'Prisoner_Buddy.cbs']
    sin[1], cbs[1] = patch_prisoner_buddy(sin[1], cbs[1])
    return viv_write(hs, ents)


FIXES = [  # (name, file under files\, original SHA-256, patched SHA-256, function)
    ('Gerritt waits for the player (Operation Rapunzel)', r'DATA\2\2_3\level.viv',
     '04d79e60af5eea5bb01e2263839f5532e45c374eb7feb7fd22b3f0f4722e58f0',
     '833cfe0fad038314f60d7e6ebd9951d02b0a5e1974267c4db93c1da6cda26a5e', fix_gerritt),
]


def sha(b): return hashlib.sha256(b).hexdigest()


def write(path, data):
    tmp = path + '.tmp'
    with open(tmp, 'wb') as o: o.write(data)
    for wait in 0.5, 1, 2, None:                              # a virus scanner can hold the file for a moment
        try: return os.replace(tmp, path)
        except PermissionError:
            if wait is None: os.remove(tmp); raise
            time.sleep(wait)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if len(args) != 1: print(__doc__); return 2
    files = os.path.abspath(args[0]); backup = os.path.join(os.path.dirname(files), 'data-patch-backup')
    prompts = os.path.join(backup, 'prompts')
    revert, check = '--revert' in sys.argv, '--check' in sys.argv
    bad = 0
    for name, rel, orig, done, fn in FIXES:
        f = os.path.join(files, rel); b = os.path.join(backup, rel)
        raw = open(f, 'rb').read()
        data = PROMPT_FIX.apply(raw, False, prompts) or raw   # hashes are of the file without the other fixes
        data = PAUSE_FIX.apply(data, False) or data
        h = sha(data)
        if revert:
            if h == done and os.path.exists(b) and sha(open(b, 'rb').read()) == orig:
                shutil.copyfile(b, f); print('reverted:', name)
            else: print('not patched, left alone:', name)
            continue
        if h == done: print('already applied:', name); continue
        if h != orig: print('SKIPPED (not the original disc file):', name, rel); bad += 1; continue
        new = fn(data)
        if sha(new) != done: print('FAILED (unexpected result):', name); bad += 1; continue
        if check: print('would apply:', name); continue
        if not os.path.exists(b):
            os.makedirs(os.path.dirname(b), exist_ok=True); write(b, data)
        write(f, new)
        print('applied:', name)

    what = 'would change' if check else 'reverted in' if revert else 'applied to'
    for fix in PAUSE_FIX, OPTIONS_FIX, PROMPT_FIX:
        changed = same = 0
        many = fix is PROMPT_FIX; patterns = fix.files if many else (fix.files,)
        for f in sorted(f for p in patterns for f in glob.glob(os.path.join(glob.escape(files), p))):
            data = open(f, 'rb').read()
            new = fix.apply(data, not revert, prompts, not check) if many else fix.apply(data, not revert)
            if new is None: print('SKIPPED (not the original screen):', fix.name, os.path.relpath(f, files)); bad += 1
            elif new == data: same += 1
            else:
                if not check: write(f, new)
                changed += 1
        print('%s: %s %d files, %d already done' % (fix.name, what, changed, same))
    return 1 if bad else 0


if __name__ == '__main__':
    try: sys.exit(main())
    except OSError as e: print('FAILED:', e); sys.exit(3)     # setup tries again at the next start
