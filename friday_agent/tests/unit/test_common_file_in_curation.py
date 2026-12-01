"""The common file is no part of the library a Curator revises (framework 0.32.0; PROJECT.md D75): the Curator is
told so when its package holds one, and a candidate that changes it is refused."""

from __future__ import annotations

from friday_agent import common_package, learning_cycle

FIELDS = dict(version="L0", tasks={"bowl": {"language": "Put the bowl on the plate", "records": ["b1"], "earlier": []}}, trigger="local_revision_may_transfer", history=(), allowance_tokens=1)


def test_the_curator_is_told_that_the_common_file_stays_as_it_is_when_the_package_holds_one():
    plain = learning_cycle.curator_text(package_files=("README.md", "library.py", "skill_model.json"), **FIELDS)
    told = learning_cycle.curator_text(package_files=("README.md", "common.py", "library.py", "skill_model.json"), **FIELDS)
    sentence = learning_cycle.COMMON_FILE_WORDS.format(file="common.py")
    assert sentence not in plain and told.count(sentence) == 1
    assert "Leave it as it is, to the byte" in sentence and "not part of the library" in sentence
    assert told.replace(sentence, "").replace("`library/common.py`, ", "") == plain


def test_a_candidate_that_changes_or_drops_the_common_file_is_refused_in_words_about_the_package(tmp_path):
    package = tmp_path / "package"
    package.mkdir()
    (package / "common.py").write_text("def helper():\n    return 1\n")
    registered = common_package.sha256_text((package / "common.py").read_text())
    assert common_package.common_refusals(package, registered) == []
    (package / "common.py").write_text("def helper():\n    return 2\n")
    assert common_package.common_refusals(package, registered) == ["`common.py` is not the file every preparation is given: a candidate of the library leaves it as it is, to the byte"]
    (package / "common.py").unlink()
    assert len(common_package.common_refusals(package, registered)) == 1
    assert common_package.common_refusals(package, None) == []            # a study without a common file registers none
