from app.services.scoring import compute_total_score, normalize_scores, recommendation_for


def test_total_score_weights():
    scores = {
        "skill": 100,
        "experience": 100,
        "project": 100,
        "education": 100,
        "depth": 100,
        "potential": 100,
    }
    assert compute_total_score(scores) == 100
    scores = {"skill": 100, "experience": 0, "project": 0, "education": 0}
    assert compute_total_score(scores) == 30
    # 技能30% + 项目25% + 经验20% + 学历10% = 85，深度与潜力不参与加权
    scores = {
        "skill": 100,
        "experience": 100,
        "project": 100,
        "education": 100,
        "depth": 0,
        "potential": 0,
    }
    assert compute_total_score(scores) == 85


def test_normalize_scores_clamps_and_fills():
    scores = normalize_scores({"skill": 150, "experience": -5, "project": "abc", "education": 70})
    assert scores == {
        "skill": 100,
        "experience": 0,
        "project": 0,
        "education": 70,
        "depth": 0,
        "potential": 0,
    }


def test_recommendation_thresholds():
    assert recommendation_for(90) == "建议面试"
    assert recommendation_for(80) == "建议面试"
    assert recommendation_for(79) == "进一步考察"
    assert recommendation_for(60) == "进一步考察"
    assert recommendation_for(59) == "暂不推荐"
