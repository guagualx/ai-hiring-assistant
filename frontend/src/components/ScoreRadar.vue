<script setup>
import { init, use } from "echarts/core";
import { RadarChart } from "echarts/charts";
import { RadarComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import { onBeforeUnmount, onMounted, ref, watch } from "vue";

use([RadarChart, RadarComponent, TooltipComponent, CanvasRenderer]);

const props = defineProps({
  scores: { type: Object, required: true },
});

const DIMS = [
  { key: "skill", label: "技能匹配" },
  { key: "experience", label: "经验匹配" },
  { key: "project", label: "项目匹配" },
  { key: "education", label: "学历匹配" },
  { key: "depth", label: "技术深度" },
  { key: "potential", label: "成长潜力" },
];

const el = ref(null);
let chart = null;

function render() {
  if (!chart) return;
  chart.setOption({
    tooltip: {},
    radar: {
      indicator: DIMS.map((d) => ({ name: d.label, max: 100 })),
      radius: "62%",
      splitNumber: 4,
      axisName: { color: "#475569", fontSize: 12 },
      splitLine: { lineStyle: { color: "#e2e8f0" } },
      splitArea: { areaStyle: { color: ["#f8fafc", "#f1f5f9"] } },
    },
    series: [
      {
        type: "radar",
        data: [
          {
            value: DIMS.map((d) => props.scores?.[d.key] ?? 0),
            name: "匹配度",
            symbol: "circle",
            symbolSize: 5,
            lineStyle: { color: "#2563eb", width: 2 },
            itemStyle: { color: "#2563eb" },
            areaStyle: { color: "rgba(37, 99, 235, 0.2)" },
          },
        ],
      },
    ],
  });
}

onMounted(() => {
  chart = init(el.value);
  render();
  window.addEventListener("resize", chart.resize);
});

watch(() => props.scores, render, { deep: true });

onBeforeUnmount(() => {
  window.removeEventListener("resize", chart.resize);
  chart?.dispose();
  chart = null;
});
</script>

<template>
  <div ref="el" class="radar"></div>
</template>
