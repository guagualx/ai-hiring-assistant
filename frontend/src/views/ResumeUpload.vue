<script setup>
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import { api, waitTask } from "../api";
import StatusBadge from "../components/StatusBadge.vue";
import LoadingStage from "../components/LoadingStage.vue";

const route = useRoute();
const positions = ref([]);
const positionId = ref("");
const files = ref([]);
const uploading = ref(false);
const uploads = ref([]);
const error = ref("");
const activePositions = computed(() =>
  positions.value.filter((p) => p.job_status === "招聘中"),
);

async function loadPositions() {
  try {
    const res = await api.listPositions();
    positions.value = res.data;
    if (route.query.position_id) {
      const target = positions.value.find((p) => p.id === Number(route.query.position_id));
      positionId.value = target && target.job_status === "招聘中" ? String(target.id) : "";
    } else if (!positionId.value && activePositions.value.length) {
      positionId.value = String(activePositions.value[0].id);
    }
  } catch (e) {
    error.value = e.message;
  }
}

function onFilesSelected(event) {
  files.value = Array.from(event.target.files || []);
}

async function upload() {
  error.value = "";
  if (!positionId.value) {
    error.value = "请先选择一个岗位";
    return;
  }
  if (!files.value.length) {
    error.value = "请选择 PDF 简历文件（可多选）";
    return;
  }
  uploading.value = true;
  try {
    const res = await api.uploadCandidates(positionId.value, files.value);
    uploads.value = res.data.map((item) => ({
      ...item,
      taskStatus: item.reused ? "success" : "processing",
      taskError: "",
      parsed: item.reused ? item.candidate.parsed_json : null,
    }));
    await Promise.all(
      uploads.value.filter((item) => !item.reused).map(async (item) => {
        try {
          const task = await waitTask(item.task_id);
          item.taskStatus = task.status;
          if (task.status === "failed") {
            item.taskError = task.error;
          } else {
            item.parsed = task.result_json;
          }
        } catch (e) {
          item.taskStatus = "failed";
          item.taskError = e.message;
        }
      }),
    );
    files.value = [];
  } catch (e) {
    error.value = e.message;
  } finally {
    uploading.value = false;
  }
}

async function retry(item) {
  item.taskStatus = "processing";
  item.taskError = "";
  try {
    const res = await api.analyzeCandidate(item.candidate.id);
    const task = await waitTask(res.data.task_id);
    item.taskStatus = task.status;
    if (task.status === "failed") {
      item.taskError = task.error;
    } else {
      item.parsed = task.result_json;
    }
  } catch (e) {
    item.taskStatus = "failed";
    item.taskError = e.message;
  }
}

onMounted(loadPositions);
</script>

<template>
  <div>
    <div class="card">
      <h2>批量上传候选人简历</h2>
      <label class="field">
        <span>选择岗位</span>
        <select v-model="positionId">
          <option value="" disabled>请选择招聘中的岗位</option>
          <option v-for="p in activePositions" :key="p.id" :value="String(p.id)">
            {{ p.title }}{{ p.status === "parsed" ? "" : "（未完成 JD 解析）" }}
          </option>
        </select>
      </label>
      <div v-if="positions.length && !activePositions.length" class="alert alert-warning">
        当前没有「招聘中」的岗位。请先在首页把岗位状态设为招聘中，或创建新岗位。
      </div>
      <label class="dropzone">
        <input type="file" accept=".pdf" multiple hidden @change="onFilesSelected" />
        <template v-if="files.length">
          已选择 {{ files.length }} 个文件：
          <span v-for="f in files" :key="f.name" class="chip">{{ f.name }}</span>
        </template>
        <template v-else>点击选择或拖入 PDF 简历文件（支持多选）</template>
      </label>
      <div class="form-actions">
        <button class="btn btn-primary" :disabled="uploading" @click="upload">
          {{ uploading ? "上传并解析中…" : "上传并 AI 解析" }}
        </button>
      </div>
      <p class="muted">上传后会自动完成简历解析与岗位匹配评估，稍后可在「候选人排名」页查看分数与报告。</p>
      <div v-if="error" class="alert alert-error">{{ error }}</div>
    </div>

    <div v-if="uploads.length" class="card">
      <h2>解析结果</h2>
      <div v-for="item in uploads" :key="item.candidate.id" class="resume-row">
        <div class="resume-row-head">
          <strong>{{ item.candidate.name }}</strong>
          <span v-if="item.reused" class="badge badge-orange">已复用画像（未重复解析）</span>
          <StatusBadge :status="item.taskStatus" />
        </div>
        <div v-if="item.taskStatus === 'processing'" class="loading-row">
          <LoadingStage text="正在解析简历…" />
        </div>
        <div v-if="item.taskStatus === 'failed'" class="alert alert-error">
          {{ item.taskError }}
          <button class="btn btn-sm" @click="retry(item)">重新解析</button>
        </div>
        <div v-if="item.parsed" class="parse-result">
          <div class="chips">
            <span class="chip">学历：{{ item.parsed.education }}</span>
            <span class="chip">专业：{{ item.parsed.major }}</span>
            <span class="chip">工作年限：{{ item.parsed.experience }}</span>
          </div>
          <h3>技术技能</h3>
          <div class="chips">
            <span v-for="s in item.parsed.skills" :key="s" class="chip chip-blue">{{ s }}</span>
            <span v-if="!item.parsed.skills.length" class="muted">未识别到技术技能</span>
          </div>
          <h3>项目经历</h3>
          <ul class="list">
            <li v-for="proj in item.parsed.projects" :key="proj">{{ proj }}</li>
            <li v-if="!item.parsed.projects.length" class="muted">未识别到项目经历</li>
          </ul>
        </div>
      </div>
    </div>
  </div>
</template>
