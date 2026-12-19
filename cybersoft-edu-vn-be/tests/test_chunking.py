from app.chunking import chunk_text


def test_chunk_text_keeps_overlap_and_stable_ids() -> None:
    text = "Đoạn thứ nhất có nội dung.\n\nĐoạn thứ hai dài hơn một chút.\n\nĐoạn thứ ba kết thúc."
    chunks = chunk_text("doc-1", text, chunk_size=55, overlap=10)

    assert len(chunks) >= 2
    assert chunks[0].chunk_id == "doc-1:chunk:0001"
    assert chunks[1].chunk_id == "doc-1:chunk:0002"
    assert chunks[0].text[-10:].strip() in chunks[1].text
