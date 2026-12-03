from app.text import chunk_page, normalize, sentences, tokenize


def test_tokenize_stems_and_drops_stopwords():
    toks = tokenize("What are the policies for remote days?")
    assert len(toks) == 3 and toks[0] == "policy"            # 'what', 'are', 'the', 'for' dropped
    assert tokenize("policies days reimbursed") == tokenize("policy day reimburse")


def test_arabic_normalisation():
    assert normalize("إجازة") == normalize("اجازه")
    assert tokenize("ما هي الإجازات") == tokenize("ما هي الاجازات")


def test_sentences_split_on_punctuation():
    assert sentences("One. Two! Three?") == ["One.", "Two!", "Three?"]


def test_chunks_overlap_and_cover_everything():
    text = " ".join(f"Sentence number {i} has some words in it." for i in range(60))
    chunks = chunk_page(text, words_per=40, overlap=10)
    assert len(chunks) > 3
    assert all(len(c.split()) <= 60 for c in chunks)
    assert "Sentence number 59" in chunks[-1]
    # overlap: last sentence of chunk n appears in chunk n+1
    assert sentences(chunks[0])[-1] in chunks[1]


def test_short_text_single_chunk():
    assert len(chunk_page("Hello there world. Another short one here.")) == 1


def test_arabic_stemming_matches_forms():
    from app.text import tokenize
    assert tokenize("الإجازات") == tokenize("اجازة")
    assert tokenize("كم يوم") == ["يوم"]
