// frontend/js/head-advisor-bridge.js
// Bridges pages/04-head-advisor.html to the live Django REST API via js/api.js

(function () {
  const SPECIALTY_TO_FA = {
    tajrobi: "تجربی",
    ensani: "انسانی",
    riazi: "ریاضی",
    farhangian: "متقاضی کنکور فرهنگیان",
    motavaseteh_1: "دوره متوسطه اول",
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

  let currentHeadUser = null;

  function toFaDigits(str) {
    return String(str).replace(/\d/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[d]);
  }

  function toLatinDigits(str) {
    return String(str || "")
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
      monthKey: `${y}-${mPad}`,
      shortLabel: `${weekday} ${toFaDigits(dPad)} ${mName}`,
    };
  };

  const origSwitchHeadTab = window.switchHeadAdvisorTab;
  window.switchHeadAdvisorTab = function (tabName) {
    if (typeof origSwitchHeadTab === "function") origSwitchHeadTab(tabName);
    if (tabName === "reports" && currentHeadUser) {
      refreshAllHeadAdvisorData();
    }
    if (tabName === "profile" && currentHeadUser) {
      const realName = (currentHeadUser.full_name || "").trim();
      const displayName = realName || "مشاور ارشد";
      const disp = document.getElementById("ha-prof-display-name");
      const inp = document.getElementById("ha-prof-name-input");
      const hdrTitle = document.getElementById("header-title");
      if (disp) disp.innerText = displayName;
      if (inp) inp.value = realName;
      if (hdrTitle) hdrTitle.innerText = displayName;
    }
  };

  function safeRun(fnName) {
    if (typeof window[fnName] === "function") {
      try {
        window[fnName]();
      } catch (err) {
        console.warn(`[head-advisor-bridge] ${fnName} warning:`, err);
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

  function mapStaffToUi(apiList, fallbackSpecFa) {
    return (apiList || []).map((u) => {
      const { firstName, lastName } = splitFullName(u.full_name || u.phone);
      const cleanId = String(u.id);
      return {
        id: cleanId,
        backendId: u.id,
        firstName,
        lastName,
        major: "کادر آموزشی متادرس",
        university: "متادرس",
        phone: u.phone,
        nid: "—",
        specialty: SPECIALTY_TO_FA[u.specialty] || fallbackSpecFa,
      };
    });
  }

  function mapStudentsToUi(apiStudents, fallbackSpecFa) {
    return (apiStudents || []).map((s) => {
      const status = s.lifecycle_status || "new";
      const groupStatus =
        status === "new" ? "new" : status === "active" ? "active" : "inactive";
      const purchaseLabel =
        groupStatus === "new"
          ? "دانش‌آموز جدید"
          : groupStatus === "active"
            ? "فعال"
            : "غیرفعال";

      return {
        id: String(s.id),
        backendId: s.id,
        name: s.full_name || s.phone,
        phone: s.phone,
        grade: s.grade || "نامشخص",
        specialty: SPECIALTY_TO_FA[s.specialty] || fallbackSpecFa,
        planId:
          s.plan_code === "metaplan"
            ? "meta_plan"
            : s.plan_code === "metamentor"
              ? "meta_mentor"
              : s.plan_code === "metaplus"
                ? "meta_plus"
                : s.has_supporter
                  ? "meta_plus"
                  : "meta_plan",
        planName: s.plan_title || (s.has_supporter ? "طرح دارای پشتیبان" : "طرح مشاوره"),
        durationMonths: s.duration_months || 1,
        remainingDays: s.remaining_days ?? 30,
        groupStatus,
        purchaseStatus: purchaseLabel,
        weeklyQuota: s.supporter_name ? 2 : 0,
        advisorName: s.advisor_name || "بدون مشاور",
        advisorPhone: "",
        supporterName: s.supporter_name || "بدون پشتیبان",
        supporterSpecialty: "—",
        nextSessionDateStr: s.next_session_date ? toFaDigits(s.next_session_date) : "تعیین نشده",
        nextSessionTime: "18:00",
        sessionLogs: [],
        weeklyCalls: [],
      };
    });
  }

  function hydrateTickets(apiTickets, currentUserId) {
    const advTks = [];
    const stuTks = [];

    (apiTickets || []).forEach((tk) => {
      const msgs = tk.messages || [];
      const firstMsg = msgs[0];
      const replyMsg = [...msgs].reverse().find((m) => m.sender === currentUserId);
      const mapped = {
        id: tk.id,
        senderRole: tk.channel_type === "advisor_to_head" ? "مشاور" : "دانش‌آموز",
        senderName: tk.sender_name || "",
        recipient: "مشاور ارشد",
        priority: PRIORITY_TO_FA[tk.priority] || "عادی",
        ticketDate: formatIsoToFaDateTime(tk.created_at),
        text: firstMsg ? firstMsg.body : tk.subject,
        status: TICKET_STATUS_TO_FA[tk.status] || tk.status,
        isAnswered: tk.status === "answered" || tk.status === "closed",
        replyAuthor: replyMsg ? replyMsg.sender_name : "",
        replyDate: replyMsg ? formatIsoToFaDateTime(replyMsg.created_at) : "",
        replyText: replyMsg ? replyMsg.body : "",
      };

      if (tk.channel_type === "advisor_to_head") {
        advTks.push(mapped);
      } else {
        stuTks.push(mapped);
      }
    });

    headAdvisorTickets = advTks;
    studentTickets = stuTks;
  }

  async function refreshAllHeadAdvisorData() {
    const specFa = SPECIALTY_TO_FA[currentHeadUser.specialty] || "تجربی";

    const [advisorsRes, supportersRes, studentsRes, ticketsRes, notifsRes] =
      await Promise.allSettled([
        MetadarsAPI.listStaff("advisor"),
        MetadarsAPI.listStaff("supporter"),
        MetadarsAPI.listStudents(),
        MetadarsAPI.listTickets(),
        MetadarsAPI.listNotifications(),
      ]);

    registeredAdvisorsList =
      advisorsRes.status === "fulfilled" ? mapStaffToUi(advisorsRes.value, specFa) : [];

    registeredSupportersList =
      supportersRes.status === "fulfilled" ? mapStaffToUi(supportersRes.value, specFa) : [];

    advisorStudents =
      studentsRes.status === "fulfilled" ? mapStudentsToUi(studentsRes.value, specFa) : [];

    await Promise.all(
      advisorStudents.map(async (stu) => {
        try {
          const sessions = await MetadarsAPI.getSessions(stu.backendId);
          if (Array.isArray(sessions)) {
            stu.sessionLogs = sessions.map((s) => ({
              id: s.id,
              date: toFaDigits(s.session_date),
              note: s.note,
            }));
          }
        } catch (err) {
          console.warn("[head-advisor-bridge] sessions load warning:", stu.backendId, err);
        }
      })
    );

    if (ticketsRes.status === "fulfilled") {
      hydrateTickets(ticketsRes.value, currentHeadUser.id);
    }

    if (notifsRes.status === "fulfilled") {
      renderLiveNotifications(notifsRes.value);
    }

    if (registeredAdvisorsList.length > 0) {
      headAdvisorSelectedReportAdvisorId = registeredAdvisorsList[0].id;
    }

    safeRun("renderHeadAdvisorViews");

    // تضمین مقداردهی صحیح دراپ‌داون مشاور در تب گزارش حتی اگر رندر اولیه مقدار پیش‌فرض بگذارد
    const repSel = document.getElementById("ha-report-advisor-select");
    if (repSel && registeredAdvisorsList.length > 0) {
      const validIds = new Set(registeredAdvisorsList.map((a) => String(a.id)));
      if (!validIds.has(String(repSel.value))) {
        repSel.value = String(registeredAdvisorsList[0].id);
      }
      headAdvisorSelectedReportAdvisorId = repSel.value;
    }
  }

  async function hydrateHeadAdvisorDashboard() {
    const user = await requireRole("head_advisor");
    if (!user) return;
    currentHeadUser = user;

    const specFa = SPECIALTY_TO_FA[user.specialty] || "تجربی";
    const headFullName = (user.full_name || "").trim();
    const headName = headFullName || "مشاور ارشد";

    currentActiveRole = "admin";
    isAdminAuthenticated = true;
    adminLoginTargetRole = "head_advisor";
    activeHeadAdvisorSpecialty = specFa;
    if (typeof headMentorsBySpecialty !== "undefined") {
      headMentorsBySpecialty[specFa] = headName;
    }

    document.querySelectorAll(".head-active-specialty-label").forEach((el) => {
      el.innerText = specFa;
    });

    const setVal = (id, val) => {
      const el = document.getElementById(id);
      if (el && val) el.value = val;
    };
    const setText = (id, val) => {
      const el = document.getElementById(id);
      if (el && val) el.innerText = val;
    };

    const setValExact = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.value = val !== undefined && val !== null ? String(val) : "";
    };
    setText("ha-prof-display-name", headName);
    setValExact("ha-prof-specialty-readonly", specFa);
    setValExact("ha-prof-name-input", headFullName);
    setValExact("ha-prof-phone-input", user.phone);
    setVal("ha-new-adv-specialty", specFa);
    try {
      const savedMeta = JSON.parse(localStorage.getItem(`metadars_ha_meta_${user.id}`) || "{}");
      const resolvedTitle = user.university_major || savedMeta.title || "";
      const resolvedBio = user.bio || savedMeta.bio || "";
      setValExact("ha-prof-title-input", resolvedTitle);
      setValExact("ha-prof-bio-input", resolvedBio);
    } catch {
      setValExact("ha-prof-title-input", user.university_major || "");
      setValExact("ha-prof-bio-input", user.bio || "");
    }

    await refreshAllHeadAdvisorData();

    safeRun("updateIranLiveClock");
    safeRun("updateAuthView");

    if (typeof window.switchRole === "function") window.switchRole("admin");
    if (typeof window.switchActiveAdminSubRole === "function") {
      window.switchActiveAdminSubRole("head_advisor");
    }
    document.getElementById("app-authenticated-wrapper")?.classList.remove("hidden");
    document.getElementById("view-admin")?.classList.remove("hidden");
    document.getElementById("admin-subview-head_advisor")?.classList.remove("hidden");
    document.getElementById("head-advisor-bottom-nav")?.classList.remove("hidden");

    if (typeof window.switchHeadAdvisorTab === "function") {
      window.switchHeadAdvisorTab("students");
    }
  }

  // ۰. ذخیره پروفایل مشاور ارشد در سرور -> PATCH /api/v1/auth/me/
  window.saveHeadAdvisorProfileDetails = async function () {
    const nameInput = document.getElementById("ha-prof-name-input");
    const titleInput = document.getElementById("ha-prof-title-input");
    const bioInput = document.getElementById("ha-prof-bio-input");
    const feedback = document.getElementById("ha-prof-save-feedback") || document.getElementById("ha-prof-save-msg");

    const fullName = nameInput?.value.trim() || "";
    const title = titleInput?.value.trim() || "";
    const bio = bioInput?.value.trim() || "";

    if (!fullName) {
      if (feedback) {
        feedback.className = "text-[11px] p-2 rounded-xl text-center font-bold bg-red-50 text-red-600";
        feedback.innerText = "لطفاً نام و نام خانوادگی مشاور ارشد را وارد کنید.";
      }
      return;
    }

    try {
      const updatedUser = await MetadarsAPI.updateMyProfile({
        full_name: fullName,
        university_major: title.slice(0, 120),
        bio,
      });
      currentHeadUser = updatedUser;
      if (typeof AuthStorage !== "undefined") {
        AuthStorage.saveSession({ user: updatedUser });
      }
      localStorage.setItem(
        `metadars_ha_meta_${updatedUser.id}`,
        JSON.stringify({ title, bio })
      );

      const specFa = SPECIALTY_TO_FA[updatedUser.specialty] || "تجربی";
      if (typeof headMentorsBySpecialty !== "undefined") {
        headMentorsBySpecialty[specFa] = fullName;
      }
      const disp = document.getElementById("ha-prof-display-name");
      if (disp) disp.innerText = fullName;
      const hdrTitle = document.getElementById("header-title");
      if (hdrTitle && currentHeadAdvisorTab === "profile") {
        hdrTitle.innerText = fullName;
      }

      if (feedback) {
        feedback.className = "text-[11px] p-2 rounded-xl text-center font-bold bg-emerald-50 text-emerald-700";
        feedback.innerText = "اطلاعات پروفایل مشاور ارشد با موفقیت در سرور ذخیره شد ✓";
        setTimeout(() => feedback.classList.add("hidden"), 3500);
      }
    } catch (err) {
      if (feedback) {
        feedback.className = "text-[11px] p-2 rounded-xl text-center font-bold bg-red-50 text-red-600";
        feedback.innerText = err?.message || "خطا در ذخیره اطلاعات پروفایل.";
      } else {
        alert(err?.message || "خطا در ذخیره اطلاعات پروفایل.");
      }
    }
  };

  window.saveHeadAdvisorProfile = function () {
    return window.saveHeadAdvisorProfileDetails();
  };

  // ۱. ساخت اکانت مشاور جدید -> POST /api/v1/auth/staff/
  window.createAdvisorByHeadAdvisor = async function () {
    const firstName = document.getElementById("ha-new-adv-fname")?.value.trim() || "";
    const lastName = document.getElementById("ha-new-adv-lname")?.value.trim() || "";
    const phone = toLatinDigits(document.getElementById("ha-new-adv-phone")?.value.trim() || "");
    const msgBox = document.getElementById("ha-create-adv-msg");

    if (!firstName || !lastName || !phone) {
      if (msgBox) {
        msgBox.classList.remove("hidden");
        msgBox.innerText = "لطفاً نام، نام خانوادگی و شماره موبایل مشاور را وارد کنید.";
      }
      return;
    }

    try {
      await MetadarsAPI.createStaff({
        phone,
        full_name: `${firstName} ${lastName}`,
        role: "advisor",
        specialty: currentHeadUser.specialty || "tajrobi",
        password: "Metadars123!",
      });

      [
        "ha-new-adv-fname",
        "ha-new-adv-lname",
        "ha-new-adv-major",
        "ha-new-adv-uni",
        "ha-new-adv-phone",
        "ha-new-adv-nid",
      ].forEach((id) => {
        const el = document.getElementById(id);
        if (el) el.value = "";
      });

      if (msgBox) {
        msgBox.classList.remove("hidden");
        msgBox.innerText = `اکانت مشاور «${firstName} ${lastName}» در سرور ایجاد شد ✓ (رمز اولیه: Metadars123!)`;
      }
      await refreshAllHeadAdvisorData();
    } catch (err) {
      if (msgBox) {
        msgBox.classList.remove("hidden");
        msgBox.innerText = err.message;
      } else {
        alert(err.message);
      }
    }
  };


  // ۱.۵ ثبت مستقیم دانش‌آموز جدید توسط مشاور ارشد -> POST /api/v1/students/create/
  window.createStudentByHeadAdvisor = async function () {
    const fname = document.getElementById("ha-stu-fname")?.value.trim() || "";
    const lname = document.getElementById("ha-stu-lname")?.value.trim() || "";
    const gradeVal = document.getElementById("ha-stu-grade")?.value || "12";
    const majorVal = document.getElementById("ha-stu-major")?.value || "تجربی";
    const nid = toLatinDigits(document.getElementById("ha-stu-nid")?.value.trim() || "");
    const examFa = document.getElementById("ha-stu-exam")?.value || "قلم چی";
    const phone = toLatinDigits(document.getElementById("ha-stu-phone")?.value.trim() || "");
    const parentPhone = toLatinDigits(document.getElementById("ha-stu-parent-phone")?.value.trim() || "");
    const planRaw = document.getElementById("ha-stu-plan")?.value || "meta_plus";
    const durationMonths = parseInt(document.getElementById("ha-stu-duration")?.value, 10) || 1;
    const errBox = document.getElementById("ha-add-stu-error");

    const showErr = (msg) => {
      if (errBox) {
        errBox.classList.remove("hidden");
        errBox.innerText = msg;
      } else {
        alert(msg);
      }
    };

    if (!fname || !lname || !phone) {
      return showErr("لطفاً نام، نام خانوادگی و شماره موبایل دانش‌آموز را وارد نمایید.");
    }
    if (errBox) errBox.classList.add("hidden");

    const gradeNames = { "12": "دوازدهم", "11": "یازدهم", "10": "دهم", "9": "نهم", "8": "هشتم", "7": "هفتم" };
    const isFirstCycle = parseInt(gradeVal, 10) <= 9;
    const majorToApi = { "تجربی": "tajrobi", "ریاضی": "riazi", "انسانی": "ensani" };
    const specialtyApi = isFirstCycle
      ? "motavaseteh_1"
      : majorToApi[majorVal] || currentHeadUser?.specialty || "tajrobi";
    const gradeTitle = isFirstCycle
      ? `${gradeNames[gradeVal] || gradeVal} متوسطه اول`
      : `${gradeNames[gradeVal] || gradeVal} ${majorVal}`;

    const examToApi = {
      "قلم چی": "qalamchi",
      "ماز": "maz",
      "گاج": "gaj",
      "سنجش": "sanjesh",
    };
    const planToApi = {
      meta_plan: "metaplan",
      meta_mentor: "metamentor",
      meta_plus: "metaplus",
    };

    try {
      await MetadarsAPI.createStudent({
        full_name: `${fname} ${lname}`.trim(),
        phone,
        national_id: nid,
        parent_phone: parentPhone,
        grade: gradeTitle,
        specialty: specialtyApi,
        exam_type: examToApi[examFa] || "other",
        plan_code: planToApi[planRaw] || "metaplus",
        duration_months: durationMonths,
      });

      [
        "ha-stu-fname",
        "ha-stu-lname",
        "ha-stu-phone",
        "ha-stu-nid",
        "ha-stu-parent-phone",
      ].forEach((id) => {
        const el = document.getElementById(id);
        if (el) el.value = "";
      });

      if (typeof window.closeModal === "function") {
        window.closeModal("ha-add-student-modal");
      }
      currentHeadAdvisorStudentGroup = "new";
      await refreshAllHeadAdvisorData();
      alert(`دانش‌آموز «${fname} ${lname}» با موفقیت در سرور ثبت شد و در گروه «جدید» قرار گرفت ✓`);
    } catch (err) {
      showErr(err?.message || "خطا در ثبت اطلاعات دانش‌آموز در سرور.");
    }
  };


  const origOpenModal = window.openModal;
  window.openModal = function (modalId) {
    if (typeof origOpenModal === "function") origOpenModal(modalId);
    if (modalId === "ha-add-student-modal" && currentHeadUser?.specialty) {
      const spec = currentHeadUser.specialty;
      const gradeSel = document.getElementById("ha-stu-grade");
      const majorSel = document.getElementById("ha-stu-major");
      if (spec === "motavaseteh_1" && gradeSel) {
        gradeSel.value = "9";
        if (typeof window.handleHaModalGradeChange === "function") window.handleHaModalGradeChange();
      } else if (majorSel && SPECIALTY_TO_FA[spec]) {
        if (gradeSel && parseInt(gradeSel.value, 10) <= 9) {
          gradeSel.value = "12";
          if (typeof window.handleHaModalGradeChange === "function") window.handleHaModalGradeChange();
        }
        majorSel.value = SPECIALTY_TO_FA[spec];
      }
    }
  };

  const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

  function resolveStaffUuid(rawVal, list, selectEl) {
    const val = String(rawVal || "").trim();
    if (UUID_RE.test(val)) return val;
    const pool = Array.isArray(list) ? list : [];
    const matched =
      pool.find((item) => String(item.id) === val || String(item.backendId) === val) ||
      (selectEl && selectEl.selectedIndex > 0 ? pool[selectEl.selectedIndex - 1] : null);
    const candidate = matched ? String(matched.backendId || matched.id || "").trim() : "";
    return UUID_RE.test(candidate) ? candidate : "";
  }

  // ۲. تخصیص مشاور و پشتیبان به دانش‌آموز -> POST /api/v1/students/<id>/assign/
  window.assignAdvisorAndSupporterToStudent = async function (studentId) {
    const advSelect = document.getElementById(`assign-adv-select-${studentId}`);
    const supSelect = document.getElementById(`assign-sup-select-${studentId}`);
    if (!advSelect || !supSelect) return;

    const advVal = String(advSelect.value || "").trim();
    if (!advVal || advVal === "none") {
      return alert("لطفاً ابتدا یک مشاور انتخاب کنید.");
    }

    const advUuid = resolveStaffUuid(
      advVal,
      typeof registeredAdvisorsList !== "undefined" ? registeredAdvisorsList : [],
      advSelect
    );
    if (!advUuid) {
      return alert("مشاور انتخاب‌شده معتبر نیست. لطفاً صفحه را رفرش کنید.");
    }

    const payload = { advisor_id: advUuid };
    const supVal = String(supSelect.value || "").trim();
    if (supVal && supVal !== "none") {
      const supUuid = resolveStaffUuid(
        supVal,
        typeof registeredSupportersList !== "undefined" ? registeredSupportersList : [],
        supSelect
      );
      if (supUuid) {
        payload.supporter_id = supUuid;
      }
    }

    try {
      const matchedStu = (typeof advisorStudents !== "undefined" ? advisorStudents : []).find(
        (s) => String(s.id) === String(studentId)
      );
      const resolvedStudentId = matchedStu
        ? matchedStu.backendId
        : toLatinDigits(String(studentId)).trim();
      await MetadarsAPI.assignStaff(resolvedStudentId, payload);
      await refreshAllHeadAdvisorData();
      alert("تخصیص مشاور و پشتیبان با موفقیت در سرور ثبت شد ✓");
    } catch (err) {
      console.error("[head-advisor-bridge] assign error:", err, payload);
      alert(err?.message || "خطا در ثبت تخصیص در سرور.");
    }
  };

  // ۲.۵ تغییر وضعیت دانش‌آموز (فعال / غیرفعال) -> PATCH /api/v1/students/<id>/status/
  window.toggleStudentActiveGroupStatus = async function (studentId, targetGroup) {
    try {
      const matchedStu = (typeof advisorStudents !== "undefined" ? advisorStudents : []).find(
        (s) => String(s.id) === String(studentId)
      );
      const resolvedStudentId = matchedStu
        ? matchedStu.backendId
        : toLatinDigits(String(studentId)).trim();
      await MetadarsAPI.updateStudentStatus(resolvedStudentId, targetGroup);
      await refreshAllHeadAdvisorData();
      alert(targetGroup === "inactive" ? "دانش‌آموز غیرفعال شد ✓" : "دانش‌آموز مجدداً فعال شد ✓");
    } catch (err) {
      alert(err?.message || "خطا در تغییر وضعیت دانش‌آموز.");
    }
  };

  // ۳. ثبت ارزیابی/بازخورد ماهانه برای مشاور -> POST /api/v1/support/evaluations/
  window.submitHeadAdvisorMonthlyEvaluation = async function () {
    const input = document.getElementById("ha-monthly-feedback-input");
    const txt = input?.value.trim() || "";
    if (!txt) return alert("لطفاً متن بازخورد را وارد کنید.");

    const sel = document.getElementById("ha-report-advisor-select");
    let chosenVal = sel ? String(sel.value || "").trim() : "";
    if ((!chosenVal || chosenVal === "none") && sel && sel.options.length > 0) {
      chosenVal = String(sel.options[0].value || "").trim();
    }
    if ((!chosenVal || chosenVal === "none") && registeredAdvisorsList.length > 0) {
      chosenVal = String(registeredAdvisorsList[0].id);
    }

    const advisorUuid = resolveStaffUuid(
      chosenVal,
      typeof registeredAdvisorsList !== "undefined" ? registeredAdvisorsList : [],
      sel
    );
    if (!advisorUuid) {
      return alert("لطفاً یک مشاور انتخاب کنید.");
    }

    const today = window.getIranDateInfo(0);
    try {
      await MetadarsAPI.saveEvaluation({
        advisor_id: advisorUuid,
        month_key: today.monthKey,
        score: 90,
        evaluation_note: txt,
      });

      input.value = "";
      const sentMsg = document.getElementById("ha-feedback-sent-msg");
      if (sentMsg) {
        sentMsg.classList.remove("hidden");
        sentMsg.innerText = "ارزیابی ماهانه در سرور ثبت شد و در پنل مشاور نمایش داده می‌شود ✓";
        setTimeout(() => sentMsg.classList.add("hidden"), 3500);
      }
    } catch (err) {
      alert(err.message);
    }
  };

  // ۴. پاسخ به تیکت مشاوران و دانش‌آموزان -> POST /api/v1/tickets/<id>/reply/
  window.replyToAdvisorTicketFromHead = async function (sourceType, ticketId) {
    const inp = document.getElementById(`ha-ticket-reply-input-${sourceType}-${ticketId}`);
    const body = inp?.value.trim() || "";
    if (!body) return alert("لطفاً متن پاسخ را وارد کنید.");

    try {
      await MetadarsAPI.replyTicket(ticketId, body);
      await refreshAllHeadAdvisorData();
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
      console.warn("[head-advisor-bridge] markNotificationsAsRead error:", err);
    }
  };

  window.logoutUser = function () {
    window.logout();
  };

  const boot = () =>
    hydrateHeadAdvisorDashboard().catch((err) => {
      console.error("[head-advisor-bridge] Failed to load head advisor dashboard:", err);
      alert("خطا در بارگذاری پنل مشاور ارشد: " + err.message);
    });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();