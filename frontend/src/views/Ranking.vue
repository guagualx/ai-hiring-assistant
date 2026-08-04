<script setup>
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import { api, waitTask } from "../api";
import StatusBadge from "../components/StatusBadge.vue";
import RecommendBadge from "../components/RecommendBadge.vue";
import LoadingStage from "../components/LoadingStage.vue";

const route = useRoute();
const positions = ref([]);
const positionId = ref("");
const ranking = ref([]);
const evaluating = ref(false);
const error = ref("");
const message = ref("");
const expanded = ref(null);
const search = ref("");
const filter = ref("全部");

const expandedItem = computed(() =>
  ranking.value.find((item) => item.candidate_id === expanded.value),
);
const selectedPosition = computed(() =>
  positions.value.find((p) => p.id === Number(positionId.value)),
);
const filteredRanking = computed(() => {
  let list = ranking.value;
  const keyword = search.value.trim();
  if (keyword) {
    list = list.filter((item) => item.name.includes(keyword));
  }
  if (filter.value !== "全部") {
    list = list.filter((item) => item.recommendation === filter.value);
  }
  return list;
});

async function loadPositions() {
  try {
    const res = await api.listPositions();
    positions.value = res.data;
    if (route.query.position_id) {
      positionId.value = String(route.query.position_id);
    } else if (positions.value.length) {
      positionId.value = String(positions.value[0].id);
    }
    await loadRanking();
  } catch (e) {
    error.value = e.message;
  }
}

async function loadRanking() {
  if (!positionId.value) return;
  error.value = "";
  message.value = "";
  try {
    const res = await api.ranking(positionId.value);
    ranking.value = res.data;
  } catch (e) {
    error.value = e.message;
  }
}

async function reEvaluate(item) {
  if (evaluating.value) return;
  const isReEval = item.total_score !== null;
  if (
    !window.confirm(
      isReEval
        ? `重新评估「${item.name}」会再次调用 AI 并覆盖现有报告（消耗额度），确定继续？`
        : `评估「${item.name}」会调用 AI（消耗额度），确定继续？`,
    )
  ) {
    return;
  }
  error.value = "";
  message.value = "";
  evaluating.value = true;
  try {
    const res = await api.evaluate(positionId.value, [item.candidate_id]);
    const data = res.data;
    if (!data.tasks.length) {
      message.value = "该候选人当前无法评估，请确认简历已解析成功";
    } else {
      await Promise.all(data.tasks.map((task) => waitTask(task.task_id)));
      message.value = `${isReEval ? "已重新评估" : "已评估"}「${item.name}」`;
    }
    await loadRanking();
  } catch (e) {
    error.value = e.message;
  } finally {
    evaluating.value = false;
  }
}

function toggle(item) {
  expanded.value = expanded.value === item.candidate_id ? null : item.candidate_id;
}

async function changeDecision(item, event) {
  error.value = "";
  try {
    const res = await api.updateDecision(item.candidate_id, event.target.value);
    item.hr_decision = res.data.hr_decision;
  } catch (e) {
    error.value = e.message;
  }
}

onMounted(loadPositions);
</script>

<template>
  <div>
    <div class="card">
      <div class="card-head">
        <div>
          <h2>候选人排名</h2>
          <p v-if="selectedPosition" class="muted">
            {{ selectedPosition.title }} · 共 {{ ranking.length }} 位候选人
          </p>
        </div>
        <label class="field field-inline">
          <span>选择岗位</span>
          <select v-model="positionId" @change="loadRanking">
            <option value="" disabled>请选择岗位</option>
            <option v-for="p in positions" :key="p.id" :value="String(p.id)">{{ p.title }}</option>
          </select>
        </label>
      </div>
      <div class="toolbar">
        <input
          v-model="search"
          type="text"
          class="search-input"
          placeholder="按姓名搜索候选人"
        />
        <span class="toolbar-label">推荐结论</span>
        <select v-model="filter" class="filter-select">
          <option value="全部">全部</option>
          <option value="建议面试">建议面试</option>
          <option value="进一步考察">进一步考察</option>
          <option value="暂不推荐">暂不推荐</option>
        </select>
        <span v-if="filteredRanking.length !== ranking.length" class="muted">
          筛选出 {{ filteredRanking.length }} 人
        </span>
      </div>
      <div v-if="message" class="alert alert-success">{{ message }}</div>
      <div v-if="evaluating" class="actions-row">
        <LoadingStage text="正在分析岗位匹配，请稍候…" />
      </div>
      <p class="muted decision-hint">HR 决策：待确认 = 还没决定 · 邀约面试 = 已约面试 · 已淘汰 = 不进入后续流程</p>
      <div v-if="error" class="alert alert-error">{{ error }}</div>
    </div>

    <div class="card">
      <table class="table">
        <thead>
          <tr>
            <th>排名</th>
            <th>候选人</th>
            <th>简历解析</th>
            <th>综合匹配度</th>
            <th>推荐结论</th>
            <th>HR 决策</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(item, index) in filteredRanking" :key="item.candidate_id">
            <td>
              <span v-if="item.total_score !== null" class="rank" :class="'rank-' + (index + 1)">{{ index + 1 }}</span>
              <span v-else class="muted">-</span>
            </td>
            <td><RouterLink class="link" :to="`/candidates/${item.candidate_id}?position=${positionId}`">{{ item.name }}</RouterLink></td>
            <td><StatusBadge :status="item.candidate_status" /></td>
            <td>
              <span v-if="item.total_score !== null" class="score-text">{{ item.total_score }}</span>
              <span v-else class="muted">未评估</span>
            </td>
            <td><RecommendBadge :recommendation="item.recommendation" /></td>
            <td>
              <select
                v-if="item.total_score !== null"
                class="status-select"
                :value="item.hr_decision || '待确认'"
                @change="changeDecision(item, $event)"
              >
                <option value="待确认">待确认</option>
                <option value="邀约面试">邀约面试</option>
                <option value="已淘汰">已淘汰</option>
              </select>
              <span v-else class="muted">-</span>
            </td>
            <td class="actions-cell">
              <button
                v-if="item.total_score !== null"
                class="btn btn-sm"
                @click="toggle(item)"
              >{{ expanded === item.candidate_id ? "收起理由" : "AI推荐理由" }}</button>
              <RouterLink class="btn btn-sm btn-primary" :to="`/candidates/${item.candidate_id}?position=${positionId}`">
                查看报告
              </RouterLink>
              <button
                v-if="item.candidate_status === 'parsed'"
                class="btn btn-sm"
                :disabled="evaluating"
                @click="reEvaluate(item)"
              >{{ item.total_score === null ? "评估" : "重新评估" }}</button>
            </td>
          </tr>
          <tr v-if="!filteredRanking.length">
            <td colspan="7" class="empty">
              {{ ranking.length ? "没有符合筛选条件的候选人" : "暂无候选人，请先上传简历" }}
            </td>
          </tr>
          <tr v-if="expandedItem">
            <td colspan="7" class="reason-cell">
              <div v-if="expandedItem.summary" class="reason-summary">
                <strong>AI 推荐理由：</strong>{{ expandedItem.summary }}
              </div>
              <div class="reason-grid">
                <div>
                  <h4 class="text-green">优势</h4>
                  <ul class="list">
                    <li v-for="s in expandedItem.strengths" :key="s">{{ s }}</li>
                    <li v-if="!expandedItem.strengths.length" class="muted">暂无</li>
                  </ul>
                </div>
                <div>
                  <h4 class="text-red">风险</h4>
                  <ul class="list">
                    <li v-for="r in expandedItem.risks" :key="r">{{ r }}</li>
                    <li v-if="!expandedItem.risks.length" class="muted">暂无</li>
                  </ul>
                </div>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
