import os
import tempfile

# 必须在导入 app 之前设置环境变量：测试使用独立的临时数据库与存储目录
_TEST_ROOT = tempfile.mkdtemp(prefix="azp_test_")
os.environ.setdefault("DATABASE_URL", f"sqlite:///{os.path.join(_TEST_ROOT, 'test.db').replace(os.sep, '/')}")
os.environ.setdefault("LLM_API_KEY", "test-key")
os.environ.setdefault("LLM_BASE_URL", "http://llm.local/v1")
os.environ.setdefault("LLM_MODEL", "test-model")
os.environ.setdefault("STORAGE_DIR", os.path.join(_TEST_ROOT, "storage"))
os.environ.setdefault("APP_PASSWORD", "")  # 测试环境关闭鉴权
