// frontend/js/support-manager-bridge.js
// Bridges pages/05-support-manager.html to the live Django REST API via js/api.js

(function () {
  const SPECIALTY_TO_FA = {
    tajrobi: "تجربی",
    ensani: "انسانی",
    riazi: "ریاضی",
    farhangian: "متقاضی کنکور فرهنگیان",
    motavaseteh_1: "دوره متوسطه اول",
  };

  const FA_TO_SPECIALTY = {
    "تجربی": "tajrobi",
    "انسانی": "ensani",
    "ریاضی": "riazi",
    "متقاضی کنکور فرهنگیان": "farhangian",
    "دوره متوسطه اول": "motavaseteh_1",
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

  let currentManagerUser = null;

  function toFaDigits(str) {
    return String(str ?? "").replace(/\d/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[d]);
  }

  function toLatinDigits(str) {
    return String(str ?? "")
      .replace(/[۰-۹]/g, (d) => "۰۱۲۳۴۵۶۷۸۹".indexOf(d))
      .replace(/[٠-٩]/g, (d) => "٠١٢٣٤٥٦٧٨٩".indexOf(d));
  }

  function splitFullName(fullName) {
    const parts = String(fullName || "").trim().split(/\s+/);
    return {
      firstName: parts[0] || "",
      lastName: parts.slice(1).join(" ") || "",
    };
  }

  function getJalaliParts(dateInput) {
    const dt = dateInput ? new Date(dateInput) : new Date();
    const parts = new Intl.DateTimeFormat("en-US-u-ca-persian", {
      timeZone: "Asia/Tehran",
      year: "numeric",
      month: "numeric",
      day: "numeric",
      weekday: "long",
    }).formatToParts(dt);
    const map = Object.fromEntries(parts.map((p) => [p.type, p.value]));
    return {
      year: parseInt(map.year, 10),
      month: parseInt(map.month, 10),
      day: parseInt(map.day, 10),
      weekday: WEEKDAY_FA[map.weekday] || "",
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

  function formatIsoToFaTime(isoStr) {
    if (!isoStr) return "";
    try {
      return new Intl.DateTimeFormat("fa-IR", {
        hour: "2-digit",
        minute: "2-digit",
        timeZone: "Asia/Tehran",
      }).format(new Date(isoStr));
    } catch {
      return "";
    }
  }

  window.getIranDateInfo = function (offsetDays = 0) {
    const target = new Date(Date.now() + offsetDays * 86400000);
    const j = getJalaliParts(target);
    const dPad = String(j.day).padStart(2, "0");
    const mPad = String(j.month).padStart(2, "0");
    const mName = MONTH_NAMES[j.month] || "";
    return {
      year: j.year,
      month: j.month,
      day: j.day,
      fullTitle: `${j.weekday} ${toFaDigits(dPad)} ${mName} ${toFaDigits(j.year)}`,
      numericDate: `${toFaDigits(j.year)}/${toFaDigits(mPad)}/${toFaDigits(dPad)}`,
      latinDate: `${j.year}/${mPad}/${dPad}`,
      shortLabel: `${j.weekday} ${toFaDigits(dPad)} ${mName}`,
    };
  };

  function safeRun(fnName) {
    if (typeof window[fnName] === "function") {
      try {
        window[fnName]();
      } catch (err) {
        console.warn(`[support-manager-bridge] ${fnName} warning:`, err);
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

  function mapSupportersFromApi(staffList) {
    return (staffList || []).map((u) => {
      const { firstName, lastName } = splitFullName(u.full_name || u.phone);
      return {
        id: String(u.id),
        backendId: u.id,
        firstName: firstName || u.phone,
        lastName,
        major: u.university_major || "پشتیبان آموزشی",
        university: u.university_name || "مجموعه متادرس",
        phone: u.phone,
        nid: u.national_id || "",
        specialty: SPECIALTY_TO_FA[u.specialty] || "تجربی",
      };
    });
  }

  function mapCallTasksFromApi(apiTasks, fallbackMonth) {
    return (apiTasks || []).map((t) => {
      const refDate = t.completed_at || t.claimed_at;
      const j = refDate ? getJalaliParts(refDate) : { month: fallbackMonth };
      return {
        id: t.id,
        monthNum: j.month || fallbackMonth,
        mode: "individual",
        studentName: t.student_name || "دانش‌آموز متادرس",
        grade: "",
        phone: t.target_phone,
        fileName: "",
        fileCount: 1,
        topic: t.batch_title || "تماس اطلاع‌رسانی",
        details: t.outcome_note || "",
        suggestedMinutes: t.suggested_minutes || 5,
        suggestedPrice: t.suggested_price_toman || 0,
        status: t.status, // open | mine | done
        claimedBy: t.supporter_name || "",
        actualMinutes: t.actual_minutes || t.suggested_minutes || 5,
        callOutcome: t.outcome_note || "",
      };
    });
  }

  function mapTicketsFromApi(apiTickets, managerId) {
    const supList = [];
    const stuList = [];
    (apiTickets || []).forEach((tk) => {
      const msgs = tk.messages || [];
      const firstMsg = msgs[0];
      const replyMsg = [...msgs].reverse().find((m) => m.sender === managerId);
      const isStudent = tk.channel_type && tk.channel_type.startsWith("student_");
      const mapped = {
        id: tk.id,
        senderRole: isStudent ? "دانش‌آموز" : "پشتیبان",
        senderName: tk.sender_name || "",
        recipient: "مدیر پشتیبانی",
        priority: PRIORITY_TO_FA[tk.priority] || "عادی",
        ticketDate: formatIsoToFaDateTime(tk.created_at),
        text: firstMsg ? firstMsg.body : tk.subject,
        status: TICKET_STATUS_TO_FA[tk.status] || tk.status,
        isAnswered: tk.status === "answered" || tk.status === "closed",
        replyAuthor: replyMsg ? replyMsg.sender_name : "",
        replyDate: replyMsg ? formatIsoToFaDateTime(replyMsg.created_at) : "",
        replyText: replyMsg ? replyMsg.body : "",
      };
      if (isStudent) stuList.push(mapped);
      else supList.push(mapped);
    });
    return { supList, stuList };
  }

  function populateDynamicMonthSelect(today) {
    const sel = document.getElementById("sm-ann-monthly-month-select");
    if (!sel) return;
    const months = [];
    for (let offset = -1; offset <= 2; offset++) {
      let m = today.month + offset;
      let y = today.year;
      if (m < 1) {
        m += 12;
        y -= 1;
      } else if (m > 12) {
        m -= 12;
        y += 1;
      }
      const tag =
        offset === 0
          ? "ماه جاری"
          : offset < 0
          ? "ماه گذشته"
          : "ماه جدید - صفر";
      months.push({
        value: m,
        label: `${MONTH_NAMES[m]} ${toFaDigits(y)} (${tag})`,
        selected: offset === 0,
      });
    }
    sel.innerHTML = months
      .map(
        (item) =>
          `<option value="${item.value}" ${item.selected ? "selected" : ""}>${item.label}</option>`
      )
      .join("");
    currentSupportMgrAnnounceMonth = today.month;
  }

  function hydrateManagerProfileCard(user) {
    const displayName = user.full_name || user.phone;
    const parts = displayName.trim().split(/\s+/);
    const initials =
      parts.length >= 2
        ? `${parts[0][0] || ""}.${parts[1][0] || ""}`
        : (displayName.slice(0, 2) || "م.پ");

    const profilePane = document.getElementById("support-mgr-tab-profile");
    if (profilePane) {
      const avatarEl = profilePane.querySelector(".w-16.h-16");
      if (avatarEl) avatarEl.innerText = initials;
      const h2El = profilePane.querySelector("h2");
      if (h2El) h2El.innerText = displayName;
      const inputs = profilePane.querySelectorAll("#support_mgr-profile-info-box input");
      if (inputs[0]) inputs[0].value = displayName;
      if (inputs[1]) inputs[1].value = user.phone;
    }
  }

  async function refreshSupportersFromBackend() {
    const staff = await MetadarsAPI.listStaff("supporter");
    registeredSupportersList = mapSupportersFromApi(staff);
    if (
      registeredSupportersList.length > 0 &&
      !registeredSupportersList.some((s) => s.id === supportMgrSelectedSupporterId)
    ) {
      supportMgrSelectedSupporterId = registeredSupportersList[0].id;
    }
    if (
      registeredSupportersList.length > 0 &&
      !registeredSupportersList.some((s) => s.id === supportMgrReportSupporterId)
    ) {
      supportMgrReportSupporterId = registeredSupportersList[0].id;
    }
  }

  async function refreshAnnouncementsFromBackend(fallbackMonth) {
    const tasks = await MetadarsAPI.listCallTasks();
    supporterAnnouncements = mapCallTasksFromApi(tasks, fallbackMonth);
  }

  async function refreshTicketsFromBackend(managerId) {
    const tickets = await MetadarsAPI.listTickets();
    const { supList, stuList } = mapTicketsFromApi(tickets, managerId);
    supporterTickets = supList;
    studentTickets = stuList;
  }

  // Override weekly calls count helper so Green/Yellow/Red uses exact backend quota status
  window.getStudentCurrentWeekCallsCount = function (stu) {
    if (typeof stu.currentWeekDoneCalls === "number") {
      return stu.currentWeekDoneCalls;
    }
    const quota = Number(stu.weeklyQuota) || 0;
    if (quota <= 0) return 0;
    const totalCalls = (stu.weeklyCalls || []).length;
    if (totalCalls === 0) return 0;
    const rem = totalCalls % quota;
    return rem === 0 ? quota : rem;
  };

  async function hydrateSupportManagerDashboard() {
    const user = await requireRole("support_manager");
    if (!user) return;
    currentManagerUser = user;

    currentActiveRole = "admin";
    adminLoginTargetRole = "support_manager";
    isAdminAuthenticated = true;

    const today = window.getIranDateInfo(0);
    populateDynamicMonthSelect(today);
    hydrateManagerProfileCard(user);

    const [staffRes, studentsRes, tasksRes, ticketsRes, notifsRes] = await Promise.allSettled([
      MetadarsAPI.listStaff("supporter"),
      MetadarsAPI.listStudents(),
      MetadarsAPI.listCallTasks(),
      MetadarsAPI.listTickets(),
      MetadarsAPI.listNotifications(),
    ]);

    registeredSupportersList =
      staffRes.status === "fulfilled" ? mapSupportersFromApi(staffRes.value) : [];

    if (registeredSupportersList.length > 0) {
      supportMgrSelectedSupporterId = registeredSupportersList[0].id;
      supportMgrReportSupporterId = registeredSupportersList[0].id;
    } else {
      supportMgrSelectedSupporterId = "";
      supportMgrReportSupporterId = "";
    }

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
      planName: "اشتراک فعال",
      groupStatus: s.lifecycle_status || "active",
      weeklyQuota: 2,
      currentWeekDoneCalls: null,
      advisorName: s.advisor_name || "بدون مشاور",
      supporterId: s.supporter ? String(s.supporter) : null,
      supporterName: s.supporter_name || "بدون پشتیبان",
      weeklyCalls: [],
    }));

    // Hydrate weekly calls & quota for students who have an assigned supporter
    const assignedStudents = advisorStudents.filter((s) => s.supporterId);
    if (assignedStudents.length > 0) {
      const callResults = await Promise.allSettled(
        assignedStudents.map((st) => MetadarsAPI.getStudentCalls(st.backendId))
      );
      callResults.forEach((res, idx) => {
        if (res.status !== "fulfilled" || !res.value) return;
        const st = assignedStudents[idx];
        const data = res.value;
        if (data.quota) {
          st.weeklyQuota = Number(data.quota.weekly_quota) || 2;
          st.currentWeekDoneCalls = Number(data.quota.completed_calls) || 0;
          st.planName = st.weeklyQuota >= 4 ? "طرح متاپلاس" : "طرح متامنتور";
        }
        if (Array.isArray(data.calls)) {
          st.weeklyCalls = data.calls.map((c) => ({
            id: c.id,
            createdAt: c.created_at || "",
            dateStr: toFaDigits(c.call_date),
            timeStr: formatIsoToFaTime(c.created_at),
            duration: Number(c.duration_minutes) || 0,
            mood: MOOD_TO_FA[c.mood] || c.mood,
            secret: c.private_note || "بدون یادداشت",
            supporterName: c.supporter_name || st.supporterName,
          }));
        }
      });
    }

    supporterAnnouncements =
      tasksRes.status === "fulfilled" ? mapCallTasksFromApi(tasksRes.value, today.month) : [];

    if (ticketsRes.status === "fulfilled") {
      const { supList, stuList } = mapTicketsFromApi(ticketsRes.value, user.id);
      supporterTickets = supList;
      studentTickets = stuList;
    } else {
      supporterTickets = [];
      studentTickets = [];
    }

    if (notifsRes.status === "fulfilled") {
      renderLiveNotifications(notifsRes.value);
    }

    // Show Support Manager panel
    document.getElementById("student-login-screen")?.classList.add("hidden");
    document.getElementById("staff-login-screen")?.classList.add("hidden");
    document.getElementById("app-authenticated-wrapper")?.classList.remove("hidden");
    document.getElementById("view-admin")?.classList.remove("hidden");
    document.getElementById("admin-subview-support_manager")?.classList.remove("hidden");
    document.getElementById("support-mgr-bottom-nav")?.classList.remove("hidden");

    const titleEl = document.querySelector("#support-mgr-tab-profile h2");
    if (titleEl && typeof window.switchSupportMgrTab === "function") {
      window.switchSupportMgrTab("supporters");
    } else {
      safeRun("renderSupportManagerViews");
    }
    safeRun("updateIranLiveClock");
  }

  // 1. ایجاد پشتیبان جدید -> POST /api/v1/auth/staff/
  window.createSupporterBySupportManager = async function () {
    const firstName = document.getElementById("sm-new-sup-fname")?.value.trim() || "";
    const lastName = document.getElementById("sm-new-sup-lname")?.value.trim() || "";
    const major = document.getElementById("sm-new-sup-major")?.value.trim() || "";
    const university = document.getElementById("sm-new-sup-uni")?.value.trim() || "";
    const phone = toLatinDigits(document.getElementById("sm-new-sup-phone")?.value.trim() || "");
    const nid = toLatinDigits(document.getElementById("sm-new-sup-nid")?.value.trim() || "");
    const specialtyFa = document.getElementById("sm-new-sup-specialty")?.value || "تجربی";
    const msgBox = document.getElementById("sm-create-sup-msg");

    const showMsg = (text, isError = false) => {
      if (!msgBox) return;
      msgBox.classList.remove("hidden");
      msgBox.className = isError
        ? "text-[11px] bg-rose-50 border border-rose-200 text-rose-800 p-2.5 rounded-xl text-center font-black"
        : "text-[11px] bg-emerald-50 border border-emerald-200 text-emerald-800 p-2.5 rounded-xl text-center font-black";
      msgBox.innerText = text;
    };

    if (!firstName || !lastName) {
      return showMsg("لطفاً نام و نام خانوادگی پشتیبان را وارد نمایید.", true);
    }
    if (!/^09\d{9}$/.test(phone)) {
      return showMsg("لطفاً شماره موبایل معتبر ۱۱ رقمی (مثلاً 09123456789) وارد نمایید.", true);
    }

    try {
      const created = await MetadarsAPI.createStaff({
        phone,
        full_name: `${firstName} ${lastName}`.trim(),
        role: "supporter",
        specialty: FA_TO_SPECIALTY[specialtyFa] || "tajrobi",
        university_major: major,
        university_name: university,
        national_id: nid,
      });

      await refreshSupportersFromBackend();
      if (created?.id) {
        supportMgrSelectedSupporterId = String(created.id);
      }

      ["sm-new-sup-fname", "sm-new-sup-lname", "sm-new-sup-major", "sm-new-sup-uni", "sm-new-sup-phone", "sm-new-sup-nid"].forEach(
        (id) => {
          const el = document.getElementById(id);
          if (el) el.value = "";
        }
      );

      showMsg(`اکانت پشتیبان «${firstName} ${lastName}» در سرور ثبت شد ✓`);
      setTimeout(() => msgBox?.classList.add("hidden"), 3500);
      safeRun("renderSupportManagerViews");
    } catch (err) {
      showMsg(err.message, true);
    }
  };

  // 2. ویرایش اطلاعات پشتیبان -> PATCH /api/v1/auth/staff/<uuid>/
  window.saveEditedSupporterInfo = async function () {
    const supId = document.getElementById("edit-sup-id")?.value;
    const sup = registeredSupportersList.find((s) => s.id === supId);
    if (!sup) return;

    const firstName = document.getElementById("edit-sup-fname")?.value.trim() || sup.firstName;
    const lastName = document.getElementById("edit-sup-lname")?.value.trim() || sup.lastName;
    const major = document.getElementById("edit-sup-major")?.value.trim() || "";
    const university = document.getElementById("edit-sup-uni")?.value.trim() || "";
    const phone = toLatinDigits(document.getElementById("edit-sup-phone")?.value.trim() || sup.phone);
    const nid = toLatinDigits(document.getElementById("edit-sup-nid")?.value.trim() || "");
    const specialtyFa = document.getElementById("edit-sup-specialty")?.value || sup.specialty;
    const oldFullName = `${sup.firstName} ${sup.lastName}`.trim();
    const newFullName = `${firstName} ${lastName}`.trim();

    try {
      await MetadarsAPI.updateStaff(sup.backendId, {
        full_name: newFullName,
        phone,
        specialty: FA_TO_SPECIALTY[specialtyFa] || "tajrobi",
        university_major: major,
        university_name: university,
        national_id: nid,
      });

      await refreshSupportersFromBackend();
      advisorStudents.forEach((st) => {
        if (st.supporterId === sup.backendId || st.supporterName === oldFullName) {
          st.supporterName = newFullName;
        }
      });

      if (typeof window.closeModal === "function") window.closeModal("edit-supporter-modal");
      safeRun("renderSupportManagerViews");
    } catch (err) {
      alert(err.message);
    }
  };

  // 3. حذف اکانت پشتیبان -> DELETE /api/v1/auth/staff/<uuid>/
  window.deleteSupporterFromEditModal = async function () {
    const supId = document.getElementById("edit-sup-id")?.value;
    const sup = registeredSupportersList.find((s) => s.id === supId);
    if (!sup) return;

    const fullName = `${sup.firstName} ${sup.lastName}`.trim();
    if (!confirm(`آیا از حذف اکانت پشتیبان «${fullName}» مطمئن هستید؟`)) return;

    try {
      await MetadarsAPI.deleteStaff(sup.backendId);
      await refreshSupportersFromBackend();
      advisorStudents.forEach((st) => {
        if (st.supporterId === sup.backendId || st.supporterName === fullName) {
          st.supporterId = null;
          st.supporterName = "بدون پشتیبان";
        }
      });

      if (typeof window.closeModal === "function") window.closeModal("edit-supporter-modal");
      safeRun("renderSupportManagerViews");
    } catch (err) {
      alert(err.message);
    }
  };

  // 4. ثبت اطلاع‌رسانی جدید (فردی یا فایل اکسل) -> POST /api/v1/announcements/tasks/ یا /upload-excel/
  window.createManagerAnnouncementItem = async function () {
    const isFileMode =
      document.getElementById("mgr-ann-file-fields") &&
      !document.getElementById("mgr-ann-file-fields").classList.contains("hidden");

    const topic = document.getElementById("mgr-ann-topic")?.value.trim() || "";
    const details = document.getElementById("mgr-ann-details")?.value.trim() || "";
    const suggestedMinutes = Math.max(
      1,
      parseInt(document.getElementById("mgr-ann-minutes")?.value, 10) || 5
    );
    const suggestedPrice = Math.max(
      0,
      parseInt(document.getElementById("mgr-ann-price")?.value, 10) || 0
    );
    const feedback = document.getElementById("mgr-ann-save-feedback");

    const showFeedback = (text, isError = false) => {
      if (!feedback) return;
      feedback.classList.remove("hidden");
      feedback.className = isError
        ? "text-[11px] bg-rose-50 border border-rose-300 text-rose-900 p-2.5 rounded-xl text-center font-black"
        : "text-[11px] bg-emerald-50 border border-emerald-300 text-emerald-900 p-2.5 rounded-xl text-center font-black";
      feedback.innerText = text;
    };

    if (!topic) {
      return showFeedback("لطفاً موضوع اطلاع‌رسانی را وارد نمایید.", true);
    }

    try {
      const today = window.getIranDateInfo(0);
      if (isFileMode) {
        const fileInput = document.getElementById("mgr-ann-file-input");
        const fileObj = fileInput?.files?.[0];
        if (!fileObj) {
          return showFeedback("لطفاً فایل اکسل (.xlsx) لیست شماره‌ها را انتخاب کنید.", true);
        }

        const formData = new FormData();
        formData.append("title", topic);
        formData.append("description", details);
        formData.append("file", fileObj);
        formData.append("suggested_minutes", String(suggestedMinutes));
        formData.append("suggested_price_toman", String(suggestedPrice));

        const res = await MetadarsAPI.uploadExcelTasks(formData);
        if (fileInput) fileInput.value = "";
        showFeedback(
          `فایل با موفقیت ثبت شد: ${(res.created_count || 0).toLocaleString("fa-IR")} شماره در پنل پشتیبانان منتشر شد ✓`
        );
      } else {
        const studentName = document.getElementById("mgr-ann-student-name")?.value.trim() || "";
        const phone = toLatinDigits(
          document.getElementById("mgr-ann-student-phone")?.value.trim() || ""
        );
        if (!/^09\d{9}$/.test(phone)) {
          return showFeedback("لطفاً شماره تماس معتبر ۱۱ رقمی دانش‌آموز را وارد نمایید.", true);
        }

        await MetadarsAPI.createSingleCallTask({
          title: details ? `${topic} - ${details}` : topic,
          target_phone: phone,
          student_name: studentName,
          suggested_minutes: suggestedMinutes,
          suggested_price_toman: suggestedPrice,
        });

        document.getElementById("mgr-ann-student-name").value = "";
        document.getElementById("mgr-ann-student-phone").value = "";
        showFeedback("اطلاع‌رسانی فردی با موفقیت در پنل پشتیبانان منتشر شد ✓");
      }

      document.getElementById("mgr-ann-topic").value = "";
      document.getElementById("mgr-ann-details").value = "";

      await refreshAnnouncementsFromBackend(today.month);
      setTimeout(() => feedback?.classList.add("hidden"), 4000);
      safeRun("renderSupportManagerViews");
    } catch (err) {
      showFeedback(err.message, true);
    }
  };

  // 5. پاسخ به تیکت‌ها -> POST /api/v1/tickets/<uuid>/reply/
  window.submitSupportManagerTicketReply = async function (sourceType, ticketId) {
    const inp = document.getElementById(`sm-reply-input-${sourceType}-${ticketId}`);
    const body = inp?.value.trim() || "";
    if (!body) return;

    try {
      await MetadarsAPI.replyTicket(ticketId, body);
      if (currentManagerUser?.id) {
        await refreshTicketsFromBackend(currentManagerUser.id);
      }
      safeRun("renderSupportManagerViews");
    } catch (err) {
      alert(err.message);
    }
  };

  // 6. تغییر رمز عبور مدیر پشتیبانی -> POST /api/v1/auth/change-password/
  window.updateSupportMgrPassword = async function () {
    const newPass = document.getElementById("sm-new-pass")?.value || "";
    const confirmPass = document.getElementById("sm-confirm-pass")?.value || "";
    const feedback = document.getElementById("sm-pass-change-feedback");
    if (!feedback) return;
    feedback.classList.remove("hidden");

    if (!newPass || newPass.length < 6 || newPass !== confirmPass) {
      feedback.className =
        "text-[11px] p-2 rounded-xl text-center font-bold bg-meta-gold/25 text-meta-navy";
      feedback.innerText = "رمز عبور باید حداقل ۶ کاراکتر و با تکرار آن یکسان باشد.";
      return;
    }

    try {
      await MetadarsAPI.changePassword(newPass, confirmPass);
      document.getElementById("sm-new-pass").value = "";
      document.getElementById("sm-confirm-pass").value = "";
      feedback.className =
        "text-[11px] p-2 rounded-xl text-center font-bold bg-emerald-50 text-emerald-800 border border-emerald-200";
      feedback.innerText = "رمز عبور مدیر پشتیبانی با موفقیت تغییر کرد ✓";
    } catch (err) {
      feedback.className =
        "text-[11px] p-2 rounded-xl text-center font-bold bg-rose-50 text-rose-800 border border-rose-200";
      feedback.innerText = err.message;
    }
  };

  // 7. اعلانات و خروج
  window.markNotificationsAsRead = async function () {
    try {
      await MetadarsAPI.markAllNotificationsRead();
      document.getElementById("notif-badge")?.classList.add("hidden");
      document.getElementById("notif-dropdown")?.classList.add("hidden");
    } catch (err) {
      console.warn("[support-manager-bridge] markNotificationsAsRead error:", err);
    }
  };

  window.logoutUser = function () {
    window.logout();
  };

  const boot = () =>
    hydrateSupportManagerDashboard().catch((err) => {
      console.error("[support-manager-bridge] Failed to load dashboard:", err);
      alert("خطا در بارگذاری پنل مدیر پشتیبانی: " + err.message);
    });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
