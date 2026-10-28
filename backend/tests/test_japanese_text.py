from kensa.text.normalize import NormalizationConfig, era_to_western, normalize, normalize_for_match
from kensa.text.query import analyze_query, coverage
from kensa.text.tokenize import char_ngrams, janome_tokens, text_units, tokenize


def test_nfkc_full_width_and_digit_commas():
    assert normalize("Ｅ０７エラー　14,000円") == "e07エラー 14000円"


def test_era_conversion():
    assert era_to_western("令和7年11月17日") == "2025年11月17日"
    assert era_to_western("平成元年") == "1989年"
    assert era_to_western("昭和64年") == "1989年"
    cfg = NormalizationConfig(era_to_western=True)
    assert normalize("令和６年４月１日", cfg) == "2024年4月1日"  # full-width digits via NFKC first


def test_long_vowel_folding_only_word_final():
    cfg = NormalizationConfig(fold_long_vowel=True)
    assert normalize("プリンター", cfg) == normalize("プリンタ", cfg)
    assert normalize("サーバーの設定", cfg) == "サーバの設定"
    # Internal long vowels are kept; the rule is applied identically to queries and documents.
    assert normalize("スリープモード", cfg) == "スリープモード"


def test_kana_fold():
    assert normalize("トナー", NormalizationConfig(kana_fold=True)) == "となー"


def test_char_bigrams_split_on_punctuation():
    assert char_ngrams("紙詰まり。E02") == ["紙詰", "詰ま", "まり", "E0", "02"]


def test_janome_content_words():
    toks = janome_tokens("有給休暇は何日もらえますか？", drop_question_words=True)
    assert "休暇" in toks or "有給休暇" in toks
    assert "何" not in toks and "は" not in toks


def test_whitespace_tokenizer_degenerates_on_japanese():
    # Japanese is not space-delimited: one token per sentence (negative control).
    assert tokenize("在宅勤務は週3日までとする。", "whitespace") == ["在宅勤務は週3日までとする。"]


def test_query_expansion_matches_variants():
    cfg = NormalizationConfig()
    q = analyze_query("暗証番号は何文字以上？", cfg, expand=True)
    assert "パスワード" in q.expansions
    units = text_units(normalize("パスワードは12文字以上とする。", cfg))
    assert coverage(q, units) > coverage(analyze_query("暗証番号は何文字以上？", cfg, expand=False), units)


def test_normalize_for_match_is_width_and_space_insensitive():
    assert normalize_for_match("１４，０００ 円") == normalize_for_match("14,000円")
