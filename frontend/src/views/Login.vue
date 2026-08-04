<script setup>
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { api } from "../api";

const route = useRoute();
const router = useRouter();
const username = ref("");
const password = ref("");
const submitting = ref(false);
const error = ref("");

async function submit() {
  if (!username.value.trim() || !password.value) {
    error.value = "请输入用户名和密码";
    return;
  }
  submitting.value = true;
  error.value = "";
  try {
    const res = await api.login(username.value.trim(), password.value);
    localStorage.setItem("azp_token", res.data.token);
    localStorage.setItem("azp_username", res.data.username);
    router.push(route.query.redirect || "/");
  } catch (e) {
    error.value = e.message;
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <div class="login-wrap">
    <form class="login-card" @submit.prevent="submit">
      <h1 class="login-title">AI 智能招聘评估系统</h1>
      <p class="muted">请登录后使用</p>
      <label class="field">
        <span>用户名</span>
        <input v-model="username" type="text" autocomplete="username" placeholder="admin" />
      </label>
      <label class="field">
        <span>密码</span>
        <input v-model="password" type="password" autocomplete="current-password" placeholder="请输入密码" />
      </label>
      <div v-if="error" class="alert alert-error">{{ error }}</div>
      <button class="btn btn-primary btn-block" type="submit" :disabled="submitting">
        {{ submitting ? "登录中…" : "登录" }}
      </button>
      <p class="muted auth-switch">没有账号？<RouterLink to="/register">立即注册</RouterLink></p>
    </form>
  </div>
</template>
