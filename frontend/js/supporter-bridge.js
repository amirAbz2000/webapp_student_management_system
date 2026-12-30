// frontend/js/supporter-bridge.js
// Bridges pages/03-supporter.html to the live Django REST API via js/api.js

(function () {
  const SPECIALTY_TO_FA = {
    tajrobi: "تجربی",
    ensani: "انسانی",
    riazi: "ریاضی",
    farhangian: "متقاضی کنکور فرهنگیان",
    motavaseteh_1: "دوره متوسطه اول",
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

  function mapFaMoodToApi(val) {
    const t = String(val || "");
    if (t.includes("افت") || t.includes("قرمز")) return "red";
    if (t.includes("پیگیری") || t.includes("زرد")) return "yellow";
    return "green";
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
      year: y,
      month: m,
      day: d,
      fullTitle: `${weekday} ${toFaDigits(dPad)} ${mName} ${toFaDigits(y)}`,
      numericDate: `${toFaDigits(y)}/${toFaDigits(mPad)}/${toFaDigits(dPad)}`,
      latinDate: `${y}/${mPad}/${dPad}`,
      shortLabel: `${weekday} ${toFaDigits(dPad)} ${mName}`,
    };
  };

  function safeRun(fnName) {
    if (typeof window[fnName] === "function") {
      try {
        window[fnName]();
      } catch (err) {
        console.warn(`[supporter-bridge] ${fnName} warning:`, err);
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

  function mapCallTasksFromApi(apiTasks, todayMonth) {
    return (apiTasks || []).map((t) => ({
      id: t.id,
      monthNum: todayMonth,
      mode: "individual",
      studentName: t.student_name || "دانش‌آموز متادرس",
      grade: "",
      phone: t.target_phone,
      fileName: "",
      fileCount: 1,
      topic: t.batch_title || "تماس اطلاع‌رسانی",
      details: t.outcome_note || "ثبت‌شده توسط مدیر پشتیبانی",
      suggestedMinutes: t.suggested_minutes || 5,
      suggestedPrice: t.suggested_price_toman || 0,
      status: t.status, // open | mine | done
      claimedBy: t.supporter_name || "",
      actualMinutes: t.actual_minutes || t.suggested_minutes || 5,
      callOutcome: t.outcome_note || "",
    }));
  }

  function mapTicketsFromApi(apiTickets, currentUserId) {
    return (apiTickets || []).map((tk) => {
      const msgs = tk.messages || [];
      const firstMsg = msgs[0];
      const replyMsg = [...msgs].reverse().find((m) => m.sender !== currentUserId);
      return {
        id: tk.id,
        senderRole: "پشتیبان",
        senderName: tk.sender_name || "",
        recipient: tk.recipient_name || "مدیر پشتیبانی",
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

  function renderSupporterAdvisorsContactCard() {
    const box = document.getElementById("supporter-advisors-contact-card");
    if (!box) return;

    const map = new Map();
    (advisorStudents || []).forEach((st) => {
      if (!st.advisorName || st.advisorName === "بدون مشاور") return;
      const key = `${st.advisorName}|${st.advisorPhone || ""}`;
      if (!map.has(key)) {
        map.set(key, {
          name: st.advisorName,
          phone: st.advisorPhone || "",
          students: [],
        });
      }
      map.get(key).students.push(st.name);
    });

    const advisors = Array.from(map.values());
    if (advisors.length === 0) {
      box.innerHTML = `
        <div class="flex items-center justify-between">
          <h4 class="font-black text-sm text-meta-navy">اطلاعات تماس مشاوران</h4>
          <span class="text-[10px] text-meta-deep">هماهنگی مستقیم</span>
        </div>
        <div class="p-3 rounded-2xl bg-meta-sky/5 text-center text-meta-deep">
          هنوز مشاوری برای دانش‌آموزان شما ثبت نشده است.
        </div>
      `;
      return;
    }

    box.innerHTML = `
      <div class="flex items-center justify-between border-b border-meta-sky/15 pb-2">
        <h4 class="font-black text-sm text-meta-navy">شماره تماس مشاوران دانش‌آموزان شما</h4>
        <span class="text-[10px] bg-meta-sky/15 text-meta-royal px-2.5 py-0.5 rounded-full font-black">ارتباط مستقیم</span>
      </div>
      <div class="space-y-2">
        ${advisors
          .map(
            (adv) => `
              <div class="p-3 rounded-2xl bg-meta-sky/5 border border-meta-sky/20 flex items-center justify-between gap-2">
                <div>
                  <div class="font-black text-meta-navy">${adv.name}</div>
                  <div class="text-[10px] text-meta-deep mt-0.5">دانش‌آموزان مشترک: ${adv.students.join("، ")}</div>
                </div>
                ${
                  adv.phone
                    ? `<div class="flex items-center gap-1.5 shrink-0">
                        <a href="tel:${adv.phone}" dir="ltr" class="bg-meta-royal hover:bg-meta-deep text-white font-black text-[11px] px-3 py-1.5 rounded-xl transition">
                          ${toFaDigits(adv.phone)}
                        </a>
                        <button type="button" onclick="navigator.clipboard?.writeText('${adv.phone}'); this.innerText='کپی شد ✓'; setTimeout(()=>this.innerText='کپی', 1500)" class="bg-white border border-meta-sky/30 text-meta-navy font-bold text-[10px] px-2.5 py-1.5 rounded-xl hover:bg-meta-sky/10 transition">
                          کپی
                        </button>
                      </div>`
                    : `<span class="text-[10px] text-meta-deep">شماره ثبت نشده</span>`
                }
              </div>
            `
          )
          .join("")}
      </div>
    `;
  }

  async function hydrateStudentCalls(studentObj, force = false) {
    if (!studentObj || (studentObj._callsLoaded && !force)) return;
    try {
      const data = await MetadarsAPI.getStudentCalls(studentObj.backendId);
      studentObj._callsLoaded = true;
      if (data?.quota?.weekly_quota) {
        studentObj.weeklyQuota = data.quota.weekly_quota;
        studentObj.planName =
          data.quota.weekly_quota >= 4 ? "طرح متاپلاس" : "طرح متامنتور";
      }
      if (Array.isArray(data?.calls)) {
        studentObj.weeklyCalls = [...data.calls].reverse().map((c) => ({
          id: c.id,
          dateStr: toFaDigits(c.call_date),
          timeStr: "",
          duration: c.duration_minutes,
          mood: MOOD_TO_FA[c.mood] || c.mood,
          secret: c.private_note || "بدون یادداشت",
        }));
      }
    } catch (err) {
      console.warn(`[supporter-bridge] calls fetch failed for student ${studentObj.backendId}:`, err);
    }
  }

  async function hydrateSupporterDashboard() {
    const user = await requireRole("supporter");
    if (!user) return;

    currentActiveRole = "supporter";
    isSupporterAuthenticated = true;

    const today = window.getIranDateInfo(0);
    if (typeof calendarState !== "undefined" && calendarState.supporter) {
      calendarState.supporter.month = today.month;
      calendarState.supporter.selectedMonth = today.month;
      calendarState.supporter.selectedDay = today.day;
      calendarState.supporter.selectedDateStr = today.fullTitle;
      const dateTextEl = document.getElementById("supporter-selected-date-text");
      if (dateTextEl) dateTextEl.innerText = today.fullTitle;
    }

    const { firstName, lastName } = splitFullName(user.full_name);
    const setVal = (id, val) => {
      const el = document.getElementById(id);
      if (el && val) el.value = val;
    };
    const setValExact = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.value = val !== undefined && val !== null ? String(val) : "";
    };
    setValExact("sup-prof-firstname", firstName);
    setValExact("sup-prof-lastname", lastName);
    setValExact("sup-prof-phone", user.phone);
    setValExact("sup-prof-major", user.university_major);
    setValExact("sup-prof-uni", user.university_name);
    setValExact("sup-prof-nid", user.national_id);
    if (user.specialty) setVal("sup-prof-specialty", SPECIALTY_TO_FA[user.specialty] || "تجربی");

    document.querySelectorAll(".supporter-name-display").forEach((el) => {
      el.innerText = user.full_name || user.phone;
    });

    const [studentsRes, tasksRes, ticketsRes, notifsRes] = await Promise.allSettled([
      MetadarsAPI.listStudents(),
      MetadarsAPI.listCallTasks(),
      MetadarsAPI.listTickets(),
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
      specialty: SPECIALTY_TO_FA[s.specialty] || "تجربی",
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
      advisorName: s.advisor_name || "بدون مشاور",
      advisorPhone: s.advisor_phone || "",
      supporterName: user.full_name || user.phone,
      nextSessionDateStr: s.next_session_date ? toFaDigits(s.next_session_date) : "تعیین نشده",
      nextSessionTime: "18:00",
      sessionLogs: [],
      weeklyCalls: [],
    }));

    if (advisorStudents.length > 0) {
      await hydrateStudentCalls(advisorStudents[0]);
    }

    const stuSelect = document.getElementById("supporter-student-select");
    if (stuSelect) {
      stuSelect.innerHTML =
        advisorStudents.length > 0
          ? advisorStudents
              .map((s) => `<option value="${s.id}">${s.name} (${s.grade} - ${s.planName})</option>`)
              .join("")
          : `<option value="">هنوز دانش‌آموزی به شما تخصیص نیافته است</option>`;
    }

    if (advisorStudents.length > 0) {
      supporterSelectedStudentId = advisorStudents[0].id;
    } else {
      supporterSelectedStudentId = "";
    }

    supporterAnnouncements =
      tasksRes.status === "fulfilled" ? mapCallTasksFromApi(tasksRes.value, today.month) : [];

    supporterTickets =
      ticketsRes.status === "fulfilled" ? mapTicketsFromApi(ticketsRes.value, user.id) : [];

    if (notifsRes.status === "fulfilled") {
      renderLiveNotifications(notifsRes.value);
    }

    renderSupporterAdvisorsContactCard();
    safeRun("updateIranLiveClock");
    safeRun("syncSupporterProfile");
    safeRun("updateAuthView");

    // باز کردن خودکار پنل پشتیبان و منوی پایین آن
    if (typeof window.switchRole === "function") window.switchRole("supporter");
    document.getElementById("app-authenticated-wrapper")?.classList.remove("hidden");
    document.getElementById("view-supporter")?.classList.remove("hidden");
    document.getElementById("supporter-bottom-nav")?.classList.remove("hidden");

    if (typeof window.switchSupporterTab === "function") {
      window.switchSupporterTab("support");
    }
    renderSupporterAdvisorsContactCard();
    if (advisorStudents.length === 0) {
      safeRun("renderSupporterViews");
      safeRun("renderSupporterAnnouncements");
      safeRun("renderSupporterTickets");
    }
  }

  const origChangeStudent = window.changeSupporterSelectedStudent;
  window.changeSupporterSelectedStudent = async function (studentId) {
    if (typeof origChangeStudent === "function") origChangeStudent(studentId);
    const stu = advisorStudents.find((s) => s.id === studentId);
    if (stu && !stu._callsLoaded) {
      await hydrateStudentCalls(stu);
      safeRun("renderSupporterViews");
    }
  };

  // ۱. ثبت تماس جدید -> POST /api/v1/support/students/<id>/calls/
  window.submitSupporterChecklistCall = async function () {
    const stu = advisorStudents.find((s) => s.id === supporterSelectedStudentId);
    if (!stu) return alert("ابتدا یک دانش‌آموز انتخاب کنید.");

    const duration = Math.max(
      1,
      parseInt(document.getElementById("supporter-call-duration")?.value, 10) || 15
    );
    const moodFa = document.getElementById("call-mood")?.value || "عالی و باانگیزه";
    const note = document.getElementById("call-secret-note")?.value.trim() || "";

    const today = window.getIranDateInfo(0);
    const m = calendarState?.supporter?.selectedMonth || today.month;
    const d = calendarState?.supporter?.selectedDay || today.day;
    const callDateJalali = `${today.year}/${String(m).padStart(2, "0")}/${String(d).padStart(2, "0")}`;

    try {
      await MetadarsAPI.logCall(stu.backendId, {
        call_date: callDateJalali,
        duration_minutes: duration,
        mood: mapFaMoodToApi(moodFa),
        private_note: note,
      });

      document.getElementById("call-secret-note").value = "";
      if (window.supporterChecklistWeekMap) {
        delete window.supporterChecklistWeekMap[stu.id];
      }
      await hydrateStudentCalls(stu, true);
      safeRun("renderSupporterViews");
    } catch (err) {
      alert(err.message);
    }
  };

  window.deleteSupporterCall = function () {
    alert("برای حفظ سوابق پشتیبانی، حذف تماس ثبت‌شده در سرور مجاز نیست.");
  };

  // ۲. رزرو تسک اطلاع‌رسانی -> POST /api/v1/announcements/tasks/<id>/claim/
  window.claimAnnouncementTask = async function (taskId) {
    try {
      const updated = await MetadarsAPI.claimCallTask(taskId);
      const item = supporterAnnouncements.find((a) => a.id === taskId);
      if (item) {
        item.status = updated.status;
        item.claimedBy = updated.supporter_name || "";
      }
      safeRun("renderSupporterAnnouncements");
    } catch (err) {
      alert(err.message);
    }
  };

  window.unclaimAnnouncementTask = function () {
    alert("آزادسازی تسک رزروشده در سرور پشتیبانی نمی‌شود؛ لطفاً تماس را تکمیل کنید.");
  };

  // ۳. تکمیل تسک اطلاع‌رسانی -> POST /api/v1/announcements/tasks/<id>/complete/
  window.completeAnnouncementTask = async function (taskId) {
    const item = supporterAnnouncements.find((a) => a.id === taskId);
    if (!item) return;

    const minsInput = document.getElementById(`ann-actual-mins-${taskId}`);
    const outcomeSelect = document.getElementById(`ann-outcome-${taskId}`);
    const actualMinutes = Math.max(
      1,
      parseInt(minsInput?.value, 10) || item.suggestedMinutes || 5
    );
    const outcomeNote = outcomeSelect?.value || "انجام شد";

    try {
      const updated = await MetadarsAPI.completeCallTask(taskId, {
        actual_minutes: actualMinutes,
        outcome_note: outcomeNote,
      });
      item.status = updated.status;
      item.actualMinutes = updated.actual_minutes;
      item.callOutcome = updated.outcome_note;
      safeRun("renderSupporterAnnouncements");
    } catch (err) {
      alert(err.message);
    }
  };

  // ۴. ارسال تیکت به مدیر پشتیبانی -> POST /api/v1/tickets/
  window.submitSupporterTicket = async function () {
    const priorityVal = document.getElementById("supporter-ticket-priority")?.value || "عادی";
    const bodyEl = document.getElementById("supporter-ticket-body");
    const body = bodyEl?.value.trim() || "";
    if (!body) return;

    try {
      await MetadarsAPI.createTicket({
        channel_type: "supporter_to_manager",
        subject: body.slice(0, 60),
        body,
        priority: mapFaPriorityToApi(priorityVal),
      });
      bodyEl.value = "";
      const user = AuthStorage.getUser();
      const freshTickets = await MetadarsAPI.listTickets();
      supporterTickets = mapTicketsFromApi(freshTickets, user?.id);
      safeRun("renderSupporterTickets");
    } catch (err) {
      alert(err.message);
    }
  };

  // ۵. اعلانات و خروج
  window.markNotificationsAsRead = async function () {
    try {
      await MetadarsAPI.markAllNotificationsRead();
      document.getElementById("notif-badge")?.classList.add("hidden");
      document.getElementById("notif-dropdown")?.classList.add("hidden");
    } catch (err) {
      console.warn("[supporter-bridge] markNotificationsAsRead error:", err);
    }
  };

  window.logoutUser = function () {
    window.logout();
  };

  const boot = () =>
    hydrateSupporterDashboard().catch((err) => {
      console.error("[supporter-bridge] Failed to load supporter dashboard:", err);
      alert("خطا در بارگذاری پنل پشتیبان: " + err.message);
    });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();