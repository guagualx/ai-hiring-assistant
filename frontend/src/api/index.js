import axios from "axios";

const http = axios.create({
  baseURL: "/api",
  timeout: 120000,
});

http.interceptors.request.use((config) => {
  const token = localStorage.getItem("azp_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

http.interceptors.response.use(
  (response) => response.data,
  (error) => {
    if (error.response?.status === 401 && !window.location.pathname.startsWith("/login")) {
      localStorage.removeItem("azp_token");
      window.location.href = "/login";
    }
    const detail = error.response?.data?.detail || error.message || "请求失败";
    return Promise.reject(new Error(detail));
  },
);

export const api = {
  health: () => http.get("/health"),
  login: (username, password) => http.post("/auth/login", { username, password }),
  register: (username, password) => http.post("/auth/register", { username, password }),
  backup: () => http.post("/dashboard/backup"),
  dashboardStats: () => http.get("/dashboard/stats"),
  createPosition: (payload) => http.post("/positions", payload),
  listPositions: () => http.get("/positions"),
  getPosition: (id) => http.get(`/positions/${id}`),
  analyzePosition: (id) => http.post(`/positions/${id}/analyze`),
  uploadCandidates: (positionId, files) => {
    const form = new FormData();
    files.forEach((file) => form.append("files", file));
    return http.post(`/positions/${positionId}/candidates`, form);
  },
  listCandidates: (positionId) =>
    http.get("/candidates", { params: { position_id: positionId } }),
  analyzeCandidate: (id) => http.post(`/candidates/${id}/analyze`),
  evaluate: (positionId, candidateIds = null, force = false) =>
    http.post(`/positions/${positionId}/evaluate`, null, {
      params: {
        force,
        ...(candidateIds && candidateIds.length ? { candidate_ids: candidateIds.join(",") } : {}),
      },
    }),
  ranking: (positionId) => http.get(`/positions/${positionId}/ranking`),
  report: (positionId, candidateId) =>
    http.get(`/positions/${positionId}/candidates/${candidateId}/report`),
  positionProfile: (id) => http.get(`/positions/${id}/profile`),
  candidateProfile: (id) => http.get(`/candidates/${id}/profile`),
  analysisHistory: (params = {}) => http.get("/analysis-history", { params }),
  getTask: (id) => http.get(`/tasks/${id}`),
  updatePositionStatus: (id, jobStatus) =>
    http.patch(`/positions/${id}/status`, { job_status: jobStatus }),
  deletePosition: (id, cleanupResumes = false) =>
    http.delete(`/positions/${id}`, { params: { cleanup_resumes: cleanupResumes } }),
  deleteCandidate: (id) => http.delete(`/candidates/${id}`),
  funnel: (positionId) => http.get(`/positions/${positionId}/funnel`),
  activity: (limit = 10) => http.get("/dashboard/activity", { params: { limit } }),
  updateDecision: (candidateId, decision) =>
    http.patch(`/candidates/${candidateId}/decision`, { decision }),
  updateNote: (candidateId, note) => http.patch(`/candidates/${candidateId}/note`, { note }),
  exportReportPdf: (positionId, candidateId) =>
    http.get(`/positions/${positionId}/candidates/${candidateId}/report.pdf`, {
      responseType: "blob",
    }),
};

/** 轮询任务直到成功/失败，返回任务对象 */
export async function waitTask(taskId, { interval = 1500, timeout = 300000 } = {}) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    const body = await api.getTask(taskId);
    const task = body.data;
    if (task.status === "success" || task.status === "failed") {
      return task;
    }
    await new Promise((resolve) => setTimeout(resolve, interval));
  }
  throw new Error("分析任务等待超时");
}
