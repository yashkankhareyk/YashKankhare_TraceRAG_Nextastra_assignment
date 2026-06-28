from app.ingestion.chunker import chunk_units
from app.ingestion.parsers import ExtractedUnit


def test_short_unit_keeps_source_metadata():
    chunks = chunk_units(
        [ExtractedUnit(text="A concise fact.", metadata={"page": 3})]
    )
    assert len(chunks) == 1
    assert chunks[0].metadata["page"] == 3
    assert chunks[0].text == "A concise fact."


def test_long_unit_overlaps_and_preserves_parts():
    text = " ".join(f"word{index}" for index in range(1200))
    chunks = chunk_units(
        [ExtractedUnit(text=text, metadata={"section": "Long"})],
        target_tokens=300,
        overlap_tokens=50,
    )
    assert len(chunks) > 3
    assert chunks[0].metadata["part"] == 1
    assert chunks[1].metadata["part"] == 2
    assert chunks[0].metadata["section"] == "Long"


def test_table_is_not_split():
    table = "\n".join(f"row {index} | value {index}" for index in range(1000))
    chunks = chunk_units([ExtractedUnit(text=table, modality="table")])
    assert len(chunks) == 1
    assert chunks[0].modality == "table"

