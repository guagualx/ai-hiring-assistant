<script setup>
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { api } from "../api";
import StatusBadge from "../components/StatusBadge.vue";
import FunnelView from "../components/FunnelView.vue";
import { formatDateTime } from "../utils/time";

const router = useRouter();
const stats = ref({ position_count: 0, candidate_count: 0, task_count: 0 });
const positions = ref([]);
const funnels = ref({});
const funnelPositionId = ref("");
const llmConfigured = ref(true);
const error = ref("");
const backupMsg = ref("");
const loading = ref(true);

const cards = [
  { label: "岗位数量", key: "position_count", color: "#2563eb" },
  { label: "候选人数", key: "candidate_count", color: "#0d9488" },
];

const JOB_STATUS_OPTIONS = ["招聘中", "已完成", "暂停"];
const JOB_STATUS_CLS = { 招聘中: "badge-green", 已完成: "badge-blue", 暂停: "badge-gray" };

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const health = await api.health();
    llmConfigured.value = health.llm_configured;
    const [statsRes, positionsRes] = await Promise.all([
      api.dashboardStats(),
      api.listPositions(),
    ]);
    stats.value = statsRes.data;
    positions.value = positionsRes.data;
    if (!funnelPositionId.value && positions.value.length) {
      funnelPositionId.value = String(positions.value[0].id);
    }
    await Promise.all(
      positions.value.map(async (position) => {
        try {
          const res = await api.funnel(position.id);
          funnels.value[position.id] = res.data;
        } catch {
          funnels.value[position.id] = null;
        }
      }),
    );
  } catch (e) {
    error.value = e.message;
  } finally {
    loading.value = false;
  }
}

async function changeStatus(position, event) {
  error.value = "";
  try {
    const res = await api.updatePositionStatus(position.id, event.target.value);
    position.job_status = res.data.job_status;
  } catch (e) {
    error.value = e.message;
  }
}

async function deletePosition(position) {
  error.value = "";
  if (!window.confirm(`确定删除岗位「${position.title}」？该岗位的画像与仅属于它的候选人将一并删除。`)) {
    return;
  }
  const cleanup = window.confirm("是否同时删除该岗位候选人的简历文件？\n点击“确定”=删除文件，点击“取消”=保留文件");
  try {
    await api.deletePosition(position.id, cleanup);
    await load();
  } catch (e) {
    error.value = e.message;
  }
}

async function backup() {
  backupMsg.value = "";
  error.value = "";
  try {
    const res = await api.backup();
    backupMsg.value = `备份成功：${res.data.filename}`;
  } catch (e) {
    error.value = e.message;
  }
}

const selectedFunnel = computed(() => funnels.value[Number(funnelPositionId.value)]);

onMounted(load);
</script>

<template>
  <div>
    <div v-if="!llmConfigured" class="alert alert-warning">
      未配置 LLM API Key：请复制 backend/.env.example 为 backend/.env 并填写 LLM_API_KEY，重启后端后即可使用 AI 分析能力。
    </div>
    <div v-if="error" class="alert alert-error">{{ error }}</div>

    <div class="stats-grid">
      <div v-for="card in cards" :key="card.key" class="stat-card">
        <div class="stat-value" :style="{ color: card.color }">{{ loading ? "…" : stats[card.key] }}</div>
        <div class="stat-label">{{ card.label }}</div>
      </div>
    </div>

    <div class="card">
      <div class="card-head">
        <div>
          <h2>招聘漏斗</h2>
          <p class="muted">查看每个岗位从收到简历到面试决策的转化情况</p>
        </div>
        <select v-model="funnelPositionId" class="funnel-select">
          <option value="" disabled>请选择岗位</option>
          <option v-for="p in positions" :key="p.id" :value="String(p.id)">{{ p.title }}</option>
        </select>
      </div>
      <FunnelView v-if="selectedFunnel" :funnel="selectedFunnel" />
      <div v-else class="muted empty">暂无数据</div>
    </div>

    <div class="card">
      <div class="card-head">
        <h2>最近创建的岗位</h2>
        <div class="actions-row">
          <button class="btn" @click="backup">备份数据</button>
          <button class="btn btn-primary" @click="router.push('/positions/new')">+ 创建岗位</button>
        </div>
      </div>
      <div v-if="backupMsg" class="alert alert-success">{{ backupMsg }}</div>
      <table class="table">
        <thead>
          <tr>
            <th>岗位名称</th>
            <th>解析状态</th>
            <th>招聘状态</th>
            <th>创建时间</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="p in positions" :key="p.id">
            <td>{{ p.title }}</td>
            <td><StatusBadge :status="p.status" /></td>
            <td>
              <select
                class="status-select"
                :class="JOB_STATUS_CLS[p.job_status]"
                :value="p.job_status"
                @change="changeStatus(p, $event)"
              >
                <option v-for="s in JOB_STATUS_OPTIONS" :key="s" :value="s">{{ s }}</option>
              </select>
            </td>
            <td class="muted">{{ formatDateTime(p.created_at) }}</td>
            <td>
              <button class="btn btn-sm btn-primary" @click="router.push(`/positions/${p.id}`)">岗位分析</button>
              <button
                v-if="p.job_status === '招聘中'"
                class="btn btn-sm"
                @click="router.push(`/resumes?position_id=${p.id}`)"
              >上传简历</button>
              <button class="btn btn-sm btn-link" @click="router.push(`/ranking?position_id=${p.id}`)">查看排名</button>
              <button
                v-if="p.job_status !== '招聘中'"
                class="btn btn-sm btn-danger"
                @click="deletePosition(p)"
              >删除</button>
            </td>
          </tr>
          <tr v-if="!positions.length">
            <td colspan="5" class="empty">
              {{ loading ? "正在加载…" : "暂无岗位，点击右上角「创建岗位」开始" }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="!loading && !positions.length" class="card">
      <h2>怎么开始使用？</h2>
      <ol class="list list-numbered">
        <li>第一步：创建岗位，填写岗位名称和 JD，AI 会自动生成岗位分析。</li>
        <li>第二步：在「简历上传」页选择岗位，批量上传候选人 PDF 简历，系统自动解析并完成岗位匹配。</li>
        <li>第三步：在「候选人排名」页查看每位候选人的匹配分数、推荐结论，点「查看报告」看完整分析。</li>
      </ol>
    </div>
  </div>
</template>
