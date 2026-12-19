"""Read-only gates shared by image checks and operational probes."""
import contextlib
import io
import json
import unittest
from pathlib import Path


def catalogs():
    import i18n
    i18n.registry()
    codes = i18n.published_codes()
    assert codes
    baseline = None
    for code in codes:
        catalog = i18n.catalog(code)
        assert catalog.locale == code and catalog.terms
        signature = {key: term.placeholders for key, term in catalog.terms.items()}
        assert all(term.text.strip() for term in catalog.terms.values())
        if baseline is None:
            baseline = signature
        assert signature == baseline


def suite(*names):
    tests = unittest.defaultTestLoader.loadTestsFromNames(names)
    result = unittest.TestResult()
    tests.run(result)
    assert result.testsRun and result.wasSuccessful()


def snapshots():
    from api.snapshots import READ_VERSIONS, WRITE_VERSION, decode, encode_v2, full_writer_content, reader_content
    from api.anonymous_case import export_snapshot
    root = Path(__file__).resolve().parents[1] / "api/fixtures/snapshots"
    matrix = json.loads((root / "matrix.json").read_text())
    assert (matrix[-1]["reads"], matrix[-1]["writes"]) == (list(READ_VERSIONS), WRITE_VERSION)
    assert 1 in READ_VERSIONS
    for index, image in enumerate(matrix):
        for neighbour in matrix[max(0, index-1):index+2]:
            assert image["writes"] in neighbour["reads"]
    for path in root.glob("v2-*.json"):
        if not path.with_name("v1-" + path.name[3:]).exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            assert encode_v2(export_snapshot(decode(2, data, "id", "time", backfill=False))) == data
    for path in root.glob("v1-*.json"):
        original = json.loads(path.read_text(encoding="utf-8"))
        encoded = encode_v2(original)
        assert encoded == json.loads(path.with_name("v2-" + path.name[3:]).read_text(encoding="utf-8"))
        assert encode_v2(export_snapshot(decode(2, encoded, "id", "time", backfill=False))) == encoded
        for version in READ_VERSIONS:
            decode(version, json.loads(path.with_name(f"v{version}-" + path.name[3:]).read_text(encoding="utf-8")), "id", "time")
    # Content fields are recorded only for an image once it is the active production slot, so the last entry that
    # has them is the rollback target of the next deploy. Read first, write later: this code's full writer must be
    # readable by that image, and this code must read what every recorded image stored.
    content_gate(matrix, full_writer_content(), reader_content())


def content_gate(matrix, writer, reader):
    """The content check of `snapshots`; `writer` and `reader` are (relationships, features) pairs."""
    released = [image["content"] for image in matrix if "content" in image]
    assert released
    latest = released[-1]
    assert set(writer[0]) <= set(latest["reads_relationships"]) and set(writer[1]) <= set(latest["reads_features"])
    # This code must read what every recorded image stored, since its snapshots stay in the database.
    assert set().union(*(image["writes_relationships"] for image in released)) <= set(reader[0])
    assert set().union(*(image["writes_features"] for image in released)) <= set(reader[1])


# The relationship codes the production image read at 68ec6dd4 (#128): RELATIONSHIPS before Epic 14 added the
# 8 newer codes. An image that advertises no content is assumed to read exactly these and no features.
BASELINE_RELATIONSHIPS = frozenset((
    'father', 'mother', 'husband', 'wife', 'son', 'daughter', 'son_of_son', 'daughter_of_son', 'grandfather',
    'paternal_grandmother', 'maternal_grandmother', 'brother', 'sister', 'paternal_brother', 'paternal_sister',
    'maternal_brother', 'maternal_sister', 'son_of_brother', 'son_of_paternal_brother', 'uncle', 'paternal_uncle',
    'son_of_uncle', 'son_of_paternal_uncle'))


def _advertised(value):
    """The set in a comma-separated advertisement; None (the baseline) when missing, empty or malformed."""
    if not value:
        return None
    items = value.split(",")
    if not all(item.isidentifier() for item in items):
        return None
    return frozenset(items)


def rollback(reads, relationships=None, features=None):
    from api.snapshots import write_version, writer_content
    versions = [int(value) for value in reads.split(",")]
    if write_version() not in versions:
        raise ValueError("snapshot writer unsupported by rollback target")
    readable_relationships = _advertised(relationships) or BASELINE_RELATIONSHIPS
    readable_features = _advertised(features) or frozenset()
    emitted_relationships, emitted_features = writer_content()
    if not set(emitted_relationships) <= readable_relationships or not set(emitted_features) <= readable_features:
        raise ValueError("snapshot content unsupported by rollback target")


def glyphs():
    from i18n.glyphs import main
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        result = main()
    if result == 2:
        import shutil
        assert shutil.which("fc-list") is None
        return "glyphs skipped: fc-list missing"
    assert result == 0


def gates():
    return {
        "purity": lambda: suite("engine.tests.test_purity"),
        "engine": lambda: suite("engine.tests.test_core", "engine.tests.test_layered", "engine.tests.test_contracts", "engine.tests.test_queries"),
        "contracts": lambda: suite("engine.tests.test_contracts"),
        "snapshots": snapshots,
        "catalogs": catalogs,
        "glyphs": glyphs,
        "presentation": lambda: suite("presentation.tests.test_display_changes"),
    }
