<script setup>
const props = defineProps({
  label: { type: String, required: true },
  score: { type: Number, required: true },
});

function color(score) {
  if (score >= 85) return "#16a34a";
  if (score >= 70) return "#d97706";
  return "#dc2626";
}
</script>

<template>
  <div class="score-card">
    <div class="score-card-head">
      <span class="score-label">{{ label }}</span>
      <strong class="score-value" :style="{ color: color(score) }">{{ score }}</strong>
    </div>
    <div class="progress">
      <div
        class="progress-bar"
        :style="{ width: Math.max(0, Math.min(100, score)) + '%', background: color(score) }"
      ></div>
    </div>
  </div>
</template>
