import os
import time

import fitz
import pytest
from fastapi.testclient import TestClient

import app.services.llm as llm_module
import app.services.task_runner as task_runner
from app.main import app


class FakeProvider:
    def __init__(self, responses):
        self.responses = list(responses)

    def chat_json(self, system_prompt, user_prompt):
        if not self.responses:
            raise AssertionError("发生了一次预期之外的 LLM 调用")
        return self.responses.pop(0)


JD_RESULT = {
    "position": "Java后端工程师",
    "skills": [
        {"name": "Java", "importance": 5},
        {"name": "MySQL", "importance": 4},
    ],
    "experience": "3年以上",
    "education": "本科",
    "keywords": ["Java", "SpringBoot", "MySQL", "高并发"],
    "position_type": "Java后端工程师",
    "core_abilities": {"后端开发": 40, "高并发设计": 30, "项目经验": 20, "沟通协作": 10},
    "required_skills": ["Java", "SpringBoot", "MySQL"],
    "plus_skills": ["Redis", "消息队列", "微服务"],
    "hidden_requirements": ["技术沟通能力", "业务理解能力"],
    "hiring_risks": ["岗位要求过高", "技能要求不明确"],
    "profile_summary": "需要具备完整 Java 后端开发能力与高并发项目经验",
}

RESUME_ZHANGSAN = {
    "name": "张三",
    "education": "本科",
    "major": "计算机科学与技术",
    "work_experience": ["某公司后端开发2年"],
    "projects": ["电商系统开发"],
    "skills": ["Java", "SpringBoot", "MySQL"],
    "experience": "2年",
    "ai_tags": ["技术型人才", "后端开发", "高并发方向"],
    "strengths": ["Java 技术栈扎实"],
    "weaknesses": ["缺少微服务经验"],
    "risks": ["项目描述需面试验证"],
    "credibility": {"score": 88, "strengths": ["有具体技术细节"], "risks": ["数据可能夸大"], "verify_topics": ["高并发方案"]},
    "recommendation_direction": "适合 Java 后端/高并发方向",
    "profile_summary": "具备完整 Java 后端开发能力的高潜力候选人",
}

RESUME_LISI = {
    "name": "李四",
    "education": "大专",
    "major": "软件技术",
    "work_experience": ["某外包公司1年"],
    "projects": ["内部管理系统"],
    "skills": ["Java", "MySQL"],
    "experience": "1年",
    "ai_tags": ["技术型人才", "后端开发"],
    "strengths": ["掌握 Java 基础"],
    "weaknesses": ["缺少高并发经验"],
    "risks": ["成长空间需验证"],
    "credibility": {"score": 80, "strengths": ["有项目名称"], "risks": ["规模描述模糊"], "verify_topics": ["项目细节"]},
    "recommendation_direction": "适合初级后端方向",
    "profile_summary": "基础扎实但经验尚浅的初级候选人",
}

MATCH_ZHANGSAN = {
    "scores": {
        "skill": 92,
        "experience": 80,
        "project": 90,
        "education": 85,
        "depth": 88,
        "potential": 90,
    },
    "stability": {"score": 85, "analysis": "过去3年工作连续性良好，无明显频繁跳槽风险"},
    "credibility": {
        "score": 88,
        "strengths": ["项目描述包含具体技术细节"],
        "risks": ["高并发数据缺少具体优化方案"],
        "verify_topics": ["数据库优化", "缓存设计", "系统架构"],
    },
    "summary": "该候选人具备较完整 Java 后端开发能力，项目经验与岗位高度相关，建议进入技术面试。",
    "strengths": ["Java 技术栈匹配度高", "有电商业务项目经验"],
    "weaknesses": ["缺少 Redis 经验", "工作年限略低于要求"],
    "risks": ["项目描述需要面试验证"],
    "interview_questions": [
        "请描述电商系统的高并发方案",
        "如何做 MySQL 索引优化",
        "SpringBoot 自动装配原理是什么",
    ],
}

MATCH_LISI = {
    "scores": {
        "skill": 70,
        "experience": 60,
        "project": 65,
        "education": 50,
        "depth": 55,
        "potential": 70,
    },
    "stability": {"score": 80, "analysis": "工作经历连续，稳定性尚可"},
    "credibility": {
        "score": 82,
        "strengths": ["有具体项目名称与职责描述"],
        "risks": ["项目规模描述模糊"],
        "verify_topics": ["微服务实践细节"],
    },
    "summary": "技能符合岗位要求，但缺少与岗位高度相关的业务项目经验，可进一步考察。",
    "strengths": ["掌握 Java 基础"],
    "weaknesses": ["缺少高并发项目经验", "学历低于岗位要求"],
    "risks": ["成长空间需面试验证"],
    "interview_questions": [
        "讲一下你参与的项目",
        "Java 集合框架了解多少",
        "如何排查线上内存溢出",
    ],
}

def _make_pdf(tmp_path, filename: str, lines: str) -> str:
    path = tmp_path / filename
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), lines, fontname="china-s")
    doc.save(str(path))
    doc.close()
    return str(path)


def _wait_task(client, task_id: int, timeout: float = 10.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        task = client.get(f"/api/tasks/{task_id}").json()["data"]
        if task["status"] in ("success", "failed"):
            return task
        time.sleep(0.05)
    raise AssertionError(f"任务 {task_id} 等待超时")


@pytest.fixture()
def client(monkeypatch):
    provider = FakeProvider(
        [
            JD_RESULT,  # 岗位画像
            RESUME_ZHANGSAN,  # 张三简历解析
            MATCH_ZHANGSAN,  # 张三自动匹配
            RESUME_LISI,  # 李四简历解析
            MATCH_LISI,  # 李四自动匹配
            MATCH_ZHANGSAN,  # force 重评张三
            MATCH_LISI,  # force 重评李四
        ]
    )
    monkeypatch.setattr(task_runner, "get_provider", lambda: provider)
    with TestClient(app) as test_client:
        yield test_client


def test_full_business_flow(client, tmp_path):
    # 1. 创建岗位 → 自动触发 JD 解析
    resp = client.post(
        "/api/positions",
        json={
            "title": "Java后端工程师",
            "jd_text": "负责后端服务开发；要求熟悉Java、SpringBoot、MySQL；有高并发项目经验。",
        },
    )
    assert resp.status_code == 200
    position = resp.json()["data"]
    assert _wait_task(client, position["task_id"])["status"] == "success"
    parsed = client.get(f"/api/positions/{position['id']}").json()["data"]["parsed_json"]
    assert parsed["position"] == "Java后端工程师"
    assert parsed["skills"][0]["importance"] == 5
    # 岗位画像已持久化
    profile_detail = client.get(f"/api/positions/{position['id']}/profile").json()["data"]
    assert profile_detail["profile"]["position_type"] == "Java后端工程师"
    assert profile_detail["profile"]["core_abilities"]["后端开发"] == 40
    assert profile_detail["profile"]["required_skills"]
    assert profile_detail["profile"]["hiring_risks"]
    assert profile_detail["candidate_count"] == 0

    # 2. 批量上传两份 PDF 简历 → 自动触发简历解析
    pdf1 = _make_pdf(tmp_path, "张三.pdf", "张三 本科 计算机科学与技术 2年Java后端经验 电商系统开发")
    pdf2 = _make_pdf(tmp_path, "李四.pdf", "李四 大专 软件技术 1年Java开发经验 内部管理系统")
    with open(pdf1, "rb") as f1, open(pdf2, "rb") as f2:
        resp = client.post(
            f"/api/positions/{position['id']}/candidates",
            files=[
                ("files", ("张三.pdf", f1, "application/pdf")),
                ("files", ("李四.pdf", f2, "application/pdf")),
            ],
        )
    assert resp.status_code == 200
    uploads = resp.json()["data"]
    assert len(uploads) == 2
    for item in uploads:
        assert _wait_task(client, item["task_id"])["status"] == "success"

    candidates = client.get(f"/api/candidates?position_id={position['id']}").json()["data"]
    assert len(candidates) == 2
    assert all(c["status"] == "parsed" for c in candidates)
    names = {c["name"] for c in candidates}
    assert names == {"张三", "李四"}
    # 候选人画像已持久化并关联岗位
    first_candidate_id = candidates[0]["id"]
    candidate_detail = client.get(f"/api/candidates/{first_candidate_id}/profile").json()["data"]
    assert candidate_detail["profile"]["ai_tags"]
    assert candidate_detail["profile"]["credibility"]["score"] >= 0
    assert candidate_detail["profile"]["recommendation_direction"]
    assert any(p["id"] == position["id"] for p in candidate_detail["positions"])

    # 3. 上传后自动完成匹配（无需手动评估），排名立即可用
    auto_ranking = client.get(f"/api/positions/{position['id']}/ranking").json()["data"]
    assert all(item["total_score"] is not None for item in auto_ranking)
    assert len(auto_ranking) == 2
    # 手动评估不再重复创建任务
    resp = client.post(f"/api/positions/{position['id']}/evaluate")
    assert resp.status_code == 200
    assert resp.json()["data"]["count"] == 0
    assert resp.json()["data"]["already_evaluated"] == 2
    # force 重新评估全部
    resp = client.post(f"/api/positions/{position['id']}/evaluate?force=true")
    assert resp.json()["data"]["count"] == 2
    for item in resp.json()["data"]["tasks"]:
        assert _wait_task(client, item["task_id"])["status"] == "success"

    # 4. 排名：综合分降序，推荐结论与阈值一致
    ranking = client.get(f"/api/positions/{position['id']}/ranking").json()["data"]
    assert [r["name"] for r in ranking] == ["张三", "李四"]
    assert ranking[0]["total_score"] == 88  # 92*0.3+90*0.25+80*0.2+85*0.1+88*0.1+90*0.05 = 87.9 → 88
    assert ranking[0]["recommendation"] == "建议面试"
    assert ranking[1]["total_score"] == 63  # 70*0.3+65*0.25+60*0.2+50*0.1+55*0.1+70*0.05 = 63.25 → 63
    assert ranking[1]["recommendation"] == "进一步考察"
    assert ranking[0]["summary"]
    assert ranking[0]["strengths"]
    assert ranking[0]["risks"]
    assert ranking[0]["hr_decision"] == "待确认"

    # 5. 评估报告：六维分数 + 优势/不足/风险 + 面试题
    report = client.get(
        f"/api/positions/{position['id']}/candidates/{ranking[0]['candidate_id']}/report"
    ).json()["data"]
    assert report["job_profile"]["position_type"] == "Java后端工程师"
    assert report["candidate_profile"]["ai_tags"]
    assert report["candidate"]["name"] == "张三"
    assert report["evaluation"]["total_score"] == 88
    assert report["evaluation"]["recommendation"] == "建议面试"
    assert len(report["evaluation"]["scores"]) == 6
    assert report["evaluation"]["strengths"]
    assert report["evaluation"]["weaknesses"]
    assert report["evaluation"]["risks"]
    assert len(report["evaluation"]["interview_questions"]) >= 3
    assert report["evaluation"]["stability"]["score"] == 85
    assert report["evaluation"]["credibility"]["verify_topics"]
    assert "建议进入技术面试" in report["evaluation"]["summary"]

    # 7. 招聘漏斗
    funnel = client.get(f"/api/positions/{position['id']}/funnel").json()["data"]
    assert funnel == {
        "received": 2,
        "high_match": 1,  # 张三 88 ≥ 70，李四 63 < 70
        "recommended_interview": 1,
        "invited": 0,
        "eliminated": 0,
        "pending_confirmation": 2,
    }

    # 8. HR 决策更新
    resp = client.patch(
        f"/api/candidates/{ranking[0]['candidate_id']}/decision",
        json={"decision": "邀约面试"},
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["hr_decision"] == "邀约面试"
    funnel = client.get(f"/api/positions/{position['id']}/funnel").json()["data"]
    assert funnel["pending_confirmation"] == 1
    assert funnel["invited"] == 1

    # 淘汰李四 → 漏斗"已淘汰"联动
    client.patch(
        f"/api/candidates/{ranking[1]['candidate_id']}/decision",
        json={"decision": "已淘汰"},
    )
    funnel = client.get(f"/api/positions/{position['id']}/funnel").json()["data"]
    assert funnel["eliminated"] == 1
    assert funnel["pending_confirmation"] == 0

    # 9. 岗位状态更新
    resp = client.patch(f"/api/positions/{position['id']}/status", json={"job_status": "暂停"})
    assert resp.json()["data"]["job_status"] == "暂停"
    client.patch(f"/api/positions/{position['id']}/status", json={"job_status": "招聘中"})

    # 10. 最近分析动态
    activity = client.get("/api/dashboard/activity").json()["data"]
    assert len(activity) >= 5
    assert any("简历分析完成" in item["text"] for item in activity)
    # 12. 分析历史查询
    history = client.get("/api/analysis-history").json()["data"]
    assert any(h["type"] == "jd_parse" and h["status"] == "success" for h in history)
    assert any(h["type"] == "match_score" and h["candidate_name"] == "张三" for h in history)

    # 6. Dashboard 统计
    stats = client.get("/api/dashboard/stats").json()["data"]
    assert stats["position_count"] == 1
    assert stats["candidate_count"] == 2
    assert stats["task_count"] >= 5


def test_scan_pdf_marks_resume_task_failed(client, tmp_path):
    resp = client.post("/api/positions", json={"title": "Java后端工程师", "jd_text": "JD 文本"})
    position = resp.json()["data"]
    assert _wait_task(client, position["task_id"])["status"] == "success"

    scan_pdf = _make_pdf(tmp_path, "扫描件.pdf", "")
    scan_pdf = str(scan_pdf)
    with open(scan_pdf, "rb") as f:
        resp = client.post(
            f"/api/positions/{position['id']}/candidates",
            files=[("files", ("扫描件.pdf", f, "application/pdf"))],
        )
    assert resp.status_code == 200
    item = resp.json()["data"][0]
    task = _wait_task(client, item["task_id"])
    assert task["status"] == "failed"
    assert "扫描件" in task["error"]
    candidate = client.get(f"/api/candidates/{item['candidate']['id']}").json()["data"]
    assert candidate["status"] == "failed"


def test_evaluate_requires_parsed_candidates(client):
    resp = client.post("/api/positions", json={"title": "岗位", "jd_text": "JD 文本"})
    position = resp.json()["data"]
    assert _wait_task(client, position["task_id"])["status"] == "success"
    resp = client.post(f"/api/positions/{position['id']}/evaluate")
    assert resp.status_code == 400
    assert "候选人" in resp.json()["detail"]


def test_evaluate_selected_candidates(client, tmp_path):
    """上传后自动评估；candidate_ids 用于按需重新评估指定候选人。"""
    resp = client.post("/api/positions", json={"title": "Java后端工程师", "jd_text": "JD 文本"})
    position = resp.json()["data"]
    assert _wait_task(client, position["task_id"])["status"] == "success"

    pdf1 = _make_pdf(tmp_path, "候选人甲.pdf", "候选人甲 本科 计算机 2年 Java")
    pdf2 = _make_pdf(tmp_path, "候选人乙.pdf", "候选人乙 硕士 软件工程 3年 Java")
    with open(pdf1, "rb") as f1, open(pdf2, "rb") as f2:
        resp = client.post(
            f"/api/positions/{position['id']}/candidates",
            files=[
                ("files", ("候选人甲.pdf", f1, "application/pdf")),
                ("files", ("候选人乙.pdf", f2, "application/pdf")),
            ],
        )
    uploads = resp.json()["data"]
    for item in uploads:
        assert _wait_task(client, item["task_id"])["status"] == "success"
    first_id = uploads[0]["candidate"]["id"]
    second_id = uploads[1]["candidate"]["id"]

    # 两个候选人均已由自动评估生成报告，确认排名已就绪
    auto_ranking = client.get(f"/api/positions/{position['id']}/ranking").json()["data"]
    assert all(item["total_score"] is not None for item in auto_ranking)

    # 按 candidate_ids 只重新评估第一个
    resp = client.post(
        f"/api/positions/{position['id']}/evaluate?candidate_ids={first_id}"
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["count"] == 1
    assert _wait_task(client, data["tasks"][0]["task_id"])["status"] == "success"

    # 无效选择报 400
    resp = client.post(f"/api/positions/{position['id']}/evaluate?candidate_ids=99999")
    assert resp.status_code == 400


def test_duplicate_upload_reparses_failed_candidate(client, tmp_path):
    """同一份解析失败的简历重传时，应重新解析而不是静默复用。"""
    resp = client.post("/api/positions", json={"title": "岗位", "jd_text": "JD 文本"})
    position = resp.json()["data"]
    assert _wait_task(client, position["task_id"])["status"] == "success"

    pdf_path = tmp_path / "scan.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(str(pdf_path))
    doc.close()
    with open(pdf_path, "rb") as f:
        resp = client.post(
            f"/api/positions/{position['id']}/candidates",
            files=[("files", ("scan.pdf", f, "application/pdf"))],
        )
    first = resp.json()["data"][0]
    assert _wait_task(client, first["task_id"])["status"] == "failed"

    with open(pdf_path, "rb") as f:
        resp = client.post(
            f"/api/positions/{position['id']}/candidates",
            files=[("files", ("scan.pdf", f, "application/pdf"))],
        )
    second = resp.json()["data"][0]
    assert second["reparsed"] is True
    assert second["task_id"] is not None
    assert second["candidate"]["id"] == first["candidate"]["id"]
    assert _wait_task(client, second["task_id"])["status"] == "failed"


def test_create_position_without_key_returns_503(client, monkeypatch):
    monkeypatch.setattr(llm_module.settings, "llm_api_key", "")
    resp = client.post("/api/positions", json={"title": "岗位", "jd_text": "JD 文本"})
    assert resp.status_code == 503
    assert "LLM API Key" in resp.json()["detail"]


@pytest.fixture()
def dedup_client(monkeypatch):
    provider = FakeProvider(
        [
            JD_RESULT,  # 岗位A画像
            RESUME_ZHANGSAN,  # 张三简历解析
            MATCH_ZHANGSAN,  # 张三自动匹配（岗位A）
            JD_RESULT,  # 岗位B画像
            MATCH_ZHANGSAN,  # 复用画像后自动匹配（岗位B）
        ]
    )
    monkeypatch.setattr(task_runner, "get_provider", lambda: provider)
    with TestClient(app) as test_client:
        yield test_client


def test_resume_dedup_and_multi_position(dedup_client, tmp_path):
    client = dedup_client
    # 岗位 A
    resp = client.post("/api/positions", json={"title": "Java后端工程师", "jd_text": "JD 文本"})
    position_a = resp.json()["data"]
    assert _wait_task(client, position_a["task_id"])["status"] == "success"
    pdf = _make_pdf(tmp_path, "张三.pdf", "张三 本科 计算机 2年 Java 电商系统")
    with open(pdf, "rb") as f:
        resp = client.post(
            f"/api/positions/{position_a['id']}/candidates",
            files=[("files", ("张三.pdf", f, "application/pdf"))],
        )
    item = resp.json()["data"][0]
    assert item["reused"] is False
    assert _wait_task(client, item["task_id"])["status"] == "success"
    candidate_id = item["candidate"]["id"]

    # 岗位 B：同一份简历 → 复用画像，不重复解析
    resp = client.post("/api/positions", json={"title": "高级后端工程师", "jd_text": "JD 文本"})
    position_b = resp.json()["data"]
    assert _wait_task(client, position_b["task_id"])["status"] == "success"
    with open(pdf, "rb") as f:
        resp = client.post(
            f"/api/positions/{position_b['id']}/candidates",
            files=[("files", ("张三.pdf", f, "application/pdf"))],
        )
    item_b = resp.json()["data"][0]
    assert item_b["reused"] is True
    assert item_b["task_id"] is None
    assert item_b["candidate"]["id"] == candidate_id

    # 候选人同时参与两个岗位，上传后已自动完成两份匹配
    detail = client.get(f"/api/candidates/{candidate_id}/profile").json()["data"]
    assert len(detail["positions"]) == 2
    assert len(detail["match_results"]) == 2
    assert {m["position_title"] for m in detail["match_results"]} == {
        "Java后端工程师",
        "高级后端工程师",
    }

    # 旧版单候选人报告接口在多岗位时拒绝
    resp = client.get(f"/api/candidates/{candidate_id}/report")
    assert resp.status_code == 400


def test_delete_position_cleans_up_linked_candidates(dedup_client, tmp_path):
    client = dedup_client
    resp = client.post("/api/positions", json={"title": "待删除岗位", "jd_text": "JD 文本"})
    position = resp.json()["data"]
    assert _wait_task(client, position["task_id"])["status"] == "success"
    pdf = _make_pdf(tmp_path, "候选人.pdf", "候选人 本科 计算机 2年 Java")
    with open(pdf, "rb") as f:
        resp = client.post(
            f"/api/positions/{position['id']}/candidates",
            files=[("files", ("候选人.pdf", f, "application/pdf"))],
        )
    candidate_id = resp.json()["data"][0]["candidate"]["id"]
    assert _wait_task(client, resp.json()["data"][0]["task_id"])["status"] == "success"

    # 招聘中的岗位不能删除
    resp = client.delete(f"/api/positions/{position['id']}")
    assert resp.status_code == 400

    # 标记已完成后可删除，且只属于该岗位的候选人一并清理
    client.patch(f"/api/positions/{position['id']}/status", json={"job_status": "已完成"})
    resp = client.delete(f"/api/positions/{position['id']}")
    assert resp.status_code == 200
    assert resp.json()["data"]["deleted"] is True
    assert client.get(f"/api/candidates/{candidate_id}").status_code == 404


def test_delete_candidate(dedup_client, tmp_path):
    client = dedup_client
    resp = client.post("/api/positions", json={"title": "岗位", "jd_text": "JD 文本"})
    position = resp.json()["data"]
    assert _wait_task(client, position["task_id"])["status"] == "success"
    pdf = _make_pdf(tmp_path, "候选人.pdf", "候选人 本科 计算机 2年 Java")
    with open(pdf, "rb") as f:
        resp = client.post(
            f"/api/positions/{position['id']}/candidates",
            files=[("files", ("候选人.pdf", f, "application/pdf"))],
        )
    candidate_id = resp.json()["data"][0]["candidate"]["id"]
    assert _wait_task(client, resp.json()["data"][0]["task_id"])["status"] == "success"

    resp = client.delete(f"/api/candidates/{candidate_id}")
    assert resp.status_code == 200
    assert resp.json()["data"]["deleted"] is True
    assert client.get(f"/api/candidates/{candidate_id}").status_code == 404
    assert client.get(f"/api/candidates/{candidate_id}/profile").status_code == 404
    funnel = client.get(f"/api/positions/{position['id']}/funnel").json()["data"]
    assert funnel["received"] == 0


def test_health_reports_llm_configured(client):
    data = client.get("/api/health").json()
    assert data["status"] == "ok"
    assert data["llm_configured"] is True


def test_candidate_note_save(client, tmp_path):
    resp = client.post("/api/positions", json={"title": "岗位", "jd_text": "JD 文本"})
    position = resp.json()["data"]
    assert _wait_task(client, position["task_id"])["status"] == "success"
    pdf = _make_pdf(tmp_path, "候选人.pdf", "候选人 本科 计算机 2年 Java")
    with open(pdf, "rb") as f:
        resp = client.post(
            f"/api/positions/{position['id']}/candidates",
            files=[("files", ("候选人.pdf", f, "application/pdf"))],
        )
    candidate_id = resp.json()["data"][0]["candidate"]["id"]
    resp = client.patch(
        f"/api/candidates/{candidate_id}/note", json={"note": "下周三 14:00 面试"}
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["note"] == "下周三 14:00 面试"
    detail = client.get(f"/api/candidates/{candidate_id}").json()["data"]
    assert detail["note"] == "下周三 14:00 面试"


def test_delete_position_cleanup_resumes_option(dedup_client, tmp_path):
    client = dedup_client
    # 第一个岗位：删除时清理简历文件
    resp = client.post("/api/positions", json={"title": "岗位A", "jd_text": "JD 文本"})
    position_a = resp.json()["data"]
    assert _wait_task(client, position_a["task_id"])["status"] == "success"
    pdf_a = _make_pdf(tmp_path, "甲.pdf", "候选人甲 本科 计算机 2年 Java")
    with open(pdf_a, "rb") as f:
        resp = client.post(
            f"/api/positions/{position_a['id']}/candidates",
            files=[("files", ("甲.pdf", f, "application/pdf"))],
        )
    resume_a = resp.json()["data"][0]["candidate"]["resume_path"]
    client.patch(f"/api/positions/{position_a['id']}/status", json={"job_status": "已完成"})
    resp = client.delete(f"/api/positions/{position_a['id']}?cleanup_resumes=true")
    assert resp.status_code == 200
    assert not os.path.exists(resume_a)

    # 第二个岗位：删除时保留简历文件
    resp = client.post("/api/positions", json={"title": "岗位B", "jd_text": "JD 文本"})
    position_b = resp.json()["data"]
    assert _wait_task(client, position_b["task_id"])["status"] == "success"
    pdf_b = _make_pdf(tmp_path, "乙.pdf", "候选人乙 硕士 软件 3年 Java")
    with open(pdf_b, "rb") as f:
        resp = client.post(
            f"/api/positions/{position_b['id']}/candidates",
            files=[("files", ("乙.pdf", f, "application/pdf"))],
        )
    resume_b = resp.json()["data"][0]["candidate"]["resume_path"]
    client.patch(f"/api/positions/{position_b['id']}/status", json={"job_status": "暂停"})
    resp = client.delete(f"/api/positions/{position_b['id']}")
    assert resp.status_code == 200
    assert os.path.exists(resume_b)


def test_report_pdf_export(client, tmp_path):
    resp = client.post("/api/positions", json={"title": "Java后端工程师", "jd_text": "JD 文本"})
    position = resp.json()["data"]
    assert _wait_task(client, position["task_id"])["status"] == "success"
    pdf = _make_pdf(tmp_path, "张三.pdf", "张三 本科 计算机 2年 Java 电商")
    with open(pdf, "rb") as f:
        resp = client.post(
            f"/api/positions/{position['id']}/candidates",
            files=[("files", ("张三.pdf", f, "application/pdf"))],
        )
    candidate_id = resp.json()["data"][0]["candidate"]["id"]
    deadline = time.time() + 30
    while time.time() < deadline:
        ranking = client.get(f"/api/positions/{position['id']}/ranking").json()["data"]
        if ranking and ranking[0]["total_score"] is not None:
            break
        time.sleep(0.2)
    resp = client.get(
        f"/api/positions/{position['id']}/candidates/{candidate_id}/report.pdf"
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert len(resp.content) > 1000
    assert resp.content[:5] == b"%PDF-"


def test_backup_database(client):
    resp = client.post("/api/dashboard/backup")
    assert resp.status_code == 200
    filename = resp.json()["data"]["filename"]
    assert filename.startswith("app-") and filename.endswith(".db")
    from pathlib import Path

    from app.config import settings

    backup_dir = Path(settings.database_url[len("sqlite:///"):]).parent / "backups"
    assert (backup_dir / filename).exists()


def test_login_required_when_enabled(client, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "app_password", "secret")
    resp = client.get("/api/positions")
    assert resp.status_code == 401
    resp = client.post(
        "/api/auth/login", json={"username": "admin", "password": "secret"}
    )
    assert resp.status_code == 200
    token = resp.json()["data"]["token"]
    resp = client.get("/api/positions", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    resp = client.post(
        "/api/auth/login", json={"username": "admin", "password": "wrong"}
    )
    assert resp.status_code == 401


def test_register_and_login(client):
    # 注册成功并自动拿到 token
    resp = client.post(
        "/api/auth/register", json={"username": "hr_user", "password": "pass123"}
    )
    assert resp.status_code == 200
    token = resp.json()["data"]["token"]
    assert (
        client.get("/api/positions", headers={"Authorization": f"Bearer {token}"}).status_code
        == 200
    )
    # 重复用户名
    resp = client.post(
        "/api/auth/register", json={"username": "hr_user", "password": "pass123"}
    )
    assert resp.status_code == 400
    # 密码过短
    resp = client.post(
        "/api/auth/register", json={"username": "short_user", "password": "123"}
    )
    assert resp.status_code == 400
    # 注册用户登录
    resp = client.post(
        "/api/auth/login", json={"username": "hr_user", "password": "pass123"}
    )
    assert resp.status_code == 200
    # 密码错误
    resp = client.post(
        "/api/auth/login", json={"username": "hr_user", "password": "wrong"}
    )
    assert resp.status_code == 401


def test_account_data_isolation(client, tmp_path, monkeypatch):
    """账号隔离：每个用户只能看到自己创建的岗位/候选人/报告。"""
    from app.config import settings

    monkeypatch.setattr(settings, "app_password", "secret")
    for username in ("iso_user_a", "iso_user_b"):
        resp = client.post(
            "/api/auth/register", json={"username": username, "password": "pass123"}
        )
        assert resp.status_code == 200

    def login(username):
        resp = client.post(
            "/api/auth/login", json={"username": username, "password": "pass123"}
        )
        return {"Authorization": f"Bearer {resp.json()['data']['token']}"}

    headers_a = login("iso_user_a")
    headers_b = login("iso_user_b")

    def wait_for(task_id, headers):
        deadline = time.time() + 30
        while time.time() < deadline:
            task = client.get(f"/api/tasks/{task_id}", headers=headers).json()["data"]
            if task["status"] in ("success", "failed"):
                return task
            time.sleep(0.1)
        raise AssertionError("任务等待超时")

    # 用户 A 创建岗位并上传简历
    resp = client.post(
        "/api/positions",
        json={"title": "A的岗位", "jd_text": "JD 文本"},
        headers=headers_a,
    )
    position_a = resp.json()["data"]
    assert wait_for(position_a["task_id"], headers_a)["status"] == "success"
    pdf = _make_pdf(tmp_path, "张三.pdf", "张三 本科 计算机 2年 Java 电商")
    with open(pdf, "rb") as f:
        resp = client.post(
            f"/api/positions/{position_a['id']}/candidates",
            files=[("files", ("张三.pdf", f, "application/pdf"))],
            headers=headers_a,
        )
    candidate_a = resp.json()["data"][0]["candidate"]["id"]

    # 用户 B 创建岗位
    resp = client.post(
        "/api/positions",
        json={"title": "B的岗位", "jd_text": "JD 文本"},
        headers=headers_b,
    )
    position_b = resp.json()["data"]
    assert wait_for(position_b["task_id"], headers_b)["status"] == "success"

    # B 只能看到自己的岗位，看不到 A 的岗位/候选人/排名
    positions_b = client.get("/api/positions", headers=headers_b).json()["data"]
    assert len(positions_b) == 1
    assert positions_b[0]["id"] == position_b["id"]
    assert positions_b[0]["title"] == "B的岗位"
    assert client.get(f"/api/positions/{position_a['id']}", headers=headers_b).status_code == 404
    assert (
        client.get(f"/api/positions/{position_b['id']}", headers=headers_a).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/candidates?position_id={position_a['id']}", headers=headers_b
        ).json()["data"]
        == []
    )
    assert (
        client.get(f"/api/positions/{position_a['id']}/ranking", headers=headers_b).status_code
        == 404
    )
    assert client.get(f"/api/candidates/{candidate_a}", headers=headers_b).status_code == 404

    # 同一份简历在不同账号下各自独立（B 上传后是新候选人，不共享 A 的）
    with open(pdf, "rb") as f:
        resp = client.post(
            f"/api/positions/{position_b['id']}/candidates",
            files=[("files", ("张三.pdf", f, "application/pdf"))],
            headers=headers_b,
        )
    item_b = resp.json()["data"][0]
    assert item_b["reused"] is False
    assert item_b["candidate"]["id"] != candidate_a
