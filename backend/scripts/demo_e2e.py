"""真实 LLM 端到端演示脚本。

用法：
    python scripts/demo_e2e.py [--base http://127.0.0.1:8090]

流程：创建岗位 -> JD 解析 -> 生成 3 份示例 PDF 简历 -> 简历解析
      -> 一键评估 -> 排名 -> 查看第一名完整报告。
"""

import argparse
import json
import os
import sys
import tempfile
import time

import fitz
import httpx

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

JD = {
    "title": "Java后端工程师",
    "jd_text": (
        "岗位职责：负责公司核心业务后端服务的设计与开发；参与高并发系统的性能优化；"
        "编写高质量、可维护的代码并参与 Code Review。\n"
        "任职要求：本科及以上学历，计算机相关专业优先；3年以上Java后端开发经验；"
        "精通Java、SpringBoot、MySQL；熟悉Redis缓存、消息队列；有高并发项目经验者优先；"
        "具备良好的沟通能力和团队协作精神。"
    ),
}

RESUMES = [
    {
        "file": "resume_1.pdf",
        "text": (
            "张三\n男 | 本科 | 计算机科学与技术 | 5年工作经验\n\n"
            "工作经历：\n某互联网公司 高级Java工程师（3年）：负责电商订单与支付系统开发，日均千万级请求。\n"
            "某软件公司 Java工程师（2年）：负责ERP系统模块开发。\n\n"
            "项目经历：\n电商平台订单中心：基于SpringBoot+MySQL+Redis实现订单与库存一致性，压测QPS 5000。\n"
            "消息推送服务：使用RabbitMQ削峰，支持百万级设备推送。\n\n"
            "技能：Java、SpringBoot、MySQL、Redis、RabbitMQ、高并发、分布式、JVM调优"
        ),
    },
    {
        "file": "resume_2.pdf",
        "text": (
            "李四\n男 | 硕士 | 软件工程 | 3年工作经验\n\n"
            "工作经历：\n某科技公司 后端开发工程师（3年）：负责微服务架构的会员系统与营销中台。\n\n"
            "项目经历：\n微服务网关重构：基于Spring Cloud Gateway实现统一鉴权与限流。\n"
            "营销活动系统：Redis缓存热点数据，活动期间稳定支撑千万级流量。\n\n"
            "技能：Java、SpringBoot、SpringCloud、MySQL、Redis、微服务、Docker"
        ),
    },
    {
        "file": "resume_3.pdf",
        "text": (
            "王五\n男 | 大专 | 计算机应用技术 | 1年工作经验\n\n"
            "工作经历：\n某外包公司 Java开发实习生转正（1年）：负责内部管理系统的功能开发与维护。\n\n"
            "项目经历：\n内部OA系统：参与考勤与审批模块开发，使用SpringBoot+MyBatis。\n\n"
            "技能：Java、SpringBoot、MyBatis、MySQL"
        ),
    },
]


def wait_task(client: httpx.Client, base: str, task_id: int, timeout: int = 300) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        task = client.get(f"{base}/api/tasks/{task_id}").json()["data"]
        if task["status"] in ("success", "failed"):
            return task
        time.sleep(2)
    raise TimeoutError(f"任务 {task_id} 等待超时")


def make_pdf(path: str, text: str) -> None:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text, fontname="china-s", fontsize=11)
    doc.save(str(path))
    doc.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8090")
    args = parser.parse_args()
    base = args.base
    client = httpx.Client(timeout=120)
    # 若系统启用了登录鉴权，先登录
    try:
        health = client.get(f"{base}/api/health").json()
        if health.get("auth_required"):
            username = os.environ.get("APP_USERNAME", "admin")
            password = os.environ.get("APP_PASSWORD", "123456")
            resp = client.post(
                f"{base}/api/auth/login",
                json={"username": username, "password": password},
            )
            resp.raise_for_status()
            client.headers["Authorization"] = f"Bearer {resp.json()['data']['token']}"
            print(f"已登录：{username}")
    except Exception as exc:  # noqa: BLE001
        print("登录失败，请检查后端 .env 中的 APP_USERNAME/APP_PASSWORD:", exc)
        sys.exit(1)

    # 1. 创建岗位并等待 JD 解析
    resp = client.post(f"{base}/api/positions", json=JD)
    resp.raise_for_status()
    position = resp.json()["data"]
    print(f"== 创建岗位「{position['title']}」 任务 {position['task_id']} ==")
    task = wait_task(client, base, position["task_id"])
    print("JD 解析:", task["status"])
    if task["status"] == "failed":
        print("失败原因:", task["error"])
        sys.exit(1)
    print(json.dumps(task["result_json"], ensure_ascii=False, indent=2))
    profile_detail = client.get(f"{base}/api/positions/{position['id']}/profile").json()["data"]
    if profile_detail["profile"]:
        profile = profile_detail["profile"]
        print("岗位画像类型:", profile["position_type"])
        print("核心能力权重:", json.dumps(profile["core_abilities"], ensure_ascii=False))

    # 2. 生成示例简历并批量上传
    tmp = tempfile.mkdtemp(prefix="azp_demo_")
    files = []
    for resume in RESUMES:
        path = os.path.join(tmp, resume["file"])
        make_pdf(path, resume["text"])
        files.append(("files", (resume["file"], open(path, "rb"), "application/pdf")))
    resp = client.post(f"{base}/api/positions/{position['id']}/candidates", files=files)
    for _, item in files:
        item[1].close()
    resp.raise_for_status()
    print("\n== 批量上传 3 份简历 ==")
    for item in resp.json()["data"]:
        task = wait_task(client, base, item["task_id"])
        print(f"简历解析 [{item['candidate']['name']}]: {task['status']}")
        if task["status"] == "failed":
            print("  失败原因:", task["error"])
            continue
        parsed = task["result_json"]
        print(
            "  ->",
            json.dumps(
                {k: parsed.get(k) for k in ("name", "education", "major", "experience", "skills")},
                ensure_ascii=False,
            ),
        )

    # 3. 一键评估
    resp = client.post(f"{base}/api/positions/{position['id']}/evaluate")
    resp.raise_for_status()
    data = resp.json()["data"]
    print(f"\n== 一键评估（{data['count']} 个任务）==")
    for item in data["tasks"]:
        task = wait_task(client, base, item["task_id"])
        print(f"匹配评分 [{item['name']}]: {task['status']}")
        if task["status"] == "failed":
            print("  失败原因:", task["error"])
            continue
        result = task["result_json"]
        print(f"  综合分={result['total_score']} 推荐={result['recommendation']}")

    # 4. 排名
    ranking = client.get(f"{base}/api/positions/{position['id']}/ranking").json()["data"]
    print("\n== 候选人排名 ==")
    for index, item in enumerate(ranking, 1):
        print(f"{index}. {item['name']}  综合分={item['total_score']}  推荐={item['recommendation']}")

    # 5. 第一名完整报告
    if ranking and ranking[0]["total_score"] is not None:
        report = client.get(
            f"{base}/api/positions/{position['id']}/candidates/{ranking[0]['candidate_id']}/report"
        ).json()["data"]
        evaluation = report["evaluation"]
        print("\n== 第一名评估报告 ==")
        print("姓名:", report["candidate"]["name"])
        print(
            "岗位画像类型:",
            report["job_profile"]["position_type"] if report["job_profile"] else "无",
        )
        print(
            "候选人AI标签:",
            report["candidate_profile"]["ai_tags"] if report["candidate_profile"] else "无",
        )
        print("六维分数:", json.dumps(evaluation["scores"], ensure_ascii=False))
        print("稳定性:", json.dumps(evaluation.get("stability"), ensure_ascii=False))
        print("真实性:", json.dumps(evaluation.get("credibility"), ensure_ascii=False))
        print("岗位适配总结:", evaluation.get("summary"))
        print("优势:", json.dumps(evaluation["strengths"], ensure_ascii=False))
        print("不足:", json.dumps(evaluation["weaknesses"], ensure_ascii=False))
        print("风险:", json.dumps(evaluation["risks"], ensure_ascii=False))
        print("推荐面试问题:", json.dumps(evaluation["interview_questions"], ensure_ascii=False))

    print("\n演示完成 ✅")


if __name__ == "__main__":
    main()
