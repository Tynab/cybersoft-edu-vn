import pytest

from app.chunking import chunk_text


def test_chunk_text_keeps_overlap_and_stable_ids() -> None:
    text = "Đoạn thứ nhất có nội dung.\n\nĐoạn thứ hai dài hơn một chút.\n\nĐoạn thứ ba kết thúc."
    chunks = chunk_text("doc-1", text, chunk_size=55, overlap=10)

    assert len(chunks) >= 2
    assert chunks[0].chunk_id == "doc-1:chunk:0001"
    assert chunks[1].chunk_id == "doc-1:chunk:0002"
    assert chunks[0].text[-10:].strip() in chunks[1].text


def test_chunk_text_respects_size_and_splits_long_sentences() -> None:
    long_word = "x" * 130
    text = f"Câu một ngắn. Câu hai cũng ngắn.\n\n{long_word}"

    chunks = chunk_text("doc", text, chunk_size=50, overlap=0)

    assert all(len(chunk.text) <= 50 for chunk in chunks)
    assert "".join(chunk.text for chunk in chunks).count("x") == 130
    assert [chunk.index for chunk in chunks] == list(range(1, len(chunks) + 1))


def test_chunk_text_returns_single_chunk_for_short_text_and_none_for_blank() -> None:
    assert [chunk.text for chunk in chunk_text("doc", "Ngắn gọn.", 100, 10)] == ["Ngắn gọn."]
    assert chunk_text("doc", " \n\n ", 100, 10) == []


def test_chunk_text_rejects_overlap_not_smaller_than_size() -> None:
    with pytest.raises(ValueError, match="overlap"):
        chunk_text("doc", "text", 10, 10)
