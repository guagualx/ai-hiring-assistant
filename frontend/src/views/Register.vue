<script setup>
import { ref } from "vue";
import { useRouter } from "vue-router";
import { api } from "../api";

const router = useRouter();
const username = ref("");
const password = ref("");
const confirmPassword = ref("");
const submitting = ref(false);
const error = ref("");

async function submit() {
  if (!username.value.trim() || !password.value || !confirmPassword.value) {
    error.value = "请填写完整信息";
    return;
  }
  if (password.value.length < 6) {
    error.value = "密码至少需要 6 位";
    return;
  }
  if (password.value !== confirmPassword.value) {
    error.value = "两次输入的密码不一致";
    return;
  }
  submitting.value = true;
  error.value = "";
  try {
    const res = await api.register(username.value.trim(), password.value);
    localStorage.setItem("azp_token", res.data.token);
    localStorage.setItem("azp_username", res.data.username);
    router.push("/");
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
      <h1 class="login-title">注册账号</h1>
      <p class="muted">创建你的招聘评估账号</p>
      <label class="field">
        <span>用户名</span>
        <input v-model="username" type="text" placeholder="2-20 个字符" />
      </label>
      <label class="field">
        <span>密码</span>
        <input v-model="password" type="password" placeholder="至少 6 位" />
      </label>
      <label class="field">
        <span>确认密码</span>
        <input v-model="confirmPassword" type="password" placeholder="再次输入密码" />
      </label>
      <div v-if="error" class="alert alert-error">{{ error }}</div>
      <button class="btn btn-primary btn-block" type="submit" :disabled="submitting">
        {{ submitting ? "注册中…" : "注册" }}
      </button>
      <p class="muted auth-switch">已有账号？<RouterLink to="/login">去登录</RouterLink></p>
    </form>
  </div>
</template>
