## [Chưa phát hành]
- `factory pack` trả thêm `advisories` (cảnh báo của cổng chấm, như `PII_NAME_SENSITIVE`, `PII_PHONE`), trước đây bị bỏ rơi. Chỉ là cảnh báo, không đổi `status` hay mã thoát.
- Bốn loại bài theo độ dài (cực ngắn, ngắn, dài, cực dài): `gate --length`, `judge --length` (MCP: `length`), ô `length` trong phiếu viết. Không chọn thì kết quả như cũ.
- Bài cực ngắn khi chọn loại (tham số hoặc phiếu) được `gate` chấm theo `micro_social`; `judge` giữ nguyên. Số đo và giới hạn: `references/nguoi-that-va-ai.md`.
- `write-prompt --mode lean` (CLI & MCP `write_prompt.mode`): chế độ prompt gọn bỏ 4 bảng thống kê cơ học (thói quen viết, spacing, typography, cụm cửa miệng) gây gồng khi học giọng, chỉ giữ 3 bài mẫu thật, `raw_words`, khóa cặp xưng hô, `edit_memory`, top cụm cấm và mức trần tiếng đệm/emoji; bổ sung quy tắc giữ lời thoại trực tiếp và cấm giải thích miếng hài / từ nối biên tập trong `rules/human_voice.json` và bước `cut`.
- Cập nhật số đo so mù đầy đủ trong `references/nguoi-that-va-ai.md` (thêm `GPT-6.3 Astra` 41/50 → 36/50, kết quả chấm độc lập từng bài 73,8% so với 72,6% bài người thật, và pilot 19 cặp `--mode lean + cut`: 18/19 so song song nhưng 15/19 thích đọc hơn bài gốc).
- Bổ sung mục `6.4` nguyên tắc viết bài bán hàng ít tương tác nhưng chuyển đổi cao (ẩn danh 100%, Zero-Leak) trong `references/chuyen-doi-va-ke-chuyen.md`.

### Câu "Tui rút ra một điều hơi quê" bị chặn cả ở bài dài
- Từ 7.2.0, `HV1` xuất hiện đúng một lần trong bài trên 800 từ thì chỉ cảnh báo, nên câu báo trước kèm tự chê lọt cả `gate` lẫn `judge`. Giờ có từ tự chê ("quê", "sến") hoặc rào đón ("hơi ngược", "nghe kỳ", "nhỏ thôi") thì chặn ở mọi độ dài. Câu báo trước không tự chê ("Tui rút ra một điều.", "một sự thật phũ phàng.") vẫn chỉ nhắc ở bài dài như cũ.
- `HV1` nhận ra câu này theo nhóm từ (động từ, số đếm, danh từ, từ tự chê) thay vì đúng một khuôn, nên bắt thêm các cách viết từng lọt ở cả bài ngắn: "nhận thấy một điều hơi quê", "4 điều hơi quê", "một vài điều hơi quê", "phát hiện một điều hơi quê", "hơi quê nhưng thật".
- Ranh giới và phần máy không thấy: `references/nguoi-that-va-ai.md`.

## [7.2.1] — 2026-12-23
### Dọn trùng khóa sau merge & sửa số liệu tài liệu
- Gộp khóa trùng trong `blank_brief` (`consent`, `raw_words`) và `BRIEF_SCHEMA` MCP (`raw_words`); giá trị giữ nguyên, chỉ bỏ bản lặp.
- Sửa số liệu phát hành cho khớp mã: CLI **31 lệnh**, **118 luật**; cập nhật `SKILL.md`, `README.md`, `.claude-plugin/marketplace.json`, docstring CLI và mô tả Đường viết trong mục 7.2.0.
- Không đổi hành vi runtime; toàn bộ test và benchmark giữ nguyên kết quả.

## [7.2.0] — 2026-12-23

### Chữ nghe như người thật — phiếu trước khi viết, 21 dấu "nghe là biết AI", chấm cả bài
- **Đổi cách dùng:** `unslop write-prompt` (và MCP `write_prompt`) dừng lại khi phiếu thiếu một trong 6 ô `topic`, `facts`, `audience`, `reader_mind`, `own_view`, `insight`, hoặc trả lời chung chung. Trước đây chỉ cần `topic`.
- **Đường viết:** 19 cách viết rút từ bài người thật (mở rộng lên 26 cách và 9 kênh ở mục tầng cách nghĩ bên dưới), mỗi cách có số bài ủng hộ, trường hợp ngược lại, và ghi rõ cái nào còn là giả thuyết; ban đầu chia theo 5 kênh `post`, `caption`, `visual_text`, `script`, `message`. `--voice` không còn bắt buộc. Có mức trần cho tiếng đệm, emoji, chữ tiếng Anh khi học theo giọng.
- **Đường chấm:** `HV1`–`HV20` bắt câu nghe là biết AI (báo trước bài học, câu đối AI với người, "Khoan." đứng một mình, gọi AI là "máy", bài nào cũng kết bằng câu hỏi…), `HV21` chấm cả bài (không đếm viết tắt, "haha", dấu chấm cuối, vì bài AI giả được ngay). Dòng nào mang `blocks_publish` thì trượt cả `gate` lẫn `judge`. Thêm `--brief`, `--recent` cho hai lệnh này. `judge` giờ cũng đọc `.unsloprc.json` và nhận `--config` như `lint` và `gate`.
- **Bớt bắt oan:** cổng 1 hiểu "24 ổ", "3 thùng"; tiếng Anh nhận chi tiết cụ thể đúng hơn; một đoạn dài lẻ loi không còn bị phạt; bài rõ giọng người thì lỗi trình bày lặt vặt hạ xuống mức nhắc.
- **Bài mẫu viết lại:** 3 mẫu trong `bai-viet-chuan-xin.md`, 3 bản trong `vi-du-1-chu-de-5-goc.md`, mẫu `TPL-25`, 4 cặp gen-eval và vài ví dụ đọc ra giống AI. Lời khuyên "mở bằng mốc giờ" đã gỡ.
- Số đo, cách đo và phần chưa biết: `references/nguoi-that-va-ai.md`.

### Tầng cách nghĩ, kênh email/comment/group & bước cắt cho `write-prompt`
- `write-prompt` thêm phần cách nghĩ (đường đi của ý, thói quen) cho bài đăng, caption, kịch bản.
- Thêm kênh `email` cùng 6 cách viết rút từ thư marketing (đều là giả thuyết, chưa có số mở thư).
- Sửa hai lời dặn đi ngược bài người thật: cấm lời khuyên cuối bài, cấm nói thẳng điều mình tin.
- Thêm bước cắt: cảnh nhỏ, câu rào đón, tâm trạng tự thêm.
- `write-prompt --step lineup|revise|cut` (MCP: `write_prompt` với `step`, `draft`, `tells`): trộn bản nháp vào giữa bài thật để tìm chỗ lộ, viết lại theo chỗ lộ, hoặc chỉ xoá.
- Phiếu nhận thêm `raw_words` (lời người đứng tên tự gõ). Thêm kênh `comment` (cần `parent_post`) và `group_post`.
- `corpus refresh` thêm bài mới vào kho đang có rồi dựng lại Voice Pack.
- `eval-gen --blind-pairs` và `--blind-score` để đo lại tỉ lệ bị nhận ra bằng cùng một cách.
- Sổ nguồn dấu hiệu văn AI 2026: `references/nguon-dau-hieu-ai.md`.
- Giới hạn: so mù 50 bài để dành, model chấm vẫn nhận ra 46 đến 50 trên 50 bài viết bằng skill, tuỳ model viết. Chưa đạt mức dưới 35 trên 50.

### Bài ngắn — che danh tính, GIỮ/GỌT, khẩu hiệu ba nhịp, Threads, `consent`, `raw_words`
- Cảnh báo (không làm trượt) khi bài có số điện thoại, địa chỉ nhà, hoặc họ tên đủ đi kèm chuyện nợ, bệnh, khiếu nại.
- `judge` in thêm hai dòng GIỮ / GỌT trích đúng câu; cảnh báo câu báo bài học và khẩu hiệu ba nhịp (bài tối đa 180 chữ).
- Kênh mới `threads` (`--channel threads`): mốc 80–100 chữ, trần 180, giới hạn 500 ký tự, báo số ký tự.
- Phiếu thêm hai ô không bắt buộc `consent`, `raw_words`.

### Content-factory — `factory brief` / `factory pack`
- `unslop factory brief` nhận request kèm `mix.json`, trả prompt viết bài hoặc danh sách ô còn thiếu kèm câu cần hỏi.
- `unslop factory pack` chấm bản nháp, đạt thì trả gói bàn giao dạng nháp cần người duyệt. Hợp đồng: `docs/factory-contract.md`.

### Judge relay — giữ gu và giữ giọng khi soát bịa
- C4 trong câu phê phán hoặc thuật lời được giữ dưới dạng cảnh báo, không chặn cổng 2. HV1 đúng một lần trong bài trên 800 từ, không kèm HV2/HV3/HV21, chỉ cảnh báo; không hạ ngưỡng chung.
- `write-prompt --format bai-hoc`: mục 2–4 câu, nhận định → chuyện thật có số → cảnh/hệ quả; thiếu chuyện bớt mục; kết một câu hỏi cụ thể. `--khen TỆP --che TỆP` đọc mẫu cục bộ, cấm mượn ý/hình ảnh, không lưu mẫu.
- `fact-check-prompt --facts TỆP --draft TỆP`: in đề cho model khác trích nguyên văn cụm gán bịa, rồi đề cho người viết chỉ sửa đúng cụm, giữ nguyên mọi câu khác; không gọi mạng/model.
- `judged TỆP.jsonl`: bảng đối chiếu gate với nhãn khen/che cục bộ; exit khác 0 khi lệch nhãn hoặc dữ liệu lỗi. Không đưa dữ liệu nhãn riêng vào gói công khai.

## [7.1.0] — 2026-12-20
### Voice Pack v2 (User-DNA Deep Learning: Text, Spacing, Typography, Signature & Edit-Diff), 115 Luật, 12 Bài Viết Mẫu Chuẩn Xịn & Audit 10 Subagent Độc Lập
- **Voice Pack v2 (`unslop.voice_pack.v2` — tương thích ngược 100% `v1`, `scripts/unslop_voice.py`):**
  - **Học 1 lệnh đa nguồn (`unslop voice-pack learn <label> <file|folder>...`):** nuốt trực tiếp `.jsonl`, `.json`, `.csv` (UTF-8 BOM/đa dòng), `.md` (bảo toàn YAML frontmatter, code fence, Setext H2, bảng Markdown), `.txt` hoặc thư mục hỗn hợp; khóa chặn symlink/FIFO/tệp nhị phân.
  - **Học sâu toàn diện DNA người viết:** `spacing_dna` (dòng đơn `\n` vs dòng trống `\n\n`, nhịp đoạn, danh sách, kiểu bố cục), `typography_dna` (`...`, `—`/`–`, `(...)`, `:`, `!`, `?`, viết thường đầu câu, emoticon văn bản `:))`/`:v`), `signature_phrases` (4 vai + lọc phân tán chủ đề + cổng anti-slop) kèm tự đề xuất `protect_candidates`, và `moves_by_format` tách riêng theo `micro`/`short`/`long`/`sales`.
  - **Học trực tiếp từ tay người dùng sửa bài (`unslop voice-pack learn-edit` & MCP `voice_pack_learn_edit`):** rút `edit_bans`, `edit_replacements`, `spacing_deltas`, `punctuation_deltas`, `pronoun_shifts` và `contrastive_pairs` (SHA-256 dedup + MMR, khử PII/secret trước khi diff, không học nhầm con số dữ kiện thành cụm cấm); tự bảo toàn `edit_memory` qua các lần rebuild (trừ khi bật `--reset-edits`).
  - **Nâng cấp `write-prompt` & `build_rewrite_prompt`:** tự bơm 5 chỉ dẫn spacing, typography, cụm cửa miệng, cụm cấm học được và cặp đối chiếu `contrastive_pairs` theo định dạng & độ trùng chủ đề.
- **Tích hợp `voice_fidelity` (0–100) vào Judge, Pairwise & Rewrite Loop (`scripts/unslop_judge.py`):**
  - 5 trục con liên tục không điểm gãy (`spacing_layout`, `typography_punctuation`, `cadence_rhythm`, `voice_markers`, `ban_and_edit_discipline`) + bộ gác chép nguyên văn 8-gram (`copy_guard`) ngay trong bộ nhớ.
  - Nối `--voice <label>` vào `unslop judge`, `unslop pairwise`, và `voice_label` vào MCP `unslop_judge`, `unslop_pairwise_judge`, `unslop_rewrite_loop`; bổ sung `unslop voice-pack fidelity` và MCP `unslop_voice_fidelity`.
- **115 luật (+3 luật 2026 0%-FPR) & vá toàn diện lõi từ audit 10 subagent:**
  - Thêm 3 luật mới 0%-FPR: `G4_STAGED_SELF_QA_PIVOT_2026`, `G4_META_THESIS_COLON_2026`, `A8_SAVE_BOOKMARK_BAIT_2026`.
  - Vá dấu nháy cong Unicode `’` (`\u2019`) ở bộ luật tiếng Anh; vá chuẩn hóa Unicode NFC toàn hệ thống (chống trượt trên macOS NFD); vá `PII_PHONE_RE` không nuốt số tiền tỷ (`20.000.000.000`) và không gộp xuống dòng `\n`; vá `split_sentences` không làm hỏng `"v2.0"`; vá `EN_SLOP_WORDS` miễn mã kỹ thuật (`mutex.unlock()`, `Keycloak realm`) & `IMG_SLASH_FRAME` miễn đường dẫn `/healthcheck/`; vá lỗ hổng 1-từ trong `protect_list`; vá 4 lỗi phân loại trục & điểm gãy tại 85.0 trong `unslop_judge.py`; vá `_doc_structure_meta` trong `unslop_corpus.py`.
- **Bảo mật MCP `--public-safe` (vá 2 lỗ hổng P1 + 1 P2, 38 tool / 33 trong `--public-safe`):**
  - Khóa chặt `unslop_corpus_list(persona_slug=...)` theo `UNSLOP_PUBLIC_PERSONAS`; `_resolve_persona_arg` chặn đường dẫn `.json`/`/` và fail-closed; truyền `include_custom_tells=(not public_safe)` cho `unslop_match_archetype`; lọc sạch exemplar/CTA/copy_guard trong `unslop_voice_fidelity` và `unslop_judge(..., include_rewrite_prompt=True)` khi chưa mở `UNSLOP_PUBLIC_EXEMPLARS`.
- **Kho 12 Bài Viết Mẫu Chuẩn Xịn (`references/bai-viet-chuan-xin.md`):**
  - 12 bài sáng tác gốc 100% bởi AgentSea (Zero-Leak) phủ đủ `micro_social`, `AR-01`, `AR-06`, `AR-11`, `AR-13`, `AR-14`, `TPL-26` Email 1-1, `TPL-27` Landing 5s, `AR-09` Reels 45s, `AR-10` Carousel 5 thẻ, `TPL-20` Copy 2 lớp và bài luận kỹ sư tiếng Anh — **12/12 bài đạt `SlopScore=0`, `Judge Grade S`, `Gate PASS 5/5`, `0` cờ Gen-5**; đồng thời cập nhật Ví dụ 5 (`references/vi-du-mau.md`) và Bản 2 `AR-03` (`references/vi-du-1-chu-de-5-goc.md`) lên chuẩn Grade S.
- **Kiểm định mở rộng:** `evals/evals.json` **105/105 ca** (`F1=100.0%`, `FPR=0.0%`), `benchmarks/content_craft_corpus.json` **120/120 ca**, `benchmarks/gen_eval_prompts.json` **18/18 cặp**, kiểm thử E2E User-DNA & 12 bài mẫu chuẩn xịn trên cả Python 3.9 và Python 3.11.

## [7.0.0] — 2026-12-20
### Hoàn Thiện Trọn Vẹn Kiến Trúc v7 (`Learn → Write → Judge` — Đủ 4 Lát Cắt), 112 Luật, 120-Case Craft Benchmark & 18-Pair Fixed Gen-Eval
- **Lát cắt 1 — Bộ phát hiện Soft-Slop Gen-4 (`G4-*`), `anchor_density` & No AI Slop Manifesto 2026 (`112` luật):**
  - Bổ sung 7 luật Soft-AI Gen-4 (`G4_REVEAL`, `G4_SECTOR_OPENER`, `G4_NOT_X_BUT_Y`, `G4_TRIAD`, `G4_ABSTRACT_OPENER`, `G4_SCENE_CLICHE`, `G4_NO_ANCHOR`) + 4 luật No AI Slop Manifesto 2026 (`EN_CLAUDISMS_2026`, `G4_TROPE_CROWNING_LINE`, `G4_TROPE_STAPLED_AFTERTHOUGHT`, `G4_TROPE_ECHO_AND_SWAP_COMMENT`) + 4 luật micro-craft thực chiến (`A7_CLICKBAIT_EMPTY_HOOK`, `A8_COMMENT_KEYWORD_BAIT_VN`, `G4_SOFT_TRANSITION_FILLER_VN`, `G4_LINKEDIN_BROETRY_VN`), nâng cấp `G4_FICTIONAL_THIRD_PERSON_SHOP` bắt thêm biến thể có ngành hàng/địa điểm xen giữa.
  - Corpus Slop Hygiene trong `unslop_corpus.py`: cảnh báo tỷ lệ nhiễm slop khi ingest và giảm hạng bài mẫu dính slop trong `retrieve_exemplars`.
  - Vá toàn bộ 12 phát hiện P1/P2 từ review độc lập (bảo toàn tệp sẵn có khi re-ingest, khóa symlink ở Voice Pack & Persona, redact token secret có dấu gạch nối, chuẩn hóa tọa độ G4 & tiền gom nhóm `1.250.000đ`, chống bậc hai trong triad, validate nested schema MCP, bảo vệ câu phủ định RED1, vá `humanize_line_audit` đọc đúng `suggestion` và nối `corpus_label`).
- **Lát cắt 2 — Voice Pack Learner & Exemplar-Grounded Write Prompt (`scripts/unslop_voice.py`):**
  - `unslop voice-pack build|show`, `unslop write-prompt` và MCP `voice_pack_build` / `write_prompt` (MMR đa dạng trên 4 nhóm `micro`/`short`/`long`/`sales`, 6–10 gạch đầu dòng `moves.bullets`, log-odds `learned_bans` và `k` bài mẫu BM25).
- **Lát cắt 3 — 6-Axis Craft Judge, Dual-Order Blind Pairwise Judge & 3-Round Rewrite Loop (`scripts/unslop_judge.py`):**
  - `unslop judge`: chấm hợp nhất 6 trục nghề viết (`word_sentence`, `hook`, `bait_cta`, `layout_cadence`, `anchor_specificity`, `format_fit`) + Linter G4 + Gen-5 De-Polish + tùy chọn Corpus Fit/Humanness + kế hoạch phẫu thuật từng dòng (`surgical_rewrite_plan`).
  - `unslop pairwise`: so sánh cặp mù 2 chiều A↔B (bất biến vị trí 100%, 0% Position Bias), kiểm bảo toàn dữ kiện Trước → Sau (miễn trừ thông minh riêng số rác bên trong câu clickbait/bait/RED1 bị cắt bỏ, khóa chặt 100% số liệu thật), và xuất 2 gói prompt mù đảo chiều cho model khác họ chấm chéo.
  - `evaluate_rewrite_loop()` & MCP `unslop_rewrite_loop`: theo dõi vòng lặp sửa tối đa 3 vòng, chọn vòng tốt nhất và dừng sớm ngay khi đạt chuẩn hoặc phát hiện tụt/rơi dữ kiện.
- **Lát cắt 4 — Bộ Đánh Giá 3 Tầng Tái Lập (`unslop benchmark --suite all`):**
  - Eval Suite (`evals/evals.json`): **101/101 ca đạt** (F1=100.0%, FPR=0.0%).
  - Micro-Content Craft Benchmark (`scripts/unslop_content_bench.py`, `benchmarks/content_craft_corpus.json`): **120 ca** (60 Golden / 60 Adversarial × 6 tầng × 10 thể loại) — F1=100.0%, FPR=0.0%, Contract 120/120, Slop Margin **+33.23**, Craft 6-Axis Margin **+29.19**, latency < 1ms/tệp.
  - Fixed Generation & Blind Pairwise Eval (`scripts/unslop_gen_eval.py`, `benchmarks/gen_eval_prompts.json`): **18 cặp Trước/Sau** × 6 kênh — Win **18/18 (100%)**, A↔B **100%**, Fact Preservation **100%**, JudgeScore **49.47 → 99.83 (+50.37)**.
- **CLI & MCP:** **28 lệnh CLI** (`+judge`, `+pairwise`, `+eval-gen`, `benchmark --suite eval|craft|gen|all`) và **36 công cụ MCP** (`32` trong `--public-safe`: `+unslop_judge`, `+unslop_pairwise_judge`, `+unslop_rewrite_loop`).

## [6.4.0] — 2026-12-15
### Nâng Cấp Khung Cấu Trúc (`writing_blueprint`), Nối Gate 6 vào MCP `unslop_gate` & Chặn Soft-AI Nhật Ký (`G3O..G3Q`)
- **90 luật tích hợp (`17` luật Lá Chắn Soft-AI Thế Hệ 3 `G3A..G3Q`):**
  - Bổ sung 3 luật phát hiện văn kể chuyện AI kiểu nhật ký an toàn (`G3_SAFE_DIARY_OPENER` `0.000%` FPR trên 4.401 bài thật), lặp liệt kê phiếm chỉ (`G3_VAGUE_PEOPLE_ANAPHORA` `0.523%` FPR), và kết bài tản văn êm ái (`G3_SAFE_TIDY_WRAPUP` `0.000%` FPR).
- **Corpus Style Engine & `writing_blueprint` (`scripts/unslop_corpus.py`):**
  - Bổ sung `structure_dna` (hook, layout, closing profile) vào hồ sơ corpus và `writing_blueprint` (khuôn hành động 7 phần, 0% văn bản gốc) vào `style_card`.
  - Bổ sung `structure_alerts` và gợi ý hành động cụ thể (`action`) trong `corpus_fit`; giảm điểm bài mẫu dính mở bài G3 khi truy xuất `retrieve_exemplars` (kèm tùy chọn `target_words`).
  - Mở rộng 8 đặc trưng cấu trúc & chống nhật ký AI vào `HUMANNESS_FEATURES` (giữ nguyên 47 `FEATURE_NAMES` tương thích hồ sơ corpus).
- **Nối Cổng 6 vào MCP `unslop_gate` & Tối ưu `unslop_corpus_list` (`scripts/unslop_mcp.py`):**
  - `unslop_gate` nhận thêm `corpus_label` và `check_humanness` (chạy đủ 6 Cổng, giữ bảo mật `--public-safe` không rò `copy_risk`, chuỗi 8-gram hay `model_path`).
  - `unslop_corpus_list` hỗ trợ lọc `label` và `summary_only=true` để tiết kiệm ngữ cảnh tác vụ viết.

# Lịch sử phiên bản (`CHANGELOG.md`)

## [6.3.1] — 2026-12-15
### Lá chắn văn "kể chuyện AI mềm" (6 luật `G3I`..`G3N`) & đặc trưng humanness mới
- **6 luật G3 mới (`social`/`micro_social`/`sales`, phần lớn cả `script`):** `G3_VAGUE_PLURAL_OPENER` (câu đầu bài "Có những cái tên/người/thứ…", được miễn khi 2 câu đầu có mốc cụ thể; tính vào Cổng 3), `G3_IMAGINE_SCENE_CUE` ("Hình dung một buổi…" ở đầu câu), `G3_EXPLAINER_SIMILE_PAIR` ("X giống như … . Có thứ …, có thứ …"), `G3_SYMMETRIC_MORAL_CLOSE` (câu chốt đoạn "Còn …, hãy để … tự …"), `G3_FAKE_SELF_CORRECTION` ("Lúc đầu mình định … Nhưng … mình thấy"), `G3_IMAGE_NOTE_LEAK` (dòng "Gợi ý ảnh:" lẫn trong bài — lỗi cứng, trượt Cổng 2 và Cổng 4; `script` không bị bắt vì kịch bản được ghi chú hình).
- **Tỷ lệ bắt nhầm đo trên 3.205 bài người thật (13 nguồn, gồm 2.501 bài tiếng Việt):** mỗi luật ≤ 0,28% số bài tiếng Việt, cao nhất 0,58% ở một nguồn (`G3_VAGUE_PLURAL_OPENER`); chỉ 0,04% bài tiếng Việt đổi từ đạt sang trượt Cổng 2 và 0,28% ở Cổng 3.
- **Humanness: 5 đặc trưng "văn vẻ" mới** (tỷ lệ đoạn ≥ 3 câu, so sánh "giống như/như thể", "hình dung/tưởng tượng", câu mở phiếm chỉ, đoạn kết hai vế "Còn …"). Chỉ `train-humanness`/`score-humanness` dùng; hồ sơ corpus và mô hình `calibrate` giữ nguyên bộ đặc trưng nên không phải nạp lại kho. Mô hình humanness huấn luyện ở 6.3.0 vẫn chấm được.

## [6.3.0] — 2026-12-15
### Corpus Style Engine: học văn phong người thật từ kho bài riêng (`unslop corpus` · Cổng 6)
- **`scripts/unslop_corpus.py` (zero-dependency):** nạp kho bài JSONL (`text` + `likes`/`comments`/`shares`) vào `$UNSLOP_HOME/corpora/<label>/` (nhãn `[a-z0-9_-]{1,40}`); `profile.json` chỉ chứa phân vị p10..p90 của ~50 đặc trưng văn phong tiếng Việt (toàn kho & top 20% tương tác) + Burrows mean/std hư từ, văn bản gốc nằm riêng ở `docs.jsonl` (quyền `0600`) và băm 8-gram ở `shingles.bin`.
- **Chấm bản nháp:** `corpus fit` (điểm 0–100 hiệu chuẩn trên bài thật mà hồ sơ chưa thấy + gợi ý sửa ngắn), `corpus exemplars` (BM25 unigram/bigram + cộng điểm log-tương tác), `corpus copy-risk` (tỷ lệ 8-gram trùng kho, cờ khi > 15%), `corpus train-humanness`/`score-humanness` (hồi quy logistic chuẩn hóa thuần Python, tách phân tầng train/validation/test seed cố định: ngưỡng p_human chọn trên validation giữ FPR ≤ 5%, AUC/FPR/TPR báo trên test riêng).
- **`corpus calibrate LABEL --negatives <AI.jsonl…> --others <nhãn…>`:** huấn luyện mô hình phân biệt riêng cho nhãn (~50 đặc trưng văn phong & cấu trúc — kết răn dạy, câu hỏi mời tương tác, bộ ba, câu đối xứng, độ so le câu trong đoạn, số tròn — + hư từ Burrows, chuẩn hóa gộp nhiều tác giả) với bài AI và bài các tác giả khác; khử trùng sha256 (NFC) và loại bài đối chứng trùng nhãn; kiểm định chéo 5-fold seed cố định, `fit = 100·p(đúng giọng)` dịch logit để ~90% bài out-of-fold của chính nhãn đạt ≥ 60 (chọn trên fold 1–4, báo tỷ lệ thật trên fold 0 giữ ngoài); gợi ý sửa ưu tiên đặc trưng có trọng số lớn; tiến độ in ra stderr. Chưa calibrate thì `corpus fit` giữ cách chấm theo khoảng cách phân vị.
- **Độ bền:** mô hình humanness/calibrate sai schema hoặc hồ sơ corpus từ phiên bản khác → `ValueError` gọn (CLI rc=2, không traceback); tương tác `NaN`/`Infinity`/âm → 0; `train-humanness` khử trùng và bỏ bài có ở cả 2 lớp (báo trong `metrics`); `--public-safe` không lộ đường dẫn mô hình.
- **Cổng 6 "Văn phong người thật":** `unslop gate --corpus LABEL --humanness` (hoặc `--humanness-model PATH`; API `run_publish_gate(corpus_label=, humanness_model=)`): trượt khi độ khớp < 60, chép nguyên văn quá ngưỡng, p_human dưới ngưỡng hoặc còn chỗ giữ chỗ chưa điền (`[cần bổ sung: …]`, `[...]`); khi có Cổng 6, Cổng 5 ghi "ĐẠT 5 CỔNG NỀN" và phán quyết cuối theo Cổng 6. Ở chế độ corpus, Cổng 2 không còn trượt vì "≥ 5 cảnh báo" (tiêu chí này làm trượt 45,1% bài người thật so với 18,6% bài AI; vẫn giữ lỗi cứng và trần SlopScore — xem `docs/decisions/2026-12-15-gate2-corpus-mode.md`). Không truyền thì kết quả giữ nguyên 5 cổng như 6.2.0.
- **Thẻ giọng `unslop corpus card LABEL [--json]`** (và field `style_card` trong `unslop_corpus_list`): ≤ 25 dòng tiếng Việt sinh từ `profile.json`, chỉ số liệu — dải p25–p75 nhóm top 20% (độ dài bài, chữ/dòng, chữ/đoạn, câu, xưng hô chính, tiểu từ, viết tắt/cười chữ, emoji, dấu câu, câu hỏi, cách kết) + tối đa 8 đặc trưng khác biệt rõ nhất so với đối chứng của `calibrate` (chênh chuẩn hóa |d| ≥ 0.2 theo std gộp, kèm chiều nhiều hơn/ít hơn và trung bình hai bên); không có văn bản gốc. Corpus nạp từ phiên bản khác vẫn được liệt kê với `style_card: null`, `stale: true`.
- **MCP 30 công cụ** (+`unslop_corpus_list`, `unslop_corpus_fit`, `unslop_corpus_exemplars`, `unslop_humanness_score`; 27 trong `--public-safe`): ở `--public-safe`, `UNSLOP_PUBLIC_CORPORA` chỉ mở số liệu (list + thẻ giọng, fit); bài mẫu nguyên văn (`unslop_corpus_exemplars`) và `copy_risk` trong fit (dò được văn bản gốc) cần thêm nhãn trong `UNSLOP_PUBLIC_EXEMPLARS` (mặc định rỗng = tắt); `persona_slug` cần có trong `UNSLOP_PUBLIC_PERSONAS`; khóa `model_path` tùy ý; mặc định không đặt biến thì giữ nguyên hành vi cũ. CLI 23 lệnh (+`corpus`).

## [6.2.0] — 2026-12-15
### Lá Chắn Soft-AI Slop Thế Hệ 3 (`G3_*`), Audit Bảo Mật P0/P1 (Gemini 4 Carbon) & `ContentBundle v1.1`
- **8 Luật Lá Chắn Soft-AI Slop Thế Hệ 3 Tiếng Việt (`G3_FAKE_NOSTALGIA_OPENER` .. `G3_EMPTY_ROUND_PCT` · nâng lên 81 luật tích hợp):**
  - Diệt tận gốc văn AI giả gần gũi: mở đầu phiếm chỉ (`"Có những ngày..."`, `"Có những lúc..."`, `"Mấy tháng nay nhiều anh em hỏi..."`), ẩn dụ đạo cụ gượng ép (`"Bạn cứ hình dung một căn bếp..."`, `"Nó giống hệt cái..."`), câu chuyển giả kịch tính (`"Nghe thì thấy lạ lắm"`), câu chốt triết lý đóng khung đối lập (`"... chưa bao giờ nằm ở ..., mà nằm ở ..."` chỉ bắt khi chốt đoạn bằng vế trừu tượng như `cách`/`tư duy`/`thái độ`), thảo mai chatbot dán trợ từ và từ dịch máy trái khẩu ngữ nghề.
  - Chống phạt nhầm người viết thật: câu mở `G3_FAKE_NOSTALGIA_OPENER` / `G3_PHANTOM_CROWD_OPENER` được miễn khi 2 câu đầu có mốc cụ thể (số, giờ, ngày như `tháng 3/2026`, địa điểm như `chợ Kim Biên`, `sạp số 12`, `quận 7`, lời thoại) và phần còn lại không xưng ngôi 2 chung chung (`bạn`, `mọi người`, `ai cũng`; `thằng bạn`, `bạn hàng`, `bạn bè`… là danh từ nên không tính); `G3_EMPTY_ROUND_PCT` được miễn khi có phép tính đầu-cuối (`"từ 5 tiếng còn 1 tiếng"`); bỏ các cụm đời thường `ngồi nhâm nhi ly cà phê`, `thử so cái … với`, `nói một cách đơn giản thì`, `không hẳn vì … mà vì`, `làm … không cần … chỉ cần`.
- **6 Bản Vá P0/P1 Từ Adversarial Review Độc Lập (Gemini 4 Carbon):**
  - Khóa cứng `--public-safe` (truyền `include_custom_tells=(not public_safe)` vào mọi công cụ MCP có chạy phân tích, gồm cả `unslop_compare` và `unslop_learn_corpus`; bounded `stream.readline` — dòng quá giới hạn được đọc bỏ tới `\n` trước khi báo lỗi — + max 16 headers chống OOM stdio; `lru_cache(maxsize=512)` cho regex cache).
  - Triệt ReDoS $\Theta(N^2)$ (`PROSE_COLON_RE` neo đầu–cuối, trần `MAX_TEXT_CHARS=120_000`; custom tells chỉ bị chặn khi lượng từ ngoài không có cận trên (`+`, `*`, `{n,}`) bọc nhóm đã có lượng từ không cận trên, luật bị bỏ được báo trong `skipped_rules` của report; `learn_from_corpus` bỏ qua bài mẫu quá `120_000` ký tự và đếm vào `skipped_long`; `unslop tell` dùng chung guard với bộ quét luật tùy biến); tăng tốc độ quét lên **`2.637 docs/s` (`2.99×`)**.
  - Bổ sung `VI_CONCRETE_RE` nhận số từ & mốc thực địa tiếng Việt (`"bốn năm"`, `"ba phần mềm"`, `"tối qua"`) chống rớt oan Cổng 1; sửa chuẩn `CAD_UNIFORM_RHYTHM` cho bài ngắn `55–110` từ; sửa dải chữ hoa tiếng Việt trong `TITLE_CASE_HEADING_RE`; khóa `allowlist` theo ranh giới từ; đưa vi phạm `never_say` / `dialect` vào Cổng 5; thêm `"editorial_watercolor"` vào MCP enum.
- **`ContentBundle v1.1` (100% tương thích ngược `unslop.content_bundle.v1`):** bổ sung `bundle_minor: "1.1"`, `bundle_id`, `export_ready`, tự che `RED3_SECRET_LEAK` trước khi tạo `image_prompt_en`, cắt lặp headline ở `visual_slides[]`, `render_tokens` cho `unslop-visual` và `tts_profile` (`engine: "vieneu-tts"`) + `start_ms/duration_ms/pause_after_ms/tts_text` cho `unslop-video`.
- **Tâm lý & Bản địa hóa Quốc tế (`references/tam-ly-va-ban-dia-hoa-quoc-te.md`) + Nâng kho mẫu lên `27 Template × 10 Mảng` (`TPL-26` & `TPL-27`):** tích hợp 100% ẩn danh kỹ thuật Email 1-1 / Zalo OA 4 nhịp không ép mua (`TPL-26`), Website / Landing 5 giây đầu & gỡ 4 tầng phản đối theo Khung 4 KHÔNG (`TPL-27`), Short-form Social / Threads độ vênh hai trục, tâm lý Video YouTube / Bài dài 6 nhịp và Bảng 12 Điều Cấm Tuyệt Đối chống Soft-AI Gen-3.
- **Kiểm định mở rộng:** `51/51` unittest, `71/71` evals (`F1=100.0%`, `FPR=0.0%`; mỗi luật `G3_*` có ít nhất 1 ca sạch), `57` mã băm SHA-256 Zero-Leak.

## [6.1.0] — 2026-12-15
### Chuẩn Hóa Toàn Bộ Hệ Sinh Thái sang Apache-2.0 + `TRADEMARKS.md` & Khuôn Mẫu Hybrid Chuyên Sâu Gần Gũi (`AR-14` · `TPL-25`)
- **Chuyển toàn bộ giấy phép sang `Apache-2.0` + `NOTICE` Section 4(d) + `TRADEMARKS.md` (Open-Core Ecosystem Standard):**
  - Toàn bộ mã nguồn, gói cài đặt, CLI, MCP server, manifest đa agent và tài sản hình ảnh thống nhất dưới **Apache License 2.0** (Copyright 2026 AgentSea).
  - Bổ sung **`TRADEMARKS.md`** & nâng cấp **`NOTICE`** theo Apache-2.0 Section 4(d) + Section 6 để bảo vệ nhãn hiệu `AgentSea` / `Unslop` / hệ sinh thái `unslop-*` (`unslop-research` → `unslop-text` → `unslop-visual` / `unslop-video`) và bắt buộc giữ ghi nhận nguồn gốc khi fork/tái phân phối.
- **Khuôn mẫu Hybrid Chuyên Sâu Gần Gũi (`AR-14` + `TPL-25` + concept `deep_editorial_essay` + phong cách ảnh `editorial_watercolor`):**
  - Kết hợp đoạn lập luận đầy đặn `35–58` từ (2–4 câu liền mạch, **không chặt vụn 1 câu 1 dòng kiểu AI**) xen `15–20%` câu neo chuyển trục `≤10` từ với hơi thở gần gũi (`0` hashtag, `0` em-dash, gần như `0` dấu `!`, `0` dòng ALL CAPS, dùng `...` & `(...)`, `0%` kết bài bằng câu hỏi mồi tương tác).
  - Khung xương sống 1 Ẩn dụ vật lý đời thường + 1 Khái niệm đặt tên gọn sắc (Named Concept) + Reward áp dụng ngay + Giải áp cuối bài; sample minh họa 100% sáng tác gốc bởi AgentSea.
- **Mở rộng Cổng Zero-Leak (`tests/test_sanitize_and_integrity.py`):** nâng lên **52 mã băm SHA-256** + kiểm bắt buộc `TRADEMARKS.md` và tính nhất quán `Apache-2.0` trên toàn bộ repo & gói `.zip`.

## [6.0.0] — 2026-12-14
### Fullstack Content Base Việt Nam: Living Persona · Phương Ngữ 3 Miền VN · Market Viral Research & Đa Concept · Spy & Clone Văn Phong · `ContentBundle v1`
- **Living Persona & Adaptive Onboarding Interview (`scripts/unslop_persona.py`):**
  - Phỏng vấn ngược thích ứng 2 chế độ (`quick` 2 lượt · 6 câu / `deep` 4 lượt · 15 câu, tối đa 3–4 câu/lượt, tự bỏ qua câu đã biết).
  - **Protect-List Seam** (miễn luật mềm cho cụm cửa miệng đặc trưng nhưng **không bao giờ miễn Vùng Đỏ `RED-1..3` hay lỗi cứng**), **`never_say`**, **Story & Proof Bank**, **Confidence Zones**, **Edit-Diff Calibration** (tự học từ bản người dùng tự tay sửa nháp AI) và **Blind Voice Check** (`unslop persona check`).
- **Bộ Phương Ngữ 3 Miền Việt Nam (`rules/dialects_vn.json`):** 4 hồ sơ `north` · `central` · `south` · `neutral` kèm 2 luật kiểm định tự động độc quyền **`DIALECT_MIX_CLASH`** (chặn trộn tiểu từ vùng miền vô duyên, miễn trích dẫn trực tiếp) và **`DIALECT_CARICATURE_OVERLOAD`** (chặn giả giọng lố).
- **Competitor Spy & Clone Bất Kỳ Văn Phong Nào (`unslop spy` & `unslop persona clone` · MCP `unslop_spy_analyze` & `unslop_persona_clone`):** giải phẫu vi mô 8 lớp (độ dài/concept, viết thường-hoa, icon/cười chữ, dòng & khoảng cách, dấu câu `/100 từ`, câu đơn/phức & liên từ, đại từ & tiểu từ, tự nhận diện 3 miền), phân tầng TOP 20% Viral vs BOTTOM 50%, Counter-Positioning Playbook (clean-room) và sinh sẵn Living Persona JSON từ `.jsonl/.json/.csv/thư mục/URL` (hỗ trợ `APIFY_TOKEN` thuần stdlib).
- **Market Viral Research, 10 Concept Matrix & Thể loại thứ 10 `micro_social` (`scripts/unslop_research.py`):**
  - Bổ sung thể loại **`micro_social`** + khuôn **`AR-12`** + **`TPL-23`** cho **Status nền màu Facebook (5–28 từ)** & Threads 1-liner — xóa bỏ định kiến "bài dài mới viral".
  - Bổ sung **`AR-13`** & **`TPL-24`** (chưng cất ẩn danh 100% chuẩn *Tâm tình gần gũi & Triết lý đời thường ứng dụng*: 0 hashtag, 0 ALL CAPS, gần như 0 dấu `!`, giải áp cuối bài).
  - Mở rộng kho thực chiến lên **24 Template × 10 Mảng (`TPL-01..TPL-24`)**: thêm Threads VN, TikTok/Reels Caption + Pinned Comment, FB Group Seeding/Lead Magnet, Performance Ads 3 góc, Zalo OA/1-1, Copy 2 lớp & Visualize Image, YouTube Long Script, SEO/AEO/GEO.
- **Viral Editorial Depth & Living Slop Tells (`rules/rules.json` + `unslop tell`):** nâng lên **73+ luật tích hợp** (`LEX_GENERIC_TRANSITION_BRIDGE`, `LEX_BORROWED_AUTHORITY_2026`, `LEX_ENGAGEMENT_HOLLOW_PROMPT`), đo **Narrative Loop Closure** (khóa vòng mở–kết) và nạp dấu AI slop mới tức thì qua `~/.unslop/custom_tells.json` (có chặn ReDoS).
- **Hợp Đồng `ContentBundle v1` (`unslop bundle` / `unslop_export_bundle`):** từ 1 văn bản PASS 5/5 xuất ngay `fb_background_card`, **`visualize_image_brief`** (Art Director prompt + headline đã qua cổng `visual_text` + caption bổ trợ), `visual_slides[]`, `video_beats[]` 3 miền & `social_variants`.
- **CLI 22 lệnh & MCP 26 công cụ** (`--public-safe` mở 23 công cụ pure in-memory, khóa sạch ghi đĩa cục bộ & subprocess), **48 ca eval × 10 thể loại** (`F1=100.0%`, `FPR=0.0%`).

## [5.5.0] — 2026-12-14
### Bổ sung DNA Thực chiến TMĐT (`AR-11` + mảng `ecom-ops-commerce` với `TPL-13`, `TPL-14`) & Lớp Nền Chữ Gốc (Text-First Foundation)
- **Khuôn viết mới `AR-11` (`rules/archetypes.json` + `references/khuon-viet-va-spacing.md`):** Chưng cất định lượng ẩn danh 100% từ 108 bài viết thực chiến ngành TMĐT/vận hành sàn (`28.768` từ, nâng tổng bộ mẫu lên **657 bài thật**): 0 emoji tuyệt đối (`100%` tập mẫu), tiêu đề nén 2–10 từ chữ thường chuẩn câu (lượt chia sẻ gấp `3,5×`), 77% bài TOP 20% thuần chữ vượt trội về chia sẻ (`6,88×` tương tác tổng), nhịp câu linh hoạt `CV >= 0,43` / `bSD >= 12` và chốt Soft-CTA hài khô không mùi bán hàng.
- **Mảng thứ 7 `ecom-ops-commerce` + 2 Template thực chiến (`TPL-13` & `TPL-14` trong `rules/templates.json`):** Phân tích biên lãi P&L / chính sách sàn (`TPL-13`) và Case vận hành thực tế kèm Soft-CTA hài khô (`TPL-14`), nâng kho mẫu lên **14 Template × 7 Mảng**.
- **Cổng Zero-Leak nâng cấp (`tests/test_sanitize_and_integrity.py`):** Mở rộng lên 46 mã băm SHA-256 ngăn tuyệt đối rò rỉ tên cá nhân/tài khoản/thương hiệu nguồn mẫu vào bản public.
- **Kiến trúc Text-First Foundation Layer (`README.md`) & `unslop doctor` động:** Chuẩn hóa vai trò lớp nền chữ cho các plugin/MCP/CLI tuyến sau (ảnh visual, carousel, video) và tự động nhận diện số khuôn/mảng trong `unslop doctor`.
- **Khắc phục toàn diện sau kiểm định độc lập (Engine Correctness & Channel Compatibility):**
  - Chặn tuyệt đối văn bản rỗng / chỉ có khoảng trắng / thẻ màu rỗng (`EMPTY_CONTENT`) trên đủ **9/9 thể loại** ở `run_publish_gate()`.
  - Khắc phục triệt để độ bảo toàn `RULE_PREFILTERS` (chuẩn hóa khoảng trắng `\s+ -> ' '`, loại bỏ khoảng trắng thừa trước dấu câu, bỏ qua prefilter trên ký tự Unicode casefold đặc biệt) kèm bài kiểm vi sai `ON vs OFF` tự động.
  - Nâng cấp **Fact-Preservation Guard** (`unslop compare`) phát hiện thêm **đảo chủ thể số liệu cục bộ** (`swapped_context_facts`, vd `"A tăng 27%, B tăng 40%"` → `"A tăng 40%, B tăng 27%"`) và sai lệch số lần xuất hiện (`count_mismatches`).
  - Giới hạn Cổng 3 (Mở bài 3 giây) vào đúng vùng mở đầu, miễn phạt lời thoại trích dẫn trực tiếp trong thân bài, tinh chỉnh `SYN_CONTRASTIVE_REFRAME_2026` bắt thêm mẫu *"Câu hỏi không phải là X. Câu hỏi là Y."*, khóa trần làm tròn xuống `<= 35%` kèm `score_breakdown` minh bạch.
  - Hỗ trợ bóc thẻ màu Zalo (`[cam]/[do]/[xanh]`) khi đo ALL CAPS, miễn phạt sai khung báo cáo Telegram Bento (`> •`) ở `general`/`technical`, và chuẩn hóa thông báo `ValueError` khi DOCX hỏng XML.

## [5.4.0] — 2026-12-14
### Chặt tận gốc AI Slop Thế hệ 2 (2026) + Sửa pha loãng điểm bài dài + Bảo mật MCP `--public-safe`
- **70 luật định lượng + bộ lọc Slop Thế hệ 2 (`rules/rules.json` + `scripts/unslop_core.py`):** bắt sống các mẫu AI thế hệ mới: `FMT_HEADING_ALLCAPS_SOCIAL` (dòng mở/tiêu đề Facebook viết HOA toàn bộ), `A7_RHETORICAL_TITLE_HOOK` (câu hỏi tu từ rỗng kiểu *"Vậy con người sẽ làm gì?"*), `SYN_CONTRASTIVE_REFRAME_2026` (khuôn tương phản xuyên câu *"Không nằm ở X. Nó nằm ở Y"*), `SYN_LEGAL_DISCLAIMER_AI` (rào đón pháp chế trong bài social/sales), `LEX_IMAGINE_OPENER` (*"Giờ hãy thử tưởng tượng"*), và `FMT_RAW_URL_IN_SOCIAL_BODY` (nhét khối URL nguồn dài vào thân bài Facebook).
- **Sửa công thức chấm điểm bài dài (800–1,500 từ):** khóa sàn mật độ `scale >= 0.65` và giới hạn `human_counterweight <= 35%` điểm slop để bài dài dính nhiều lỗi không bị pha loãng xuống điểm thấp giả tạo; siết Cổng 2 & Cổng 3 chặn mở bài ALL CAPS / câu hỏi tu từ sáo / dồn ≥ 5 cảnh báo.
- **Bảo mật & tương thích MCP (`scripts/unslop_mcp.py`, `.mcp.json`):** ẩn hoàn toàn `support_project` khỏi JSON trả về trong chế độ `--public-safe`, giới hạn `Content-Length <= 10 MB` chống OOM DoS, và chuẩn hóa `.mcp.json` dùng đường dẫn tương đối `scripts/unslop_mcp.py` tương thích đa host (OMP/Cursor/VS Code).

## [5.3.0] — 2026-12-14
### Hợp nhất 1-cửa cho mọi tác vụ có chữ + Chế độ `--public-safe` cho Bot công khai (AgentSea)
- **65 luật định lượng (`rules/rules.json` + C-Prefilter):** bổ sung 3 luật tiếng Anh thực chiến `EN_SIGNPOST_ANNOUNCE` (`EN4`), `EN_REASSURANCE_KICKER` (`EN5`), `EN_FALSE_RANGE` (`EN6`) cùng nhóm mẫu mở rộng *Clean but Soulless → Has a Pulse* trong `references/tieng-anh.md`.
- **Ghostwriting & Voice Bible 1-cửa (`references/ghostwriting-va-brand-voice.md`):** hợp nhất 2 đường dựng Hồ Sơ Giọng (trích xuất từ bài mẫu sẵn qua `unslop voice-extract` / `unslop learn` hoặc phỏng vấn 13 chiều phong cách), Sổ Dữ Kiện Khóa Cứng (Fact Ledger) chống bịa trải nghiệm và 6 chế độ vận hành.
- **Mở rộng `references/chuyen-doi-va-ke-chuyen.md` & `references/kich-ban-va-chu-tren-anh.md`:** tích hợp bảng tra nhanh 14 công thức Copywriting kinh điển, 4 phong cách kể chuyện & tin nhắn thực chiến, khung Sales Call / VSL gọn, ngân hàng 10 công thức Hook 3 giây (≤12 từ) và Beat Sheet chuẩn từng giây cho Short (15–60s) & Long (3–8 phút) kèm 3 biến thể A/B Hook.
- **MCP `--public-safe` (`scripts/unslop_mcp.py`):** thêm cờ `--public-safe` / `UNSLOP_PUBLIC_SAFE=1` dành riêng cho bot phục vụ khách hàng công khai (chỉ mở 14 tool thuần text-in/json-out trong bộ nhớ, tắt `unslop_star_repo` và bỏ CTA GitHub khỏi `instructions`).

## [5.2.0] — 2026-12-14
### Tối ưu hiệu năng 2.1× + Bộ Benchmark 4 trục tái lập + Visual Identity GitHub Flagship (AgentSea)
- **Tối ưu lõi `scripts/unslop_core.py`:** thêm `Compiled Rule Plan` + tiền lọc chuỗi C-level cho 56/62 luật + gộp regex tiểu từ tiếng Việt + cache JSON theo `mtime_ns` + toán tử `mean/pstdev` thuần float → đạt **3,300+ tài liệu/giây (`~0.30 ms/tệp`)**, nhanh hơn **2.1×** (apples-to-apples) mà giữ 0 thư viện ngoài.
- **Sửa tinh vi `NUMBER_UNIT_RE`:** thêm boundary `(?![A-Za-zÀ-ỹ])` sau đơn vị chữ (`g`, `m`, `h`...) và bổ sung đơn vị `ms` để không bắt nhầm chuỗi kiểu `12/12 giá` thành `12 g`.
- **Bộ Benchmark 4 trục tự động (`scripts/unslop_bench.py` + `benchmarks/BENCHMARK.md`):**
  1. Đối chiếu độ chính xác trên 44 ca × 9 thể loại (`unslop-text` F1 100% / FPR 0% vs Single-Genre F1 77.5% vs Keyword-Only Baseline F1 52.4% / FPR 7.1%).
  2. Đo throughput & peak RAM thực tế (1,100 lượt).
  3. Kiểm định Fact-Preservation Guard (10/10 = 100%).
  4. Đo tốc độ & Zero-Leak của `unslop learn` trên 100 bài viết mẫu (~43 ms, 0 leak).
  - Tự sinh cặp biểu đồ `assets/benchmark-dark.svg` & `assets/benchmark-light.svg` trực tiếp từ số liệu chạy thật.
- **Giao diện GitHub Flagship & Quản trị repo chuyên nghiệp (AgentSea):**
  - Banner Hero adaptive `<picture>` (`assets/hero-dark.svg`, `assets/hero-light.svg`), Ghostty-style `assets/terminal-demo.svg`, và GitHub Social Preview OG Image `assets/social-preview.png` (`1280×640`).
  - Đầy đủ `.github/ISSUE_TEMPLATE/{bug_report,feature_request,new_slop_pattern,config}.yml`, `.github/PULL_REQUEST_TEMPLATE.md`, `CODE_OF_CONDUCT.md`.
  - Thống nhất thương hiệu gọn sạch **AgentSea** và tích hợp cổng `unslop_bench.py` vào GitHub Actions CI.

## [5.1.0] — 2026-12-14
### Tập trung 1 nỗi đau: triệt tận gốc AI Slop cho mọi định dạng chữ gốc + Packaging Đa Agent Coding
- Bổ sung 2 thể loại `script` (kịch bản video/Reels/voiceover) và `visual_text` (chữ trên ảnh/carousel/static card), tổng 9 genres & 10 Archetypes (`AR-01..AR-10`).
- Bổ sung `unslop learn` / `unslop_learn_corpus` (học DNA ẩn danh 50–100+ bài), `unslop compare` / `unslop_compare` (đối chiếu Trước → Sau bảo toàn số liệu), `unslop benchmark`, `unslop star` / `unslop_star_repo`.
- Đóng gói đầy đủ 8 plugin manifests cho 7 AI coding agent + `NOTICE`, `CITATION.cff`, `llms.txt`, `pyproject.toml`.

## [5.0.0] — 2026-12-14
### Phát hành bản hợp nhất Zero-Dependency đầu tiên
- Engine chấm SlopScore 7 chiều minh bạch (`rules/rules.json`), 82 giọng văn, 8 Archetypes (`AR-01..AR-08`), 5 Cổng Xuất Bản + 3 Vùng Đỏ, đọc HTML/DOCX/thư mục, xuất SARIF 2.1.0, CLI 10 lệnh & MCP 10 công cụ.
