<script setup>
const props = defineProps({
  funnel: { type: Object, required: true },
});

const STAGES = [
  { key: "received", label: "收到简历", color: "#64748b" },
  { key: "high_match", label: "高匹配候选", color: "#8b5cf6" },
  { key: "recommended_interview", label: "推荐面试", color: "#f59e0b" },
  { key: "invited", label: "邀约面试", color: "#0ea5e9" },
  { key: "eliminated", label: "已淘汰", color: "#ef4444" },
  { key: "pending_confirmation", label: "待确认", color: "#16a34a" },
];

function ratio(key) {
  const total = props.funnel.received || 1;
  return Math.max(4, Math.round(((props.funnel[key] || 0) / total) * 100));
}
</script>

<template>
  <div class="funnel">
    <div v-for="stage in STAGES" :key="stage.key" class="funnel-row">
      <span class="funnel-label">{{ stage.label }}</span>
      <div class="funnel-bar-wrap">
        <div
          class="funnel-bar"
          :style="{ width: ratio(stage.key) + '%', background: stage.color }"
        ></div>
      </div>
      <span class="funnel-count">{{ funnel[stage.key] || 0 }}</span>
    </div>
  </div>
</template>
