<script setup>
import { onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { api, waitTask } from "../api";
import { formatDateTime } from "../utils/time";

const route = useRoute();
const router = useRouter();
const detail = ref(null);
const loading = ref(true);
const error = ref("");
const analyzing = ref(false);

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const detailRes = await api.positionProfile(route.params.id);
    detail.value = detailRes.data;
  } catch (e) {
    error.value = e.message;
  } finally {
    loading.value = false;
  }
}

async function reanalyze() {
  if (!detail.value || analyzing.value) return;
  if (
    !window.confirm(
      "重新分析会再次调用 AI 生成岗位分析（消耗额度），确定继续？",
    )
  ) {
    return;
  }
  analyzing.value = true;
  error.value = "";
  try {
    const res = await api.analyzePosition(detail.value.position.id);
    const task = await waitTask(res.data.task_id);
    if (task.status === "failed") {
      error.value = task.error || "岗位分析失败";
    } else {
      await load();
    }
  } catch (e) {
    error.value = e.message;
  } finally {
    analyzing.value = false;
  }
}

onMounted(load);
</script>

<template>
  <div>
    <div v-if="loading" class="loading-row"><span class="spinner"></span> 正在加载岗位分析…</div>
    <div v-if="error" class="alert alert-error">{{ error }}</div>

    <template v-if="detail">
      <div class="card report-head">
        <div>
          <h2>{{ detail.position.title }}</h2>
          <p class="muted">
            分析时间：{{
              formatDateTime(detail.profile?.created_at || detail.position.created_at)
            }}
            · 候选人 {{ detail.candidate_count }} 人 · 匹配报告 {{ detail.match_count }} 份
          </p>
        </div>
        <div class="report-head-right">
          <span class="badge badge-gray">{{ detail.position.job_status }}</span>
          <button
            v-if="detail.position.job_status === '招聘中'"
            class="btn btn-sm"
            @click="router.push(`/resumes?position_id=${detail.position.id}`)"
          >上传简历</button>
          <button class="btn btn-sm" :disabled="analyzing" @click="reanalyze">
            {{ analyzing ? "分析中…" : "重新分析" }}
          </button>
          <button class="btn btn-sm" @click="router.push(`/ranking?position_id=${detail.position.id}`)">
            查看排名
          </button>
        </div>
      </div>

      <div v-if="!detail.profile" class="card">
        <p class="muted">岗位分析尚未生成，请先在「创建岗位」页触发 JD 分析。</p>
      </div>

      <template v-if="detail.profile">
        <div class="card">
          <div class="card-head">
            <h2>岗位分析</h2>
            <span class="badge badge-blue">{{ detail.profile.position_type }}</span>
          </div>
          <p v-if="detail.profile.summary" class="summary-text">{{ detail.profile.summary }}</p>
          <h3>核心能力权重</h3>
          <div class="ability-list">
            <div
              v-for="(weight, name) in detail.profile.core_abilities"
              :key="name"
              class="ability-item"
            >
              <span class="ability-name">{{ name }}</span>
              <div class="funnel-bar-wrap">
                <div class="funnel-bar" :style="{ width: weight + '%', background: '#2563eb' }"></div>
              </div>
              <span class="ability-weight">{{ weight }}%</span>
            </div>
          </div>
        </div>

        <div class="report-grid">
          <div class="card">
            <h3>必须技能</h3>
            <div class="chips">
              <span v-for="s in detail.profile.required_skills" :key="s" class="chip chip-blue">{{ s }}</span>
              <span v-if="!detail.profile.required_skills.length" class="muted">无</span>
            </div>
          </div>
          <div class="card">
            <h3>加分技能</h3>
            <div class="chips">
              <span v-for="s in detail.profile.plus_skills" :key="s" class="chip">{{ s }}</span>
              <span v-if="!detail.profile.plus_skills.length" class="muted">无</span>
            </div>
          </div>
        </div>

        <div class="report-grid">
          <div class="card">
            <h3 class="text-orange">隐性要求</h3>
            <ul class="list">
              <li v-for="h in detail.profile.hidden_requirements" :key="h">{{ h }}</li>
              <li v-if="!detail.profile.hidden_requirements.length" class="muted">无</li>
            </ul>
          </div>
          <div class="card">
            <h3 class="text-red">招聘风险</h3>
            <ul class="list">
              <li v-for="r in detail.profile.hiring_risks" :key="r">{{ r }}</li>
              <li v-if="!detail.profile.hiring_risks.length" class="muted">无</li>
            </ul>
          </div>
        </div>
      </template>
    </template>
  </div>
</template>
