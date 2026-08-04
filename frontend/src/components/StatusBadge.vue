<script setup>
const props = defineProps({
  status: { type: String, required: true },
});

const MAP = {
  pending: { text: "待处理", cls: "badge-gray" },
  processing: { text: "处理中", cls: "badge-blue" },
  success: { text: "成功", cls: "badge-green" },
  parsed: { text: "已解析", cls: "badge-green" },
  failed: { text: "失败", cls: "badge-red" },
};
</script>

<template>
  <span class="badge" :class="MAP[status]?.cls || 'badge-gray'">
    {{ MAP[status]?.text || status }}
  </span>
</template>
