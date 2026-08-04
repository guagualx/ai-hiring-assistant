<script setup>
const props = defineProps({
  recommendation: { type: String, default: "" },
});

const CLS = {
  建议面试: "badge-green",
  进一步考察: "badge-orange",
  暂不推荐: "badge-red",
};
</script>

<template>
  <span v-if="recommendation" class="badge" :class="CLS[recommendation] || 'badge-gray'">
    {{ recommendation }}
  </span>
  <span v-else class="muted">未评估</span>
</template>
