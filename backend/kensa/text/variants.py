"""A small dictionary of Japanese orthographic and terminology variants (表記ゆれ・同義語).

Used for query expansion by pipelines that enable ``query_expansion``.

Honesty note: this dictionary was written by the same author as the demo dataset, so
its coverage of the demo questions is optimistic. Groups were written as general
business vocabulary, several groups do not occur in the corpus at all, and some
variants used in the demo questions are deliberately *not* covered (e.g. なくす/紛失,
外部のAI/生成AIサービス). Results that depend on expansion should be read with that
bias in mind; a held-out dictionary or a learned expansion model is future work.
"""

from __future__ import annotations

VARIANT_GROUPS: list[list[str]] = [
    # security / IT
    ["パスワード", "暗証番号"],
    ["多要素認証", "二要素認証", "2要素認証", "二段階認証", "2段階認証", "mfa", "2fa"],
    ["ログイン", "サインイン", "ログオン"],
    ["ノートpc", "ノートパソコン", "ラップトップ"],
    ["スマートフォン", "スマホ", "携帯電話"],
    ["電子メール", "メール", "eメール"],
    ["ウェブ", "web", "ウエブ"],
    ["インターフェース", "インタフェース"],
    ["サーバー", "サーバ"],
    ["コンピューター", "コンピュータ"],
    ["ユーザー", "ユーザ"],
    ["プリンター", "プリンタ"],
    # office equipment
    ["紙詰まり", "かみづまり", "ペーパージャム"],
    ["トナーカートリッジ", "トナー"],
    # HR / work rules
    ["在宅勤務", "テレワーク", "リモートワーク"],
    ["年次有給休暇", "有給休暇", "年休", "有休"],
    ["休日出勤", "休日勤務", "休日労働"],
    ["保育所", "保育園"],
    ["給与", "給料", "賃金"],
    ["育児休業", "育休"],
    ["介護休業", "介護休暇"],
    # expenses / general affairs
    ["出張旅費", "出張費", "旅費"],
    ["接待交際費", "交際費", "接待費"],
    ["領収書", "レシート"],
    ["宿泊施設", "ホテル"],
    ["引越し", "引っ越し", "引越"],
    ["申込み", "申し込み", "申込"],
    ["問い合わせ", "問合せ", "問い合せ"],
    ["受付", "受け付け"],
    ["取り扱い", "取扱い", "取扱"],
    ["打ち合わせ", "打合せ"],
]
