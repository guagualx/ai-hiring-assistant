"""评分规则：加权综合分 + 推荐阈值（后端保证可复现）。"""

WEIGHTS = {
    "skill": 0.30,
    "project": 0.25,
    "experience": 0.20,
    "education": 0.10,
    "depth": 0.10,
    "potential": 0.05,
}

SCORE_KEYS = ["skill", "experience", "project", "education", "depth", "potential"]


def _clamp(value: int) -> int:
    return max(0, min(100, value))


def normalize_scores(raw: dict | None) -> dict:
    raw = raw or {}
    scores = {}
    for key in SCORE_KEYS:
        try:
            value = int(raw.get(key, 0))
        except (TypeError, ValueError):
            value = 0
        scores[key] = _clamp(value)
    return scores


def compute_total_score(scores: dict) -> int:
    """综合分 = 技能30% + 项目25% + 经验20% + 学历10% + 技术深度10% + 成长潜力5%。"""
    total = sum(WEIGHTS[key] * _clamp(int(scores.get(key, 0))) for key in WEIGHTS)
    return round(total)


def recommendation_for(total_score: int) -> str:
    if total_score >= 80:
        return "建议面试"
    if total_score >= 60:
        return "进一步考察"
    return "暂不推荐"
