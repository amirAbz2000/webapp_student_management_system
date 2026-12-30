// frontend/js/student-bridge.js
// Bridges pages/01-student.html to the live Django REST API via js/api.js

(function () {
  const PLAN_CODE_TO_UI = {
    metaplan: "meta_plan",
    metamentor: "meta_mentor",
    metaplus: "meta_plus",
  };

  const SPECIALTY_TO_FA = {
    tajrobi: "تجربی",
    ensani: "انسانی",
    riazi: "ریاضی",
    farhangian: "متقاضی کنکور فرهنگیان",
    motavaseteh_1: "دوره متوسطه اول",
  };

  const EXAM_TO_FA = {
    qalamchi: "قلم چی",
    gaj: "گاج",
    maz: "ماز",
    sanjesh: "سنجش",
    school: "امتحانات مدرسه",
    other: "سایر",
  };

  const PLAN_TYPE_TO_FA = {
    study: "کتاب درسی",
    test: "کتاب کمک درسی",
    review: "مرور",
    compensatory: "ویدیو آموزشی",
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

  function mapFaPlanTypeToApi(val) {
    const text = String(val || "");
    if (text.includes("کمک") || text.includes("تست")) return "test";
    if (text.includes("مرور")) return "review";
    if (text.includes("ویدیو") || text.includes("جبران")) return "compensatory";
    return "study";
  }

  function mapFaSpecialtyToApi(gradeVal, majorVal) {
    const g = parseInt(gradeVal, 10);
    if (!Number.isNaN(g) && g <= 9) return "motavaseteh_1";
    const m = String(majorVal || "");
    if (m.includes("تجربی")) return "tajrobi";
    if (m.includes("انسانی")) return "ensani";
    if (m.includes("ریاضی")) return "riazi";
    if (m.includes("فرهنگیان")) return "farhangian";
    return "tajrobi";
  }

  function mapFaExamToApi(examVal) {
    const e = String(examVal || "");
    if (e.includes("قلم")) return "qalamchi";
    if (e.includes("گاج")) return "gaj";
    if (e.includes("ماز")) return "maz";
    if (e.includes("سنجش")) return "sanjesh";
    if (e.includes("مدرسه")) return "school";
    return "other";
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
        console.warn(`[student-bridge] ${fnName} warning:`, err);
      }
    }
  }

  const defaultStudentTemplate =
    typeof advisorStudents !== "undefined" && advisorStudents.length > 0
      ? structuredClone(advisorStudents[0])
      : {};

  let liveStudentProfileId = null;

  async function hydratePlans() {
    const apiPlans = await MetadarsAPI.getPlans();
    if (!Array.isArray(apiPlans) || apiPlans.length === 0) return;

    const existingById = new Map(metadarsPlansCatalog.map((p) => [p.id, p]));
    const hydrated = apiPlans.map((plan) => {
      const uiId = PLAN_CODE_TO_UI[plan.code] || plan.code;
      const existing = existingById.get(uiId) || {};
      const descLines = (plan.description || "")
        .split(/\r?\n/)
        .map((line) => line.replace(/^[\s•\-*–—·]+/, "").trim())
        .filter(Boolean)
        .map((line) =>
          line
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;")
        );
      return {
        ...existing,
        id: uiId,
        backendCode: plan.code,
        title: plan.title,
        subtitle: existing.subtitle || "",
        hasSupport: plan.has_supporter,
        weeklyQuota: plan.weekly_call_quota,
        reportTracking: plan.has_supporter ? "توسط پشتیبان" : "توسط مشاور",
        features: descLines.length > 0 ? descLines : existing.features || [],
        durations: (plan.pricings || []).map((pr) => ({
          pricingId: pr.id,
          months: pr.duration_months,
          label: `${pr.duration_months.toLocaleString("fa-IR")} ماهه`,
          discountText: pr.discount_percent > 0 ? `${pr.discount_percent.toLocaleString("fa-IR")}٪ تخفیف` : "",
          price: pr.price_toman,
          oldPrice: pr.old_price_toman,
        })),
      };
    });

    metadarsPlansCatalog.splice(0, metadarsPlansCatalog.length, ...hydrated);
  }

  function mapTasksFromApi(apiTasks) {
    return (apiTasks || []).map((t) => {
      const rep = t.report;
      return {
        id: t.id,
        studentId: "s1",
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
    });
  }

  function mapTicketsFromApi(apiTickets, currentUserId) {
    return (apiTickets || []).map((tk) => {
      const msgs = tk.messages || [];
      const firstMsg = msgs[0];
      const replyMsg = [...msgs].reverse().find((m) => m.sender !== currentUserId);
      return {
        id: tk.id,
        senderRole: "دانش‌آموز",
        senderName: tk.sender_name || "",
        recipient: tk.channel_type === "student_to_supporter" ? "مدیر پشتیبانی" : "مشاور ارشد",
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

  const GRADE_TO_VAL = {
    "دوازدهم": "12",
    "یازدهم": "11",
    "دهم": "10",
    "نهم": "9",
    "هشتم": "8",
    "هفتم": "7",
    "12": "12",
    "11": "11",
    "10": "10",
    "9": "9",
    "8": "8",
    "7": "7",
  };

  function fillProfileInputs(user, profile) {
    const { firstName, lastName } = splitFullName(profile?.full_name || user.full_name);
    const setVal = (id, val) => {
      const el = document.getElementById(id);
      if (el && val !== undefined && val !== null && val !== "") el.value = val;
    };
    const setText = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.value = val !== undefined && val !== null ? String(val) : "";
    };
    setText("prof-student-firstname", firstName || "");
    setText("prof-student-lastname", lastName || "");
    setText("prof-student-phone", user?.phone || "");
    setText("prof-student-nid", profile?.national_id ? toFaDigits(profile.national_id) : "");
    setText("prof-parent-phone", profile?.parent_phone ? toFaDigits(profile.parent_phone) : "");
    if (profile?.grade) {
      const gVal = GRADE_TO_VAL[String(profile.grade).trim()] || profile.grade;
      setVal("prof-grade", gVal);
    }
    if (profile?.exam_type) setVal("prof-exam-select", EXAM_TO_FA[profile.exam_type] || profile.exam_type);
    if (profile?.specialty) setVal("prof-major", SPECIALTY_TO_FA[profile.specialty] || profile.specialty);
  }

  async function hydrateStudentDashboard() {
    const user = await requireRole("student");
    if (!user) return;

    currentActiveRole = "student";
    isStudentAuthenticated = true;
    currentLoggedInStudentId = "s1";
    selectedPlanDayOffset = typeof getActiveReportDayOffset === "function" ? getActiveReportDayOffset() : 0;

    const [profiles, subData] = await Promise.all([
      MetadarsAPI.listStudents(),
      MetadarsAPI.getMySubscription(),
      hydratePlans(),
    ]);

    const profile = Array.isArray(profiles) && profiles.length > 0 ? profiles[0] : null;
    liveStudentProfileId = profile ? profile.id : null;

    isStudentProfileCompleted = Boolean(profile && profile.is_profile_complete);
    hasActiveStudentSubscription = Boolean(subData && subData.active);
    isPlanExpired = !hasActiveStudentSubscription;

    const sub = subData?.subscription || null;
    const { firstName, lastName } = splitFullName(profile?.full_name || user.full_name);
    const uiPlanId = sub ? PLAN_CODE_TO_UI[sub.plan_code] || "meta_plus" : "meta_plan";
    const matchedPlan = metadarsPlansCatalog.find((p) => p.id === uiPlanId);

    let remainingDays = 0;
    if (sub?.expires_at) {
      remainingDays = Math.max(0, Math.ceil((new Date(sub.expires_at).getTime() - Date.now()) / 86400000));
    }

    const hydratedStudent = {
      ...defaultStudentTemplate,
      id: "s1",
      name: profile?.full_name || user.full_name || user.phone,
      firstName,
      lastName,
      phone: user.phone,
      grade: profile?.grade || "",
      specialty: SPECIALTY_TO_FA[profile?.specialty] || "تجربی",
      examType: EXAM_TO_FA[profile?.exam_type] || "قلم چی",
      planId: uiPlanId,
      planName: sub?.plan_title ? `طرح ${sub.plan_title}` : "فاقد طرح",
      durationMonths: sub?.duration_months || 0,
      remainingDays,
      expiresAt: sub?.expires_at || null,
      weeklyQuota: matchedPlan?.weeklyQuota || 0,
      advisorName: profile?.advisor_name || "بدون مشاور",
      advisorPhone: defaultStudentTemplate.advisorPhone || "",
      supporterName: profile?.supporter_name || "بدون پشتیبان",
      nextSessionDateStr: profile?.next_session_date || "تعیین نشده",
      nextSessionTime: profile?.next_session_time || defaultStudentTemplate.nextSessionTime || "18:00",
      sessionLogs: [],
      weeklyCalls: [],
    };

    advisorStudents = [hydratedStudent];
    advisorFeedbacks = [];
    if (typeof syncStudentSessionDisplay === "function") syncStudentSessionDisplay();
    fillProfileInputs(user, profile);

    document.querySelectorAll(".advisor-name-display").forEach((el) => {
      el.innerText = hydratedStudent.advisorName;
    });
    document.querySelectorAll(".supporter-name-display").forEach((el) => {
      el.innerText = hydratedStudent.supporterName;
    });

    if (liveStudentProfileId && hasActiveStudentSubscription) {
      const [tasksRes, progressRes, callsRes, ticketsRes, notifsRes, feedbacksRes] = await Promise.allSettled([
        MetadarsAPI.getTasks(liveStudentProfileId),
        MetadarsAPI.getStudentProgress(liveStudentProfileId),
        MetadarsAPI.getStudentCalls(liveStudentProfileId),
        MetadarsAPI.listTickets(),
        MetadarsAPI.listNotifications(),
        MetadarsAPI.getFeedbacks(liveStudentProfileId),
      ]);

      studyTasks = tasksRes.status === "fulfilled" ? mapTasksFromApi(tasksRes.value) : [];

      if (progressRes.status === "fulfilled" && Array.isArray(progressRes.value.taraaz_history)) {
        taraazHistory = progressRes.value.taraaz_history.map((item, idx) => ({
          id: idx + 1,
          date: item.exam_date,
          score: item.score,
          title: item.exam_title,
        }));
      } else {
        taraazHistory = [];
      }

      if (callsRes.status === "fulfilled" && Array.isArray(callsRes.value.calls)) {
        hydratedStudent.weeklyCalls = [...callsRes.value.calls].reverse().map((c) => ({
          id: c.id,
          dateStr: toFaDigits(c.call_date),
          timeStr: "",
          duration: c.duration_minutes,
          mood: "",
          secret: "",
        }));
      }

      studentTickets =
        ticketsRes.status === "fulfilled" ? mapTicketsFromApi(ticketsRes.value, user.id) : [];

      if (notifsRes.status === "fulfilled") {
        renderLiveNotifications(notifsRes.value);
      }

      const mappedFeedbacks =
        feedbacksRes.status === "fulfilled" && Array.isArray(feedbacksRes.value)
          ? feedbacksRes.value.map((f) => ({
              studentId: "s1",
              dayOffset: jalaliToDayOffset(f.target_date),
              author: f.advisor_name || hydratedStudent.advisorName,
              time: toFaDigits(f.target_date),
              text: f.feedback_note,
            }))
          : [];
      advisorFeedbacks.splice(0, advisorFeedbacks.length, ...mappedFeedbacks);
      console.log("[student-bridge] loaded feedbacks:", mappedFeedbacks);
    } else {
      renderLiveNotifications([]);
      studyTasks = [];
      taraazHistory = [];
      studentTickets = [];
    }

    safeRun("updateIranLiveClock");
    safeRun("updateAuthView");
    if (typeof window.switchStudentTab === "function") {
      window.switchStudentTab(
        !isStudentProfileCompleted || !hasActiveStudentSubscription ? "profile" : "plan"
      );
    }
    safeRun("syncStudentNameFields");
    if (profile?.advisor_alocom_link) {
      const alEl = document.getElementById("student-alocom-link");
      if (alEl) alEl.href = profile.advisor_alocom_link;
    }
    safeRun("syncStudentSessionDisplay");
    safeRun("renderSubscriptionPlanCards");
    safeRun("updateStudentLockAndOnboardingUI");
    safeRun("renderTasks");
    safeRun("renderStudentTickets");
    safeRun("renderTaraazSparkline");
    safeRun("renderCommentsCallsAndExams");
  }

  window.saveStudentProfileInfo = async function () {
    const fn = document.getElementById("prof-student-firstname")?.value.trim() || "";
    const ln = document.getElementById("prof-student-lastname")?.value.trim() || "";
    const nid = document.getElementById("prof-student-nid")?.value.trim() || "";
    const parentPhone = document.getElementById("prof-parent-phone")?.value.trim() || "";
    const gradeVal = document.getElementById("prof-grade")?.value || "12";
    const majorVal = document.getElementById("prof-major")?.value || "تجربی";
    const examVal = document.getElementById("prof-exam-select")?.value || "قلم چی";
    const msg = document.getElementById("student-prof-save-msg");

    if (!fn || !ln || !nid || !parentPhone) {
      if (msg) {
        msg.classList.remove("hidden");
        msg.className = "text-[11px] bg-rose-100 text-rose-800 p-2.5 rounded-xl text-center font-black";
        msg.innerText = "لطفاً تمامی فیلدهای ستاره‌دار (نام، نام خانوادگی، کد ملی و شماره والدین) را کامل وارد کنید.";
      }
      return;
    }

    const gradeNames = { "12": "دوازدهم", "11": "یازدهم", "10": "دهم", "9": "نهم", "8": "هشتم", "7": "هفتم" };
    try {
      const updated = await MetadarsAPI.completeProfile({
        full_name: `${fn} ${ln}`,
        national_id: toLatinDigits(nid),
        parent_phone: toLatinDigits(parentPhone),
        grade: gradeNames[gradeVal] || gradeVal,
        specialty: mapFaSpecialtyToApi(gradeVal, majorVal),
        exam_type: mapFaExamToApi(examVal),
      });

      liveStudentProfileId = updated.id;
      isStudentProfileCompleted = true;

      if (msg) {
        msg.classList.remove("hidden");
        msg.className = "text-[11px] bg-emerald-100 text-emerald-900 p-2.5 rounded-xl text-center font-black";
        msg.innerText = "اطلاعات پرونده تحصیلی شما در سرور ذخیره شد ✓";
      }
      await hydrateStudentDashboard();
      if (!hasActiveStudentSubscription) {
        setTimeout(() => safeRun("openStudentPlansPage"), 800);
      }
    } catch (err) {
      if (msg) {
        msg.classList.remove("hidden");
        msg.className = "text-[11px] bg-rose-100 text-rose-800 p-2.5 rounded-xl text-center font-black";
        msg.innerText = err.message;
      } else {
        alert(err.message);
      }
    }
  };

  window.confirmZibalPaymentSuccess = async function () {
    if (!pendingZibalCheckout?.durObj?.pricingId) {
      alert("لطفاً ابتدا یک طرح معتبر انتخاب کنید.");
      return;
    }
    try {
      const res = await MetadarsAPI.checkout(pendingZibalCheckout.durObj.pricingId);
      if (res.payment_url) {
        window.location.href = res.payment_url;
      }
    } catch (err) {
      alert(err.message);
    }
  };

  window.saveStudentReport = async function () {
    if (typeof validateModalTestCounts === "function" && !validateModalTestCounts()) {
      return;
    }
    const task = studyTasks.find((item) => item.id === activeTaskId);
    if (!task) return;

    const totalTests = parseInt(document.getElementById("rep-total-test")?.value, 10) || 0;
    const payload = {
      actual_type: mapFaPlanTypeToApi(document.getElementById("rep-type")?.value),
      actual_minutes: parseInt(document.getElementById("rep-time")?.value, 10) || 0,
      total_tests: totalTests,
      correct_tests: totalTests > 0 ? parseInt(document.getElementById("rep-correct")?.value, 10) || 0 : 0,
      wrong_tests: totalTests > 0 ? parseInt(document.getElementById("rep-wrong")?.value, 10) || 0 : 0,
      description: document.getElementById("rep-desc")?.value || "",
    };

    try {
      const saved = await MetadarsAPI.submitReport(task.id, payload);
      task.reported = true;
      task.actualType = PLAN_TYPE_TO_FA[saved.actual_type] || payload.actual_type;
      task.actualTime = saved.actual_minutes;
      task.totalTests = saved.total_tests;
      task.correctTests = saved.correct_tests;
      task.wrongTests = saved.wrong_tests;
      task.desc = saved.description;

      if (typeof closeModal === "function") closeModal("report-modal");
      safeRun("renderTasks");
    } catch (err) {
      alert(err.message);
    }
  };

  window.submitStudentTicket = async function () {
    const recipientVal = document.getElementById("student-ticket-recipient")?.value || "";
    const priorityVal = document.getElementById("student-ticket-priority")?.value || "عادی";
    const body = document.getElementById("student-ticket-body")?.value.trim() || "";
    if (!body) return;

    const channelType = recipientVal.includes("پشتیبان")
      ? "student_to_supporter"
      : "student_to_advisor";

    try {
      await MetadarsAPI.createTicket({
        channel_type: channelType,
        subject: body.slice(0, 60),
        body,
        priority: mapFaPriorityToApi(priorityVal),
      });
      document.getElementById("student-ticket-body").value = "";
      const user = AuthStorage.getUser();
      const freshTickets = await MetadarsAPI.listTickets();
      studentTickets = mapTicketsFromApi(freshTickets, user?.id);
      safeRun("renderStudentTickets");
    } catch (err) {
      alert(err.message);
    }
  };

  window.markNotificationsAsRead = async function () {
    try {
      await MetadarsAPI.markAllNotificationsRead();
      document.getElementById("notif-badge")?.classList.add("hidden");
      document.getElementById("notif-dropdown")?.classList.add("hidden");
    } catch (err) {
      console.warn("[student-bridge] markNotificationsAsRead error:", err);
    }
  };

  window.logoutUser = function () {
    window.logout();
  };
window.updateStudentPassword = async function () {
    const newPassEl = document.getElementById("prof-new-pass");
    const confirmPassEl = document.getElementById("prof-confirm-pass");
    const feedbackEl = document.getElementById("pass-change-feedback");

    const newPassword = newPassEl?.value || "";
    const confirmPassword = confirmPassEl?.value || "";

    const showFeedback = (text, isError) => {
      if (!feedbackEl) {
        alert(text);
        return;
      }
      feedbackEl.classList.remove("hidden");
      feedbackEl.className = isError
        ? "text-[11px] bg-rose-100 text-rose-800 p-2 rounded-xl text-center font-bold"
        : "text-[11px] bg-emerald-100 text-emerald-900 p-2 rounded-xl text-center font-bold";
      feedbackEl.innerText = text;
    };

    if (!newPassword || newPassword.length < 6) {
      return showFeedback("رمز عبور جدید باید حداقل ۶ کاراکتر باشد.", true);
    }
    if (newPassword !== confirmPassword) {
      return showFeedback("رمز جدید و تکرار آن یکسان نیستند.", true);
    }

    try {
      const res = await MetadarsAPI.changePassword(newPassword, confirmPassword);
      if (newPassEl) newPassEl.value = "";
      if (confirmPassEl) confirmPassEl.value = "";
      showFeedback(res?.detail || "رمز عبور با موفقیت تغییر یافت ✓", false);
    } catch (err) {
      showFeedback(err.message || "خطا در تغییر رمز عبور.", true);
    }
  };
  const boot = () =>
    hydrateStudentDashboard().catch((err) => {
      console.error("[student-bridge] Failed to load student dashboard:", err);
      alert("خطا در بارگذاری اطلاعات پنل دانش‌آموز: " + err.message);
    });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();

(function handleZibalPaymentBanner() {
  const show = () => {
    const params = new URLSearchParams(window.location.search);
    const status = params.get("payment");
    if (!status) return;

    const ref = params.get("ref") || "";
    const msg = params.get("msg") || "";
    const isSuccess = status === "success";

    const banner = document.createElement("div");
    banner.id = "zibal-payment-banner";
    banner.setAttribute("dir", "rtl");
    banner.className = isSuccess
      ? "fixed top-4 left-4 right-4 max-w-md mx-auto z-[9999] bg-emerald-600 text-white p-4 rounded-2xl shadow-2xl text-xs font-bold flex items-center justify-between gap-3"
      : "fixed top-4 left-4 right-4 max-w-md mx-auto z-[9999] bg-rose-600 text-white p-4 rounded-2xl shadow-2xl text-xs font-bold flex items-center justify-between gap-3";

    const textEl = document.createElement("div");
    textEl.innerText = isSuccess
      ? `پرداخت با موفقیت انجام شد و اشتراک شما فعال گردید ✓${ref ? ` (کد پیگیری: ${ref})` : ""}`
      : `پرداخت ناموفق بود: ${msg || "تراکنش تکمیل نشد."}`;

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "shrink-0 bg-white/20 hover:bg-white/30 px-2.5 py-1 rounded-lg font-black";
    closeBtn.innerText = "بستن";
    closeBtn.onclick = () => banner.remove();

    banner.appendChild(textEl);
    banner.appendChild(closeBtn);
    document.body.appendChild(banner);

    params.delete("payment");
    params.delete("ref");
    params.delete("already");
    params.delete("msg");
    const newQs = params.toString();
    const cleanUrl = window.location.pathname + (newQs ? `?${newQs}` : "") + window.location.hash;
    window.history.replaceState({}, "", cleanUrl);

    setTimeout(() => banner.remove(), 10000);
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", show);
  } else {
    show();
  }
})();
