# Cross Concerto: English translation guide

## Task format
- Input: `_tl/text/<scene>.json` has `{"file", "lines": [{"k", "s", "jp", "cn"}]}`.
  - `k` is the line key, `s` is the speaker (JP name; `null` means narration; `[CHOICE]` means a menu choice).
  - `jp` is the source text. `cn` is the official Simplified Chinese translation. Use it only as a reference when the Japanese is ambiguous. Translate from the Japanese.
- Output: `_tl/text_en/<scene>.json`, one JSON object `{ "<k>": "<English>", ... }` with **every** key, in order, UTF-8.
- Validate with `python -I _tl/tools/check_en.py <scene>` and fix everything it reports.

## Style
- Write natural, fluent, idiomatic English that is faithful in meaning and tone, and reads like a professional VN localization. Avoid literal, stiff, or MTL-style phrasing. Restructure sentences freely, but never add or drop information.
- Narration is Satoru's first-person past tense, unless a scene clearly uses another narrator (a flashback or another character's POV). Keep the voice consistent within a scene.
- Characters' speech should sound like them: Ruri is polite, composed, and dryly teasing. Satoru is laconic and blunt. Casual characters use contractions and casual speech. Keep register differences, such as keigo, as formal or polite English.
- Use contractions naturally in dialogue.
- Read the whole file first, so pronouns, gender, and context are right. The `s` field tells you who is speaking.

## Formatting rules
- Dialogue is wrapped in JP 「…」. Render it as “…” (curly double quotes). Inner 『…』 becomes ‘…’, or “…” for titles and emphasized terms. Narration has no quotes.
- …… / … becomes `...` (three ASCII dots, no spaces before). ―― / — becomes `—` (one em dash). ！？ becomes ?!; ～ is dropped, or rendered as a tone.
- Keep control tokens exactly as they are, in the same count and order: `\k` (wait for click) and `\x`. They are literal backslash sequences; in JSON write them as `"\\k"`.
- Never insert line breaks (`\n`); the tooling wraps lines.
- No Japanese characters in the output, except ♪.
- Length: the text box fits about **200 characters**. Keep each line at or under 200 if you can; the hard limit is **230**. Be concise when the source is long.
- Choices (`[CHOICE]`): a short phrase in the same style as the original menu option.
- Onomatopoeia and SFX: translate the meaning (“Phew...”, “Hmm?”, “Ugh...”), or use a natural English interjection.

## Names and honorifics
- Use Western order (given name first) when a full name appears: Satoru Yaegaki.
- Keep the honorifics -san, -kun, -chan, -senpai, -sensei, and -sama when the Japanese uses them. A bare name stays bare.
- Family address terms: 兄さん/お兄ちゃん/兄様 (used toward Satoru) become “Nii-san”, “Onii-chan”, and “Nii-sama”, matching the original form. Ruri calls Satoru “Nii-san”.

| Japanese | English | Notes |
|---|---|---|
| 八重垣悟 | Satoru Yaegaki | protagonist, has a prosthetic right arm (義手) |
| 八重垣瑠璃 | Ruri Yaegaki | Satoru's younger sister |
| 稲田鏡花 | Kyouka Inada | |
| 初芝未来 | Mirai Hatsushiba | student council president (生徒会長) |
| 初芝香苗 | Kanae Hatsushiba | teacher, Kanae-sensei / Hatsushiba-sensei |
| 西ノ宮透子 | Touko Nishinomiya | |
| 姫様 / ひめさま | “the Princess”; “Princess” as a form of address | what Kyouka, servants and villagers call Ruri |
| 松田さん | Matsuda-san | Ruri's butler-like servant |
| 蔵 | the storehouse | where young Satoru was kept |
| 忌み子 | the cursed child | |
| 失敗作 | failure | how Satoru calls himself |
| お手伝いさん | housekeeper | not the same as メイド (maid) |
| 寮母さん | the dorm mother | |
| くすくす / ふふ | “Hee hee” / “Fufu” | laughs |
| 予習 (Ruri previewing the future) | ‘preview’ (“preview” in narration) | |
| 未来視 / 予知 / 予知能力者 | future sight / precognition / precog | |
| オカ研 | the Occult Club (short for the Occult Research Club) | |
| 生贄 | sacrifice | |
| 巫女 | shrine maiden | |
| 瑠璃様 | Ruri-sama | |
| 再開発地区 | the redevelopment district | |
| お化けの森 / おばけの森 | the Ghost Forest | |
| 奈落 | the Abyss | the ritual place; capitalized |
| 柊 (plant) | holly | the city/academy names stay Hiiragi / Hiiragimiya |
| 書庫 | the library | the room in the Saijou house |
| 依代 / 依り代 | vessel | 器 = receptacle |
| タマ | Tama | Rito's name for Sakimitama |
| 姐さん (thugs about Rito) | Big Sis | |
| 先輩 (bare, as address) | Senpai | Mirai/Touko are “Senpai” to Satoru |
| オカルト研究会 | the Occult Research Club | |
| 寮監 / 寮長 | dorm supervisor (teacher) / dorm head (Mirai) | |
| 兄バカ | overprotective big brother | |
| 肝試し | test of courage | |

Already used in finished scenes, so keep them consistent: Kyouka calls Satoru “Satoru-san” in public and “Satoru-chan” in private; Touko and Mirai say “Satoru-kun”; Ryuuta says “Ruri-chan” and “Kyouka-chan”. Use “...” for …… and “......” for a long ………… pause. Thoughts in （） stay in parentheses.
| 神凪莉都 | Rito Kannagi | 神凪家 = the Kannagi family |
| 中野綾 | Aya Nakano | |
| 西条美加 | Mika Saijou | 西条家 = the Saijou family |
| 藤波竜太 | Ryuuta Fujinami | |
| 土橋健吾 | Kengo Dobashi | classmate |
| 倉上進矢 | Shinya Kurakami | |
| 夕月小夜璃 | Sayori Yuuzuki | |
| 犬神先生 | Inugami-sensei | |
| 眞知 | Machi | |
| 朔 | Saku | |
| 永久子 | Towako | |
| 岩動 | Isurugi | |
| 仁科 | Nishina | |
| 西城 | Saijou (different kanji from 西条; same reading) | |
| 柊市 | Hiiragi City | |
| 柊宮学園 | Hiiragimiya Academy | |
| 御津上市 | Mitsukami City | |
| 天都原学園 | Amatsuhara Academy | |
| 見鬼 | Kenki (“the seeing eye for demons”) | spirit-sight ability; gloss on first appearance only |
| 荒御魂 | Aramitama | the rough/violent spirit; also a character name |
| 和御魂 | Nigimitama | |
| 幸御魂 | Sakimitama | |
| 奇御魂 | Kushimitama | |
| 四霊四魂 | the Four Souls (shikon) | |
| 御魂 | mitama (soul/spirit) | |
| 生徒会長 | student council president | |
| 義手 | prosthetic arm | |
| オカルト | the occult | |
| メイド | maid | |

Speaker name labels (`s`) are mapped separately, so you don't translate them.
