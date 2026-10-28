"""A tiny deterministic dataset used by unit tests."""

MINI = {
    "id": "mini-test",
    "name": "Mini test dataset",
    "version": "0.0.1",
    "synthetic": True,
    "license": "test",
    "documents": [
        {"id": "d1", "title": "テスト規程", "text": "# テスト規程\n\n## 第1条（休暇）\n\n有給休暇は年10日とする。\n\n## 第2条（手当）\n\n在宅勤務手当は月額3,000円とする。\n"},
        {"id": "d2", "title": "機器マニュアル", "text": "# マニュアル\n\n## エラー\n\n| コード | 内容 |\n| --- | --- |\n| E01 | 用紙切れ |\n| E02 | 紙詰まり |\n"},
    ],
    "questions": [
        {"id": "a1", "question": "有給休暇は何日ですか？", "categories": ["direct"], "answerable": True,
         "reference_answer": "10日", "key_facts": [["10日"]], "evidence": [{"doc_id": "d1", "quote": "有給休暇は年10日とする。"}]},
        {"id": "a2", "question": "E02の内容は？", "categories": ["table"], "answerable": True,
         "reference_answer": "紙詰まり", "key_facts": [["紙詰まり"]], "evidence": [{"doc_id": "d2", "quote": "| E02 | 紙詰まり |"}]},
        {"id": "u1", "question": "社員食堂の営業時間は？", "categories": ["unanswerable"], "answerable": False,
         "reference_answer": "記載なし", "key_facts": [], "evidence": []},
    ],
}
