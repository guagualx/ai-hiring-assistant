<script setup>
import { computed } from "vue";
import { useRoute, useRouter } from "vue-router";

const route = useRoute();
const router = useRouter();
const isAuthPage = computed(() => route.path === "/login" || route.path === "/register");
const pageTitle = computed(() => route.meta.title || "AI 智能招聘评估系统");
const loggedIn = computed(
  () =>
    route.path !== "/login" &&
    route.path !== "/register" &&
    !!localStorage.getItem("azp_token"),
);

function logout() {
  localStorage.removeItem("azp_token");
  localStorage.removeItem("azp_username");
  router.push("/login");
}
</script>

<template>
  <div v-if="isAuthPage" class="auth-shell">
    <RouterView />
  </div>
  <div v-else class="layout">
    <aside class="sidebar">
      <div class="brand">
        <span class="brand-logo">AI</span>
        <span>智能招聘评估</span>
      </div>
      <nav class="nav">
        <RouterLink to="/" class="nav-item" active-class="active">首页</RouterLink>
        <RouterLink to="/positions/new" class="nav-item" active-class="active">创建岗位</RouterLink>
        <RouterLink to="/resumes" class="nav-item" active-class="active">简历上传</RouterLink>
        <RouterLink to="/ranking" class="nav-item" active-class="active">候选人排名</RouterLink>
      </nav>
    </aside>
    <div class="main">
      <header class="topbar">
        <h1 class="page-title">{{ pageTitle }}</h1>
        <span class="page-subtitle">AI 智能招聘评估系统 · MVP</span>
        <button v-if="loggedIn" class="btn btn-sm logout-btn" @click="logout">退出登录</button>
      </header>
      <main class="content">
        <RouterView />
      </main>
    </div>
  </div>
</template>
