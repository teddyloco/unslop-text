#!/usr/bin/env python3
"""
unslop_research.py — Market Viral Research Blueprint, Concept Matrix (Ngắn · Nền Màu FB ·
Ảnh Visualize + Caption · Tâm Tình · Chuyên Sâu Gần Gũi · Video), 4-Angle Hook Generator & ContentBundle v1 Contract
cho unslop-text v7.1.0 (AgentSea · Apache-2.0 · zero-dependency).
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from typing import Any

WORD_RE = re.compile(r"[^\W_]+(?:['’-][^\W_]+)*", re.UNICODE)
SECRET_REDACT_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:"
    r"sk-[A-Za-z0-9][A-Za-z0-9_-]{19,}(?![A-Za-z0-9_])|"
    r"sk_(?:live|test)_[A-Za-z0-9]{20,}(?![A-Za-z0-9_])|"
    r"gh[pousr]_[A-Za-z0-9]{20,}(?![A-Za-z0-9_])|"
    r"github_pat_[A-Za-z0-9_]{20,}(?![A-Za-z0-9_])|"
    r"AIza[0-9A-Za-z\-_]{30,}(?![A-Za-z0-9_])|"
    r"AKIA[0-9A-Z]{16}(?![A-Za-z0-9_])|"
    r"apify_api_[A-Za-z0-9]{20,}(?![A-Za-z0-9_])|"
    r"xox[baprs]-[A-Za-z0-9-]{10,}(?![A-Za-z0-9_])"
    r")"
)
THINK_CLOSED_RE = re.compile(r"<think(?:ing)?>[\s\S]*?</think(?:ing)?>", re.IGNORECASE)
THINK_UNCLOSED_RE = re.compile(r"<think(?:ing)?>[\s\S]*$", re.IGNORECASE)
VALID_DIALECTS = ("north", "central", "south", "neutral")
DEC_PROTECT_RE = re.compile(r"(\d)\.(\d)")


def _sanitize_public_text(text: Any, *, replacement: str = "[REDACTED_SECRET]") -> str:
    norm = unicodedata.normalize("NFC", str(text or "")).replace("\r\n", "\n").replace("\r", "\n")
    cleaned = THINK_CLOSED_RE.sub("", norm)
    cleaned = THINK_UNCLOSED_RE.sub("", cleaned)
    cleaned = SECRET_REDACT_RE.sub(replacement, cleaned)
    return cleaned.strip()


def _normalize_dialect(dialect: Any) -> str:
    d = str(dialect or "neutral").strip().lower()
    return d if d in VALID_DIALECTS else "neutral"


def _as_clean_str_list(items: Any) -> list[str]:
    if items is None:
        return []
    if isinstance(items, str):
        raw_items: list[Any] = [items]
    elif isinstance(items, (list, tuple, set)):
        raw_items = list(items)
    else:
        return []
    out: list[str] = []
    for item in raw_items:
        s = _sanitize_public_text(item)
        if s:
            out.append(s)
    return out

# 10 Concept thực chiến trải đều toàn phổ độ dài: từ 5 chữ nền màu Facebook đến bài phân tích sâu & Video
CONCEPT_CATALOG: list[dict[str, Any]] = [
    {
        "id": "fb_bg_oneliner",
        "name": "Status Nền Màu Facebook (Siêu ngắn 5–28 từ)",
        "length_bucket": "micro_bg",
        "word_range": [5, 28],
        "genre": "micro_social",
        "archetype": "AR-12",
        "template_id": "TPL-23",
        "needs_image": False,
        "when_to_use": "Khi bắt được 1 sự thật ai cũng đang âm thầm bức xúc, 1 câu ngược dòng sắc lẹm, hoặc 1 quan sát đời thường khiến người đọc gật gù trong 1,5 giây và bấm Share/Comment ngay trên nền màu có sẵn của Facebook.",
        "viral_mechanic": "Tốc độ tiêu thụ 1,5 giây · Zero ma sát · Hiệu ứng 'nói hộ tiếng lòng' nổ comment & share.",
        "visual_spec": "Dùng trực tiếp nền màu đơn sắc tương phản cao có sẵn của Facebook (đen/trắng, xanh đậm/trắng, vàng nhạt/đen); 0 link, 0 hashtag, 0–1 emoji tối đa.",
    },
    {
        "id": "threads_micro_chain",
        "name": "Threads VN / X Micro-Take + Chuỗi Reply",
        "length_bucket": "micro_bg",
        "word_range": [15, 65],
        "genre": "micro_social",
        "archetype": "AR-08",
        "template_id": "TPL-15",
        "needs_image": False,
        "when_to_use": "Khi muốn 'nhả miếng' một nhận định sắc về vấn đề đang nóng trên thị trường rồi mở rộng 2–3 tầng bằng chuỗi reply bên dưới.",
        "viral_mechanic": "Thuật toán Threads/X ưu tiên tốc độ reply 15 phút đầu và cuộc tranh luận lành mạnh có chính kiến.",
        "visual_spec": "Thuần chữ là chủ đạo; chỉ đính kèm 1 ảnh chụp màn hình/số liệu thật ở reply 2 nếu cần bằng chứng.",
    },
    {
        "id": "visualize_image_caption",
        "name": "Ảnh Visualize Đắt Giá + Caption Post Viral Ngắn (35–120 từ)",
        "length_bucket": "short_caption",
        "word_range": [35, 120],
        "genre": "social",
        "archetype": "AR-02",
        "template_id": "TPL-20",
        "needs_image": True,
        "when_to_use": "Khi có 1 phép so sánh đối lập, 1 cơ chế/quy trình, 1 con số thị trường hoặc 1 mô hình 2×2 mà nhìn vào 1 tấm ảnh Visualize/Infographic hiểu ngay trong 2 giây, đi kèm caption ngắn sắc bổ trợ góc nhìn thật.",
        "viral_mechanic": "Ảnh chặn ngón tay lướt (Thumb-stop) + Caption khơi chiều sâu (KHÔNG đọc lại y hệt chữ trên ảnh) → tỷ lệ Save & Share rất cao.",
        "visual_spec": "1 ảnh duy nhất tỉ lệ 4:5 hoặc 1:1, >=65% khoảng trắng, tối đa 1 tiêu đề 4–10 từ + 1 thông điệp trực quan (biểu đồ, sơ đồ 2 cột, trước/sau, hoặc ẩn dụ điện ảnh mộc). Cấm ảnh AI bóng nhựa màu tím.",
    },
    {
        "id": "carousel_visual_story",
        "name": "Chuỗi 5–7 Thẻ Carousel Visual Trượt Tay",
        "length_bucket": "short_caption",
        "word_range": [60, 180],
        "genre": "visual_text",
        "archetype": "AR-10",
        "template_id": "TPL-12",
        "needs_image": True,
        "when_to_use": "Khi đóng gói 1 checklist, 1 lộ trình từng bước hoặc 1 bộ đối chiếu Trước → Sau cần người đọc vuốt giữ chân (dwell time) và lưu lại.",
        "viral_mechanic": "Lượt vuốt qua slide 2–5 đẩy mạnh điểm phân phối của Facebook/Instagram/TikTok Photo Mode.",
        "visual_spec": "5–7 slide đồng bộ lưới chữ, bìa ≤ 10 từ, mỗi thẻ ≤ 35 từ, 1 màu nhấn duy nhất.",
    },
    {
        "id": "newsjack_viral_take",
        "name": "Newsjack / Bẻ Góc Sóng Thị Trường (120–320 từ)",
        "length_bucket": "medium_story",
        "word_range": [120, 320],
        "genre": "social",
        "archetype": "AR-06",
        "template_id": "TPL-01",
        "needs_image": True,
        "when_to_use": "Khi thị trường/ngành vừa nổ ra tin nóng, thay đổi chính sách, tranh luận chia phe hoặc cú sốc công nghệ — bẻ góc từ bề mặt sang tầng sâu hơn dựa trên trải nghiệm/số liệu thật.",
        "viral_mechanic": "Mượn sẵn lưu lượng tìm kiếm & sự chú ý đang nóng của thị trường + tạo khác biệt nhờ góc nhìn ngược đám đông.",
        "visual_spec": "Ảnh chụp tin gốc/bảng số liệu thật highlight 1–2 dòng, hoặc 1 tấm ảnh editorial/infographic tóm gọn cú bẻ góc.",
    },
    {
        "id": "story_scar_medium",
        "name": "Lát Cắt Đời Thật & Vết Sẹo Thực Chiến (150–380 từ)",
        "length_bucket": "medium_story",
        "word_range": [150, 380],
        "genre": "social",
        "archetype": "AR-03",
        "template_id": "TPL-03",
        "needs_image": False,
        "when_to_use": "Khi muốn xây niềm tin sâu và giữ độc giả trung thành qua 1 câu chuyện đời thật có mốc giờ, chi tiết giác quan và 1 bài học rút ra từ trả giá thật.",
        "viral_mechanic": "Skin in the game — kể chuyện thật không khoe mẽ, 0 emoji hoặc tối đa 1, để lại dư âm khiến người đọc tự chia sẻ.",
        "visual_spec": "Thuần chữ hoặc 1 ảnh đời thật mộc không filter, không đè chữ.",
    },
    {
        "id": "ecom_pnl_deep_dive",
        "name": "Phân Tích Sâu P&L / Thực Địa Ngành (380–900 từ)",
        "length_bucket": "long_deep",
        "word_range": [380, 900],
        "genre": "social",
        "archetype": "AR-11",
        "template_id": "TPL-13",
        "needs_image": False,
        "when_to_use": "Khi bóc trần cấu trúc chi phí, biên lãi, chính sách sàn hoặc bài toán vận hành cho tệp chủ doanh nghiệp/chủ shop/chuyên gia sẵn sàng đọc sâu.",
        "viral_mechanic": "Thẩm quyền tĩnh lặng (0 emoji, 0 dấu hỏi xin tương tác) → hút đúng khách hàng có tiền và đối tác chất lượng cao.",
        "visual_spec": "Thuần chữ hoặc 1 ảnh bảng tính P&L / sơ đồ cấu trúc chi phí rõ nét.",
    },
    {
        "id": "group_seeding_gift",
        "name": "Bài Group Seeding Giá Trị 80% + Quà Tặng Comment",
        "length_bucket": "medium_story",
        "word_range": [140, 320],
        "genre": "social",
        "archetype": "AR-05",
        "template_id": "TPL-17",
        "needs_image": True,
        "when_to_use": "Khi đăng vào cộng đồng/Group Facebook để kéo lead tự nhiên bằng checklist/template thật mà không bị mùi lùa gà.",
        "viral_mechanic": "Cho trước 80% giá trị dùng được ngay + 1 từ khóa nhận quà tự nhiên ở cuối (0 giá, 0 link ngoài trong thân bài).",
        "visual_spec": "Ảnh chụp thật giao diện checklist/template/sheet đang chạy thực tế.",
    },
    {
        "id": "reels_tiktok_video",
        "name": "Kịch Bản Video Ngắn 30–60s + Caption & Pinned Comment",
        "length_bucket": "short_caption",
        "word_range": [85, 190],
        "genre": "script",
        "archetype": "AR-09",
        "template_id": "TPL-16",
        "needs_image": False,
        "when_to_use": "Khi chủ đề có hành động quay được trên tay/màn hình hoặc cần giọng nói biểu cảm 3 miền kéo reach khám phá từ người lạ.",
        "viral_mechanic": "Hook 3 giây hình + tiếng khớp nhau, câu thoại ≤ 28 từ, kèm caption ngắn + Pinned Comment khơi tranh luận.",
        "visual_spec": "Quay cảnh thật 1,5 giây đầu, chữ on-screen ≤ 8 từ/nhịp, tránh chữ dày che mặt.",
    },
    {
        "id": "zalo_ads_conversion",
        "name": "Zalo 1-1 / OA & Performance Ads 3 Góc Tâm Lý",
        "length_bucket": "short_caption",
        "word_range": [45, 160],
        "genre": "sales",
        "archetype": "AR-05",
        "template_id": "TPL-18",
        "needs_image": True,
        "when_to_use": "Khi cần chuyển đổi trực tiếp qua Zalo OA/1-1 (tỷ lệ mở 60–80%) hoặc chạy quảng cáo Meta/TikTok cần 3 góc thử nghiệm A/B.",
        "viral_mechanic": "125 ký tự đầu khóa thẳng nỗi đau/bằng chứng trước nút Xem thêm; 1 mục tiêu duy nhất mỗi tin.",
        "visual_spec": "Ảnh sản phẩm/kết quả thực tế hoặc khung Before/After sạch, 0 từ vi phạm chính sách quảng cáo.",
    },
    {
        "id": "deep_editorial_essay",
        "name": "Bài Tư Duy Chuyên Sâu Gần Gũi — Đoạn Đầy Đặn + 1 Ẩn Dụ + Khái Niệm Đặt Tên (280–650 từ)",
        "length_bucket": "long_deep",
        "word_range": [280, 650],
        "genre": "social",
        "archetype": "AR-14",
        "template_id": "TPL-25",
        "needs_image": True,
        "when_to_use": "Khi muốn viết bài chuyên sâu có chiều sâu tư duy và tỷ lệ Save/Share cao mà vẫn giữ giọng gần gũi, mộc mạc, ngang hàng — không mỏng như status lướt, không khô cứng kiểu giáo trình.",
        "viral_mechanic": "Đoạn lập luận đầy đặn 35–58 từ xen câu neo chuyển trục ≤10 từ + 1 Ẩn dụ đời thường + 1 Khái niệm đặt tên gọn sắc + 0 hashtag/0 dấu !/giải áp cuối bài.",
        "visual_spec": "Thuần chữ hoặc đúng 1 tấm minh họa màu nước/gouache biên tập 4:5 trên giấy mỹ thuật gân nhám (1 ẩn dụ thị giác duy nhất, >=65% khoảng trắng, 0 bóng nhựa AI, 0 nút bán hàng).",
    },
]

VIRAL_TRIGGERS_VN: list[dict[str, str]] = [
    {
        "id": "VT-01",
        "name": "Nói hộ nỗi ấm ức ngầm của số đông",
        "mechanism": "Gọi đúng tên 1 điều ai trong nghề cũng bực hoặc đang chịu đựng nhưng ngại nói ra — cực mạnh cho Status nền màu FB (5–28 từ) & Threads.",
    },
    {
        "id": "VT-02",
        "name": "Bẻ góc ngược đám đông (Counter-Consensus)",
        "mechanism": "Lúc 90% thị trường đang hô hào 1 chiều về tin nóng/trend, đưa ra tầng phân tích thứ 2 kèm bằng chứng thực địa khiến người đọc phải dừng lại suy nghĩ.",
    },
    {
        "id": "VT-03",
        "name": "Bóc trần con số thật & hậu trường (Skin in the Game)",
        "mechanism": "Chi phí thật, biên lãi thật, lần trả học phí thật, ảnh màn hình thật — thứ mà văn AI tổng hợp không bao giờ tự có.",
    },
    {
        "id": "VT-04",
        "name": "Hiệu ứng 'Lưu ngay để dùng' (High Utility / Visualize)",
        "mechanism": "Nén kiến thức rối rắm thành 1 tấm ảnh Visualize/Sơ đồ 2 cột hoặc 1 bảng đối chiếu gọn — người đọc bấm Save và gửi thẳng vào nhóm công ty.",
    },
    {
        "id": "VT-05",
        "name": "Lạ hóa chuyện đời thường 1 câu trúng tim",
        "mechanism": "Chấm đúng 1 chi tiết vật lý nhỏ xíu ai cũng từng gặp (vd: 23h đêm ngồi soi bảng ads, mở điện thoại thấy tin báo hoàn đơn) để kích hoạt đồng cảm tức thì.",
    },
]

GOAL_TO_CONCEPTS: dict[str, list[str]] = {
    "viral_reach": ["fb_bg_oneliner", "visualize_image_caption", "newsjack_viral_take", "threads_micro_chain"],
    "comment_explosion": ["fb_bg_oneliner", "threads_micro_chain", "newsjack_viral_take", "group_seeding_gift"],
    "newsjack_trend": ["newsjack_viral_take", "fb_bg_oneliner", "visualize_image_caption", "reels_tiktok_video"],
    "save_share": ["visualize_image_caption", "deep_editorial_essay", "carousel_visual_story", "ecom_pnl_deep_dive"],
    "authority": ["deep_editorial_essay", "ecom_pnl_deep_dive", "story_scar_medium", "visualize_image_caption"],
    "lead_conversion": ["group_seeding_gift", "zalo_ads_conversion", "visualize_image_caption", "story_scar_medium"],
    "short_video": ["reels_tiktok_video", "visualize_image_caption", "fb_bg_oneliner"],
}


def list_concepts(length_bucket: str | None = None) -> list[dict[str, Any]]:
    if not length_bucket:
        return list(CONCEPT_CATALOG)
    lb = length_bucket.strip().lower()
    return [c for c in CONCEPT_CATALOG if c["length_bucket"] == lb]


def generate_hook_angles(
    topic: str,
    *,
    facts: list[str] | None = None,
    dialect: str = "neutral",
    audience: str = "người đọc mục tiêu",
) -> dict[str, Any]:
    """Sinh khung 4 góc mở bài khác tâm lý + biến thể siêu ngắn cho Status nền màu Facebook."""
    t = _sanitize_public_text(topic)
    if not t:
        raise ValueError("Cần nhập chủ đề (topic) để sinh góc mở bài.")
    fact_list = _as_clean_str_list(facts)
    anchor_fact = fact_list[0] if fact_list else "[chèn 1 con số / mốc giờ / bằng chứng thật]"
    eff_dialect = _normalize_dialect(dialect)

    dialect_cue = {
        "north": "dùng nhịp gãy gọn, sắc, có thể đệm nhẹ 'đấy / nhé / thật ra' khi hợp ngữ cảnh",
        "central": "giữ ~90% từ phổ thông, mộc mạc thẳng thắn, tối đa 1 điểm nhấn nhẹ 'thiệt tình / nghe / chớ'",
        "south": "mở thẳng tự nhiên như ngồi cà phê, có thể dùng 'nói thiệt / thiệt ra / nha / nè' tiết chế",
        "neutral": "tiếng Việt phổ thông hiện đại, sắc gọn, 0 câu dọn họng",
    }.get(eff_dialect, "tiếng Việt phổ thông hiện đại, sắc gọn")

    return {
        "schema_version": "6.4.0",
        "topic": t,
        "dialect": eff_dialect,
        "dialect_note": dialect_cue,
        "angles": [
            {
                "angle_id": "HOOK_FB_BG_MICRO",
                "name": "Siêu ngắn Nền Màu Facebook (5–22 từ — Đấm thẳng tâm lý)",
                "format": "fb_bg_oneliner",
                "pattern": f"1 câu ngắn ngược dòng hoặc nói hộ tiếng lòng về '{t}' — đọc 1,5 giây thấy ngay chính mình, 0 giải thích dài.",
                "skeleton": f"[Nêu thẳng 1 sự thật phũ phàng về {t} trong ≤ 18 từ — không rào đón, không giải thích ở câu 2].",
                "guard": "Chạy unslop_gate(genre='micro_social', target_archetype='AR-12').",
            },
            {
                "angle_id": "HOOK_DATA_PNL",
                "name": "Neo Số Liệu & Hậu Trường Thực Địa",
                "format": "ecom_pnl_deep_dive / visualize_image_caption",
                "pattern": "Đặt ngay con số thiệt hại/chênh lệch thật ở dòng 1 rồi mới bóc nguyên nhân.",
                "skeleton": f"{anchor_fact} — đó là lý do nhiều {audience} đang nhìn sai hoàn toàn về {t}.",
                "guard": "Chỉ dùng số thật đã kiểm chứng; thiếu số thì đánh dấu [cần bổ sung] thay vì bịa.",
            },
            {
                "angle_id": "HOOK_DAILY_SCENE",
                "name": "Cảnh Đời Thường Quay Phim Được (Giác quan + Mốc giờ)",
                "format": "story_scar_medium / reels_tiktok_video",
                "pattern": "Mở bằng 1 khoảnh khắc cụ thể (mấy giờ, đang cầm gì, thấy câu nói nào) thay vì định nghĩa khái niệm.",
                "skeleton": f"Lúc [mốc giờ thật], mình mở [màn hình/sổ/tin nhắn thật] liên quan tới {t} và thấy đúng 1 chi tiết đáng suy ngẫm: {anchor_fact}.",
                "guard": "Không mở bằng 'Hãy tưởng tượng...' hay 'Trong cuộc sống hiện đại...'.",
            },
            {
                "angle_id": "HOOK_CONTRARIAN_NEWSJACK",
                "name": "Phản Biện Ngược Đám Đông (Bẻ Sóng Thị Trường)",
                "format": "newsjack_viral_take / threads_micro_chain",
                "pattern": "Trích câu đám đông đang hô hào trong ngoặc kép ở dòng 1 → lật thẳng bằng góc nhìn tầng 2 ở dòng 2.",
                "skeleton": f"\"Ai cũng đang nói về {t} theo hướng [quan điểm đám đông].\"\nNhưng khi cầm {anchor_fact} ra đối chiếu thực tế, vấn đề nằm ở chỗ khác hẳn.",
                "guard": "Tuyệt đối tránh cấu trúc máy móc 'Không phải X, mà là Y' lặp lại quá 1 lần.",
            },
        ],
    }


def build_viral_research_brief(
    topic: str,
    *,
    market_signals: list[str] | None = None,
    audience: str = "chủ doanh nghiệp / người làm thực chiến tại Việt Nam",
    goal: str = "viral_reach",
    dialect: str = "neutral",
    persona: dict[str, Any] | None = None,
    preferred_length: str = "auto",
) -> dict[str, Any]:
    """
    Lập Viral Market Research Brief + Chọn Concept đa độ dài (từ 5 chữ nền màu FB đến Ảnh Visualize
    + Caption và Bài sâu) trước khi viết, giúp agent nghiên cứu sóng thị trường thật rồi bẻ góc hay hơn.
    """
    t = _sanitize_public_text(topic)
    if not t:
        raise ValueError("Cần nhập chủ đề (topic) để lập bản nghiên cứu viral.")
    g = (goal or "viral_reach").strip().lower()
    if g not in GOAL_TO_CONCEPTS:
        g = "viral_reach"

    signals = _as_clean_str_list(market_signals)
    p = persona if isinstance(persona, dict) else {}
    eff_dialect = _normalize_dialect(p.get("dialect") or dialect)
    eff_audience = str(p.get("audience_icp") or audience).strip()
    common_enemy = str(p.get("common_enemy") or "cách làm sáo rỗng, nói suông thiếu kiểm chứng").strip()

    # Chọn Top 3 concept đa dạng độ dài — KHÔNG ép mọi chủ đề đều viết bài dài!
    by_id = {c["id"]: c for c in CONCEPT_CATALOG}
    pref = (preferred_length or "auto").strip().lower()
    if pref in {"micro", "micro_bg", "short"}:
        pick_ids = ["fb_bg_oneliner", "visualize_image_caption", "threads_micro_chain"]
    elif pref in {"visual", "image", "visualize"}:
        pick_ids = ["visualize_image_caption", "carousel_visual_story", "fb_bg_oneliner"]
    elif pref in {"long", "deep"}:
        pick_ids = ["deep_editorial_essay", "ecom_pnl_deep_dive", "visualize_image_caption"]
    else:
        pick_ids = GOAL_TO_CONCEPTS[g][:3]
        # Đảm bảo luôn có ít nhất 1 phương án ngắn/nền màu và 1 phương án có visualize image nếu chế độ auto
        if "fb_bg_oneliner" not in pick_ids and g in {"viral_reach", "comment_explosion", "newsjack_trend"}:
            pick_ids = ["fb_bg_oneliner"] + pick_ids[:2]

    recommended = [by_id[cid] for cid in pick_ids if cid in by_id]

    live_search_queries = [
        f"{t} tranh cãi thị trường Việt Nam mới nhất",
        f"{t} nỗi đau thực tế chủ shop doanh nghiệp số liệu 2026",
        f"{t} xu hướng viral Facebook Threads TikTok Việt Nam",
    ]

    signal_status = (
        f"Đã nạp {len(signals)} tín hiệu thị trường thật làm nguyên liệu bẻ góc."
        if signals
        else "Chưa nạp tín hiệu thị trường sống — BẮT BUỘC chạy web_search / x_search / Tavily bằng 3 truy vấn gợi ý trước khi viết bài bắt trend!"
    )

    angle_jacking = [
        {
            "angle": "1. Cú Đấm 1 Câu Nền Màu (Siêu ngắn 5–25 từ)",
            "strategy": f"Chưng cất toàn bộ sóng thị trường về '{t}' thành đúng 1 câu nói hộ tiếng lòng {eff_audience}, đối chọi thẳng với '{common_enemy}'.",
            "best_concept": "fb_bg_oneliner",
        },
        {
            "angle": "2. Ảnh Visualize 1 Nhìn Hiểu Liền + Caption Ngắn Sắc",
            "strategy": f"Biến dữ kiện/so sánh đắt nhất về '{t}' thành 1 tấm ảnh đối chiếu 2 cột hoặc sơ đồ/infographic sạch (≤10 từ tiêu đề), caption bổ trợ câu chuyện thật 50–110 từ.",
            "best_concept": "visualize_image_caption",
        },
        {
            "angle": "3. Bẻ Sóng Tầng 2 (Newsjacking Ngược Đám Đông)",
            "strategy": f"Đám đông đang bàn bề mặt của '{t}'; mình lùi 1 bước bóc cơ chế vận hành/con số thật bên dưới bằng trải nghiệm trực tiếp.",
            "best_concept": "newsjack_viral_take",
        },
    ]

    hooks = generate_hook_angles(
        t,
        facts=signals[:3] if signals else None,
        dialect=eff_dialect,
        audience=eff_audience,
    )

    return {
        "schema_version": "6.4.0",
        "topic": t,
        "goal": g,
        "dialect": eff_dialect,
        "audience": eff_audience,
        "persona_slug": p.get("slug") if p else None,
        "market_research_gate": {
            "has_live_signals": bool(signals),
            "status": signal_status,
            "captured_signals": signals,
            "recommended_live_queries": live_search_queries,
            "five_questions_before_writing": [
                "1. 24 giờ – 7 ngày qua, vấn đề cụ thể nào xoay quanh chủ đề này đang khiến cộng đồng VN tranh luận gay gắt nhất?",
                "2. Câu nói sáo mòn mà 90% người khác đang lặp lại là gì (để tuyệt đối tránh viết giống họ)?",
                "3. Đâu là bằng chứng thật, ảnh chụp thật, số liệu thật hoặc vết sẹo cá nhân từ Story/Proof Bank có thể đưa vào?",
                "4. Ý tưởng này mạnh nhất ở định dạng nào: 1 câu nền màu FB (10–20 từ), 1 ảnh Visualize + Caption ngắn, Carousel 5 thẻ, hay bài phân tích sâu?",
                "5. Người đọc xong sẽ làm hành động gì: bật cười gật gù Share ngay, cãi nhau văn minh ở Comment, hay Lưu về gửi cho đội ngũ?",
            ],
        },
        "viral_triggers_vn": VIRAL_TRIGGERS_VN,
        "angle_jacking_matrix": angle_jacking,
        "recommended_concepts": recommended,
        "hook_variants": hooks["angles"],
        "anti_long_bias_rule": "KHÔNG mặc định viết bài dài 500+ chữ. Nếu ý tưởng nén gọn thành 1 câu 15 từ trên nền màu Facebook hoặc 1 tấm ảnh Visualize + caption 70 từ đắt hơn, hãy ưu tiên xuất bản định dạng đó!",
    }


def _clean_short_line(text: str, max_words: int) -> str:
    flat = re.sub(r"\s+", " ", text).strip().strip("#*-•>\"“”")
    ws = flat.split()
    if len(ws) <= max_words:
        return flat
    return " ".join(ws[:max_words]).rstrip(",;:")


def _choose_visual_concept(text: str, visual_style: str | None = None) -> dict[str, Any]:
    low = text.lower()
    if visual_style:
        st = visual_style.strip().lower()
    elif any(k in low for k in ("%", "triệu", "tỷ", "p&l", "biên lãi", "chi phí", "giảm từ", "tăng từ")):
        st = "data_chart_card"
    elif any(k in low for k in ("trước", "sau", "so với", "vs", "khác nhau", "cách cũ")):
        st = "comparison_two_column"
    elif any(k in low for k in ("bước 1", "bước 2", "quy trình", "tầng", "khung", "lộ trình")):
        st = "framework_diagram"
    elif len(WORD_RE.findall(text)) <= 32:
        st = "fb_colored_bg_or_quote"
    else:
        st = "editorial_photo_metaphor"

    specs = {
        "data_chart_card": {
            "concept_type": "data_chart_card",
            "aspect_ratio": "4:5",
            "layout": "Thẻ trực quan số liệu 1 điểm nhấn lớn giữa khung, cột so sánh tối giản, nền giấy sáng #FAFAF8 hoặc Graphite #0C0E12, 1 màu nhấn duy nhất.",
            "prompt_style": "Clean Swiss editorial data visualization card, warm off-white paper texture #FAFAF8, crisp minimalist geometric bar comparison, single terracotta accent #C84B31, generous 70% negative space, ultra-clean studio graphic design, no text clutter, no neon purple gradients, no glossy 3D plastic",
        },
        "comparison_two_column": {
            "concept_type": "comparison_two_column",
            "aspect_ratio": "4:5",
            "layout": "Sơ đồ 2 cột đối lập rõ rệt (Trái: Cách cũ / Bẫy phổ biến · Phải: Cách làm thực chiến), >65% khoảng trắng, tối đa 3 gạch siêu gọn mỗi bên.",
            "prompt_style": "Minimalist two-column editorial infographic background, subtle warm light gray #F4F3EF and crisp white split panels, thin architectural divider line, high contrast clean typography safe zones, 70% whitespace, modern print magazine aesthetic, zero AI glossy sheen, no random gibberish text",
        },
        "framework_diagram": {
            "concept_type": "framework_diagram",
            "aspect_ratio": "4:5",
            "layout": "Sơ đồ quy trình 3–4 nấc từ trên xuống hoặc vòng lặp gọn mắt, mũi tên mảnh, mỗi hộp ≤ 6 từ.",
            "prompt_style": "Clean architectural process diagram background, tactile matte paper aesthetic #FAFAF8, fine charcoal linework, muted sage and deep navy accents, spacious safe-zone blocks for crisp typography, zero clutter, zero neon gradients",
        },
        "fb_colored_bg_or_quote": {
            "concept_type": "quote_poster",
            "aspect_ratio": "1:1",
            "layout": "Dùng trực tiếp nền màu có sẵn của Facebook; nếu xuất ảnh quote card thì giữ đúng 1 câu chính ở trung tâm, 75% khoảng trống, không viền rườm rà.",
            "prompt_style": "Ultra-minimalist editorial quote card background, deep matte charcoal #111317 with subtle natural paper grain and warm side light vignette, completely clean center safe-zone for typography, no icons, no stock sparkles, no text",
        },
        "editorial_photo_metaphor": {
            "concept_type": "editorial_photo_metaphor",
            "aspect_ratio": "4:5",
            "layout": "1 bức ảnh chụp biên tập tự nhiên (ánh sáng thực, bối cảnh đời thật tại Việt Nam/văn phòng/xưởng/bàn làm việc) với vùng trống sạch phía trên để đặt hoặc bỏ chữ.",
            "prompt_style": "Authentic documentary editorial photography, natural window daylight, realistic Vietnamese workspace or daily life scene, shot on 35mm film lens with subtle depth of field, clean upper negative space, candid unposed atmosphere, zero overly smooth AI skin, zero neon cyberpunk lighting, no text overlay",
        },
        "editorial_watercolor": {
            "concept_type": "editorial_watercolor",
            "aspect_ratio": "4:5",
            "layout": "1 bức minh họa màu nước/gouache biên tập trên giấy mỹ thuật gân nhám (bảng màu trầm ấm: xanh chàm, đất nung, kem giấy), duy nhất 1 ẩn dụ thị giác khớp thẳng bài viết, >=65% khoảng trắng phía trên để đặt tiêu đề serif tối giản; tuyệt đối 0 website, 0 khung nút bán hàng.",
            "prompt_style": "Minimalist editorial watercolor and gouache illustration on textured warm fine-art paper, muted indigo and terracotta earth tones, single poetic physical metaphor centered cleanly, generous 65% negative space at top for serif typography overlay, timeless book-cover aesthetic, matte organic brushstrokes, zero glossy 3D plastic, zero neon purple gradients, no embedded text",
        },
    }
    return specs.get(st, specs["editorial_photo_metaphor"])


def build_content_bundle(
    text: str,
    *,
    gate_result: dict[str, Any],
    visual_gate_fn: Any,
    topic: str | None = None,
    dialect: str = "neutral",
    persona: dict[str, Any] | None = None,
    visual_style: str | None = None,
) -> dict[str, Any]:
    """
    Hợp đồng ContentBundle v1 (`unslop.content_bundle.v1`):
    Từ 1 văn bản gốc đã qua kiểm định unslop_gate → xuất đầy đủ đầu ra đa định dạng:
      - fb_background_card (5–28 từ cho status nền màu Facebook)
      - visualize_image_brief (concept ảnh + headline đã qua visual_text gate + prompt Art Director + caption bổ trợ)
      - visual_slides[] (cho plugin Carousel / Static Card)
      - video_beats[] (cho plugin Reels / Shorts / Remotion kèm dialect 3 miền)
      - social_variants (facebook_post, fb_bg_oneliner, threads_chain, tiktok_caption, pinned_comment, zalo_message)
    """
    normalized = unicodedata.normalize("NFC", str(text or "")).replace("\r\n", "\n").replace("\r", "\n").strip()
    raw_topic = unicodedata.normalize("NFC", str(topic or "")).replace("\r\n", "\n").replace("\r", "\n").strip()
    had_text_secret = bool(SECRET_REDACT_RE.search(normalized))
    had_topic_secret = bool(SECRET_REDACT_RE.search(raw_topic))
    safe_text = _sanitize_public_text(normalized)
    safe_topic = _sanitize_public_text(raw_topic)
    eff_dialect = _normalize_dialect(dialect)
    paras = [p.strip() for p in re.split(r"\n+", safe_text) if p.strip()]
    protected = DEC_PROTECT_RE.sub(r"\1<DEC>\2", safe_text)
    sents = [s.replace("<DEC>", ".").strip() for s in re.split(r"(?<=[.!?…])\s+|\n+", protected) if s.strip()]
    total_words = len(WORD_RE.findall(safe_text))

    if total_words <= 32:
        length_bucket = "micro_bg"
    elif total_words <= 130:
        length_bucket = "short_caption"
    elif total_words <= 380:
        length_bucket = "medium_story"
    else:
        length_bucket = "long_deep"

    first_para = paras[0] if paras else safe_text
    last_para = paras[-1] if paras else safe_text
    headline = _clean_short_line(first_para, 10)
    subline = _clean_short_line(paras[1] if len(paras) > 1 else (sents[1] if len(sents) > 1 else ""), 15)
    fb_bg_text = _clean_short_line(first_para if len(WORD_RE.findall(first_para)) <= 24 else (sents[0] if sents else first_para), 24)

    # Kiểm định riêng headline chữ trên ảnh qua cổng visual_text để đảm bảo 0 AI slop & đúng ngân sách từ
    vis_text_sample = headline if not subline else f"{headline}\n\n{subline}"
    vis_gate = visual_gate_fn(vis_text_sample)
    vis_spec = _choose_visual_concept(safe_text, visual_style=visual_style)

    # Tạo visual_slides (tối đa 6 slide, loại lặp nguyên tiêu đề khỏi thân slide)
    slides: list[dict[str, Any]] = [{
        "slide_no": 1,
        "role": "cover",
        "headline": headline,
        "body": subline,
        "whitespace_min_pct": 70,
        "visual_cue": "Tiêu đề nổi bật ở tâm điểm, 0 chữ vụn quanh mép.",
        "data_slots": [],
    }]
    if len(paras) > 2:
        body_paras = paras[1:-1]
    elif len(paras) > 1:
        body_paras = paras[1:]
    else:
        body_paras = sents[1:]
    for idx, bp in enumerate(body_paras[:4], 2):
        sh = _clean_short_line(bp, 8)
        rest = bp[len(sh):].lstrip(" .,;:-–—") if bp.startswith(sh) and len(bp) > len(sh) + 12 else bp
        slides.append({
            "slide_no": idx,
            "role": "point",
            "headline": sh,
            "body": _clean_short_line(rest, 30),
            "whitespace_min_pct": 65,
            "visual_cue": "1 ý chính mỗi thẻ, biểu tượng tối giản hoặc con số lớn nếu có.",
            "data_slots": re.findall(r"\b\d+(?:[.,]\d+)?\s*(?:%|triệu|tỷ|ngàn|nghìn|giờ|phút|ngày|năm)\b", bp, re.I)[:3],
        })
    if len(paras) > 2:
        ch = _clean_short_line(last_para, 9)
        crest = last_para[len(ch):].lstrip(" .,;:-–—") if last_para.startswith(ch) and len(last_para) > len(ch) + 10 else last_para
        slides.append({
            "slide_no": len(slides) + 1,
            "role": "closing",
            "headline": ch,
            "body": _clean_short_line(crest, 26),
            "whitespace_min_pct": 70,
            "visual_cue": "Câu chốt đọng lại, khoảng trống thoáng, 0 nút bấm sến.",
            "data_slots": [],
        })

    # Tạo video_beats v1.1 (kèm timing ms & tts_text sạch cho VieNeu-TTS / unslop-video)
    def _to_tts_text(s: str) -> str:
        t = re.sub(r"(\d+)\s*%", r"\1 phần trăm", s)
        t = re.sub(r"\bP&L\b", "bảng lãi lỗ", t, flags=re.I)
        t = t.replace("/", " trên ").replace("(", ", ").replace(")", ", ")
        return re.sub(r"\s+", " ", t).strip()

    video_beats: list[dict[str, Any]] = []
    ms_cursor = 0
    for b_idx, sent in enumerate(sents[:8], 1):
        spoken = _clean_short_line(sent, 26)
        wc = max(1, len(WORD_RE.findall(spoken)))
        dur_ms = max(2500, int(round((wc / 155.0) * 60000.0)))
        pause_ms = 320 if b_idx == 1 else 240
        sec_start = int(round(ms_cursor / 1000.0))
        sec_end = int(round((ms_cursor + dur_ms) / 1000.0))
        video_beats.append({
            "beat_no": b_idx,
            "sec_range": f"{sec_start}s–{sec_end}s",
            "start_ms": ms_cursor,
            "duration_ms": dur_ms,
            "pause_after_ms": pause_ms,
            "role": "hook_3s" if b_idx == 1 else ("closing" if b_idx == len(sents[:8]) else "body"),
            "spoken_line": spoken,
            "tts_text": _to_tts_text(spoken),
            "dialect": eff_dialect,
            "aspect_ratio": "9:16",
            "on_screen_text": _clean_short_line(spoken, 7),
            "visual_action": (
                "Cảnh thao tác thật / biểu cảm trực diện ở 1,5 giây đầu"
                if b_idx == 1
                else "Cắt cảnh minh họa cụ thể / B-roll thực địa hoặc màn hình thật khớp lời nói"
            ),
        })
        ms_cursor += dur_ms + pause_ms

    # Biến thể đa kênh (trên bản safe_text đã che secret)
    threads_chain = [_clean_short_line(p, 48) for p in paras[:4]] or [_clean_short_line(safe_text, 48)]
    caption_companion = (
        safe_text
        if total_words <= 120
        else "\n\n".join(paras[:2] + ([last_para] if len(paras) > 2 else []))
    )
    tiktok_caption = _clean_short_line(first_para, 35)
    zalo_msg = _clean_short_line(" ".join(paras[:2]), 80)

    # Dựng image_prompt_en chuẩn Art Director (tách riêng chữ Việt để render overlay sắc nét, tránh AI vẽ sai dấu!)
    topic_hint = _sanitize_public_text(raw_topic, replacement="") or headline.replace("[REDACTED_SECRET]", "").strip()
    image_prompt_en = (
        f"{vis_spec['prompt_style']}. Visual theme: {topic_hint}. "
        f"Aspect ratio {vis_spec['aspect_ratio']}. "
        "Leave clean unobstructed negative space for crisp Vietnamese typography overlay; "
        "do NOT bake messy distorted text into the pixels unless explicitly rendering clean minimal vector graphics."
    )

    p = persona if isinstance(persona, dict) else {}
    gr = gate_result if isinstance(gate_result, dict) else {}
    report = gr.get("report") if isinstance(gr.get("report"), dict) else {}
    findings = report.get("findings") if isinstance(report.get("findings"), list) else []
    bundle_id = hashlib.sha256(f"{safe_text}|{eff_dialect}|{vis_spec['concept_type']}".encode("utf-8")).hexdigest()[:12]
    has_red3 = any(isinstance(f, dict) and f.get("rule_id") == "RED3_SECRET_LEAK" for f in findings)
    had_secret = has_red3 or had_text_secret or had_topic_secret
    tts_preset = {
        "south": "vn_south_warm_conversational",
        "north": "vn_north_crisp_editorial",
        "central": "vn_central_natural_warm",
    }.get(eff_dialect, "vn_neutral_clear")

    return {
        "schema": "unslop.content_bundle.v1",
        "bundle_minor": "1.1",
        "schema_version": "6.4.0",
        "bundle_id": bundle_id,
        "export_ready": bool(gr.get("passed")) and (not had_secret),
        "topic": safe_topic or headline,
        "dialect": eff_dialect,
        "persona_slug": p.get("slug") if p else None,
        "recommended_format": {
            "length_bucket": length_bucket,
            "total_words": total_words,
            "prefer_fb_background": total_words <= 28,
        },
        "gate_verdict": {
            "passed": gr.get("passed", False),
            "verdict": gr.get("verdict"),
            "slop_score": gr.get("slop_score"),
            "humanity_score": gr.get("humanity_score"),
            "genre": gr.get("genre"),
        },
        "source_text": safe_text,
        "fb_background_card": {
            "text": fb_bg_text,
            "word_count": len(WORD_RE.findall(fb_bg_text)),
            "ready_for_fb_bg": 4 <= len(WORD_RE.findall(fb_bg_text)) <= 28,
            "bg_palette_suggestion": "Nền đơn sắc có sẵn trên Facebook: Đen chữ trắng (thẳng gắt) hoặc Xanh navy / Be ấm chữ đậm (gần gũi).",
        },
        "visualize_image_brief": {
            "concept_type": vis_spec["concept_type"],
            "aspect_ratio": vis_spec["aspect_ratio"],
            "layout_guide": vis_spec["layout"],
            "headline_on_image": headline,
            "subline_on_image": subline,
            "whitespace_min_pct": 65,
            "vietnamese_diacritics_rule": "Nếu dùng AI image_gen, ưu tiên ảnh nền/minh họa không nhồi chữ rồi ghép chữ Việt bằng HTML/SVG hoặc giữ đúng ≤6 từ rõ dấu; luôn tự soi mắt kiểm 0 mất dấu trước khi gửi.",
            "image_prompt_en": image_prompt_en,
            "caption_companion": caption_companion,
            "caption_rule": "Caption bổ trợ góc nhìn/trải nghiệm thật đằng sau tấm ảnh — KHÔNG đọc lại nguyên văn chữ đã nằm trên ảnh.",
            "render_tokens": {
                "canvas_px": [1080, 1080] if vis_spec["aspect_ratio"] == "1:1" else [1080, 1350],
                "safe_zone_box": {"x": 0.08, "y": 0.08, "w": 0.84, "h": 0.30},
                "palette": {"bg": "#FAFAF8", "fg": "#111317", "accent": "#C84B31"},
                "font_roles": {"heading": "Noto Serif", "body": "Be Vietnam Pro"},
            },
            "visual_gate_check": {
                "passed": vis_gate["passed"],
                "slop_score": vis_gate["slop_score"],
                "verdict": vis_gate["verdict"],
            },
        },
        "visual_slides": slides,
        "tts_profile": {
            "engine": "vieneu-tts",
            "voice_preset": tts_preset,
            "dialect": eff_dialect,
            "ref_audio_uri": None,
            "ref_text": None,
            "speed": 1.0,
            "sample_rate_hz": 24000,
        },
        "video_beats": video_beats,
        "social_variants": {
            "facebook_post": safe_text,
            "fb_bg_oneliner": fb_bg_text,
            "threads_chain": threads_chain,
            "tiktok_caption": tiktok_caption,
            "pinned_comment": f"Anh em gặp ca tương tự thì đang xử lý kiểu nào — chia sẻ cách làm thực tế bên dưới để cùng đối chiếu.",
            "zalo_message": zalo_msg,
        },
    }
