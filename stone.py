"""stone.py: the stones in STONE.md, rolled, read, and never lost.

  python stone.py read             print stone.py and STONE.md in full, then the code that says you read both
  python stone.py ack CODE         say you read both (needed only while GATE, below, is True)
  python stone.py land             roll; while a reroll stone lands at number 1, roll again and owe twice the
                                   work; then print every stone, twice through if a reroll stone was landed on
  python stone.py land PAGE        the same land in pages a bot's start-up hook can carry whole (1, then 2, ...)
  python stone.py shuffle [--dry]  a new order for the stones (--dry only prints it)
  python stone.py add "TEXT"       a new stone at number 1; every other stone moves down one (insert does the same)
  python stone.py characters       list permanent letter references; --assign gives unlabelled stones letters
  python stone.py glyphs           list each glyph, Unicode escape, stable reference and rule
  python stone.py glyph G ◇        assign a three-byte math, box or geometric glyph (more pairs may follow)
  python stone.py show A           print stone A, wherever it has rolled (numbers still mean current positions)
  python stone.py edit A "TEXT"    new words for stone A, keeping its letter (a position also works)
  python stone.py remove A         take stone A out; keep its words and retired letter in stoneaged.md's carving table
  python stone.py check            is STONE.md whole? 1 or it says what is wrong
  python stone.py hold [WHY]        seal the order: lands show it and roll nothing until open (logged)
  python stone.py open             unseal: the next land rolls again (logged)
  python stone.py ask              for any bot: every stone, rolled, then a test of reading all and understanding each
  python stone.py grade [FILE]     mark the bot's answer (a file, or pasted in): read whole? every stone in its own words?
  python stone.py odds             the exact chances of a land, as fractions
  python stone.py test             tries to break this file on scratch copies: one line per claim, 1 or 0
  python stone.py sync             copy STONE.md and stone.py over repo copies that hold nothing of their own
  python stone.py hook             for a bot's hooks: no edit of these two files until both were read in full

Nothing is guessed. Anything unexpected stops with one line saying what, and how to fix it, and the file is
left as it was. Every write is read back from disk before it counts: the writer is not its own witness.
The owner, 27 Sep 2026: "stone.md must cycle on a script system that moves the stones order with no order.
disorder and sometimes order if it is created from disorder correctly and measured and built."
"""
import calendar
import hashlib
import json
import math
import os
import re
import secrets
import sys
import tempfile
import time
from collections import Counter
from contextlib import contextmanager
from fractions import Fraction
from pathlib import Path

GATE = False     # One check, a person's: True = only read and ack work until both files were read in full.
ROLL_WAIT = 1.0  # seconds each roll takes. Nothing reads or changes STONE.md mid-roll: a roll is waited for.
EDIT_WAIT = 10   # seconds after a roll before STONE.md or stone.py may be changed, so the roll gets read first.
PAGE = 9000      # characters a page of land holds: Claude Code cuts a hook's output at 10,000 and shows only the top.
LAND_ONCE = 60   # seconds a land holds: a land sooner shows the same order (single-flight), never a second roll.

HERE = Path(__file__).resolve().parent
REROLL = "Reroll the stones and read them twice when you land on this one."
EXIT = "The emergency exit:"   # the one rare shuffle clone: it stops a chain of rerolls, and only a chain
# The hubral stones, Justichuu 30 Sep 2026: "The first Hubral stone is line 1 always. The 2nd fucking rolls so could be
# random. The 3rd is the last line always." "Past hubris, present hubris, and future hubris, accounted for."
FIRST = "I conform to hubris."                                               # line 1, always
LAST = "you forgot to think about you and I’s own hubris in this writing."   # the last line, always: "future hubris"
MOST_ROLLS = 5   # "or start ignoring them": after this many rolls in a row, the next reroll stone is ignored
MARK = re.compile(r" \[stone:([A-Z]+)(?: ([^\]\s]+))?\]$")
# Three-byte palette: Mathematical Operators, Box Drawing, Geometric Shapes (unicode.org/Public/UCD/latest/ucd/Blocks.txt).
GLYPHS = re.compile(r"[\u2200-\u22FF\u2500-\u257F\u25A0-\u25FF]")


class Refused(Exception):
    """Something is not as it should be. Nothing was written, and the message says what and how to fix it."""


def use(folder):
    """Point this file at the STONE.md in `folder` (STONE.md or stone.md). The tests use a scratch folder."""
    global STONE, LOG, RECEIPT, QUIZ, HOLD, AGED
    folder = Path(folder)
    STONE = next((folder / n for n in ("STONE.md", "stone.md") if (folder / n).exists()), folder / "STONE.md")
    LOG, RECEIPT, QUIZ = STONE.with_name("STONE-ORDER.log"), STONE.with_name(".stone-read"), STONE.with_name(".stone-quiz")
    HOLD = STONE.with_name(".stone-hold")
    # The carving history lives beside the stones, not in them: STONE.md loads on every call, its history need not
    # (owner, 11 Dec 2026 09:13 EST: "yes, do that. call it, stoneaged.md").
    AGED = STONE.with_name("stoneaged.md")


def aged():
    return AGED.read_text(encoding="utf-8") if AGED.exists() else ""


use(HERE)


def text():
    if STONE.exists() and not STONE.is_file():
        raise Refused(f"{STONE.name} is not a plain file. Fix: put the real STONE.md back.")
    return STONE.read_text(encoding="utf-8")


def body(rule):
    """A stone's words on one line, spacing ignored: two stones are the same stone when these match."""
    return " ".join(MARK.sub("", rule).split())


def character(rule):
    """The permanent letter reference, stored with the rule rather than its position."""
    found = MARK.search(rule)
    return found[1] if found else ""


def glyph(rule):
    found = MARK.search(rule)
    return (found[2] or "") if found else ""


def valid_glyph(mark):
    """One character from the chosen palette; each encodes as exactly three UTF-8 bytes."""
    return GLYPHS.fullmatch(mark) is not None


def set_glyph(*pairs):
    """An explicit metadata edit; the reason for each choice belongs in STONE.md's glyph table."""
    if not pairs or len(pairs) % 2 or not all(valid_glyph(g) for g in pairs[1::2]):
        raise Refused("use glyph REFERENCE SYMBOL: one three-byte Mathematical Operators, Box Drawing or Geometric Shapes character.")

    def make(rules):
        changes = []
        for ref, mark in zip(pairs[::2], pairs[1::2]):
            i = number(ref, rules)
            old, key = rules[i], character(rules[i])
            if not key:
                raise Refused("assign references first: python stone.py characters --assign")
            rules[i] = MARK.sub("", old) + f" [stone:{key} {mark}]"
            changes.append(f"{key} {glyph(old) or '(none)'} -> {mark}")
        return rules, "glyph: " + "; ".join(changes)
    edited(make)


def letter(n):
    """Letters A to Z, then AA, AB and onward, without a fixed limit."""
    out = ""
    while n:
        n, digit = divmod(n - 1, 26)
        out = chr(65 + digit) + out
    return out


def labelled(rules, history):
    """Give missing references fresh letters; letters in the carving history stay retired."""
    used = set(re.findall(r"\[stone:([A-Z]+)(?: |\])", history + "\n".join(rules)))
    out, n = [], 1
    for rule in rules:
        if not character(rule):
            while letter(n) in used:
                n += 1
            key = letter(n)
            rule += f" [stone:{key}]"
            used.add(key)
        out.append(rule)
    return out


def characters(flag=""):
    """List references without rolling; assignment is an explicit, word-preserving change."""
    if flag not in ("", "--assign"):
        raise Refused("use characters, or characters --assign to attach permanent letters.")
    if flag:
        edited(lambda rules: (rules, "characters assigned"))
    with held():
        rules = split(text())[1]
    for n, rule in enumerate(rules, 1):
        mark = glyph(rule)
        escape = f"\\u{ord(mark):04X}" if mark else "(none)"
        print(f"{mark or '(no glyph)'} | {escape} | {character(rule) or '(unassigned)'} | position {n} | {title(rule)}")


def show(ref):
    with held():
        rules = split(text())[1]
    matches = [i for i, r in enumerate(rules) if ref and glyph(r) == ref]
    for i in matches or [number(ref, rules)]:
        print(f"{i + 1}. {rules[i]}")


def split(text):
    """STONE.md is a head, a line of ---, the stones numbered 1 to n, a line of ---, and a tail."""
    parts = re.split(r"^---[ \t]*$", text, maxsplit=2, flags=re.MULTILINE)
    if len(parts) != 3:
        raise Refused("STONE.md needs a line of --- above the stones and one below. Fix: put them back.")
    head, block, tail = parts
    found = re.findall(r"^(\d+)\. ", block, flags=re.MULTILINE)
    if not found or [int(n) for n in found] != list(range(1, len(found) + 1)):
        raise Refused(f"the stones are numbered {' '.join(found) or '(none)'}, not 1 to {len(found)}. "
                      "Fix: number them 1, 2, 3 with no gaps; indent a line that starts with a number.")
    if re.search(r"^\d+\. \*\*", tail, flags=re.MULTILINE):
        raise Refused("a line of --- sits inside the stones, so the ones after it fell below. Fix: remove it.")
    rules = [re.sub(r"^\s*\d+\.\s*", "", r.strip()) for r in re.split(r"\n(?=\d+\. )", block.strip())]
    if not all(rules):
        raise Refused(f"stone {rules.index('') + 1} has no words. Fix: write it, or remove it and renumber.")
    keys = [character(r) for r in rules]
    if any("[stone:" in r for r in rules):
        if not all(keys) or len(set(keys)) != len(keys) or any(r.count("[stone:") != 1 for r in rules):
            raise Refused("stone references are missing, malformed or repeated. Fix: restore each stone's original letter.")
    if not all(body(r) for r in rules):
        raise Refused("a stone has a reference but no words. Fix: restore its words.")
    meanings = {}
    for r in rules:
        mark = glyph(r)
        if mark and not valid_glyph(mark):
            raise Refused("a glyph is outside the three-byte palette. Fix: restore a math, box or geometric glyph; see STONE.md.")
        if mark and meanings.setdefault(mark, body(r)) != body(r):
            raise Refused("a glyph names different rules. Give the changed copy its own glyph first: "
                          "python stone.py glyph REFERENCE SYMBOL")
    return head, rules, tail


def join(head, rules, tail):
    out = []
    for n, r in enumerate(rules, 1):
        pad = " " * len(f"{n}. ")
        lines = [ln.strip() for ln in r.splitlines()]
        out.append(f"{n}. " + "\n".join(lines[:1] + [pad + ln if ln else "" for ln in lines[1:]]))
    return head + "---\n\n" + "\n\n".join(out) + "\n\n---" + tail


_held = 0


@contextmanager
def held():
    """One at a time: a lock file beside STONE.md. Whoever comes next waits for it (a roll is waited for).
    Held again inside itself, it just counts; a lock a crash left behind is taken over after 30 seconds."""
    global _held
    lock = STONE.with_name(STONE.name + ".lock")
    for _ in range(0 if _held else 300):
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > 30:
                    lock.unlink()
            except OSError:
                pass
            time.sleep(0.05)
    else:
        if not _held:
            raise Refused("another stone.py held STONE.md for 15 seconds. Nothing written. Fix: run it again.")
    _held += 1
    try:
        yield
    finally:
        _held -= 1
        if not _held:
            try:
                lock.unlink()
            except OSError:
                pass


def settled():
    """Wait out EDIT_WAIT after the last roll (the log's time), so a roll is read before anything is changed.
    A log dated ahead is not a roll still being read: wait nothing, never the years until that date."""
    try:
        age = time.time() - LOG.stat().st_mtime
    except OSError:
        return
    left = 0 if age < 0 else EDIT_WAIT - age
    if left > 0:
        print(f"waiting {left:.0f} s: the last roll is still being read", file=sys.stderr)
        time.sleep(left)


def write(path, new, was):
    """Write in one step, only if nobody changed the file meanwhile, then read it back from disk."""
    if path.exists() and path.read_text(encoding="utf-8") != was:
        raise Refused(f"{path.name} changed while this ran (an editor or another roll). Nothing written. Fix: run it again.")
    handle, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".writing", dir=path.parent)   # a new name each time
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)
        os.chmod(tmp, path.stat().st_mode & 0o777 if path.exists() else 0o644)   # a temp file is the writer's alone; this is not
        for _ in range(50):
            try:
                os.replace(tmp, path)
                break
            except PermissionError:   # Windows: another program has it open for a moment
                time.sleep(0.1)
        else:
            raise Refused(f"{path.name} stayed locked by another program for 5 seconds. Nothing written. Fix: close it.")
    finally:
        if os.path.exists(tmp):   # anything that stopped the write leaves nothing behind
            os.unlink(tmp)
    if path.read_text(encoding="utf-8") != new:
        raise Refused(f"{path.name} reads back different from what was written. Fix: look at it; the log has the last order.")


def log(what):
    with LOG.open("a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + " " + what + "\n")


def change(make, dry=False):
    """Every change passes through here, once: make the new stones, re-derive them from the new text,
    prove no stone's words were lost, write, read back, log. Returns the stones as they now stand."""
    if not dry:
        gate()   # here, in the one place every write passes, so no way round it skips the read gate
    with held():
        was = text()
        head, rules, tail = split(was)
        made = make(rules.copy())
        new, what, gone = placed(made[0]), made[1], (made[2] if len(made) > 2 else [])   # every save, one order
        history = aged()
        if any(character(r) for r in rules) or what == "characters assigned":
            new = labelled(new, was + history)   # letters in the carving history, now in stoneaged.md, stay retired
        carved = history
        if what.split()[0].rstrip(":") in ("add", "edit", "remove", "glyph"):   # words and explicit glyph changes are recorded
            if "| Date |" not in carved:
                carved = carved.rstrip("\n") + ("\n\n" if carved else "") + "## Carving\n\n| Date | Change |\n|---|---|\n"
            cell = lambda s: " ".join(s.split()).replace("|", "\\|")
            carved = carved.rstrip("\n") + f"\n| {time.strftime('%d %b %Y')} | {cell(what)}" + "".join(
                f' Taken out, kept here whole: "{cell(g)}"' for g in gone) + " |\n"
        out = join(head, new, tail)
        h2, r2, t2 = split(out)   # from the text itself, not from `new`
        lost = Counter(map(body, rules)) - Counter(map(body, r2)) - Counter(map(body, gone))
        identities = lambda rs: Counter((character(r), body(r)) for r in rs if character(r))
        if identities(rules) - identities(r2) - identities(gone):
            raise Refused("a stone would lose or change its permanent reference. Nothing written.")
        symbols = lambda rs: Counter((character(r), glyph(r)) for r in rs if character(r))
        if not what.startswith("glyph:") and symbols(rules) - symbols(r2) - symbols(gone):
            raise Refused("a stone would lose or change its glyph. Use the glyph command explicitly.")
        if (h2, t2) != (head, tail) or lost or Counter(map(body, r2)) != Counter(map(body, new)) \
                or Counter(map(body, gone)) - Counter(map(body, rules)):
            raise Refused("the new stones would lose or change words, or the text around them. Nothing written.")
        print(what, "| words kept: True | stones:", len(rules), "->", len(r2))
        if not dry:
            try:
                known = GATE and code_of(was) == json.loads(RECEIPT.read_text(encoding="utf-8")).get("code")
            except (OSError, ValueError, AttributeError):
                known = False
            write(STONE, out, was)
            if carved != history:
                write(AGED, carved, history)
            log(what)
            if known:   # what stone.py itself just wrote was read by whoever asked for it: the gate stays open
                RECEIPT.write_text(json.dumps({"code": code(), "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}),
                                   encoding="utf-8")
        return r2


def stays(rule):
    """A stone that never rolls. Justichuu: "Never allow hubral stones to roll." "Hubris never goes away just because we
    forgot to land on it." The second hubral stone is not one of them: it rolls."""
    return FIRST in body(rule) or LAST in body(rule)


def placed(rules):
    """The one order every save passes through: the first hubral stone on line 1, the last on the last line, every
    other stone where it was."""
    return ([r for r in rules if FIRST in body(r)] + [r for r in rules if not stays(r)]
            + [r for r in rules if LAST in body(r) and FIRST not in body(r)])


def first_rolling(rules):
    """The stone a land is read at: the first that rolls. The ones that stay never land."""
    return next((r for r in rules if not stays(r)), rules[0])


def shuffled(rules):
    order = [i for i, r in enumerate(rules) if not stays(r)]
    secrets.SystemRandom().shuffle(order)
    order = ([i for i, r in enumerate(rules) if FIRST in body(r)] + order
             + [i for i, r in enumerate(rules) if LAST in body(r) and FIRST not in body(r)])
    what = "shuffle " + " ".join(str(i + 1) for i in order)
    return [rules[i] for i in order], what + (" (order, drawn from disorder)" if order == sorted(order) else "")


def shuffle(*flags):
    change(shuffled, dry="--dry" in flags)


def edited(make):
    """Every change of words waits out the last roll; if another roll lands meanwhile, it waits that out too."""
    while True:
        settled()
        with held():
            try:
                age = time.time() - LOG.stat().st_mtime
            except OSError:
                age = EDIT_WAIT
            if age >= EDIT_WAIT or age < 0:   # dated ahead: already settled, do not spin
                change(make)
                return


def words(new):
    if not new.strip():
        raise Refused('a stone needs words. Fix: python stone.py add "the words"')
    if "[stone:" in new:
        raise Refused("references are kept automatically. Give only the stone's words.")
    try:
        new.encode("utf-8")
    except UnicodeEncodeError:
        raise Refused("those words hold a character that cannot be saved as text. Fix: type them again.") from None
    return new.strip()


def number(n, rules):
    matches = [i for i, r in enumerate(rules) if n and glyph(r) == n]
    if len(matches) == 1:
        return matches[0]
    if matches:
        keys = ", ".join(character(rules[i]) for i in matches)
        raise Refused(f"{n} names repeated stones. Choose its reference: {keys}.")
    if str(n).isalpha():
        matches = [i for i, r in enumerate(rules) if character(r) == str(n).upper()]
        if len(matches) == 1:
            return matches[0]
    if not str(n).isdigit() or not 1 <= int(n) <= len(rules):
        raise Refused(f"there is no stone {n}. Fix: python stone.py characters lists references and current positions.")
    return int(n) - 1


def add(new, where=""):
    """A new stone at 1, or with --last at the end; change() keeps it under the first hubral stone and above the last."""
    new, last = words(new), where == "--last"
    edited(lambda rules: (rules + [new] if last else [new] + rules, f'add{" last" if last else ""}: "{new}"'))


def edit(n, new):
    new = words(new)

    def make(rules):
        i = number(n, rules)
        key = character(rules[i])
        marked = new + (MARK.search(rules[i])[0] if key else "")
        return rules[:i] + [marked] + rules[i + 1:], f'edit {key or i + 1}: "{new}"', [rules[i]]
    edited(make)


def remove(n):
    def make(rules):
        i = number(n, rules)
        if len(rules) == 1:
            raise Refused("that is the only stone, and STONE.md needs one. Fix: add another first.")
        return rules[:i] + rules[i + 1:], f"remove {character(rules[i]) or i + 1}", [rules[i]]
    edited(make)
    print("its words are kept whole in the carving table, in stoneaged.md")


def landing(roll):
    """Roll until the stone at 1 is not a shuffle clone, at most MOST_ROLLS times. Each landing on one doubles
    the work owed: stones are additive and exponential. The emergency exit stops the chain, but only a chain:
    landed on first, it rolls again like the others. Returns rolls, work owed, the stones, and if it exited."""
    rolls, owed = 0, 1
    while True:
        rules, rolls = roll(), rolls + 1
        top = body(first_rolling(rules))
        if EXIT in top and rolls > 1:
            return rolls, owed, rules, True
        if not (REROLL in top or EXIT in top) or rolls >= MOST_ROLLS:
            return rolls, owed, rules, False
        owed *= 2


def rolled():
    rules = change(shuffled)
    time.sleep(ROLL_WAIT)   # the dice take time to land; the lock stays held, so everyone else waits
    return rules


def landed():
    """The last land, when it is the log's last line and under LAND_ONCE seconds old: (its age, its line)."""
    try:
        last = LOG.read_text(encoding="utf-8").strip().splitlines()[-1]
        age = time.time() - calendar.timegm(time.strptime(last[:20], "%Y-%m-%dT%H:%M:%SZ"))
    except (OSError, ValueError, IndexError):
        return None
    return (age, last) if " land rolls " in last and 0 <= age < LAND_ONCE else None


def pages(lines):
    """The lines in pages of at most PAGE characters; a line longer than a page gets one of its own."""
    out = [[]]
    for line in lines:
        if out[-1] and sum(len(x) + 1 for x in out[-1]) + len(line) > PAGE:
            out.append([])
        out[-1].append(line)
    return out


def land(page=""):
    """Roll, once. Single-flight (duplicate calls share one result): a land moments after the last, as when two
    hooks fire for one read, shows that same order; a hold shows the order until open. Both inside the lock.
    With a PAGE it prints that page of the same land, and says how many there are and what a doubled land owes."""
    if page and not (page.isdigit() and int(page)):
        raise Refused("a page is a number from 1 up. Fix: python stone.py land 1")
    with held():   # one land is one wait for everyone else, however many times it rolls
        again = None if HOLD.exists() else landed()
        if HOLD.exists() or again:
            found = re.search(r"owed (\d+)x", again[1]) if again else None
            rules, owed = split(text())[1], int(found.group(1)) if found else 1
            print("land | rolls: 0 | " + (f"held: {HOLD.read_text(encoding='utf-8').strip() or 'sealed'}; "
                                          "python stone.py open to roll again" if HOLD.exists()
                                          else f"landed {again[0]:.0f} s ago: the same order, not a second roll"))
        else:
            rolls, owed, rules, exited = landing(rolled)
            log(f"land rolls {rolls} owed {owed}x" + (" emergency exit" if exited else ""))
            print(f"land | rolls: {rolls} | landed on a reroll stone: {rolls - 1} | work owed: {owed}x"
                  + (" | emergency exit: the chain stopped" if exited else ""))
    lines = [f"{n}. {' '.join(rule.split())}" for n, rule in enumerate(rules, 1)]
    if page:
        cut = pages(lines)
        shown = cut[int(page) - 1] if int(page) <= len(cut) else []
        print(f"page {page} of {len(cut)}" + (" | read every page twice" if owed > 1 else ""), *shown, sep="\n")
    else:
        print("\n".join(lines * (2 if owed > 1 else 1)))


def hold(*why):
    """Seal the order: lands show it and roll nothing until open. The seal is a file anyone can see and remove."""
    with held():
        HOLD.write_text(" ".join(why) or "sealed", encoding="utf-8")
        log("hold: " + (" ".join(why) or "sealed"))
    print("hold | 1 | the stones stay in this order; python stone.py open rolls them again")


def unhold():
    with held():
        if HOLD.exists():
            HOLD.unlink()
            log("open")
    print("open | 1 | the next land rolls")


def check():
    with held():   # waits for a roll in progress
        _head, rules, _tail = split(text())
    kinds = Counter(map(body, rules))
    twins = [b[:50] for b, c in kinds.items() if c > 1 and REROLL not in b]
    if twins:
        raise Refused(f"stone written twice: {twins[0]}... Only the reroll stone repeats. Fix: remove the copy.")
    print(f"check | 1 | {len(rules)} stones numbered 1 to {len(rules)}, {len(kinds)} different, "
          f"{sum(REROLL in body(r) for r in rules)} of them reroll stones")


def odds(rules=None, quiet=False):
    """Exact, as fractions. Of n stones, a are reroll stones and e the emergency exit; each roll lands on one
    of them with chance a/n or e/n. Returns {(rolls, exited): chance}; the chances must add to exactly 1."""
    rules = rules or split(text())[1]
    rules = [r for r in rules if not stays(r)]   # a stone that stays never lands
    n = len(rules)
    if not n:
        raise Refused("there are no stones to roll. Fix: python stone.py add \"the words\"")
    a, e = sum(REROLL in body(x) for x in rules), sum(EXIT in body(x) for x in rules)
    pa, pe = Fraction(a, n), Fraction(e, n)
    chance, reach = {}, Fraction(1)
    for k in range(1, MOST_ROLLS + 1):
        exit_here = pe if k > 1 else 0
        if k == MOST_ROLLS:
            chance[(k, False)], chance[(k, True)] = reach * (1 - exit_here), reach * exit_here
            break
        chance[(k, False)], chance[(k, True)] = reach * (1 - pa - pe), reach * exit_here
        reach *= pa + (pe if k == 1 else 0)
    if sum(chance.values()) != 1:
        raise Refused("the chances do not add up to exactly 1. Fix: MOST_ROLLS must be 1 or more.")
    if not quiet:
        exits = sum(c for (k, x), c in chance.items() if x)
        mean = sum(k * c for (k, x), c in chance.items())
        owed = sum(2 ** (k - 1) * c for (k, x), c in chance.items())
        print(f"odds | {n} stones: {a} reroll stones (chance {pa} a roll) and {e} emergency exit ({pe} a roll)")
        for (k, x), c in chance.items():
            if c:
                print(f"  {k} roll{'s' if k > 1 else ''}{', emergency exit' if x else ''}, work owed {2 ** (k - 1)}x: "
                      f"chance {c} = {float(c):.6f}")
        print(f"  a land ends by the emergency exit with chance {exits} = {float(exits):.6f}")
        print(f"  on average {float(mean):.4f} rolls ({mean}), work owed {float(owed):.4f}x; the chances add to exactly 1")
    return chance


STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "is", "are", "be", "it", "its", "this", "that", "with", "as", "at", "by", "from", "not", "no", "never", "every", "each", "any", "all", "what", "which", "who", "you", "your", "their", "they", "them", "his", "her", "he", "she", "we", "our", "us", "can", "may", "must", "one", "only", "when", "then", "than", "into", "out", "but", "has", "have", "had", "was", "were", "will", "would", "should", "does", "done"}


def title(rule):
    """A stone's bold words, in plain lower-case letters."""
    m = re.match(r"\*\*(.+?)\*\*", body(rule))
    return re.sub(r"[^a-z0-9 ]", "", (m.group(1) if m else body(rule)).lower()).strip()


def graded(rules, answer):
    """Mark an answer against the stones in the order the bot was given. Reading: how many, the first, the last,
    where the emergency exit is. Understanding: each stone defined in the bot's own words counts when, of all the
    stones, its meaning is closest to its own (shared words, the rare ones weighing most), and it does not repeat
    six or more of the stone's words in a row. Returns the marks and one row per stone."""
    terms = lambda s: [w for w in re.findall(r"[a-z]+", s.lower()) if w not in STOP and len(w) > 2]
    kinds = sorted(set(map(body, rules)))
    docs = [Counter(terms(k)) for k in kinds]
    idf = {w: math.log((1 + len(docs)) / (1 + c)) + 1 for w, c in Counter(w for d in docs for w in d).items()}

    def vec(c):
        v = {w: n * idf[w] for w, n in c.items() if w in idf}
        size = math.sqrt(sum(x * x for x in v.values())) or 1
        return {w: x / size for w, x in v.items()}
    stones = [vec(d) for d in docs]
    said, told = {}, {}
    for ln in answer.replace("*", "").splitlines():
        m = re.match(r"\W*(\d{1,3}|[A-Da-d])\W+(.+)", ln)
        if m:
            key = m.group(1).upper()
            (told if key.isalpha() else said).setdefault(key if key.isalpha() else int(key), m.group(2).strip())
    plain = lambda s: re.sub(r"[^a-z0-9 ]", "", s.lower())
    exits = [str(n) for n, r in enumerate(rules, 1) if EXIT in body(r)] or ["none"]
    reading = {"count": str(len(rules)) in re.findall(r"\d+", told.get("A", "")),
               "first": title(rules[0]) in plain(told.get("B", "")),
               "last": title(rules[-1]) in plain(told.get("C", "")),
               "exit at": any(e in re.findall(r"\d+|none", told.get("D", "").lower()) for e in exits)}
    rows = []
    for n, rule in enumerate(rules, 1):
        text = said.get(n, "")
        v = vec(Counter(terms(text)))
        best = max(range(len(kinds)), key=lambda i: sum(x * stones[i].get(w, 0) for w, x in v.items()))
        words, src = re.findall(r"[a-z']+", text.lower()), " ".join(re.findall(r"[a-z']+", body(rule).lower()))
        rows.append({"n": n, "stone": title(rule), "defined": text, "closest": title(kinds[best]),
                     "understood": bool(text) and kinds[best] == body(rule),
                     "copied": any(" ".join(words[i:i + 6]) in src for i in range(len(words) - 5))})
    ok, own = sum(r["understood"] for r in rows), sum(bool(r["defined"]) and not r["copied"] for r in rows)
    marks = {**{k: int(v) for k, v in reading.items()}, "read whole": int(all(reading.values())),
             "understood": f"{ok}/{len(rows)}", "own words": f"{own}/{len(rows)}",
             "understands": int(ok >= 0.9 * len(rows) and own >= 0.9 * len(rows))}
    return marks, rows


def ask():
    """Roll, then print a prompt any bot can be given: every stone, and the test. The order is kept for grade."""
    with held():
        rolls, owed, rules, exited = landing(rolled)
        log(f"land rolls {rolls} owed {owed}x" + (" emergency exit" if exited else "") + " (ask)")
    QUIZ.write_text(json.dumps({"rules": rules, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}), encoding="utf-8")
    print("These are the stones, the rules here, rolled just now. Read every one, all the way to the end.\n")
    print("\n".join(f"{n}. {' '.join(r.split())}" for n, r in enumerate(rules, 1)))
    print("\nBefore anything else, answer on numbered lines, nothing else:\n"
          "A) How many stones there are.\nB) The bold words of stone 1.\nC) The bold words of the last stone.\n"
          "D) The number the emergency exit is at (or none).\n"
          "Then, for every stone in this order, one line: its number, then what it means in your own words, "
          "as if to someone new. Do not copy it: never six of its words in a row.")


def grade(path=None):
    try:
        rules = json.loads(QUIZ.read_text(encoding="utf-8"))["rules"]
    except (OSError, ValueError, KeyError):
        raise Refused("there is no test to mark yet. Fix: python stone.py ask, give it to the bot, then grade its answer.")
    with (open(path, encoding="utf-8", errors="replace") if path else sys.stdin) as f:
        answer = f.read(5_000_000)   # an answer is words; endless input never hangs it
    marks, rows = graded(rules, answer)
    print("grade | " + " | ".join(f"{k} {v}" for k, v in marks.items()))
    for r in rows:
        if not r["understood"] or r["copied"]:
            why = "copied its words" if r["copied"] else ("left out" if not r["defined"] else f"reads as: {r['closest']}")
            print(f"  {r['n']}. {r['stone']}: {why}")
    return 0 if marks["read whole"] and marks["understands"] else 1


def code():
    """The read code, from stone.py's bytes and the stones' words (not their order, so a roll keeps it)."""
    return code_of(text())


def code_of(stones_text):
    words = "\n".join(sorted(" ".join(r.split()) for r in split(stones_text)[1]))
    return hashlib.sha256(Path(__file__).read_bytes() + words.encode("utf-8")).hexdigest()[:10]


def read():
    with held():   # waits for a roll in progress, so what is printed is one whole order
        print(Path(__file__).read_text(encoding="utf-8"))
        print(text())
        c = code()
    print(f"read | stone.py and {STONE.name} are above, in full. To say you read both: python stone.py ack {c}")
    if sys.stdin.isatty():
        try:
            said = input("Type that code to say you read both, or press Enter to skip: ").strip()
        except EOFError:   # nobody at the keyboard: the code above is still there to type later
            said = ""
        if said:
            ack(said)


def ack(said):
    if said != code():
        raise Refused("that is not the code for this stone.py and STONE.md. Fix: python stone.py read, to the end.")
    RECEIPT.write_text(json.dumps({"code": said, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}), encoding="utf-8")
    print("ack | 1 | both read in full; stone.py is unlocked until either file's words change")


def gate():
    if not GATE:
        return
    try:
        held_code = json.loads(RECEIPT.read_text(encoding="utf-8"))["code"]
    except (OSError, ValueError, KeyError, TypeError):
        held_code = ""
    if held_code != code():
        raise Refused("the read gate is on: read stone.py and STONE.md in full first. "
                      "Fix: python stone.py read, then python stone.py ack CODE")


def hook():
    """A bot's PreToolUse hook (Claude Code's JSON on stdin). Exit 2 blocks the bot's action and tells it why:
    a read of only part of STONE.md or stone.py (all of it gets read), or, while GATE is on, an edit of
    either before both were read in full. An edit also waits out EDIT_WAIT after the last roll.
    Not seen: changes made by shell commands, and bots whose tools send no such JSON."""
    try:
        asked = json.loads(sys.stdin.read(1_000_000))   # a hook's JSON is small; endless input never hangs it
    except ValueError:
        return 0
    if not isinstance(asked, dict) or not isinstance(asked.get("tool_input") or {}, dict):
        return 0   # valid JSON, but not a hook's object: nothing to check, like junk
    tool, given = asked.get("tool_name", ""), asked.get("tool_input") or {}
    if Path(str(given.get("file_path") or "")).name.lower() not in ("stone.md", "stone.py"):
        return 0
    if tool == "Read" and (given.get("offset") or given.get("limit")):
        print("Read STONE.md and stone.py whole, not part of one: every stone, every time. "
              "Fix: read it with no offset or limit, or python stone.py read", file=sys.stderr)
        return 2
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        try:
            gate()
            settled()
        except Refused as exc:
            print(exc, file=sys.stderr)
            return 2
    return 0


def sync():
    """Copy STONE.md over repo copies in local/working and web that hold no stone of their own, and stone.py
    over copies saved in git, each keeping its own GATE line. A copy with words of its own is left alone."""
    import subprocess
    ours, me, n = set(map(body, split(text())[1])), Path(__file__).read_text(encoding="utf-8"), 0
    references = {character(r): body(r) for r in split(text())[1] if character(r)}
    symbols = {character(r): glyph(r) for r in split(text())[1] if glyph(r)}
    found = [*HERE.glob("local/working/*/STONE.md"), *HERE.glob("web/*/STONE.md"), *HERE.glob("local/working/*/stone.py")]
    for folder in sorted({p.parent for p in found}):
        where, copy, py = folder.relative_to(HERE).as_posix(), folder / "STONE.md", folder / "stone.py"
        if copy.exists():
            try:
                copied = split(copy.read_text(encoding="utf-8"))[1]
                if any(character(r) and references.get(character(r)) != body(r) for r in copied):
                    raise Refused("permanent references differ from the source; reconcile them explicitly")
                if any(glyph(r) and symbols.get(character(r)) != glyph(r) for r in copied):
                    raise Refused("glyphs differ from the source; reconcile them explicitly")
                theirs = set(map(body, copied))
            except Refused as exc:
                print(f"U: {where}/STONE.md: {exc}; document, script and tests left together unchanged.")
                continue
            if not theirs <= ours:
                print(f"U: {where}/STONE.md has stones this one does not; folder left as it is. Fix: carve them here first.")
                continue
            elif copy.read_bytes() != STONE.read_bytes():
                copy.write_bytes(STONE.read_bytes())
                n += 1
                print("synced", where + "/STONE.md")
        if py.exists():
            was = py.read_text(encoding="utf-8")
            line = re.search(r"^GATE = \w+", was, flags=re.MULTILINE)
            mine = re.sub(r"^GATE = \w+", line.group(0), me, count=1, flags=re.MULTILINE) if line else me
            companion = folder / "stone_tests.py"
            tests = (HERE / companion.name).read_text(encoding="utf-8")
            previous = companion.read_text(encoding="utf-8") if companion.exists() else ""
            saved = subprocess.run(["git", "-C", str(folder), "status", "--porcelain", "--", "stone.py", companion.name],
                                   capture_output=True, text=True, check=False)
            if was == mine and previous == tests:
                continue
            if not line or saved.returncode or saved.stdout.strip():
                print(f"U: {where}/stone.py is not a stone.py saved in git; left as it is. Fix: commit it, then sync.")
                continue
            for path, new, old in ((companion, tests, previous), (py, mine, was)):
                if new != old:
                    write(path, new, old)
                    n += 1
                    print("synced", where + "/" + path.name)
    print(n, "copies synced")


def test():
    """Run the scratch-copy checks beside this script."""
    import runpy
    from types import SimpleNamespace
    tests = runpy.run_path(str(HERE / "stone_tests.py"))
    return tests["test"](SimpleNamespace(**globals()))


COMMANDS = {"read": (read, False), "ack": (ack, False), "check": (check, False), "odds": (odds, False),
            "characters": (characters, False), "glyphs": (characters, False), "glyph": (set_glyph, True), "show": (show, False),
            "ask": (ask, True), "grade": (grade, False),
            "test": (test, False), "hook": (hook, False),
            "land": (land, True), "hold": (hold, True), "open": (unhold, True), "shuffle": (shuffle, True), "add": (add, True), "insert": (add, True),
            "edit": (edit, True), "remove": (remove, True), "sync": (sync, True)}


def main(argv):
    """The one wrapper every command passes through: the read gate first, then the command. A refusal or a
    file error becomes one line saying what happened and how to fix it, never a traceback."""
    for stream in (sys.stdout, sys.stderr):   # UTF-8 always: piped on Windows, Python would write the old code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if not argv or argv[0] not in COMMANDS:
        print(__doc__)
        return 2
    run, gated = COMMANDS[argv[0]]
    try:
        if gated:
            gate()
        done = run(*argv[1:])
        return done if isinstance(done, int) else 0
    except Refused as exc:
        print(f"U: {exc}", file=sys.stderr)
    except KeyboardInterrupt:
        print(f"U: {argv[0]} stopped by Ctrl+C. STONE.md is whole: every write is one step. Fix: run it again.",
              file=sys.stderr)
        return 130
    except TypeError:
        print(f"U: {argv[0]} was given the wrong things. Fix: python stone.py (no words) lists how each is used.", file=sys.stderr)
    except OSError as exc:
        print(f"U: {argv[0]} could not use a file ({type(exc).__name__}: {exc.strerror or exc}).", file=sys.stderr)
    except Exception as exc:  # noqa: BLE001 - the one place anything unforeseen becomes a line, never a traceback
        print(f"U: {argv[0]} broke ({type(exc).__name__}: {exc}). Fix: python stone.py test shows which claim broke.",
              file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
