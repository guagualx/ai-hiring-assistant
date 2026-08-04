<script setup>
import { ref } from "vue";
import { api, waitTask } from "../api";
import StatusBadge from "../components/StatusBadge.vue";
import LoadingStage from "../components/LoadingStage.vue";

const title = ref("");
const jdText = ref("");
const submitting = ref(false);
const taskStatus = ref("");
const parsed = ref(null);
const error = ref("");
const positionId = ref(null);

async function submit() {
  error.value = "";
  if (!title.value.trim() || !jdText.value.trim()) {
    error.value = "请填写岗位名称和岗位描述";
    return;
  }
  submitting.value = true;
  taskStatus.value = "processing";
  parsed.value = null;
  try {
    const res = await api.createPosition({
      title: title.value.trim(),
      jd_text: jdText.value.trim(),
    });
    positionId.value = res.data.id;
    const task = await waitTask(res.data.task_id);
    if (task.status === "success") {
      taskStatus.value = "success";
      parsed.value = task.result_json;
    } else {
      taskStatus.value = "failed";
      error.value = task.error || "JD 解析失败";
    }
  } catch (e) {
    taskStatus.value = "failed";
    error.value = e.message;
  } finally {
    submitting.value = false;
  }
}

async function retry() {
  if (!positionId.value) return;
  error.value = "";
  taskStatus.value = "processing";
  try {
    const res = await api.analyzePosition(positionId.value);
    const task = await waitTask(res.data.task_id);
    if (task.status === "success") {
      taskStatus.value = "success";
      parsed.value = task.result_json;
    } else {
      taskStatus.value = "failed";
      error.value = task.error || "JD 解析失败";
    }
  } catch (e) {
    taskStatus.value = "failed";
    error.value = e.message;
  }
}
</script>

<template>
  <div>
    <div class="card">
      <h2>岗位信息</h2>
      <form class="form" @submit.prevent="submit">
        <label class="field">
          <span>岗位名称</span>
          <input v-model="title" type="text" placeholder="例如：Java 后端工程师" />
        </label>
        <label class="field">
          <span>岗位描述（JD）</span>
          <textarea
            v-model="jdText"
            rows="7"
            placeholder="负责后端服务开发；要求熟悉 Java、SpringBoot、MySQL；有高并发项目经验。"
          ></textarea>
        </label>
        <div class="form-actions">
          <button class="btn btn-primary" type="submit" :disabled="submitting">
    {{ submitting ? "分析中…" : "创建岗位并分析" }}
          </button>
        </div>
      </form>
      <div v-if="error" class="alert alert-error">{{ error }}</div>
    </div>

    <div v-if="taskStatus" class="card">
      <div class="card-head">
        <h2>岗位分析结果</h2>
        <StatusBadge :status="taskStatus" />
      </div>
      <div v-if="taskStatus === 'processing'" class="loading-row">
        <LoadingStage text="正在分析岗位需求，请稍候…" />
      </div>
      <div v-if="taskStatus === 'failed'" class="actions-row">
        <button class="btn" @click="retry">重新解析</button>
      </div>
      <div v-if="parsed" class="parse-result">
        <div class="actions-row">
          <RouterLink class="btn btn-sm btn-primary" :to="`/positions/${positionId}`">
            查看岗位分析 →
          </RouterLink>
        </div>
        <div class="result-grid">
          <div class="result-item">
            <span class="result-label">岗位名称</span>
            <span class="result-value">{{ parsed.position }}</span>
          </div>
          <div class="result-item">
            <span class="result-label">经验要求</span>
            <span class="result-value">{{ parsed.experience }}</span>
          </div>
          <div class="result-item">
            <span class="result-label">学历要求</span>
            <span class="result-value">{{ parsed.education }}</span>
          </div>
        </div>
        <h3>核心技能要求</h3>
        <table class="table">
          <thead>
            <tr>
              <th>技能</th>
              <th>重要程度</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="skill in parsed.skills" :key="skill.name">
              <td>{{ skill.name }}</td>
              <td>
                <span
                  v-for="n in 5"
                  :key="n"
                  class="star"
                  :class="{ on: n <= skill.importance }"
                >★</span>
              </td>
            </tr>
          </tbody>
        </table>
        <h3>岗位关键词</h3>
        <div class="chips">
          <span v-for="kw in parsed.keywords" :key="kw" class="chip">{{ kw }}</span>
        </div>
      </div>
    </div>
  </div>
</template>
