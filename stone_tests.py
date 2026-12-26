"""Scratch-copy regression checks for stone.py, run by python stone.py test."""
import json
import math
import os
import re
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path


def old_words(body):
    """What of a stone the carving table keeps whole: a rule's bold sentence, or a stone of quoted words entire (21 Oct:
    a quoted stone rolled to number 2 and the test, reading only bold text, broke)."""
    return body.split("**")[1] if "**" in body else body


def test(stone):
    """Try to break this file: statistics in memory, and every file claim on scratch copies in a temp folder."""
    import subprocess
    good, me, results = stone.text(), Path(stone.__file__).read_text(encoding="utf-8"), []
    head, rules, tail = stone.split(good)

    def claim(words, ok):
        results.append(bool(ok))
        print(f"test | {int(bool(ok))} | {words}")

    live_glyphs = [stone.glyph(r) for r in rules]
    claim("every live stone glyph is one three-byte character and round-trips through its Unicode escape",
          all(len(g) == 1 and len(g.encode("utf-8")) == 3 and stone.valid_glyph(g)
              and json.loads('"\\u' + f"{ord(g):04X}" + '"') == g for g in live_glyphs))
    allowed = "∀⋿─╿■◿◇∲"
    excluded = ("=", "¿", "𝐀", "𝟙", "�", "↻", "ℹ", "█", "⚒", "✳", "◇\ufe0f", "\ud800")
    claim("palette accepts all three block edges and refuses other blocks, byte widths and character sequences",
          all(stone.valid_glyph(g) for g in allowed) and not any(stone.valid_glyph(g) for g in excluded))
    # Keep the original legacy-file tests; references have their own cases below.
    rules = [stone.MARK.sub("", r) for r in rules]
    good = stone.join(head, rules, tail)

    whole = all(Counter(map(stone.body, r)) == Counter(map(stone.body, rules)) and (h, t) == (head, tail)
                for h, r, t in (stone.split(stone.join(head, stone.shuffled(rules)[0], tail)) for _ in range(2000)))
    claim("2000 shuffles keep every stone's words, and the text above and below them", whole)
    kinds, tries = Counter(map(stone.body, rules)), 200 * len(rules)
    tops = Counter(stone.body(stone.first_rolling(stone.shuffled(rules)[0])) for _ in range(tries))
    moving = Counter(stone.body(r) for r in rules if not stone.stays(r))
    m = sum(moving.values())
    worst = max(abs(tops[b] - tries * c / m) / math.sqrt(tries * c / m * (1 - c / m))
                for b, c in moving.items() if c < m) if len(moving) > 1 else 0
    claim(f"{tries} shuffles: each stone lands at 1 as often as its copies say ({worst:.1f} standard errors at worst; 4 fails)", worst < 4)
    sims = [stone.landing(lambda: stone.shuffled(rules)[0]) for _ in range(40000)]
    claim("40000 lands stop within 5 rolls; one that stopped sooner stopped on a plain stone, or on the "
          "emergency exit after the first roll, never on the first",
          all(1 <= k <= stone.MOST_ROLLS and (k == stone.MOST_ROLLS or (stone.EXIT in stone.body(stone.first_rolling(r)) and k > 1 and x)
                                        or not (stone.REROLL in stone.body(stone.first_rolling(r)) or stone.EXIT in stone.body(stone.first_rolling(r))))
              for k, _, r, x in sims))
    chance = stone.odds(rules, quiet=True)
    mean = sum(k * c for (k, x), c in chance.items())
    spread = math.sqrt(float(sum(k * k * c for (k, x), c in chance.items()) - mean * mean) / len(sims))
    got = sum(s[0] for s in sims) / len(sims)
    rare = float(sum(c for (k, x), c in chance.items() if x))
    seen = sum(s[3] for s in sims) / len(sims)
    claim(f"the exact odds add to 1; 40000 lands average {got:.4f} rolls against the exact {float(mean):.4f}, and "
          f"end by the emergency exit {seen:.4%} of the time against the exact {rare:.4%}",
          sum(chance.values()) == 1 and abs(got - float(mean)) <= 4 * spread + 1e-12
          and abs(seen - rare) <= 4 * math.sqrt(rare * (1 - rare) / len(sims)) + 1e-12)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "stone_tests.py").write_bytes(Path(__file__).read_bytes())

        def put(content):
            (tmp / "STONE.md").write_bytes(content.encode("utf-8"))
            for leftover in (tmp / ".stone-read", tmp / "STONE-ORDER.log", tmp / ".stone-hold", tmp / "stoneaged.md"):
                if leftover.exists():
                    leftover.unlink()

        # The stones and their carving history, which lives in stoneaged.md beside STONE.md since 11 Dec 2026.
        record = lambda: "".join((tmp / n).read_text(encoding="utf-8") for n in ("STONE.md", "stoneaged.md") if (tmp / n).exists())

        def cli(*args, gate=False, stdin="", fresh=True, waits=(0.02, 0), once=60):
            if fresh:
                mine = re.sub(r"^GATE = \w+", f"GATE = {gate}", me, count=1, flags=re.MULTILINE)
                mine = re.sub(r"^LAND_ONCE = [\d.]+", f"LAND_ONCE = {once}", mine, count=1, flags=re.MULTILINE)
                mine = re.sub(r"^ROLL_WAIT = [\d.]+", f"ROLL_WAIT = {waits[0]}", mine, count=1, flags=re.MULTILINE)
                mine = re.sub(r"^EDIT_WAIT = [\d.]+", f"EDIT_WAIT = {waits[1]}", mine, count=1, flags=re.MULTILINE)
                (tmp / "stone.py").write_text(mine, encoding="utf-8", newline="\n")
            done = subprocess.run([sys.executable, str(tmp / "stone.py"), *args], input=stdin, capture_output=True,
                                  text=True, encoding="utf-8", errors="replace", timeout=120, check=False)
            return done.returncode, done.stdout + done.stderr

        def now():
            return stone.split((tmp / "STONE.md").read_text(encoding="utf-8"))[1]

        put(good)
        code_, _ = cli("characters", "--assign")
        marked = (tmp / "STONE.md").read_text(encoding="utf-8")
        mapping = lambda rs: {stone.character(r): stone.body(r) for r in rs}
        assigned = mapping(now())
        ok = code_ == 0 and len(assigned) == len(rules) and "" not in assigned
        ok &= Counter(assigned.values()) == kinds
        for _ in range(5):
            ok &= cli("shuffle")[0] == 0 and mapping(now()) == assigned
        claim("every stone, including each reroll copy, keeps its distinct letter through shuffles and reloads", ok)
        claim("read receipts survive a shuffle but change when references change",
              stone.code_of(marked) == stone.code_of((tmp / "STONE.md").read_text(encoding="utf-8"))
              and stone.code_of(marked) != stone.code_of(marked.replace("[stone:A]", "[stone:ZZ]", 1)))
        before = (tmp / "STONE.md").read_bytes()
        listed = cli("characters")
        key = next(k for k, r in assigned.items() if not stone.stays(r))
        shown = cli("show", key.lower())
        ok = listed[0] == shown[0] == 0 and f"[stone:{key}]" in shown[1]
        ok &= (tmp / "STONE.md").read_bytes() == before
        cli("characters", "--assign")
        ok &= (tmp / "STONE.md").read_bytes() == before
        ok &= f"[stone:{key}]" in cli("land")[1] and f"[stone:{key}]" in cli("ask")[1]
        claim("lookup reads without rolling; assignment is repeatable; show, land and ask display references", ok)
        ok = cli("edit", key, "Changed through the permanent reference.")[0] == 0
        changed = mapping(now())
        ok &= changed[key] == "Changed through the permanent reference."
        ok &= {k: v for k, v in changed.items() if k != key} == {k: v for k, v in assigned.items() if k != key}
        i = next(i for i, r in enumerate(now(), 1) if stone.character(r) == key)
        ok &= cli("edit", str(i), "Changed through its current position.")[0] == 0
        ok &= mapping(now())[key] == "Changed through its current position."
        claim("editing by letter or position changes only the requested stone and keeps its reference", ok)
        put(marked)
        last = stone.character(now()[-1])
        ok = cli("remove", last)[0] == 0 and last not in mapping(now())
        ok &= f"[stone:{last}]" in record() and f"[stone:{last}]" not in "".join(now())
        ok &= cli("add", "A new stone after retiring the highest reference.")[0] == 0
        added = set(mapping(now())) - set(assigned)
        ok &= len(added) == 1 and last not in mapping(now())
        claim("removing the highest letter archives it; adding never reuses the retired reference", ok)
        ref = f"[stone:{key}]"
        other = next(k for k in assigned if k != key)
        broken_refs = [marked.replace(ref, f"[stone:{other}]", 1), marked.replace(" " + ref, "", 1),
                       marked.replace(ref, "[stone:?]", 1)]
        ok = True
        for broken in broken_refs:
            put(broken)
            for command in (("check",), ("shuffle",), ("characters", "--assign")):
                ok &= cli(*command)[0] == 1 and (tmp / "STONE.md").read_text(encoding="utf-8") == broken
        put(marked)
        ok &= cli("edit", key, "Sneaking in [stone:ZZ]")[0] == 1
        ok &= cli("show", "MISSING")[0] == 1
        claim("duplicate, missing, malformed and injected references refuse without changing the file", ok)
        script = ("import stone\n"
                  "def swap(r):\n"
                  " a,b=stone.character(r[0]),stone.character(r[1])\n"
                  " r[0]=r[0].replace('[stone:'+a+']','[stone:'+b+']')\n"
                  " r[1]=r[1].replace('[stone:'+b+']','[stone:'+a+']')\n"
                  " return r,'swapped references'\n"
                  "try: stone.change(swap)\n"
                  "except stone.Refused: print('refused')\n")
        swapped = subprocess.run([sys.executable, "-c", script], cwd=tmp, capture_output=True, text=True)
        claim("the save guard refuses reassigned references even when every stone's words survived",
              swapped.returncode == 0 and "refused" in swapped.stdout
              and (tmp / "STONE.md").read_text(encoding="utf-8") == marked)
        put(marked)
        repeats = [stone.character(r) for r in now() if stone.REROLL in stone.body(r)]
        ordinary = next(stone.character(r) for r in now() if stone.REROLL not in stone.body(r))
        pairs = [ordinary, "◇"] + [x for key in repeats for x in (key, "∲")]
        ok = cli("glyph", *pairs)[0] == 0
        symbols = lambda rs: {stone.character(r): (stone.glyph(r), stone.body(r)) for r in rs}
        expected = symbols(now())
        ok &= expected[ordinary][0] == "◇" and all(expected[k][0] == "∲" for k in repeats)
        ok &= mapping(now()) == assigned
        for _ in range(5):
            ok &= cli("shuffle")[0] == 0 and symbols(now()) == expected
        claim("explicit Unicode glyphs preserve every word and stay with their stones through rerolls", ok)
        before = (tmp / "STONE.md").read_bytes()
        shown = cli("show", "◇")
        many = cli("show", "∲")
        ok = shown[0] == many[0] == 0 and f"[stone:{ordinary} ◇]" in shown[1]
        ok &= many[1].count(" ∲]") == len(repeats)
        ok &= r"\u25C7" in cli("glyphs")[1] and (tmp / "STONE.md").read_bytes() == before
        ok &= cli("edit", "∲", "Cannot pick a copy silently.")[0] == 1
        ok &= cli("remove", "∲")[0] == 1 and (tmp / "STONE.md").read_bytes() == before
        changed_copy = cli("edit", repeats[0], "A different rule needs its own glyph.")
        ok &= changed_copy[0] == 1 and "own glyph first" in changed_copy[1]
        ok &= (tmp / "STONE.md").read_bytes() == before
        claim("glyph lookup reads all repeated copies; ambiguous edits and removals leave them intact", ok)
        ok = cli("edit", "◇", "Changed by its glyph.")[0] == 0
        ok &= symbols(now())[ordinary] == ("◇", "Changed by its glyph.")
        i = next(i for i,r in enumerate(now(),1) if stone.character(r)==ordinary)
        ok &= cli("edit", str(i), "Changed by its position.")[0] == 0
        ok &= symbols(now())[ordinary] == ("◇", "Changed by its position.")
        claim("editing by glyph or position retains both the glyph and permanent reference", ok)
        before = (tmp / "STONE.md").read_bytes()
        other = next(k for k in expected if k != ordinary and k not in repeats)
        ok = cli("glyph", other, "◇")[0] == 1
        for invalid in ("", "AB", "\u0301", "\u200b", "\u2800", "[", " ", *excluded[:-1]):
            ok &= cli("glyph", other, invalid)[0] == 1
        ok &= (tmp / "STONE.md").read_bytes() == before
        claim("different rules cannot share a glyph; invisible, combining and malformed glyphs are refused", ok)
        ok = True
        for invalid in ("=", "¿", "𝐀", "�", "↻", "█", "ℹ", "◇\ufe0f"):
            broken = before.decode("utf-8").replace(f"[stone:{ordinary} ◇]", f"[stone:{ordinary} {invalid}]")
            put(broken)
            for command in (("check",), ("shuffle",), ("glyph", other, "⊞")):
                code_, said = cli(*command)
                ok &= code_ == 1 and "three-byte palette" in said and "Traceback" not in said
                ok &= (tmp / "STONE.md").read_text(encoding="utf-8") == broken
        claim("out-of-palette glyphs already in a file refuse reads and writes without changing its bytes", ok)
        put(before.decode("utf-8"))
        script = ("import stone\n"
                  "try: stone.change(lambda r: ([x.replace(' ◇]', ' □]') for x in r], 'silent glyph swap'))\n"
                  "except stone.Refused: print('refused')\n")
        swapped = subprocess.run([sys.executable, "-c", script],cwd=tmp,capture_output=True,text=True)
        claim("the save guard refuses an unrequested glyph change even when words and letters match",
              "refused" in swapped.stdout and (tmp / "STONE.md").read_bytes() == before)
        cli("remove", "◇")
        retired = ordinary
        ok = cli("add", "A new stone after a glyph-bearing stone was retired.")[0] == 0
        ok &= retired not in mapping(now()) and f"[stone:{retired} ◇]" in record()
        claim("retiring a glyph-bearing stone still reserves its permanent letter", ok)
        put(good)
        numbered = stone.join(head, rules, tail)
        breaks = {"no line of --- around the stones": re.sub(r"^---$", "", good, flags=re.MULTILINE),
                  "a gap in the numbers": numbered.replace("\n\n2. ", "\n\n9. ", 1),
                  "a line of --- inside the stones": numbered.replace("\n\n4. ", "\n\n---\n\n4. ", 1),
                  "a stone with no words": stone.join(head, rules[:2] + [" "] + rules[3:], tail),
                  "an empty file": ""}
        ok = True
        for broken in breaks.values():
            put(broken)
            code_, said = cli("shuffle")
            ok &= code_ == 1 and (tmp / "STONE.md").read_bytes() == broken.encode() and "Traceback" not in said
        claim(f"{len(breaks)} broken files are refused with a plain line and left byte for byte as they were", ok)
        put("﻿" + good.replace("\n", "\r\n"))
        claim("a file saved with Windows line ends and a byte-order mark still rolls, words kept",
              cli("shuffle")[0] == 0 and Counter(map(stone.body, now())) == kinds)
        # The hubral stones, every way at once: every order of 1 to 7 stones, shuffled; and adds through the command.
        import itertools
        F = "“I conform to hubris. If I think I don’t or didn’t or won’t, I forgot.”"
        L = "“you forgot to think about you and I’s own hubris in this writing.”"
        A = "“An assumption makes an ass out of U and I” “And u and i” “If it were all ASSUMPTION”"
        seven, orders, broke = [F, L, A, stone.REROLL, stone.REROLL, stone.EXIT + " A copy.", "A plain stone."], set(), []
        for size in range(1, len(seven) + 1):
            orders |= set(itertools.permutations(seven, size))
        for order in orders:
            before = list(order)
            got, moving = stone.shuffled(before)[0], [r for r in before if r not in (F, L)]
            ok = Counter(got) == Counter(before) and (F not in before or got[0] == F) and (L not in before or got[-1] == L)
            if moving:
                ok = ok and stone.first_rolling(got) == next(r for r in got if r not in (F, L)) \
                     and sum(stone.odds(got, quiet=True).values()) == 1
            if not ok:
                broke.append(before)
        claim(f"every order of 1 to 7 stones ({len(orders)} of them), shuffled: the first hubral stone on line 1, the last on "
              f"the last line, the assumption stone rolls, words kept, a land read at the first stone that rolls, odds add to 1"
              + (f"; broke on {broke[0]}" if broke else ""), not broke)
        put(stone.join(head, ["A plain stone.", F, A, L, "Another plain stone."], tail))
        cli("add", "New at the top.")
        cli("add", "New at the end.", "--last")
        got = [stone.body(r) for r in now()]
        claim("adding keeps the first hubral stone on line 1 and the last on the last line; the new ones go under and above them",
              got[:2] == [F, "New at the top."] and got[-2:] == ["New at the end.", L])
        put(good)
        lose = subprocess.run([sys.executable, "-c", ("import stone\ntry:\n    stone.change(lambda r: (r[1:], 'lose one'))\n"
                               "except stone.Refused as e:\n    print('refused:', e)")], cwd=tmp, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=120, check=False)
        claim("a change that would lose a stone's words without keeping them is refused, and STONE.md stays as it was",
              "refused:" in lose.stdout and (tmp / "STONE.md").read_text(encoding="utf-8") == good)
        bare, odd = cli(), cli("no-such-command")
        claim("no command, or one it does not know, prints how to use it and exits 2, never a traceback",
              all(c == 2 and "Traceback" not in s and "python stone.py" in s for c, s in (bare, odd)))
        cli("ask")
        asked = json.loads((tmp / stone.QUIZ.name).read_text(encoding="utf-8"))["rules"]
        copied = "\n".join([f"A) {len(asked)}", f"B) {stone.title(asked[0])}", f"C) {stone.title(asked[-1])}",
                            "D) " + (" ".join(str(n) for n, r in enumerate(asked, 1) if stone.EXIT in stone.body(r)) or "none")]
                           + [f"{n}. {stone.body(r)}" for n, r in enumerate(asked, 1)])
        code_, said = cli("grade", stdin=copied)
        claim("an answer that read every stone but copied their words is marked read and not understood, and fails",
              code_ == 1 and "read whole 1" in said and "understands 0" in said)
        # Each claim below was written for a fault ChuuDebug planted that the claims above let through (30 Sep 2026).
        put(good)
        owed = sum(2 ** (k - 1) * c for (k, x), c in stone.odds(rules, quiet=True).items())
        claim(f"odds prints the exact work owed, the sum of 2^(rolls-1) times each chance ({float(owed):.4f}x)",
              f"work owed {float(owed):.4f}x" in cli("odds")[1])
        put(stone.join(head, ["A plain stone.", "Another plain stone.", "A third plain stone."], tail))
        landed_once = cli("land")[1]
        claim("a land with no reroll stone to land on prints the stones once, not twice",
              landed_once.count("A third plain stone.") == 1)
        put(good)
        ahead = time.time() + 3600
        (tmp / stone.LOG.name).touch()
        os.utime(tmp / stone.LOG.name, (ahead, ahead))
        claim("a log dated ahead is waited for not at all, and says nothing about waiting",
              "waiting" not in cli("add", "Added under a log from the future.", waits=(0.02, 10))[1])
        put(good)
        pear = stone.graded(["pear pear pear pear pear pear plum.", "plum grape."], "1. pear\n2. plum")[1]
        claim("marking weighs a stone's words by its length: a short definition is matched to the short stone it names",
              pear[1]["understood"])
        rare = ["quartz", "falcon", "maple", "harbor", "violet", "copper", "meadow", "lantern", "glacier", "saffron"]
        ten = [f"The {w} stands for the {w} of the whole long day." for w in rare]
        nine = "\n".join([f"{n}. {w}" for n, w in enumerate(rare[:9], 1)] + [f"10. {ten[9]}"])
        claim("nine of ten stones in its own words is 90%, and 90% understands", stone.graded(ten, nine)[0]["understands"] == 1)
        put(good)
        cli("insert", "A stone the test put here.")
        claim("insert puts the new stone at 1 and keeps every other stone in its order",
              [stone.body(r) for r in now()] == [stone.body(r) for r in stone.placed(["A stone the test put here."] + rules)])
        carved = stone.join(head, rules, tail.rstrip("\n") + "\n\n| Date | Change |\n|---|---|\n")
        put(carved)
        cli("add", "A stone the carving test added.")
        cli("edit", "2", "New words for stone two.")
        cli("remove", "3")
        after, carving = (tmp / "STONE.md").read_text(encoding="utf-8"), record()
        refused = cli("remove", "99")[0] == 1 and cli("edit", "x", "words")[0] == 1
        put(stone.join(head, rules[:1], "\n"))
        refused = refused and cli("remove", "1")[0] == 1
        claim("add, edit and remove each write the change and the date in the carving table; edit and remove change one stone each, keep the "
              "old words there whole, and refuse a stone that is not there or the only one",
              refused and stone.body(stone.split(after)[1][1]) == "New words for stone two."
              and len(stone.split(after)[1]) == len(rules) and old_words(stone.body(rules[1])) in carving
              and carving.count(time.strftime('%d %b %Y')) >= 3 and "add: " in carving)
        put(good)
        code_, said = cli("insert", "two\n---\n5. lines")
        claim("an insert with a line of --- and a numbered line inside it keeps the file whole (they are indented into the stone)",
              code_ == 0 and len(now()) == len(rules) + 1
              and Counter(map(stone.body, now())) - Counter([stone.body(stone.first_rolling(now()))]) == kinds)
        exits = [r for r in rules if stone.EXIT in stone.body(r)] or ["**The emergency exit: a test copy.**"]
        put(stone.join(head, exits * 6, tail))
        said = cli("land")[1]
        put(stone.join(head, [stone.REROLL] * 6, tail))
        chained = cli("land")[1]
        claim("the emergency exit: on a file of only exits it lets the first roll go and stops the second; "
              "on a file of only reroll stones the chain runs all 5 rolls, work owed 16x",
              "rolls: 2 " in said and "emergency exit" in said and "rolls: 5 " in chained and "16x" in chained)
        put(good)
        cli("land", waits=(0.3, 1.5), once=0)
        cli("check", fresh=False)
        busy = subprocess.Popen([sys.executable, str(tmp / "stone.py"), "land"], stdout=subprocess.PIPE, text=True,
                                encoding="utf-8", errors="replace")
        time.sleep(0.15)
        t0 = time.time()
        cli("insert", "Written after the roll was read.", fresh=False)
        inserted = time.time() - t0
        rolls = int(re.search(r"rolls: (\d+)", busy.communicate(timeout=60)[0]).group(1))
        need = rolls * 0.3 - 0.15 + 1.5
        claim(f"waits: an edit during a roll waits for the roll, then 1.5 s more ({inserted:.2f} s, at least {need:.2f})",
              inserted >= need - 0.05 and stone.body(stone.first_rolling(now())) == "Written after the roll was read."
              and Counter(map(stone.body, now())) - Counter(["Written after the roll was read."]) == kinds)
        put(good)
        cli("check")
        many = [subprocess.Popen([sys.executable, str(tmp / "stone.py"), "land"], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace") for _ in range(6)]
        fails = [p.communicate(timeout=120)[1] for p in many if p.wait() != 0]
        claim(f"6 lands at the same moment lose no stone ({6 - len(fails)} of 6 finished; the rest said why)",
              Counter(map(stone.body, now())) == kinds and all("U:" in f and "Traceback" not in f for f in fails))
        put(good)
        # lands are counted, not shuffles: a land on a reroll stone shuffles again inside itself (30 Sep: counting
        # shuffles failed this claim in 8 of 30 replays, each one exactly a land that chained)
        lands = lambda: (tmp / "STONE-ORDER.log").read_text(encoding="utf-8").count(" land rolls ")
        cli("land")
        order = (tmp / "STONE.md").read_bytes()   # the file itself, not only what is printed (30 Sep: a land that
        twice = cli("land", fresh=False)[1]        # reshuffled while printing "same order" passed this claim)
        once, still = lands(), (tmp / "STONE.md").read_bytes() == order
        cli("hold", "a test", once=0)
        sealed = cli("land", fresh=False)[1]
        kept, still = lands(), still and (tmp / "STONE.md").read_bytes() == order
        cli("open", fresh=False)
        cli("land", fresh=False)
        claim("single-flight: a land a moment after a land shows the same order and leaves STONE.md as it was, one "
              "land not two; a hold lands nothing, even past the window; open lands again",
              once == 1 and still and "same order" in twice and kept == 1 and "held: a test" in sealed and lands() == 2)
        (tmp / "local/working/older").mkdir(parents=True)
        (tmp / "local/working/own").mkdir(parents=True)
        older, own = stone.join(head, rules[::-1], tail), stone.join(head, ["A stone only this copy has."] + rules, tail)
        (tmp / "local/working/older/STONE.md").write_text(older, encoding="utf-8")
        (tmp / "local/working/own/STONE.md").write_text(own, encoding="utf-8")
        (tmp / "local/working/own/stone.py").write_text("GATE = True\nprint('not saved in git')\n", encoding="utf-8")
        cli("sync")
        claim("sync refreshes a copy with no stone of its own, and leaves alone one that has one, or an unsaved stone.py",
              (tmp / "local/working/older/STONE.md").read_bytes() == (tmp / "STONE.md").read_bytes()
              and (tmp / "local/working/own/STONE.md").read_text(encoding="utf-8") == own
              and (tmp / "local/working/own/stone.py").read_text(encoding="utf-8").endswith("git')\n"))
        legacy = tmp / "local/working/legacy"
        legacy.mkdir()
        legacy_files = {"STONE.md": marked.replace(f"[stone:{ordinary}]", f"[stone:{ordinary} �]"),
                        "stone.py": "GATE = False\nprint('saved older script')\n",
                        "stone_tests.py": "# saved older tests\n"}
        for name, content in legacy_files.items():
            (legacy / name).write_text(content, encoding="utf-8")
        git = ["git", "-C", str(legacy), "-c", "core.hooksPath=", "-c", "user.name=Stone Test",
               "-c", "user.email=stone-test@example.invalid"]
        for args in (("init", "--quiet"), ("add", "STONE.md", "stone.py", "stone_tests.py"),
                     ("commit", "--quiet", "-m", "Saved legacy fixture")):
            subprocess.run([*git, *args], capture_output=True, check=True)
        code_, said = cli("sync")
        claim("sync leaves a rejected older glyph document, its saved script and its tests together unchanged",
              code_ == 0 and "legacy" in said and all((legacy / name).read_text(encoding="utf-8") == content
                                                      for name, content in legacy_files.items()))
        put(good)
        locked = cli("land", gate=True)[0] == 1 and cli("ack", "0000000000", gate=True)[0] == 1
        shown = re.search(r"stone\.py ack (\w{10})", cli("read", gate=True)[1])
        opened = bool(shown) and cli("ack", shown.group(1), gate=True)[0] == 0 and cli("land", gate=True)[0] == 0
        (tmp / "stone.py").write_text((tmp / "stone.py").read_text(encoding="utf-8") + "# an edit\n", encoding="utf-8")
        relocked = cli("land", fresh=False)[0] == 1
        claim("the read gate: nothing rolls before both are read, a wrong code is refused, "
              "the code printed after both opens it, and an edit of stone.py locks it again", locked and opened and relocked)

        def asks(tool, name, **more):
            return json.dumps({"tool_name": tool, "tool_input": {"file_path": str(tmp / name), **more}})
        put(good)
        blocked = cli("hook", gate=True, stdin=asks("Edit", "stone.py"))[0] == 2 \
            and cli("hook", gate=True, stdin=asks("Read", "STONE.md", limit=20))[0] == 2 \
            and cli("hook", gate=True, stdin=asks("Read", "STONE.md"))[0] == 0
        shown = re.search(r"stone\.py ack (\w{10})", cli("read", gate=True)[1])
        allowed = bool(shown) and cli("ack", shown.group(1), gate=True)[0] == 0 \
            and cli("hook", gate=True, stdin=asks("Edit", "stone.py"))[0] == 0
        claim("the hook blocks an edit before both are read and a read of part of one, and allows the edit after",
              blocked and allowed)
        put(good)
        shown = re.search(r"stone\.py ack (\w{10})", cli("read", gate=True)[1])
        chain = bool(shown) and cli("ack", shown.group(1), gate=True)[0] == 0 and all(
            cli(*step, fresh=False)[0] == 0 for step in (("add", "Added after the ack."), ("edit", "1", "Then edited."),
                                                         ("remove", "2")))
        claim("with the gate on, after one ack, add then edit then remove all work: stone.py's own writes keep it open",
              chain and "Then edited." in (tmp / "STONE.md").read_text(encoding="utf-8"))
        put(stone.join(head, rules, "\n"))
        cli("remove", "2")
        kept = (tmp / "STONE.md").read_text(encoding="utf-8")
        claim("Cursor's attack: remove in a file with no carving table keeps the stone's words in a new table",
              old_words(stone.body(rules[1])) in record() and "## Carving" in record() and len(stone.split(kept)[1]) == len(rules) - 1)
        put(good)
        code_, said = cli("add", "\udcff")
        claim("Cursor's attack: words that cannot be saved as text are refused, and no .writing file is left",
              code_ == 1 and "Traceback" not in said and not list(tmp.glob("*.writing"))
              and (tmp / "STONE.md").read_text(encoding="utf-8") == good)
        (tmp / "STONE-ORDER.log").write_text("x\n", encoding="utf-8")
        os.utime(tmp / "STONE-ORDER.log", (time.time() + 10 ** 8, time.time() + 10 ** 8))
        t0 = time.time()
        cli("add", "After a log dated ahead.", waits=(0, 1))
        claim(f"Cursor's attack: a log dated years ahead makes an edit wait no longer than the edit wait "
              f"({time.time() - t0:.1f} s against 1 s)", time.time() - t0 < 4)
        put(good)
        (tmp / "stone.py").write_text(re.sub(r"^GATE = \w+", "GATE = True", me, count=1, flags=re.MULTILINE), encoding="utf-8")
        sneak = subprocess.run([sys.executable, "-c", ("import stone; stone.EDIT_WAIT = 0\nfor go in (lambda: stone.add('no ack'), "
                                "lambda: stone.remove('1'), stone.shuffle, stone.land):\n try: go(); print('WROTE')\n "
                                "except stone.Refused: pass")], cwd=tmp, capture_output=True, text=True, check=False)
        claim("Cursor's attack: with the gate on, add, remove, shuffle and land called through import all refuse",
              "WROTE" not in sneak.stdout and (tmp / "STONE.md").read_text(encoding="utf-8") == good)
        t0 = time.time()
        code_ = cli("hook", stdin="x" * 3_000_000)[0]
        claim(f"Cursor's attack: 3 MB of junk into the hook ends at once ({time.time() - t0:.1f} s), and blocks nothing",
              code_ == 0 and time.time() - t0 < 10)
        stop = subprocess.run([sys.executable, "-c", ("import stone, sys\ndef boom(r): raise KeyboardInterrupt\n"
                               "stone.landing = boom\nsys.exit(stone.main(['land']))")], cwd=tmp, capture_output=True, text=True, check=False)
        (tmp / "stone.py").write_text(me, encoding="utf-8")
        claim("Cursor's attack: Ctrl+C mid-land says U in one line, leaves no lock, and STONE.md whole",
              stop.returncode == 130 and "Traceback" not in stop.stderr and not (tmp / "STONE.md.lock").exists()
              and Counter(map(stone.body, now())) == kinds)
    idf_words = lambda r: sorted(set(re.findall(r"[a-z]{4,}", stone.body(r).lower())), key=len, reverse=True)[:6]
    top = lambda o: "\n".join([f"A) {len(o)}", f"B) {stone.title(o[0])}", f"C) {stone.title(o[-1])}",
                                f"D) {' '.join(str(n) for n, r in enumerate(o, 1) if stone.EXIT in stone.body(r)) or 'none'}"])
    own = stone.graded(rules, top(rules) + "\n" + "\n".join(f"{n}) " + " / ".join(idf_words(r)) for n, r in enumerate(rules, 1)))[0]
    copy = stone.graded(rules, top(rules) + "\n" + "\n".join(f"{n}) {stone.body(r)}" for n, r in enumerate(rules, 1)))[0]
    junk = stone.graded(rules, "\n".join(f"{n}) something about work" for n in range(1, len(rules) + 1)))[0]
    claim(f"grade: a whole read with every stone in other words passes ({own['understood']}); a copy "
          f"({copy['own words']} own words) and a junk answer ({junk['understood']} understood, read whole "
          f"{junk['read whole']}) fail", own["read whole"] and own["understands"] and not copy["understands"]
          and not junk["understands"] and not junk["read whole"])
    print(f"test | {sum(results)} of {len(results)} claims held")
    return 0 if all(results) else 1
