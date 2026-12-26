# stone

Rules get lost because everyone reads the top of the list and stops. Stone shuffles them, so whoever reads them, a
person or a bot, meets all of them.

Two files do it: `STONE.md` holds the rules (the stones) and `stone.py` rolls them. Python 3.7 or newer, nothing to
install, nothing goes online.

## Start

1. Download `stone.zip` from [Releases](https://github.com/Justichuu/stone/releases/latest) and unzip it. Copy `STONE.md`
   and `stone.py` into your folder.
2. Roll the stones and read them:

   ```
   python stone.py land
   ```

3. Make them yours:

   ```
   python stone.py add "Your new rule."
   python stone.py edit 3 "New words for stone 3."
   python stone.py remove 5
   ```

   Each change is written down in `stoneaged.md` with its date, and a removed stone's words are kept there whole.
   After a roll it waits 10 seconds before it changes anything, so the roll gets read first.

The stones in here are Justichuu's own. Some name tools only Justichuu has, like `map.lnk`, `/AATM` and `/web`. Swap
those for yours.

## How a roll goes

Three stones say "reroll". If one comes up first, the stones roll again and you owe a second read. One rare stone, the
emergency exit, stops a chain of rerolls. The first and last stones never move. `python stone.py odds` gives the exact
chances.

Each stone keeps a letter and a glyph for good, like `[stone:X ◉]`. Its number changes with every roll, so point at a
stone by letter: `python stone.py show X`.

## Give them to Claude Code

Put this in `.claude/settings.json`. The first two hooks roll the stones into every new session. It takes two because
Claude Code cuts a hook's output at 10,000 characters and shows only the top of it, and these stones are longer than that.
If yours need a third page, page 2 says so.

The last hook stops a bot from reading only part of the stones.

```json
{"hooks": {
  "SessionStart": [{"hooks": [
    {"type": "command", "command": "python \"${CLAUDE_PROJECT_DIR}/stone.py\" land 1"},
    {"type": "command", "command": "python \"${CLAUDE_PROJECT_DIR}/stone.py\" land 2"}]}],
  "PreToolUse": [{"matcher": "Read|Edit|Write|MultiEdit", "hooks": [
    {"type": "command", "command": "python \"${CLAUDE_PROJECT_DIR}/stone.py\" hook"}]}]
}}
```

If your computer says `python3` instead of `python`, change that word. Without a `python` it can start, the last hook
blocks every read.

For any other bot, `python stone.py ask` prints the stones with a short test, and `python stone.py grade answer.txt`
marks what the bot wrote back. It compares words, so a wrong meaning in the right words can still pass.

## Lock it

`GATE = False` near the top of `stone.py` leaves it open. Make it `True` and nothing rolls or changes until someone runs
`python stone.py read`, then `python stone.py ack` with the code it prints at the end.

## Check it

```
python stone.py test
```

It tries to break itself on scratch copies and prints one line per claim: lost words, files cut short, several rolls at
once, Ctrl+C halfway. It takes about a minute. `python stone.py` alone lists every command.

If something is wrong, it says what and how to fix it in one line that starts with `U:`, and leaves your file as it was.

## More

The paper behind it is [Stone](https://chuumind.com/library/papers/stone/) on ChuuMind.

U Device License 1.0, in [LICENSE](LICENSE).
