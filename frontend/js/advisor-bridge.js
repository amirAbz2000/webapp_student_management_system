// frontend/js/advisor-bridge.js
// Bridges pages/02-advisor.html to the live Django REST API via js/api.js

(function () {
  const SPECIALTY_TO_FA = {
    tajrobi: "تجربی",
    ensani: "انسانی",
    riazi: "ریاضی",
    farhangian: "متقاضی کنکور فرهنگیان",
    motavaseteh_1: "دوره متوسطه اول",
  };

  const PLAN_TYPE_TO_FA = {
    study: "کتاب درسی",
    test: "کتاب کمک درسی",
    review: "مرور",
    compensatory: "ویدیو آموزشی",
  };

  const MOOD_TO_FA = {
    green: "عالی و باانگیزه",
    yellow: "نیازمند پیگیری",
    red: "افت انگیزه",
  };

  const PRIORITY_TO_FA = {
    normal: "عادی",
    important: "مهم",
    urgent: "فوری",
  };

  const TICKET_STATUS_TO_FA = {
    open: "در انتظار بررسی",
    answered: "بررسی شده ✓",
    closed: "بسته شده",
  };

  const MONTH_NAMES = [
    "", "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
    "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند",
  ];

  const WEEKDAY_FA = {
    Saturday: "شنبه",
    Sunday: "یکشنبه",
    Monday: "دوشنبه",
    Tuesday: "سه‌شنبه",
    Wednesday: "چهارشنبه",
    Thursday: "پنجشنبه",
    Friday: "جمعه",
  };

  function toFaDigits(str) {
    return String(str).replace(/\d/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[d]);
  }

  function toLatinDigits(str) {
    return String(str || "")
      .replace(/[۰-۹]/g, (d) => "۰۱۲۳۴۵۶۷۸۹".indexOf(d))
      .replace(/[٠-٩]/g, (d) => "٠١٢٣٤٥٦٧٨٩".indexOf(d));
  }

  function normalizeJalali(str) {
    const parts = toLatinDigits(str).replace(/-/g, "/").split("/");
    if (parts.length !== 3) return toLatinDigits(str);
    return `${parts[0]}/${parts[1].padStart(2, "0")}/${parts[2].padStart(2, "0")}`;
  }

  window.getIranDateInfo = function (offsetDays = 0) {
    const target = new Date(Date.now() + offsetDays * 86400000);
    const parts = new Intl.DateTimeFormat("en-US-u-ca-persian", {
      timeZone: "Asia/Tehran",
      year: "numeric",
      month: "numeric",
      day: "numeric",
      weekday: "long",
    }).formatToParts(target);

    const map = Object.fromEntries(parts.map((p) => [p.type, p.value]));
    const y = parseInt(map.year, 10);
    const m = parseInt(map.month, 10);
    const d = parseInt(map.day, 10);
    const dPad = String(d).padStart(2, "0");
    const mPad = String(m).padStart(2, "0");
    const weekday = WEEKDAY_FA[map.weekday] || "";
    const mName = MONTH_NAMES[m] || "";

    return {
      fullTitle: `${weekday} ${toFaDigits(dPad)} ${mName} ${toFaDigits(y)}`,
      numericDate: `${toFaDigits(y)}/${toFaDigits(mPad)}/${toFaDigits(dPad)}`,
      latinDate: `${y}/${mPad}/${dPad}`,
      shortLabel: `${weekday} ${toFaDigits(dPad)} ${mName}`,
    };
  };

  function jalaliToDayOffset(targetJalali) {
    if (!targetJalali) return 0;
    const normalized = normalizeJalali(targetJalali);
    for (let offset = -60; offset <= 60; offset++) {
      const info = window.getIranDateInfo(offset);
      if (normalizeJalali(info.numericDate) === normalized) {
        return offset;
      }
    }
    return 0;
  }

  function parseJalaliParts(str) {
    const clean = toLatinDigits(str || "").replace(/-/g, "/");
    const parts = clean.split("/").map((x) => parseInt(x, 10));
    if (parts.length !== 3 || parts.some(isNaN)) return null;
    return { year: parts[0], month: parts[1], day: parts[2] };
  }

  function jalaliToPrettyTitle(jalaliStr) {
    const p = parseJalaliParts(jalaliStr);
    if (!p) return "تعیین نشده";
    if (typeof persianMonths1405 !== "undefined" && typeof persianWeekdayNames !== "undefined") {
      const mObj = persianMonths1405.find((m) => m.num === p.month);
      if (mObj) {
        const wIdx = (mObj.startOffset + (p.day - 1)) % 7;
        const weekday = persianWeekdayNames[wIdx] || "";
        const dayFa = toFaDigits(String(p.day).padStart(2, "0"));
        return `${weekday} ${dayFa} ${mObj.name} ${toFaDigits(p.year)}`;
      }
    }
    return toFaDigits(`${p.year}/${String(p.month).padStart(2, "0")}/${String(p.day).padStart(2, "0")}`);
  }

  function mapFaPlanTypeToApi(val) {
    const text = String(val || "");
    if (text.includes("کمک") || text.includes("تست")) return "test";
    if (text.includes("مرور")) return "review";
    if (text.includes("ویدیو") || text.includes("جبران")) return "compensatory";
    return "study";
  }

  function mapFaPriorityToApi(val) {
    if (val === "فوری") return "urgent";
    if (val === "مهم") return "important";
    return "normal";
  }

  function splitFullName(fullName) {
    const parts = String(fullName || "").trim().split(/\s+/);
    return {
      firstName: parts[0] || "",
      lastName: parts.slice(1).join(" ") || "",
    };
  }

  function formatIsoToFaDateTime(isoStr) {
    if (!isoStr) return "";
    try {
      return new Intl.DateTimeFormat("fa-IR", {
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        timeZone: "Asia/Tehran",
      }).format(new Date(isoStr));
    } catch {
      return isoStr;
    }
  }

  function safeRun(fnName) {
    if (typeof window[fnName] === "function") {
      try {
        window[fnName]();
      } catch (err) {
        console.warn(`[advisor-bridge] ${fnName} warning:`, err);
      }
    }
  }

  function renderLiveNotifications(notifs) {
    const unread = (notifs || []).filter((n) => !n.is_read);
    const badge = document.getElementById("notif-badge");
    if (badge) {
      if (unread.length > 0) {
        badge.classList.remove("hidden");
        badge.innerText = unread.length.toLocaleString("fa-IR");
      } else {
        badge.classList.add("hidden");
      }
    }
    const listContainer = document.querySelector("#notif-dropdown .space-y-2");
    if (listContainer && Array.isArray(notifs)) {
      listContainer.innerHTML =
        notifs.length === 0
          ? `<div class="p-2.5 bg-meta-sky/5 rounded-2xl text-meta-deep text-center">اعلان جدیدی ندارید.</div>`
          : notifs
              .slice(0, 8)
              .map(
                (n) => `
                  <div class="p-2.5 ${n.is_read ? "bg-meta-navy/5" : "bg-meta-sky/10"} rounded-2xl text-meta-navy">
                    <strong>${n.title}</strong>
                    <div class="text-[10px] text-meta-deep mt-0.5">${n.message}</div>
                  </div>
                `
              )
              .join("");
    }
  }

  function mapTicketsFromApi(apiTickets, currentUserId) {
    return (apiTickets || []).map((tk) => {
      const msgs = tk.messages || [];
      const firstMsg = msgs[0];
      const replyMsg = [...msgs].reverse().find((m) => m.sender !== currentUserId);
      return {
        id: tk.id,
        senderRole: tk.sender === currentUserId ? "مشاور" : "دانش‌آموز",
        senderName: tk.sender_name || "",
        recipient: tk.recipient_name || "مشاور ارشد",
        priority: PRIORITY_TO_FA[tk.priority] || "عادی",
        ticketDate: formatIsoToFaDateTime(tk.created_at),
        text: firstMsg ? firstMsg.body : tk.subject,
        status: TICKET_STATUS_TO_FA[tk.status] || tk.status,
        isAnswered: tk.status === "answered" || tk.status === "closed",
        replyAuthor: replyMsg ? replyMsg.sender_name : "",
        replyDate: replyMsg ? formatIsoToFaDateTime(replyMsg.created_at) : "",
        replyText: replyMsg ? replyMsg.body : "",
      };
    });
  }

  async function hydrateStudentDetails(studentObj) {
    const sid = studentObj.backendId;
    const [tasksRes, sessionsRes, callsRes, fbRes] = await Promise.allSettled([
      MetadarsAPI.getTasks(sid),
      MetadarsAPI.getSessions(sid),
      MetadarsAPI.getStudentCalls(sid),
      MetadarsAPI.getFeedbacks(sid),
    ]);

    const mappedTasks =
      tasksRes.status === "fulfilled"
        ? (tasksRes.value || []).map((t) => {
            const rep = t.report;
            return {
              id: t.id,
              studentId: studentObj.id,
              dayOffset: jalaliToDayOffset(t.target_date),
              targetDate: t.target_date,
              subject: t.subject,
              topic: t.topic,
              planType: PLAN_TYPE_TO_FA[t.plan_type] || t.plan_type,
              planTime: t.planned_minutes,
              planTests: t.planned_tests,
              reported: Boolean(rep),
              actualType: rep ? PLAN_TYPE_TO_FA[rep.actual_type] || rep.actual_type : "",
              actualTime: rep ? rep.actual_minutes : 0,
              totalTests: rep ? rep.total_tests : 0,
              correctTests: rep ? rep.correct_tests : 0,
              wrongTests: rep ? rep.wrong_tests : 0,
              desc: rep ? rep.description : "",
            };
          })
        : [];

    if (sessionsRes.status === "fulfilled" && Array.isArray(sessionsRes.value)) {
      studentObj.sessionLogs = sessionsRes.value.map((s) => ({
        id: s.id,
        date: toFaDigits(s.session_date),
        note: s.note,
      }));
    }

    if (callsRes.status === "fulfilled" && Array.isArray(callsRes.value?.calls)) {
      studentObj.weeklyCalls = [...callsRes.value.calls].reverse().map((c) => ({
        id: c.id,
        dateStr: toFaDigits(c.call_date),
        timeStr: "",
        duration: c.duration_minutes,
        mood: MOOD_TO_FA[c.mood] || c.mood,
        secret: c.private_note || "بدون یادداشت",
      }));
    }

    const mappedFeedbacks =
      fbRes.status === "fulfilled"
        ? (fbRes.value || []).map((f) => ({
            studentId: studentObj.id,
            dayOffset: jalaliToDayOffset(f.target_date),
            author: studentObj.advisorName,
            time: toFaDigits(f.target_date),
            text: f.feedback_note,
          }))
        : [];

    return { mappedTasks, mappedFeedbacks };
  }

  let currentHeadAdvisorName = "";

  window.syncAdvisorProfile = function () {
    const fn = document.getElementById("adv-prof-firstname")?.value.trim() || "";
    const ln = document.getElementById("adv-prof-lastname")?.value.trim() || "";
    const fullName = `${fn} ${ln}`.trim();
    const spec = document.getElementById("adv-prof-specialty")?.value || "تجربی";
    const headName =
      currentHeadAdvisorName ||
      (typeof headMentorsBySpecialty !== "undefined" && headMentorsBySpecialty[spec]) ||
      "سرمشاور دپارتمان";

    document.querySelectorAll(".advisor-name-display").forEach((el) => {
      if (fullName) el.innerText = fullName;
    });
    const fieldBadge = document.getElementById("advisor-field-badge");
    if (fieldBadge) fieldBadge.innerText = `مشاور تخصصی: ${spec}`;
    const headLabel = document.getElementById("advisor-head-mentor-label");
    if (headLabel) headLabel.innerText = headName;
    const headPill = document.getElementById("head-specialty-pill");
    if (headPill) headPill.innerText = spec;
    const headTitle = document.getElementById("head-mentor-title");
    if (headTitle) headTitle.innerText = headName;
  };

  async function hydrateAdvisorDashboard() {
    const user = await requireRole("advisor");
    if (!user) return;

    currentActiveRole = "advisor";
    isAdvisorAuthenticated = true;
    advisorPlanDayOffset =
      typeof getActiveReportDayOffset === "function" ? getActiveReportDayOffset() : 0;

    const { firstName, lastName } = splitFullName(user.full_name);
    const specFa = SPECIALTY_TO_FA[user.specialty] || "تجربی";
    currentHeadAdvisorName = user.head_advisor_name || "";
    if (currentHeadAdvisorName && typeof headMentorsBySpecialty !== "undefined") {
      headMentorsBySpecialty[specFa] = currentHeadAdvisorName;
    }
    const resolvedHeadName =
      currentHeadAdvisorName ||
      (typeof headMentorsBySpecialty !== "undefined" && headMentorsBySpecialty[specFa]) ||
      `سرمشاور دپارتمان ${specFa}`;
    const headLabelEl = document.getElementById("advisor-head-mentor-label");
    if (headLabelEl) headLabelEl.innerText = resolvedHeadName;
    const headTitleEl = document.getElementById("head-mentor-title");
    if (headTitleEl) headTitleEl.innerText = resolvedHeadName;
    const setVal = (id, val) => {
      const el = document.getElementById(id);
      if (el && val) el.value = val;
    };
    const setValExact = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.value = val !== undefined && val !== null ? String(val) : "";
    };
    setValExact("adv-prof-firstname", firstName);
    setValExact("adv-prof-lastname", lastName);
    setValExact("adv-prof-phone", user.phone);
    setVal("adv-prof-specialty", specFa);
    setValExact("adv-prof-major", user.university_major);
    setValExact("adv-prof-uni", user.university_name);
    setValExact("adv-prof-nid", user.national_id);
    setValExact("adv-prof-alocom", user.alocom_link);
    const phoneEl = document.getElementById("adv-prof-phone");
    if (phoneEl) {
      phoneEl.readOnly = true;
      phoneEl.classList.add("bg-meta-sky/5", "cursor-not-allowed");
    }

    const [studentsRes, ticketsRes, evalsRes, notifsRes] = await Promise.allSettled([
      MetadarsAPI.listStudents(),
      MetadarsAPI.listTickets(),
      MetadarsAPI.listEvaluations(),
      MetadarsAPI.listNotifications(),
    ]);

    const apiStudents =
      studentsRes.status === "fulfilled" && Array.isArray(studentsRes.value)
        ? studentsRes.value
        : [];

    advisorStudents = apiStudents.map((s) => ({
      id: String(s.id),
      backendId: s.id,
      name: s.full_name || s.phone,
      phone: s.phone,
      grade: s.grade || "",
      specialty: SPECIALTY_TO_FA[s.specialty] || specFa,
      planName: s.plan_title || (s.expires_at ? "اشتراک فعال" : "فاقد طرح فعال"),
      durationMonths: s.duration_months != null ? Number(s.duration_months) : 0,
      remainingDays: s.remaining_days != null ? Math.max(0, Number(s.remaining_days)) : 0,
      expiresAt: s.expires_at || null,
      groupStatus: s.lifecycle_status || "active",
      weeklyQuota:
        s.weekly_call_quota != null
          ? Math.max(0, Number(s.weekly_call_quota))
          : s.plan_code === "metaplus"
            ? 4
            : s.has_supporter
              ? 2
              : 0,
      advisorName: user.full_name || user.phone,
      advisorPhone: user.phone,
      supporterName: s.supporter_name || "بدون پشتیبان",
      nextSessionDateStr: s.next_session_date ? jalaliToPrettyTitle(s.next_session_date) : "تعیین نشده",
      nextSessionTime: s.next_session_time || "18:00",
      nextSessionMonth: (parseJalaliParts(s.next_session_date)?.month) || (parseJalaliParts(window.getIranDateInfo(0).numericDate)?.month) || 9,
      nextSessionDay: (parseJalaliParts(s.next_session_date)?.day) || (parseJalaliParts(window.getIranDateInfo(0).numericDate)?.day) || 1,
      sessionLogs: [],
      weeklyCalls: [],
    }));

    const detailsList = await Promise.all(advisorStudents.map(hydrateStudentDetails));
    studyTasks = detailsList.flatMap((d) => d.mappedTasks);
    advisorFeedbacks = detailsList.flatMap((d) => d.mappedFeedbacks);

    if (advisorStudents.length > 0) {
      advisorSelectedStudentId = advisorStudents[0].id;
    } else {
      advisorSelectedStudentId = "";
    }

    const optionsHtml =
      advisorStudents.length > 0
        ? advisorStudents.map((s) => `<option value="${s.id}">${s.name} (${s.grade})</option>`).join("")
        : `<option value="">هنوز دانش‌آموزی به شما تخصیص نیافته است</option>`;

    ["advisor-plan-student-select", "advisor-report-student-select", "advisor-head-student-select"].forEach(
      (id) => {
        const sel = document.getElementById(id);
        if (sel) sel.innerHTML = optionsHtml;
      }
    );

    headAdvisorTickets =
      ticketsRes.status === "fulfilled" ? mapTicketsFromApi(ticketsRes.value, user.id) : [];

    if (evalsRes.status === "fulfilled" && Array.isArray(evalsRes.value) && evalsRes.value.length > 0) {
      const latest = evalsRes.value[0];
      const fbAuthor = document.getElementById("head-feedback-author");
      const fbDate = document.getElementById("head-feedback-date");
      const fbText = document.getElementById("head-feedback-text");
      if (fbAuthor) fbAuthor.innerText = resolvedHeadName;
      if (fbDate)
        fbDate.innerText = `ماه ارزیابی: ${toFaDigits(latest.month_key)}`;
      if (fbText) fbText.innerText = latest.evaluation_note;
    } else {
      const fbAuthor = document.getElementById("head-feedback-author");
      const fbDate = document.getElementById("head-feedback-date");
      const fbText = document.getElementById("head-feedback-text");
      if (fbAuthor) fbAuthor.innerText = resolvedHeadName || "مشاور ارشد";
      if (fbDate) fbDate.innerText = "";
      if (fbText) fbText.innerText = "هنوز بازخوردی ثبت نشده است.";
    }

    if (notifsRes.status === "fulfilled") {
      renderLiveNotifications(notifsRes.value);
    }

    safeRun("updateIranLiveClock");
    safeRun("syncAdvisorProfile");
    safeRun("updateAuthView");
    if (typeof window.switchRole === "function") window.switchRole("advisor");
    document.getElementById("app-authenticated-wrapper")?.classList.remove("hidden");
    document.getElementById("view-advisor")?.classList.remove("hidden");
    document.getElementById("advisor-bottom-nav")?.classList.remove("hidden");
    if (typeof window.switchAdvisorTab === "function") {
      window.switchAdvisorTab("planning");
    }
    safeRun("renderAdvisorViews");
  }

  // 1. Add Study Task
  window.addAdvisorPlanRow = async function () {
    const stu = advisorStudents.find((s) => s.id === advisorSelectedStudentId);
    if (!stu) return alert("ابتدا یک دانش‌آموز انتخاب کنید.");

    const subject = document.getElementById("plan-subject")?.value || "";
    const planTypeFa = document.getElementById("plan-type")?.value || "کتاب درسی";
    const topic = document.getElementById("plan-topic")?.value.trim() || "";
    const plannedMinutes = parseInt(document.getElementById("plan-time")?.value, 10) || 0;
    const plannedTests = parseInt(document.getElementById("plan-tests")?.value, 10) || 0;

    if (!topic) return alert("لطفاً نام مبحث یا فصل را وارد کنید.");

    const dateInfo = window.getIranDateInfo(advisorPlanDayOffset);

    try {
      const created = await MetadarsAPI.createTask(stu.backendId, {
        target_date: dateInfo.latinDate,
        subject,
        topic,
        plan_type: mapFaPlanTypeToApi(planTypeFa),
        planned_minutes: plannedMinutes,
        planned_tests: plannedTests,
      });

      studyTasks.push({
        id: created.id,
        studentId: stu.id,
        dayOffset: advisorPlanDayOffset,
        targetDate: created.target_date,
        subject: created.subject,
        topic: created.topic,
        planType: PLAN_TYPE_TO_FA[created.plan_type] || planTypeFa,
        planTime: created.planned_minutes,
        planTests: created.planned_tests,
        reported: false,
        actualType: "",
        actualTime: 0,
        totalTests: 0,
        correctTests: 0,
        wrongTests: 0,
        desc: "",
      });

      document.getElementById("plan-topic").value = "";
      safeRun("renderAdvisorViews");
    } catch (err) {
      alert(err.message);
    }
  };

  // 2. Delete Study Task
  window.deleteAdvisorPlanRow = async function (taskId) {
    try {
      await MetadarsAPI.deleteTask(taskId);
      studyTasks = studyTasks.filter((t) => t.id !== taskId);
      safeRun("renderAdvisorViews");
    } catch (err) {
      alert(err.message);
    }
  };

  // 3. Submit Daily Feedback
  window.submitAdvisorDailyFeedback = async function () {
    const stu = advisorStudents.find((s) => s.id === advisorSelectedStudentId);
    const input = document.getElementById("advisor-feedback-input");
    const note = input?.value.trim() || "";
    if (!stu || !note) return;

    const activeOffset =
      typeof getActiveReportDayOffset === "function" ? getActiveReportDayOffset() : 0;
    const dateInfo = window.getIranDateInfo(activeOffset);

    try {
      await MetadarsAPI.saveFeedback(stu.backendId, {
        target_date: dateInfo.latinDate,
        feedback_note: note,
      });
      input.value = "";
      alert("بازخورد روزانه شما در سرور ثبت شد ✓");
    } catch (err) {
      alert(err.message);
    }
  };

  // 4. Record Advisor Session
  window.recordNewStudentSession = async function (studentIdx) {
    const stu = advisorStudents[studentIdx];
    if (!stu) return;

    const activeOffset =
      typeof getActiveReportDayOffset === "function" ? getActiveReportDayOffset() : 0;
    const dateInfo = window.getIranDateInfo(activeOffset);

    try {
      const created = await MetadarsAPI.logSession(stu.backendId, {
        session_date: dateInfo.latinDate,
        note: "جلسه مشاوره هفتگی",
      });
      stu.sessionLogs.push({
        id: created.id,
        date: toFaDigits(created.session_date),
        note: created.note,
      });
      safeRun("renderAdvisorViews");
    } catch (err) {
      alert(err.message);
    }
  };

  window.deleteRecordedSession = async function (studentIdx, logId) {
    const stu = advisorStudents[studentIdx];
    if (!stu) return;
    try {
      await MetadarsAPI.deleteSession(logId);
      stu.sessionLogs = stu.sessionLogs.filter((l) => String(l.id) !== String(logId));
      safeRun("renderAdvisorViews");
    } catch (err) {
      alert(err?.message || "خطا در حذف جلسه.");
    }
  };

  // 5. Submit Advisor Ticket
  window.submitAdvisorTicket = async function () {
    const priorityVal = document.getElementById("head-ticket-priority")?.value || "عادی";
    const bodyEl = document.getElementById("head-ticket-body");
    const body = bodyEl?.value.trim() || "";
    if (!body) return;

    try {
      await MetadarsAPI.createTicket({
        channel_type: "advisor_to_head",
        subject: body.slice(0, 60),
        body,
        priority: mapFaPriorityToApi(priorityVal),
      });
      bodyEl.value = "";
      const user = AuthStorage.getUser();
      const freshTickets = await MetadarsAPI.listTickets();
      headAdvisorTickets = mapTicketsFromApi(freshTickets, user?.id);
      safeRun("renderAdvisorViews");
    } catch (err) {
      alert(err.message);
    }
  };

  // 6. Notifications & Logout
  window.markNotificationsAsRead = async function () {
    try {
      await MetadarsAPI.markAllNotificationsRead();
      document.getElementById("notif-badge")?.classList.add("hidden");
      document.getElementById("notif-dropdown")?.classList.add("hidden");
    } catch (err) {
      console.warn("[advisor-bridge] markNotificationsAsRead error:", err);
    }
  };

  window.updateAdvisorPassword = async function () {
    const newPassEl = document.getElementById("adv-new-pass");
    const confirmPassEl = document.getElementById("adv-confirm-pass");
    const msgEl = document.getElementById("adv-pass-change-feedback");

    const newPassword = newPassEl?.value || "";
    const confirmPassword = confirmPassEl?.value || "";

    const showFeedback = (text, isError) => {
      if (!msgEl) return alert(text);
      msgEl.classList.remove("hidden");
      msgEl.className = isError
        ? "text-[11px] bg-rose-100 text-rose-800 p-2 rounded-xl text-center font-bold"
        : "text-[11px] bg-emerald-100 text-emerald-900 p-2 rounded-xl text-center font-bold";
      msgEl.innerText = text;
    };

    if (newPassword.length < 6) {
      return showFeedback("رمز عبور جدید باید حداقل ۶ کاراکتر باشد.", true);
    }
    if (newPassword !== confirmPassword) {
      return showFeedback("رمز جدید و تکرار آن یکسان نیستند.", true);
    }

    try {
      const res = await MetadarsAPI.changePassword(newPassword, confirmPassword);
      if (newPassEl) newPassEl.value = "";
      if (confirmPassEl) confirmPassEl.value = "";
      showFeedback(res?.detail || "رمز عبور مشاور با موفقیت تغییر یافت ✓", false);
    } catch (err) {
      showFeedback(err.message || "خطا در تغییر رمز عبور.", true);
    }
  };

  window.saveAdvisorProfileAlert = async function () {
    const fn = document.getElementById("adv-prof-firstname")?.value.trim() || "";
    const ln = document.getElementById("adv-prof-lastname")?.value.trim() || "";
    const fullName = `${fn} ${ln}`.trim();
    const major = document.getElementById("adv-prof-major")?.value.trim() || "";
    const uni = document.getElementById("adv-prof-uni")?.value.trim() || "";
    const nid = toLatinDigits(document.getElementById("adv-prof-nid")?.value.trim() || "");
    const specFa = document.getElementById("adv-prof-specialty")?.value || "تجربی";
    let alocom = document.getElementById("adv-prof-alocom")?.value.trim() || "";

    if (!fullName) return alert("لطفاً نام و نام خانوادگی مشاور را وارد کنید.");
    if (alocom && !/^https?:\/\//i.test(alocom)) {
      alocom = "https://" + alocom;
      const alEl = document.getElementById("adv-prof-alocom");
      if (alEl) alEl.value = alocom;
    }

    const FA_TO_SPEC = {
      "تجربی": "tajrobi",
      "انسانی": "ensani",
      "ریاضی": "riazi",
      "متقاضی کنکور فرهنگیان": "farhangian",
      "دوره متوسطه اول": "motavaseteh_1",
    };

    const btn = document.querySelector('button[onclick="saveAdvisorProfileAlert()"]');
    const origText = btn ? btn.innerText : "";
    if (btn) btn.disabled = true;

    try {
      const updated = await MetadarsAPI.updateMyProfile({
        full_name: fullName,
        specialty: FA_TO_SPEC[specFa] || "tajrobi",
        university_major: major,
        university_name: uni,
        national_id: nid,
        alocom_link: alocom,
      });
      if (typeof AuthStorage !== "undefined" && typeof AuthStorage.setUser === "function") {
        AuthStorage.setUser(updated);
      }
      safeRun("syncAdvisorProfile");
      if (btn) {
        btn.innerText = "تغییرات در سرور ذخیره شد ✓";
        setTimeout(() => {
          btn.innerText = origText;
          btn.disabled = false;
        }, 2500);
      }
    } catch (err) {
      if (btn) btn.disabled = false;
      alert(err.message || "خطا در ذخیره پروفایل مشاور.");
    }
  };

  window.selectCalendarDay = async function (mode, monthNum, dayNum) {
    if (mode !== "advisor") return;
    const stu = advisorStudents.find((s) => s.id === advisorSelectedStudentId) || advisorStudents[0];
    if (!stu) return;

    const todayParts = parseJalaliParts(window.getIranDateInfo(0).numericDate) || { year: 1405 };
    const jalaliDate = `${todayParts.year}/${String(monthNum).padStart(2, "0")}/${String(dayNum).padStart(2, "0")}`;

    stu.nextSessionMonth = monthNum;
    stu.nextSessionDay = dayNum;
    stu.nextSessionDateStr = jalaliToPrettyTitle(jalaliDate);
    document.getElementById("persian-calendar-popup-advisor")?.classList.add("hidden");
    safeRun("syncStudentSessionDisplay");
    safeRun("renderAdvisorViews");

    try {
      await MetadarsAPI.updateNextSession(stu.backendId, {
        next_session_date: jalaliDate,
        next_session_time: stu.nextSessionTime || "18:00",
      });
    } catch (err) {
      alert("خطا در ذخیره تاریخ جلسه: " + (err.message || err));
    }
  };

  window.selectTimeSlot = async function (mode, timeStr) {
    if (mode !== "advisor") return;
    const stu = advisorStudents.find((s) => s.id === advisorSelectedStudentId) || advisorStudents[0];
    if (!stu) return;

    stu.nextSessionTime = timeStr;
    document.getElementById("time-picker-popup-advisor")?.classList.add("hidden");
    safeRun("syncStudentSessionDisplay");
    safeRun("renderAdvisorViews");

    try {
      await MetadarsAPI.updateNextSession(stu.backendId, {
        next_session_time: timeStr,
      });
    } catch (err) {
      alert("خطا در ذخیره ساعت جلسه: " + (err.message || err));
    }
  };

  window.logoutUser = function () {
    window.logout();
  };

  const boot = () =>
    hydrateAdvisorDashboard().catch((err) => {
      console.error("[advisor-bridge] Failed to load advisor dashboard:", err);
      alert("خطا در بارگذاری پنل مشاور: " + err.message);
    });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();