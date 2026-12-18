// metadars_project/js/api.js
const API_BASE =
  (location.hostname === "localhost" || location.hostname === "127.0.0.1") &&
  location.port === "3000"
    ? "http://localhost:8000/api/v1"
    : "/api/v1";

const ROLE_PAGES = {
  student: "/pages/01-student.html",
  advisor: "/pages/02-advisor.html",
  supporter: "/pages/03-supporter.html",
  head_advisor: "/pages/04-head-advisor.html",
  support_manager: "/pages/05-support-manager.html",
};

const AuthStorage = {
  getAccess: () => localStorage.getItem("metadars_access"),
  getRefresh: () => localStorage.getItem("metadars_refresh"),
  getUser: () => {
    try {
      return JSON.parse(localStorage.getItem("metadars_user") || "null");
    } catch {
      return null;
    }
  },
  saveSession({ access, refresh, user }) {
    if (access) localStorage.setItem("metadars_access", access);
    if (refresh) localStorage.setItem("metadars_refresh", refresh);
    if (user) localStorage.setItem("metadars_user", JSON.stringify(user));
  },
  clear() {
    localStorage.removeItem("metadars_access");
    localStorage.removeItem("metadars_refresh");
    localStorage.removeItem("metadars_user");
  },
};

let refreshPromise = null;

async function refreshAccessToken() {
  if (refreshPromise) return refreshPromise;

  const refresh = AuthStorage.getRefresh();
  if (!refresh) return null;

  refreshPromise = fetch(`${API_BASE}/auth/token/refresh/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh }),
  })
    .then(async (res) => {
      if (!res.ok) throw new Error("Refresh failed");
      const data = await res.json();
      AuthStorage.saveSession({ access: data.access, refresh: data.refresh });
      return data.access;
    })
    .catch(() => {
      AuthStorage.clear();
      return null;
    })
    .finally(() => {
      refreshPromise = null;
    });

  return refreshPromise;
}

/**
 * Extracts a clean Persian error message from our custom DRF exception format:
 * { success: false, status_code: 400, errors: { detail: "..." } | { field: ["..."] } }
 */
function extractErrorMessage(payload, fallback = "خطایی در ارتباط با سرور رخ داد.") {
  const err = payload?.errors || payload;
  if (!err) return fallback;
  if (typeof err === "string") return err;
  if (typeof err.detail === "string") return err.detail;

  const firstKey = Object.keys(err)[0];
  if (firstKey) {
    const val = err[firstKey];
    return Array.isArray(val) ? val[0] : String(val);
  }
  return fallback;
}

async function apiRequest(path, { method = "GET", body = null, auth = true, _retried = false } = {}) {
  const headers = {};
  const isFormData = body instanceof FormData;

  if (!isFormData && body !== null) {
    headers["Content-Type"] = "application/json";
  }
  if (auth && AuthStorage.getAccess()) {
    headers["Authorization"] = `Bearer ${AuthStorage.getAccess()}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: body === null ? null : isFormData ? body : JSON.stringify(body),
  });

  // Automatically refresh once on 401
  if (res.status === 401 && auth && !_retried) {
    const newAccess = await refreshAccessToken();
    if (newAccess) {
      return apiRequest(path, { method, body, auth, _retried: true });
    }
    window.location.href = "/index.html";
    throw new Error("نشست کاربری منقضی شده است.");
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const error = new Error(extractErrorMessage(data));
    error.status = res.status;
    error.payload = data;
    throw error;
  }
  return data;
}

/**
 * Call at the top of each role page (e.g., requireRole("student")).
 * Verifies token with /auth/me/ and redirects if the user opens the wrong role page.
 */
async function requireRole(expectedRole) {
  if (!AuthStorage.getAccess()) {
    window.location.href = "/index.html";
    return null;
  }
  try {
    const user = await apiRequest("/auth/me/");
    AuthStorage.saveSession({ user });
    if (expectedRole && user.role !== expectedRole) {
      window.location.href = ROLE_PAGES[user.role] || ((location.hostname === "localhost" || location.hostname === "127.0.0.1") && location.port === "3000" ? "http://localhost:8000/admin/" : "/admin/");
      return null;
    }
    return user;
  } catch {
    AuthStorage.clear();
    window.location.href = "/index.html";
    return null;
  }
}

function logout() {
  AuthStorage.clear();
  window.location.href = "/index.html";
}

// High-level API methods grouped by backend app
const MetadarsAPI = {

  // Auth

  // Auth
  requestOtp: (phone) =>
    apiRequest("/auth/otp/request/", { method: "POST", body: { phone }, auth: false }),
  verifyOtp: (phone, code) =>
    apiRequest("/auth/otp/verify/", { method: "POST", body: { phone, code }, auth: false }),
  loginPassword: (phone, password) =>
    apiRequest("/auth/login/password/", { method: "POST", body: { phone, password }, auth: false }),
  changePassword: (newPassword, confirmPassword) =>
    apiRequest("/auth/change-password/", {
      method: "POST",
      body: { new_password: newPassword, confirm_password: confirmPassword },
    }),
  me: () => apiRequest("/auth/me/"),
  listStaff: (role = "") => apiRequest(`/auth/staff/${role ? `?role=${role}` : ""}`),
  createStaff: (payload) => apiRequest("/auth/staff/", { method: "POST", body: payload }),
  updateStaff: (userId, payload) => apiRequest(`/auth/staff/${userId}/`, { method: "PATCH", body: payload }),
  deleteStaff: (userId) => apiRequest(`/auth/staff/${userId}/`, { method: "DELETE" }),

  updateMyProfile: (payload) =>
    apiRequest("/auth/me/", { method: "PATCH", body: payload }),

  // Plans & Billing
  getPlans: () => apiRequest("/plans/", { auth: false }),
  getMySubscription: () => apiRequest("/billing/me/"),
  checkout: (plan_pricing_id) => apiRequest("/billing/checkout/", { method: "POST", body: { plan_pricing_id } }),

  // Students
  completeProfile: (payload) => apiRequest("/students/complete-profile/", { method: "POST", body: payload }),
  createStudent: (payload) => apiRequest("/students/create/", { method: "POST", body: payload }),
  listStudents: (lifecycleStatus = "") =>
    apiRequest(`/students/${lifecycleStatus ? `?lifecycle_status=${lifecycleStatus}` : ""}`),
  assignStaff: (studentId, payload) =>
    apiRequest(`/students/${studentId}/assign/`, { method: "POST", body: payload }),

  updateNextSession: (studentId, payload) =>
    apiRequest(`/students/${studentId}/next-session/`, { method: "PATCH", body: payload }),
  updateStudentStatus: (studentId, lifecycle_status) =>
    apiRequest(`/students/${studentId}/status/`, { method: "PATCH", body: { lifecycle_status } }),

  // Planning
  getTasks: (studentId) => apiRequest(`/planning/students/${studentId}/tasks/`),
  createTask: (studentId, payload) =>
    apiRequest(`/planning/students/${studentId}/tasks/`, { method: "POST", body: payload }),
  deleteTask: (taskId) =>
    apiRequest(`/planning/tasks/${taskId}/`, { method: "DELETE" }),
  submitReport: (taskId, payload) =>
    apiRequest(`/planning/tasks/${taskId}/report/`, { method: "POST", body: payload }),
  getSessions: (studentId) => apiRequest(`/planning/students/${studentId}/sessions/`),
  logSession: (studentId, payload) =>
    apiRequest(`/planning/students/${studentId}/sessions/`, { method: "POST", body: payload }),
  deleteSession: (sessionId) =>
    apiRequest(`/planning/sessions/${sessionId}/`, { method: "DELETE" }),
  getFeedbacks: (studentId) => apiRequest(`/planning/students/${studentId}/feedback/`),
  saveFeedback: (studentId, payload) =>
    apiRequest(`/planning/students/${studentId}/feedback/`, { method: "POST", body: payload }),
  addTaraaz: (studentId, payload) =>
    apiRequest(`/planning/students/${studentId}/taraaz/`, { method: "POST", body: payload }),

  // Support
  getStudentCalls: (studentId) => apiRequest(`/support/students/${studentId}/calls/`),
  logCall: (studentId, payload) =>
    apiRequest(`/support/students/${studentId}/calls/`, { method: "POST", body: payload }),
  getMoodDonut: () => apiRequest("/support/mood-donut/"),
  listEvaluations: () => apiRequest("/support/evaluations/"),
  saveEvaluation: (payload) => apiRequest("/support/evaluations/", { method: "POST", body: payload }),

  // Tickets
  listTickets: (params = "") => apiRequest(`/tickets/${params ? `?${params}` : ""}`),
  createTicket: (payload) => apiRequest("/tickets/", { method: "POST", body: payload }),
  replyTicket: (ticketId, body) => apiRequest(`/tickets/${ticketId}/reply/`, { method: "POST", body: { body } }),
  closeTicket: (ticketId) => apiRequest(`/tickets/${ticketId}/close/`, { method: "POST" }),

  // Announcements
  listCallTasks: (status = "") => apiRequest(`/announcements/tasks/${status ? `?status=${status}` : ""}`),
  createSingleCallTask: (payload) => apiRequest("/announcements/tasks/", { method: "POST", body: payload }),
  uploadExcelTasks: (formData) => apiRequest("/announcements/upload-excel/", { method: "POST", body: formData }),
  claimCallTask: (taskId) => apiRequest(`/announcements/tasks/${taskId}/claim/`, { method: "POST" }),
  completeCallTask: (taskId, payload) =>
    apiRequest(`/announcements/tasks/${taskId}/complete/`, { method: "POST", body: payload }),
  getMonthlyCallReport: (year, month) =>
    apiRequest(`/announcements/monthly-report/?jalali_year=${year}&jalali_month=${month}`),

  // Notifications
  listNotifications: (unreadOnly = false) =>
    apiRequest(`/notifications/${unreadOnly ? "?unread=true" : ""}`),
  markNotificationRead: (id) => apiRequest(`/notifications/${id}/read/`, { method: "POST" }),
  markAllNotificationsRead: () => apiRequest("/notifications/mark-all-read/", { method: "POST" }),

  // Reports
  getStudentProgress: (studentId) => apiRequest(`/reports/students/${studentId}/progress/`),
  getAdvisorWorkload: () => apiRequest("/reports/advisors/workload/"),
  getSupporterCallsReport: () => apiRequest("/reports/supporters/calls/"),
  getMonthlyRollup: (year, month) =>
    apiRequest(`/reports/monthly-rollup/?jalali_year=${year}&jalali_month=${month}`),
};

window.MetadarsAPI = MetadarsAPI;
window.AuthStorage = AuthStorage;
window.ROLE_PAGES = ROLE_PAGES;
window.requireRole = requireRole;
window.logout = logout;