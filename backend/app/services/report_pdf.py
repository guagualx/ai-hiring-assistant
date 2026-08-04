"""候选人 AI 评估报告导出 PDF（PyMuPDF 生成，嵌入中文字体保证排版一致）。"""

import os
from datetime import datetime, timezone
from typing import Any

import fitz

_FONT_CANDIDATES = (
    r"C:\Windows\Fonts\simhei.ttf",   # 黑体
    r"C:\Windows\Fonts\msyh.ttc",     # 微软雅黑
    r"C:\Windows\Fonts\Deng.ttf",     # 等线
    r"C:\Windows\Fonts\simsun.ttc",   # 宋体
)
_FONT_FILE = next((p for p in _FONT_CANDIDATES if os.path.exists(p)), None)
_FONT_NAME = "fzreport"

ACCENT = (0.15, 0.39, 0.92)
DARK = (0.13, 0.16, 0.21)
GRAY = (0.45, 0.5, 0.58)
GREEN = (0.09, 0.64, 0.29)
ORANGE = (0.85, 0.47, 0.02)
RED = (0.86, 0.15, 0.15)


def _score_color(value: int) -> tuple:
    if value >= 80:
        return GREEN
    if value >= 60:
        return ORANGE
    return RED


def _wrap(text: str, max_chars: int) -> list[str]:
    lines = []
    for raw_line in text.split("\n"):
        while len(raw_line) > max_chars:
            lines.append(raw_line[:max_chars])
            raw_line = raw_line[max_chars:]
        lines.append(raw_line)
    return lines


def _format_ts(iso: str) -> str:
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone().strftime("%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return iso or ""


def build_candidate_report_pdf(
    *,
    position: dict[str, Any],
    candidate: dict[str, Any],
    job_profile: dict[str, Any] | None,
    candidate_profile: dict[str, Any] | None,
    evaluation: dict[str, Any],
) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    margin = 48
    page_width = page.rect.width
    y = margin

    def _text_args(size):
        kwargs = {"fontname": _FONT_NAME, "fontsize": size}
        if _FONT_FILE:
            kwargs["fontfile"] = _FONT_FILE
        return kwargs

    def put(text: str, size: float = 10.5, spacing: float = 3.5, color=DARK, gap_after: float = 0):
        nonlocal page, y
        max_chars = max(10, int((page_width - margin * 2) / (size * 1.0)))
        for line in _wrap(text, max_chars):
            if y > page.rect.height - margin - 24:
                page = doc.new_page()
                y = margin
            page.insert_text((margin, y), line, color=color, **_text_args(size))
            y += size + spacing
        y += gap_after

    def heading(text: str):
        nonlocal page, y
        y += 5
        if y > page.rect.height - margin - 24:
            page = doc.new_page()
            y = margin
        page.insert_text((margin, y), text, color=ACCENT, **_text_args(12.5))
        y += 16
        page.draw_line((margin, y), (page_width - margin, y), color=(0.85, 0.89, 0.95), width=0.9)
        y += 8

    def score_bar(label: str, value: int):
        nonlocal page, y
        if y > page.rect.height - margin - 24:
            page = doc.new_page()
            y = margin
        bar_x = margin + 100
        bar_width = page_width - margin - bar_x - 36
        color = _score_color(value)
        page.insert_text((margin, y), label, color=DARK, **_text_args(10))
        page.insert_text((page_width - margin - 30, y), str(value), color=color, **_text_args(10))
        page.draw_rect(fitz.Rect(bar_x, y - 7, bar_x + bar_width, y - 1), color=None, fill=(0.93, 0.95, 0.98))
        page.draw_rect(
            fitz.Rect(bar_x, y - 7, bar_x + bar_width * max(0, min(100, value)) / 100, y - 1),
            color=None,
            fill=color,
        )
        y += 17

    # 标题
    page.insert_text(
        (margin, y),
        f"{candidate.get('name') or '候选人'} · AI 评估报告",
        color=DARK,
        **_text_args(19),
    )
    y += 26
    parsed = candidate.get("parsed_json") or {}
    put(f"岗位：{position.get('title') or ''}    岗位类型：{(job_profile or {}).get('position_type') or '未知'}", size=10, color=GRAY)
    put(
        f"学历：{parsed.get('education') or '未知'}    专业：{parsed.get('major') or '未知'}    工作年限：{parsed.get('experience') or '未知'}",
        size=10,
        color=GRAY,
    )
    put(f"评估时间：{_format_ts(evaluation.get('created_at') or '')}", size=10, color=GRAY, gap_after=8)

    # 一、简历分析
    if candidate_profile:
        heading("一、简历分析")
        tags = "、".join(candidate_profile.get("ai_tags") or [])
        if tags:
            put(f"AI 标签：{tags}")
        if candidate_profile.get("summary"):
            put(f"画像摘要：{candidate_profile['summary']}")
        if candidate_profile.get("recommendation_direction"):
            put(f"推荐方向：{candidate_profile['recommendation_direction']}")
        skills = "、".join(candidate_profile.get("skills") or [])
        put(f"技能：{skills or '无'}")
        for label, key in (("工作经历", "work_experience"), ("项目经历", "projects")):
            items = candidate_profile.get(key) or []
            put(f"{label}：")
            for item in items:
                put(f"    · {item}")
            if not items:
                put("    · 无")

    # 二、匹配报告
    heading("二、匹配报告")
    put(
        f"综合匹配度：{evaluation.get('total_score')}    推荐结论：{evaluation.get('recommendation')}",
        size=11,
        gap_after=4,
    )
    if evaluation.get("summary"):
        put(f"岗位适配总结：{evaluation['summary']}", gap_after=4)

    scores = evaluation.get("scores") or {}
    score_labels = {
        "skill": "技能匹配度",
        "experience": "经验匹配度",
        "project": "项目匹配度",
        "education": "学历匹配度",
        "depth": "技术深度",
        "potential": "成长潜力",
    }
    for key, label in score_labels.items():
        score_bar(label, int(scores.get(key, 0)))
    y += 4

    stability = evaluation.get("stability") or {}
    if stability:
        put(f"稳定性评估：{stability.get('score', '-')}/100    {stability.get('analysis') or ''}")
    credibility = evaluation.get("credibility") or {}
    if credibility:
        put(f"简历真实性：{credibility.get('score', '-')}/100")
        topics = "、".join(credibility.get("verify_topics") or [])
        if topics:
            put(f"建议面试验证：{topics}")

    for label, key in (("优势", "strengths"), ("不足", "weaknesses"), ("风险", "risks")):
        items = evaluation.get(key) or []
        put(f"{label}：")
        for item in items:
            put(f"    · {item}")
        if not items:
            put("    · 无")

    questions = evaluation.get("interview_questions") or []
    put("推荐面试问题：")
    for index, question in enumerate(questions, 1):
        put(f"    {index}. {question}")

    doc.set_metadata({"title": f"{candidate.get('name') or '候选人'} AI 评估报告"})
    doc.subset_fonts()  # 只保留用到的字形，避免整包字体导致文件过大
    output = doc.tobytes()
    doc.close()
    return output
