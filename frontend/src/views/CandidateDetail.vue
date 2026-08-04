<script setup>
import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { api, waitTask } from "../api";
import RecommendBadge from "../components/RecommendBadge.vue";
import ScoreRadar from "../components/ScoreRadar.vue";
import ScoreCard from "../components/ScoreCard.vue";
import { formatDateTime } from "../utils/time";

const route = useRoute();
const router = useRouter();
const detail = ref(null);
const selectedPositionId = ref(null);
const loading = ref(true);
const error = ref("");
const reparsing = ref(false);
const noteDraft = ref("");
const noteMsg = ref("");
const savingNote = ref(false);

const DIMS = [
  ["skill", "技能匹配度"],
  ["experience", "经验匹配度"],
  ["project", "项目匹配度"],
  ["education", "学历匹配度"],
  ["depth", "技术深度"],
  ["potential", "成长潜力"],
];

const candidate = computed(() => detail.value?.candidate || null);
const profile = computed(() => detail.value?.profile || null);
const needsReparse = computed(
  () => candidate.value && (candidate.value.status !== "parsed" || !profile.value),
);
const positions = computed(() => detail.value?.positions || []);
const matchResults = computed(() => detail.value?.match_results || []);
const selectedReport = computed(() =>
  matchResults.value.find(
    (item) => item.position_id === Number(selectedPositionId.value),
  ),
);
const selectedPositionTitle = computed(() => {
  const position = positions.value.find(
    (item) => item.id === Number(selectedPositionId.value),
  );
  return position?.title || "";
});

function scoreColor(score) {
  if (score >= 80) return "#16a34a";
  if (score >= 60) return "#d97706";
  return "#dc2626";
}

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const res = await api.candidateProfile(route.params.id);
    detail.value = res.data;
    const fromQuery = Number(route.query.position);
    const firstWithReport = matchResults.value[0]?.position_id;
    selectedPositionId.value =
      fromQuery ||
      firstWithReport ||
      positions.value[0]?.id ||
      null;
    noteDraft.value = detail.value.candidate.note || "";
  } catch (e) {
    error.value = e.message;
  } finally {
    loading.value = false;
  }
}

async function removeCandidate() {
  if (!detail.value) return;
  if (
    !window.confirm(
      `确定删除候选人「${detail.value.candidate.name}」？将同时删除其简历分析、匹配报告和简历文件。`,
    )
  ) {
    return;
  }
  error.value = "";
  try {
    await api.deleteCandidate(detail.value.candidate.id);
    router.push("/ranking");
  } catch (e) {
    error.value = e.message;
  }
}

async function reparse() {
  if (!candidate.value || reparsing.value) return;
  reparsing.value = true;
  error.value = "";
  try {
    const res = await api.analyzeCandidate(candidate.value.id);
    const task = await waitTask(res.data.task_id);
    if (task.status === "failed") {
      error.value = task.error || "简历解析失败";
    } else {
      await load();
    }
  } catch (e) {
    error.value = e.message;
  } finally {
    reparsing.value = false;
  }
}

async function saveNote() {
  if (!candidate.value) return;
  savingNote.value = true;
  error.value = "";
  noteMsg.value = "";
  try {
    const res = await api.updateNote(candidate.value.id, noteDraft.value);
    candidate.value.note = res.data.note;
    noteMsg.value = "备注已保存";
  } catch (e) {
    error.value = e.message;
  } finally {
    savingNote.value = false;
  }
}

async function exportPdf() {
  if (!candidate.value || !selectedReport.value) return;
  error.value = "";
  try {
    const blob = await api.exportReportPdf(selectedReport.value.position_id, candidate.value.id);
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `评估报告-${candidate.value.name}.pdf`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  } catch (e) {
    error.value = e.message;
  }
}

onMounted(load);
</script>

<template>
  <div>
    <div v-if="loading" class="loading-row"><span class="spinner"></span> 正在加载候选人…</div>
    <div v-if="error" class="alert alert-error">{{ error }}</div>

    <template v-if="detail">
      <div class="card report-head">
        <div>
          <h2>{{ candidate.name }}</h2>
          <p class="muted">
            学历：{{ candidate.parsed_json?.education || "未知" }} · 专业：{{ candidate.parsed_json?.major || "未知" }} · 工作年限：{{ candidate.parsed_json?.experience || "未知" }}
          </p>
        </div>
        <div class="report-head-right">
          <span class="badge badge-gray">HR 决策：{{ candidate.hr_decision || "未评估" }}</span>
          <button
            v-if="needsReparse"
            class="btn btn-sm"
            :disabled="reparsing"
            @click="reparse"
          >{{ reparsing ? "解析中…" : "重新解析简历" }}</button>
          <button v-if="selectedReport" class="btn btn-sm" @click="exportPdf">导出 PDF</button>
          <button class="btn btn-sm btn-danger" @click="removeCandidate">删除候选人</button>
        </div>
      </div>

      <div class="card">
        <h2>备注</h2>
        <textarea
          v-model="noteDraft"
          class="note-textarea"
          placeholder="记录面试时间、联系方式等备注信息"
        ></textarea>
        <div class="form-actions">
          <button class="btn btn-sm" :disabled="savingNote" @click="saveNote">
            {{ savingNote ? "保存中…" : "保存备注" }}
          </button>
          <span v-if="noteMsg" class="muted">{{ noteMsg }}</span>
        </div>
      </div>

      <div v-if="profile" class="card">
        <div class="card-head">
          <h2>简历分析</h2>
          <div class="chips">
            <span v-for="tag in profile.ai_tags" :key="tag" class="chip chip-blue">{{ tag }}</span>
          </div>
        </div>
        <p v-if="profile.summary" class="summary-text">{{ profile.summary }}</p>
        <p v-if="profile.recommendation_direction" class="muted">
          推荐方向：{{ profile.recommendation_direction }}
        </p>
        <h3>技术技能</h3>
        <div class="chips">
          <span v-for="s in profile.skills" :key="s" class="chip">{{ s }}</span>
          <span v-if="!profile.skills.length" class="muted">无</span>
        </div>
        <div class="report-grid">
          <div>
            <h3>工作经历</h3>
            <ul class="list">
              <li v-for="w in profile.work_experience" :key="w">{{ w }}</li>
              <li v-if="!profile.work_experience.length" class="muted">无</li>
            </ul>
          </div>
          <div>
            <h3>项目经历</h3>
            <ul class="list">
              <li v-for="p in profile.projects" :key="p">{{ p }}</li>
              <li v-if="!profile.projects.length" class="muted">无</li>
            </ul>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-head">
          <h2>匹配报告{{ selectedPositionTitle ? " · " + selectedPositionTitle : "" }}</h2>
          <div class="chips">
            <button
              v-for="p in positions"
              :key="p.id"
              class="chip chip-link"
              :class="{ active: Number(selectedPositionId) === p.id }"
              @click="selectedPositionId = p.id"
            >
              {{ p.title }}
              <template v-if="matchResults.find((m) => m.position_id === p.id)">
                （{{ matchResults.find((m) => m.position_id === p.id).total_score }}）
              </template>
            </button>
          </div>
        </div>

        <template v-if="selectedReport">
          <div class="summary-box">
            <div class="report-head-right">
              <RecommendBadge :recommendation="selectedReport.recommendation" />
              <div class="total-score">
                <span class="total-label">综合匹配度</span>
                <strong class="total-value">{{ selectedReport.total_score }}</strong>
              </div>
            </div>
            <p v-if="selectedReport.summary" class="summary-text">{{ selectedReport.summary }}</p>
            <p class="muted">评估时间：{{ formatDateTime(selectedReport.created_at) }}</p>
          </div>

          <div class="card inner-card">
            <h3>能力评分雷达图</h3>
            <ScoreRadar :scores="selectedReport.scores" />
          </div>

          <div class="card inner-card">
            <h3>各维度评分</h3>
            <div class="score-grid">
              <ScoreCard
                v-for="[key, label] in DIMS"
                :key="key"
                :label="label"
                :score="selectedReport.scores[key] || 0"
              />
            </div>
          </div>

          <div class="report-grid">
            <div class="card inner-card">
              <h3>稳定性评估</h3>
              <div class="sub-score">
                <strong :style="{ color: scoreColor(selectedReport.stability?.score) }">
                  {{ selectedReport.stability?.score ?? "-" }}
                </strong>
                <span class="muted">/ 100</span>
              </div>
              <p class="analysis-text">{{ selectedReport.stability?.analysis || "暂无" }}</p>
            </div>
            <div class="card inner-card">
              <h3>简历真实性分析</h3>
              <div class="sub-score">
                <strong :style="{ color: scoreColor(selectedReport.credibility?.score) }">
                  {{ selectedReport.credibility?.score ?? "-" }}
                </strong>
                <span class="muted">/ 100 可信度</span>
              </div>
              <div class="chips">
                <span
                  v-for="t in selectedReport.credibility?.verify_topics || []"
                  :key="t"
                  class="chip chip-blue"
                >验证：{{ t }}</span>
              </div>
            </div>
          </div>

          <div class="report-grid">
            <div class="card inner-card">
              <h3 class="text-green">优势</h3>
              <ul class="list">
                <li v-for="s in selectedReport.strengths" :key="s">{{ s }}</li>
                <li v-if="!selectedReport.strengths.length" class="muted">暂无</li>
              </ul>
            </div>
            <div class="card inner-card">
              <h3 class="text-orange">不足</h3>
              <ul class="list">
                <li v-for="w in selectedReport.weaknesses" :key="w">{{ w }}</li>
                <li v-if="!selectedReport.weaknesses.length" class="muted">暂无</li>
              </ul>
            </div>
          </div>

          <div class="card inner-card">
            <h3 class="text-red">风险提示</h3>
            <ul class="list">
              <li v-for="r in selectedReport.risks" :key="r">{{ r }}</li>
              <li v-if="!selectedReport.risks.length" class="muted">暂无</li>
            </ul>
          </div>

          <div class="card inner-card">
            <h3>推荐面试问题</h3>
            <ol class="list list-numbered">
              <li v-for="q in selectedReport.interview_questions" :key="q">{{ q }}</li>
            </ol>
          </div>
        </template>

        <div v-else class="muted empty">
          该岗位暂无匹配报告（简历上传后会自动评估，请稍后刷新查看）
        </div>
      </div>
    </template>
  </div>
</template>
