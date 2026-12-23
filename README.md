<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/hero-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="./assets/hero-light.svg">
  <img alt="unslop-text by AgentSea" src="./assets/hero-dark.svg" width="100%">
</picture>

<br/>

**Chỉ tập trung 1 nỗi đau duy nhất:** triệt tận gốc mùi **AI slop** ở mọi lớp chữ đầu nguồn — bài Facebook/Fanpage, caption, kịch bản video, chữ trên ảnh/carousel, salepage, email và tài liệu.  
*Đổi cách nói, không đổi điều được nói · 100% offline Python 3.10+ stdlib · 0 external dependencies.*

<p>
  <a href="https://github.com/teddyloco/unslop-text/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/teddyloco/unslop-text/ci.yml?style=flat-square&logo=github&label=CI" alt="CI"></a>
  <a href="https://github.com/teddyloco/unslop-text/releases"><img src="https://img.shields.io/badge/release-v7.2.0-10b981?style=flat-square" alt="v7.2.0"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-0f172a?style=flat-square" alt="Apache-2.0 License"></a>
  <a href="https://github.com/teddyloco/unslop-text/stargazers"><img src="https://img.shields.io/github/stars/teddyloco/unslop-text?style=flat-square&color=f59e0b" alt="GitHub Stars"></a>
</p>

<p>
  <a href="#chạy-trong-30-giây"><b>Quick Start</b></a> ·
  <a href="#benchmark-đo-lường-thực-tế"><b>Benchmark</b></a> ·
  <a href="#10-hồ-sơ-thể-loại-chống-phạt-nhầm"><b>10 Genres</b></a> ·
  <a href="#cài-cho-mọi-agent-coding"><b>7 AI Hosts</b></a> ·
  <a href="#tham-khảo-cli--mcp"><b>CLI &amp; MCP</b></a> ·
  <a href="https://github.com/teddyloco/unslop-text"><b>⭐ Star Repo</b></a>
</p>

</div>

---

## Khung sản xuất thực chiến (1 Chủ đề → Nhiều bài chuẩn kênh)

| Bộ công cụ thực chiến | Tài nguyên trong gói | Lệnh chạy ngay |
|---|---|---|
| **Vòng Lặp v7.1 `Learn → Write → Judge` (Voice Pack v2 User-DNA)** | `scripts/unslop_voice.py` · `scripts/unslop_judge.py` · [bai-viet-chuan-xin.md](references/bai-viet-chuan-xin.md) | `unslop voice-pack learn my-voice ./posts/` · `unslop judge post.md --voice my-voice` |
| **27 Template × 10 Mảng & 11 Concept Đa Độ Dài** | `rules/templates.json` · [market-viral-research-va-concept-matrix.md](references/market-viral-research-va-concept-matrix.md) · [tam-ly-va-ban-dia-hoa-quoc-te.md](references/tam-ly-va-ban-dia-hoa-quoc-te.md) | `unslop research "<chủ đề>"` · `unslop template compose --topic "..."` |
| **Living Persona & Phỏng Vấn Ngược + 3 Miền VN** | `rules/dialects_vn.json` · [phuong-ngu-3-mien-va-ban-sac.md](references/phuong-ngu-3-mien-va-ban-sac.md) | `unslop persona interview --mode quick` · `unslop dialect check post.md --dialect south` |
| **Spy Đối Thủ & Clone Bất Kỳ Văn Phong Nào** | `scripts/unslop_persona.py` (`unslop spy` · `unslop persona clone`) | `unslop spy ./rival.jsonl --slug rival-voice --save-persona --out-report spy.md` |
| **Hợp Đồng `ContentBundle v1.1` (Ảnh Visualize · Slides · Video)** | `scripts/unslop_research.py` (`unslop bundle`) | `unslop bundle post.md --dialect south --out bundle.json` |

---

## Xem chạy thực tế

<p align="center">
  <img src="./assets/terminal-demo.svg" alt="unslop-text Ghostty Terminal Demo" width="100%">
</p>

---

## Benchmark đo lường thực tế (3 tầng kiểm định · v7.2.0)

Thay vì hứa suông *"viết tự nhiên hơn"*, mọi tuyên bố của `unslop-text v7.2.0` được kiểm chứng tự động bằng **3 bộ benchmark độc lập** tái lập 100% tại máy (`unslop benchmark --suite all` · xem đầy đủ tại [benchmarks/BENCHMARK.md](benchmarks/BENCHMARK.md), [benchmarks/BENCHMARK-REPORT.md](benchmarks/BENCHMARK-REPORT.md) và [benchmarks/GEN-EVAL-REPORT.md](benchmarks/GEN-EVAL-REPORT.md)):

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./assets/benchmark-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="./assets/benchmark-light.svg">
    <img alt="unslop-text v7.2.0 Benchmark Chart" src="./assets/benchmark-dark.svg" width="100%">
  </picture>
</p>

| Phương pháp (trên cùng 105 ca eval × 10 thể loại) | Precision | Recall | **F1 Score** | **False Positive** | Tách biệt (Slop vs Sạch) |
|---|---:|---:|---:|---:|---:|
| **`unslop-text v7.2.0` (118 luật · 7-Dim + Discourse + 10-Genre)** | **100.0%** | **100.0%** | **100.0%** | **0.0%** | **+30.3 điểm** |
| 7-Dim Single-Genre (không tách thể loại) | 100.0% | 57.6% | 73.1% | 0.0% | +18.6 điểm |
| Keyword-Only Baseline (chỉ lọc từ cấm) | 77.8% | 23.7% | 36.4% | 8.7% | +9.3 điểm |

- **Micro-Content Craft Benchmark (`120` ca = 60 Golden / 60 Adversarial × 6 tầng × 10 thể loại):** **F1 = 100.0%**, **FPR = 0.0%**, **Contract = 120/120 (100.0%)**, SlopScore **0.00 vs 33.08 (+33.08)**, CraftScore 6 trục **99.95 vs 69.53 (+30.42)**, độ trễ **0.696 ms/tệp**.
- **Fixed Generation & Blind Pairwise Eval (`18` cặp Trước → Sau × 6 kênh):** bản sạch thắng **18/18 (100.0%)**, nhất quán đảo chiều A↔B **100.0% (0% Position Bias)**, bảo toàn số liệu **100.0%**, JudgeScore tăng **47.38 → 99.83 (+52.45 điểm)**, SlopScore giảm **39.00 → 0.00 (−39.00 điểm)**.
- **Tốc độ xử lý thực đo (`Compiled Rule Plan + C-Prefilter`):** **2,024.9 tài liệu/giây** (`0.494 ms/tệp`, **0 thư viện ngoài**).
- **Cổng bảo toàn số liệu (`unslop compare`):** **10/10 (100%)** bắt đúng mọi ca đánh rơi hoặc tự bịa thêm con số, giá bán hay mốc thời gian.
- **Học Corpus ẩn danh (`unslop learn`):** xử lý & gỡ sạch 100% PII (URL, handle, email, SĐT) cho **100 bài mẫu trong 68.0 ms**, 0 dữ liệu thô lọt ra output.

---

## Chạy trong 30 giây

Chỉ cần Python 3.10+ — không cần cài bất kỳ package ngoài nào, không cần API key.

```bash
git clone https://github.com/teddyloco/unslop-text.git
cd unslop-text

# Cài 1 lệnh cho AI host bạn đang dùng + gắn lệnh toàn cục `unslop`
python3 scripts/install_hosts.py --host antigravity --install-bin

# Thử ngay linter 7 chiều + 4 trục benchmark
unslop lint --demo
python3 scripts/unslop_bench.py
```

<details>
<summary><b>Hoặc cài editable bằng pip / uv / pipx để mở toàn cục `unslop` và `unslop-mcp`</b></summary>

```bash
pip install -e .
# Kiểm tra toàn vẹn gói & cổng chất lượng
unslop doctor && unslop eval && unslop benchmark
```
</details>

---

## 10 Hồ sơ thể loại chống phạt nhầm

Phần lớn công cụ chống AI slop rơi vào hai bẫy: (1) phạt nhầm công văn hành chính/phiếu kỹ thuật chuẩn; (2) xóa hết sáo ngữ rồi để lại câu cụt vô hồn hoặc ép bài status nền màu 15 từ phải viết dài 500 chữ. `unslop-text v7.2.0` tách bạch **10 hồ sơ thể loại (`--genre`)** đi kèm **118 luật định lượng 7 chiều + discourse** (gồm lá chắn Soft-AI Gen-3/4/5, `anchor_density`, No AI Slop Manifesto 2026 & bộ bắt hook clickbait/bait comment/save-bait/self-Q&A/Broetry), **4 hồ sơ phương ngữ 3 miền VN (`--dialect`)** và **14 khuôn viết (`AR-01..AR-14`, gồm khuôn AgentSea Hybrid Chuyên Sâu Gần Gũi `AR-14`)**:

| `--genre` | Kênh nội dung | Cơ chế kiểm định chuyên biệt |
|---|---|---|
| `social` | Facebook, Fanpage, Threads, X, Zalo, Caption | Hook 3s, đoạn ≤45 từ mobile, CV nhịp ≥0.28, phương ngữ 3 miền, 3 Vùng Đỏ |
| `micro_social` | **Status Nền Màu Facebook (5–28 từ), Threads 1-liner & Caption siêu ngắn** | Chấp nhận 1–2 câu siêu nén (`AR-12`/`TPL-23`), cảnh báo tràn `>45` từ (`MIC1`), không phạt oan thiếu đoạn dài nhưng vẫn chặn chặt AI slop & Vùng Đỏ |
| `sales` | Salepage, Landing Page HTML, Copywriting, Offer, Email | Hook 3s, bắt quảng cáo rỗng, Vùng Đỏ 1 & 3, kiểm gradient tím HTML |
| `script` | **Kịch bản Video, Reels, Shorts, TikTok, Voiceover** | Bắt `SCR1` mở sáo, `SCR2` liên từ văn viết, `SCR3` kết subscribe, `SCR4` câu >28 từ hụt hơi + **ước lượng giây đọc** |
| `visual_text` | **Chữ trên Ảnh, Carousel Slide, Static Card, Thumbnail** | Ngân sách ≤38 từ/thẻ (`VIS3`), tiêu đề ≤14 từ (`VIS4`), cấm ALL CAPS hét (`VIS2`), cấm `/ ... /` & `Đừng X mà Y` |
| `general` | Blog, bài chia sẻ, văn bản tổng hợp | Cân bằng 7 chiều mặc định |
| `administrative` | Công văn, nghị quyết, báo cáo hành chính | Miễn phạt công thức chuẩn Nghị định 30 & 05-HD/VPTW, tự soát H7 địa giới 2 cấp sau 01/7/2025 |
| `technical` | Tài liệu kỹ thuật, SOP, phiếu thao tác, README | Miễn phạt câu bước ngắn `KT-03`, khóa lộ API key (`RED3`) |
| `academic` | Giáo án, sư phạm, bài nghiên cứu | Bắt văn mẫu sáo, giữ chuẩn mực học thuật |
| `english` | X, LinkedIn, Email, README, Prose tiếng Anh | Bộ luật AI slop tiếng Anh 2026 (`EN1`, `EN2`, `EN3`) |

---

## Cài cho mọi Agent Coding

Đóng gói sẵn manifest chính chủ cho **7 AI coding agent** — cài 1 lệnh qua `scripts/install_hosts.py` (hỗ trợ `--dry-run`):

| Agent Coding | Manifest trong repo | Lệnh cài 1 dòng |
|---|---|---|
| **Claude Code** | `.claude-plugin/{plugin,marketplace}.json` · `.mcp.json` | `python3 scripts/install_hosts.py --host claude --install-bin` |
| **Google Antigravity** | `gemini-extension.json` · `SKILL.md` | `python3 scripts/install_hosts.py --host antigravity --install-bin` |
| **OpenAI Codex** | `.codex-plugin/plugin.json` · `SKILL.md` | `python3 scripts/install_hosts.py --host codex --install-bin` |
| **Cursor** | `.cursor/mcp.json` · `.cursor/rules/unslop-text.mdc` | `python3 scripts/install_hosts.py --host cursor` |
| **OpenCode** | `opencode.json` | `python3 scripts/install_hosts.py --host opencode` |
| **VS Code / Copilot** | `.vscode/mcp.json` | `python3 scripts/install_hosts.py --host vscode` |
| **Windsurf** | `scripts/install_hosts.py` | `python3 scripts/install_hosts.py --host windsurf` |

*Chatbot một tệp (ChatGPT, Claude web, Gemini web): tải gói sẵn ở [Releases](https://github.com/teddyloco/unslop-text/releases) (`unslop-text-skill.zip` / `unslop-text-compact.md`). Chi tiết: [docs/cai-dat/README.md](docs/cai-dat/README.md).*

---

## Học thêm phong cách viết từ tập 50–100+ bài mẫu (`unslop learn`)

Khi muốn nạp thêm DNA văn phong từ một bộ 50–100+ bài viết thật (`.jsonl`, `.json`, `.csv`, `.md` hoặc cả thư mục):

```bash
unslop learn ./corpus-posts.jsonl \
  --name custom-style-01 \
  --max-sample-slop 45 \
  --out-voice ./voice.json \
  --out-archetype ./archetype.json
```

Engine tự động gỡ sạch 100% URL, `@handle`, email, SĐT, đường dẫn; loại bài nhiễm slop; tách phân tầng **TOP 20% vs BOTTOM 50%** (khi có số liệu tương tác) và xuất **Voice Profile + Archetype Candidate** sạch Zero-Leak.

---

## Corpus Style Engine — chấm độ khớp với kho bài thật của bạn (`unslop corpus`, v6.3.0)

Nạp hàng nghìn bài thật (JSONL: `text` + `likes`/`comments`/`shares`) vào kho riêng `$UNSLOP_HOME/corpora/<label>/`, rồi chấm bản nháp theo đúng giọng của nhóm **top 20% tương tác**:

```bash
unslop corpus ingest my-voice ./posts.jsonl              # profile.json chỉ chứa thống kê, không chứa văn bản gốc
unslop corpus calibrate my-voice --negatives ai.jsonl --others other-voice   # mô hình đúng giọng riêng (khuyên dùng)
unslop corpus fit my-voice draft.md                      # điểm khớp 0–100 + gợi ý sửa ngắn
unslop corpus exemplars my-voice "chốt đơn cuối tuần" -k 3  # bài mẫu thật gần chủ đề (BM25 + tương tác)
unslop corpus card my-voice                              # thẻ giọng ≤ 25 dòng, chỉ số liệu (không văn bản gốc)
unslop corpus copy-risk my-voice draft.md                # tỷ lệ chép nguyên văn 8-gram
unslop corpus train-humanness --human human.jsonl --ai ai.jsonl   # hồi quy logistic, FPR held-out ≤ 5%
unslop gate draft.md --corpus my-voice --humanness       # thêm Cổng 6 "Văn phong người thật" (mô hình khác: --humanness-model PATH)
```

- ~50 đặc trưng văn phong & cấu trúc tiếng Việt (nhịp câu, dòng/đoạn, dấu câu, emoji/hashtag, đại từ, trợ từ, viết tắt đời thường, từ nối văn AI, kết răn dạy, câu hỏi mời tương tác, bộ ba, câu đối xứng, số tròn) + Burrows Delta hư từ. Sau `calibrate`, điểm là xác suất "đúng giọng" so với bài AI và tác giả khác (60 ≈ mức của 10% bài out-of-fold kém nhất của chính bạn); chưa calibrate thì điểm theo khoảng cách phân vị.
- MCP `--public-safe`: `UNSLOP_PUBLIC_CORPORA` chỉ mở số liệu (list + `style_card`, fit); bài mẫu nguyên văn qua `unslop_corpus_exemplars` và `copy_risk` trong fit cần thêm nhãn trong `UNSLOP_PUBLIC_EXEMPLARS`; `persona_slug` chỉ nạp khi có trong `UNSLOP_PUBLIC_PERSONAS` (mặc định khóa cả ba).

---

## Tham khảo CLI & MCP

<details open>
<summary><b>CLI — 28 lệnh cốt lõi (`unslop`)</b></summary>

```bash
# Chấm SlopScore 7 chiều (118 luật + 21 dấu "nghe là biết AI" · 10 thể loại · 3 miền · Living Persona)
unslop lint post.md --genre social --dialect south --persona my-brand
unslop lint bg-status.txt --genre micro_social
unslop lint reels-script.md --genre script --dialect north
unslop lint carousel.md --genre visual_text

# Vòng lặp v7.1: Learn (Voice Pack v2 User-DNA) → Write (BM25 Exemplar Prompt) → Judge (6 trục Craft + Voice Fidelity + Blind Pairwise)
unslop voice-pack learn my-voice ./my-posts.jsonl --ai-samples ai.jsonl
unslop voice-pack learn-edit my-voice --before ai.md --after my-edited.md
unslop voice-pack fidelity post.md --voice my-voice
unslop write-prompt --brief brief.json --voice my-voice --format short --k 3   # thiếu 1 trong 6 ô của phiếu là dừng, hỏi lại
unslop write-prompt --brief brief.json --voice my-voice --step lineup --draft post.md   # trộn nháp với 3 bài thật để tìm chỗ lộ (rồi --step revise)
unslop corpus refresh my-voice bai-moi.jsonl   # thêm bài mới, giữ bài cũ, dựng lại Voice Pack
unslop gate post.md --genre social --brief brief.json --recent ./bai-gan-day/
unslop judge post.md --genre social --dialect south --voice my-voice --rewrite-prompt
unslop pairwise draft-ai.md draft-clean.md --genre social --before-after --blind-prompt
unslop eval-gen --write-md benchmarks/GEN-EVAL-REPORT.md

# Living Persona: phỏng vấn ngược (quick 6 câu / deep 15 câu), Edit-Diff tự học & Blind Voice Check
unslop persona interview --mode quick
unslop persona calibrate ai_draft.md my_edited.md --persona my-brand --save
unslop persona check draft.md --persona my-brand

# Spy đối thủ / Clone bất kỳ văn phong nào (chạy ngay trong mọi AI coding agent!)
unslop spy ./competitor-posts.jsonl --slug rival-voice --formal-spelling --save-persona --out-report spy.md
unslop persona clone ./my-old-posts.jsonl --slug my-voice --save

# Nghiên cứu sóng thị trường, chọn Concept đa độ dài (từ 5 từ nền màu đến Ảnh Visualize & Dài) + 4 Hook Angles
unslop research "Chi phí sàn TMĐT 2026" --signals "Phí sàn tăng 3%;Shop 1 tỷ vẫn lỗ" --dialect south
unslop hooks "Tự động hóa đội ngũ 5 người" --dialect south

# Xuất hợp đồng ContentBundle v1.1 (FB BG Card + Visualize Image Brief + Carousel Slides + Video Beats 3 miền)
unslop bundle post.md --genre social --dialect south --out bundle.json

# Living Slop Tells: nạp dấu AI slop mới phát hiện cục bộ ngay lập tức
unslop tell add --pattern "một bước chuyển dịch thầm lặng" --label "Khuôn AI mới"

# 1 Chủ đề → Dàn ý đa góc (27 Template × 10 Mảng) & 5/6 Cổng Xuất Bản (AR-01..AR-14)
unslop template list
unslop gate post.md --genre social --dialect south --archetype AR-14 --format markdown
unslop compare draft-before.md draft-after.md --genre social

# Bộ cổng kiểm thử chất lượng toàn diện (3 tầng benchmark) & thả sao repo
unslop doctor && unslop eval && unslop benchmark --suite all
unslop star --yes
```
*(Dòng gợi ý thả sao tự tắt trong chế độ `json`, `sarif`, `CI=true`, `--no-star-prompt` hoặc `UNSLOP_NO_STAR_PROMPT=1`.)*
</details>

<details>
<summary><b>Máy chủ MCP — 38 công cụ stdio JSON-RPC 2.0 (`scripts/unslop_mcp.py`, 33 tool trong `--public-safe`)</b></summary>

| Công cụ MCP | Chức năng |
|---|---|
| `unslop_lint` / `unslop_gate` | Chấm SlopScore 7 chiều (118 luật + `HV1`–`HV21`) & 5/6 Cổng Xuất Bản trên 10 thể loại, 4 phương ngữ 3 miền & Living Persona |
| `unslop_judge` / `unslop_pairwise_judge` / `unslop_rewrite_loop` | **Kiến trúc v7.1:** Chấm 6 trục Craft + Gen-5 + Voice Fidelity + phẫu thuật dòng, so sánh cặp mù 2 chiều A↔B chống Position Bias & theo dõi vòng lặp sửa tối đa 3 vòng |
| `voice_pack_build` / `voice_pack_learn_edit` / `unslop_voice_fidelity` / `write_prompt` | **Voice Pack v2 User-DNA:** Dựng gói giọng MMR + log-odds + Spacing/Typography/Pronoun Pair EN/VN, tự học Edit-Diff, chấm 5 trục Voice Fidelity & sinh prompt bám bài mẫu thật (BM25) |
| `unslop_humanize_audit` | Phẫu thuật từng dòng từng chữ thừa, văn giáo trình, truyện ngôi 3 bịa & Gen-5 De-Polisher |
| `unslop_clean` / `unslop_compare` | Dọn rác kỹ thuật an toàn & Fact-Preservation Guard (bắt rơi/thêm/đảo chủ thể số liệu) |
| `unslop_persona_interview` / `unslop_persona_save` | Phỏng vấn ngược thích ứng (`quick`/`deep`) & lưu Living Persona (`--public-safe` ẩn ghi đĩa) |
| `unslop_persona_calibrate` / `unslop_persona_check` | Tự học từ Edit-Diff (nháp AI vs bản người sửa) & Blind Voice Check |
| `unslop_persona_clone` / `unslop_spy_analyze` | **Học/Clone bất kỳ văn phong nào & Spy giải phẫu 8 lớp đối thủ + TOP 20% Viral + Counter-Positioning** |
| `unslop_dialect_guide` | Tra cứu quy chuẩn 3 miền VN (`north`/`central`/`south`/`neutral`) & kiểm `DIALECT_MIX_CLASH` |
| `unslop_research_brief` / `unslop_generate_hook_angles` | Market Viral Research Brief + 11 Concept Matrix đa độ dài + 4 góc Hook (gồm nền màu FB & bài chuyên sâu gần gũi) |
| `unslop_export_bundle` | Xuất hợp đồng `ContentBundle v1.1` (`fb_background_card`, `visualize_image_brief`, `visual_slides`, `video_beats`) |
| `unslop_tell_manage` | Nạp/xem/xóa Living Slop Tells cục bộ (ẩn trong `--public-safe`) |
| `unslop_learn_corpus` / `unslop_extract_voice` | Học DNA ẩn danh 100% từ 10–500+ bài mẫu & trích xuất Style Fingerprint |
| `unslop_corpus_list` / `unslop_corpus_fit` / `unslop_corpus_exemplars` / `unslop_humanness_score` | Corpus Style Engine: độ khớp với kho bài thật, bài mẫu tham chiếu, rủi ro chép nguyên văn & p_human; `unslop_corpus_list` kèm thẻ giọng `style_card` |
| `unslop_list_templates` / `unslop_compose_brief` | Kho 27 Template × 10 Mảng (`TPL-01..TPL-27`, gồm Email 1-1 & Website 5s) & dàn ý đa góc từ 1 chủ đề |
| `unslop_list_archetypes` / `unslop_match_archetype` | Tra cứu & đối chiếu 14 khuôn viết (`AR-01..AR-14`) |
| `unslop_list_voices` / `unslop_list_rules` / `unslop_platform_hint` / `unslop_rewrite_plan` / `unslop_star_repo` | 82 giọng văn, 118 luật, ước lượng N1–N10, prompt 2 lượt & nút Star repo |

</details>

---

## Minh bạch & Cam kết Zero-Leak

- SlopScore và ước lượng `N1–N10` phản ánh mật độ khuôn mẫu ngôn ngữ để hỗ trợ biên tập rõ ràng hơn cho người đọc thật — **không phải** công cụ xác định tác giả và không dùng để buộc tội bất kỳ ai.
- Toàn bộ Archetypes (`AR-01..AR-14`), Templates (`TPL-01..TPL-27`) và bài mẫu minh họa đều do **AgentSea** xây dựng và chưng cất định lượng ẩn danh — **0 tên cá nhân bên thứ ba, 0 link tài khoản ngoài, 0 trích dẫn sao chép nguyên văn** (được kiểm tự động bằng bộ 106 mã băm SHA-256 rút gọn 16 hex và bộ lọc đường dẫn/URL/ký tự trong `tests/test_sanitize_and_integrity.py`).
- Lệnh `unslop learn` khử các thông tin liên hệ được hỗ trợ (URL, `@handle`, email, SĐT, đường dẫn) trước khi đo và không lưu nguyên văn bài gốc; lệnh `unslop compare` kiểm tra bảo toàn số liệu, số lần xuất hiện và ghép cặp chủ thể cục bộ (không thay thế kiểm chứng nguồn dữ kiện bên ngoài).

---

<div align="center">

### Ủng hộ `unslop-text`

Phát hành theo giấy phép **[Apache-2.0](LICENSE)** bởi **AgentSea** · [NOTICE](NOTICE) · [TRADEMARKS.md](TRADEMARKS.md) · [CITATION.cff](CITATION.cff) · [BENCHMARK.md](benchmarks/BENCHMARK.md)

Nếu `unslop-text` giúp bài viết, kịch bản và salepage của bạn sạch hẳn mùi AI, hãy tặng dự án **1 sao trên GitHub** hoặc chạy nhanh `unslop star --yes`!

<a href="https://github.com/teddyloco/unslop-text/stargazers"><img src="https://img.shields.io/badge/⭐_Star_unslop--text_on_GitHub-10b981?style=for-the-badge" alt="Star unslop-text on GitHub"></a>

</div>
