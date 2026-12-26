"""stone.py under pytest: its own claims on a scratch copy, plus the hook, the pages and what the README says."""
import json
import os
import re
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
import stone  # noqa: E402

README = (REPO / "README.md").read_text(encoding="utf-8")


@pytest.fixture
def copy(tmp_path):
    for name in ("stone.py", "stone_tests.py", "STONE.md"):
        shutil.copy(REPO / name, tmp_path / name)
    return tmp_path


def cli(folder, *args, stdin="", cwd=None, env=None):
    return subprocess.run([sys.executable, str(folder / "stone.py"), *args], cwd=cwd or folder, input=stdin, env=env,
                          capture_output=True, text=True, encoding="utf-8", timeout=600)


def rules(folder):
    return stone.split((folder / "STONE.md").read_text(encoding="utf-8"))[1]


def test_every_claim_of_stone_py_test_holds(copy):
    run = cli(copy, "test")
    assert run.returncode == 0, run.stdout + run.stderr
    assert "| 0 |" not in run.stdout


def test_check_passes_on_the_shipped_file(copy):
    run = cli(copy, "check")
    assert run.returncode == 0 and run.stdout.startswith("check | 1 |"), run.stderr


def test_the_readme_steps_work_from_an_empty_folder(copy):
    before = rules(copy)
    for step in (["land"], ["add", "Your new rule."], ["edit", "3", "New words for stone 3."], ["remove", "5"]):
        os.utime(copy / "STONE-ORDER.log", (0, 0)) if (copy / "STONE-ORDER.log").exists() else None   # no 10 s waits here
        done = cli(copy, *step)
        assert done.returncode == 0, (step, done.stderr)
    kept = (copy / "stoneaged.md").read_text(encoding="utf-8")
    assert len(rules(copy)) == len(before) and "Your new rule." in kept and kept.count("Taken out, kept here whole") == 2


def test_every_command_the_readme_names_exists():
    named = set(re.findall(r"stone\.py\\?\"? ([a-z]+)", README))
    assert named and named <= set(stone.COMMANDS), named - set(stone.COMMANDS)


def test_the_readme_hooks_carry_every_stone_whole(copy):
    """The hooks as written: each output under Claude Code's 10,000 character cut, one roll between them, no stone missing."""
    hooks = json.loads(re.search(r"```json\n(.+?)```", README, re.S)[1])["hooks"]
    lands = [h["command"].split()[-2:] for h in hooks["SessionStart"][0]["hooks"]]
    said = [cli(copy, *words) for words in lands]
    assert all(s.returncode == 0 and len(s.stdout) < 10_000 for s in said), [len(s.stdout) for s in said]
    whole = "\n".join(s.stdout for s in said)
    assert f"page {len(lands)} of {len(lands)}" in whole
    assert re.findall(r"^\d+\. .+$", whole, re.M) == [f"{n}. {' '.join(r.split())}" for n, r in enumerate(rules(copy), 1)]
    assert (copy / "STONE-ORDER.log").read_text(encoding="utf-8").count(" land rolls ") == 1
    assert all("${CLAUDE_PROJECT_DIR}/stone.py" in h["command"] for kind in hooks.values() for e in kind for h in e["hooks"])


def test_a_page_that_is_not_there_says_so_and_a_page_that_is_not_a_number_rolls_nothing(copy):
    assert re.search(r"^page 9 of \d$", cli(copy, "land", "9").stdout, re.M)
    was = (copy / "STONE.md").read_bytes()
    os.utime(copy / "STONE-ORDER.log", (0, 0))
    assert cli(copy, "land", "x").returncode == 1 and (copy / "STONE.md").read_bytes() == was


def test_a_doubled_land_says_to_read_every_page_twice(copy):
    (copy / "STONE.md").write_text("head\n\n---\n\n" + "\n\n".join(f"{n}. {stone.REROLL}" for n in range(1, 4)) + "\n\n---\n",
                                   encoding="utf-8")
    assert "read every page twice" in cli(copy, "land", "1").stdout


@pytest.mark.skipif(os.name == "nt", reason="Windows has no such permissions")
def test_a_roll_keeps_the_files_permissions(copy):
    os.chmod(copy / "STONE.md", 0o664)
    assert cli(copy, "land").returncode == 0 and (copy / "STONE.md").stat().st_mode & 0o777 == 0o664


@pytest.mark.parametrize("sent", ["[]", "null", "3", '"text"', '{"tool_name": "Read", "tool_input": "STONE.md"}',
                                  '{"tool_name": "Read", "tool_input": {"file_path": "other.md", "offset": 5}}',
                                  '{"tool_name": "Edit", "tool_input": {"file_path": "other.py"}}'])
def test_hook_lets_everything_that_is_not_about_the_stones_through(copy, sent):
    run = cli(copy, "hook", stdin=sent, cwd=copy.parent)
    assert (run.returncode, run.stderr) == (0, "")


def test_hook_blocks_a_partial_read(copy):
    asked = {"tool_name": "Read", "tool_input": {"file_path": "STONE.md", "offset": 10}}
    assert cli(copy, "hook", stdin=json.dumps(asked), cwd=copy.parent).returncode == 2


def test_split_and_join_keep_every_stone():
    head, rolled, tail = stone.split((REPO / "STONE.md").read_text(encoding="utf-8"))
    assert stone.split(stone.join(head, rolled, tail)) == (head, rolled, tail)


def test_odds_add_to_exactly_one():
    assert sum(stone.odds(rules(REPO), quiet=True).values()) == Fraction(1)


def test_what_the_readme_says_about_these_stones():
    bodies = [stone.body(r) for r in rules(REPO)]
    assert sum(stone.REROLL in b for b in bodies) == 3 and sum(stone.EXIT in b for b in bodies) == 1
    assert stone.FIRST in bodies[0] and stone.LAST in bodies[-1]
    assert "[stone:X ◉]" in (REPO / "STONE.md").read_text(encoding="utf-8")


def test_wrong_usage_is_exit_2_and_no_traceback(copy):
    run = cli(copy, "no-such-command")
    assert run.returncode == 2 and "Traceback" not in run.stderr
