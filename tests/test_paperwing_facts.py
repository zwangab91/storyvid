"""The manuscript skill's facts.py: quotations checked against the source texts, lines against the manuscript."""
import importlib.util
import pathlib

PATH = pathlib.Path(__file__).resolve().parents[1] / ".claude/skills/paperwing-manuscript/scripts/facts.py"
spec = importlib.util.spec_from_file_location("facts", PATH)
facts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(facts)

SOURCE = "那座山正當頂上，\n有一塊仙石。〈其石有三丈六尺五寸高〉四面更無樹木遮陰，[12] 左右倒有芝蘭相襯。"
TEXT = "山顶上有一块仙石。\n\n风一吹，芝兰香了。"
STORY = """## Sources
## Facts
| id | fact | the book's words | where |
|---|---|---|---|
| F1 | a stone | 正當頂上，有一塊仙石 | ch. 1 |
| F2 | its height | 其石有三丈六尺五寸高 | ch. 1 |
| F3 | orchids | 四面更無樹木遮陰，左右…芝蘭相襯 | ch. 1 |
## Characters
## Places and things
## Lines
| ¶ | sentence | from |
|---|---|---|
| 1 | 山顶上有一块仙石。 | F1 |
| 2 | 风一吹，芝兰香了。 | F3; ours: the wind |
## Ours
## Left out
## Not what people remember
"""


def test_a_clean_story_file():
    assert facts.check(STORY, TEXT, [SOURCE]) == ([], 3, 2, 1)


def test_it_finds_an_invented_quotation_an_unknown_id_and_a_changed_line():
    story = STORY.replace("有一塊仙石 |", "有一塊大石 |").replace("| F1 |\n| 2", "| F9 |\n| 2").replace("芝兰香了", "芝兰开了")
    bad = facts.check(story, TEXT, [SOURCE])[0]
    assert any("F1: not in the sources" in b for b in bad)
    assert any("unknown F9" in b for b in bad)
    assert any("Lines is not the manuscript" in b for b in bad)


def test_a_line_needs_a_source_or_the_word_ours_with_a_reason():
    bad = facts.check(STORY.replace("| F1 |\n| 2", "| the book |\n| 2").replace("ours: the wind", "ours"), TEXT, [SOURCE])[0]
    assert any("no source and not ours" in b for b in bad)
    assert any("ours without a reason" in b for b in bad)


def test_a_missing_section_is_a_problem():
    assert 'no "## Left out" section' in facts.check(STORY.replace("## Left out\n", ""), TEXT, [SOURCE])[0]
