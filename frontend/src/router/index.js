import { createRouter, createWebHistory } from "vue-router";
import { api } from "../api";
import Dashboard from "../views/Dashboard.vue";
import PositionCreate from "../views/PositionCreate.vue";
import ResumeUpload from "../views/ResumeUpload.vue";
import Ranking from "../views/Ranking.vue";
import PositionDetail from "../views/PositionDetail.vue";
import CandidateDetail from "../views/CandidateDetail.vue";
import Login from "../views/Login.vue";
import Register from "../views/Register.vue";

const routes = [
  { path: "/login", component: Login, meta: { title: "登录" } },
  { path: "/register", component: Register, meta: { title: "注册" } },
  { path: "/", component: Dashboard, meta: { title: "首页" } },
  { path: "/positions/new", component: PositionCreate, meta: { title: "创建岗位" } },
  { path: "/resumes", component: ResumeUpload, meta: { title: "简历上传" } },
  { path: "/ranking", component: Ranking, meta: { title: "候选人排名" } },
  { path: "/positions/:id", component: PositionDetail, meta: { title: "岗位分析" } },
  { path: "/candidates/:id", component: CandidateDetail, meta: { title: "候选人" } },
  {
    path: "/positions/:pid/candidates/:cid/report",
    redirect: (to) => `/candidates/${to.params.cid}?position=${to.params.pid}`,
  },
  {
    path: "/candidates/:cid/report",
    redirect: (to) => `/candidates/${to.params.cid}`,
  },
];

const router = createRouter({
  history: createWebHistory(),
  routes,
});

router.beforeEach(async (to) => {
  const token = localStorage.getItem("azp_token");
  const authPage = to.path === "/login" || to.path === "/register";
  if (token) return authPage ? "/" : true;
  let authRequired = true;
  try {
    authRequired = (await api.health()).auth_required;
  } catch {
    authRequired = true;
  }
  if (!authRequired) return "/";
  return authPage ? true : "/login";
});

export default router;
