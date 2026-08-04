<script setup>
defineProps({
  text: { type: String, default: "处理中…" },
});
</script>

<template>
  <div class="loading-row">
    <span class="spinner"></span>
    <span>{{ text }}</span>
  </div>
</template>
