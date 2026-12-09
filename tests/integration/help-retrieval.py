"""Three developer checks on a migrated Compose DB. All fixture writes roll back."""
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import psycopg

from retrieval import retrieve
from retrieval.index import CORPUS, activate


def refs(question):
    result = retrieve(question, db)
    print(f"{question} -> {result.outcome}", [
        f"{p.document_id}#{p.section_id}@{p.revision}" for p in result.passages
    ])
    assert result.outcome == ("evidence" if result.passages else "no_evidence")
    return [(p.document_id, p.section_id, p.revision) for p in result.passages]


retry = "When can I retry an individual failed image?"
with psycopg.connect() as db, db.transaction(force_rollback=True):
    activate(db)
    assert refs(retry)[0] == ("recovery", "retry", "r2")
    assert "same saved original" in retrieve(retry, db).passages[0].text

    assert refs("What is the maximum file size?")[0] == ("inspection", "bytes", "r2")
    assert refs("What's the difference between processed and finished?")[:1] == [("inspection", "counts", "r2")]

    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copytree(CORPUS, root, dirs_exist_ok=True)
        # The QA invocation mounts the source corpus, including this actual draft.
        assert "polarizing filters" in (root / "drafts/capture-equipment/r1.md").read_text()
        (root / "active.toml").write_text('[active]\ninspection = "r1"\nrecovery = "r1"\n')
        activate(db, root)
        assert not refs("polarizing filters")
        old_phrase = "results stay in place"
        assert refs(old_phrase) == [("recovery", "retry", "r1")]
        shutil.copyfile(CORPUS / "active.toml", root / "active.toml")
        activate(db, root)
        activate(db, root)
        assert refs(retry) == [("recovery", "retry", "r2")]
        assert not refs(old_phrase)
        assert db.execute("""
            SELECT count(*) FROM help_passages WHERE document_id='recovery' AND revision='r2'
        """).fetchone() == (2,)
        assert not refs("polarizing filters")

    assert not refs("How do I forecast an eclipse?")
    assert not refs("How do I watermark an image?")
    assert not refs("image")
print("Passed all three retrieval checks")
