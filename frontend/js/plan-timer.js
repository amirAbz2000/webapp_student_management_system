(function () {
  "use strict";

  const FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹";
  const toFa = (n) => Number(n).toLocaleString("fa-IR");
  const faPad = (n) =>
    String(Math.max(0, Math.floor(n)))
      .padStart(2, "0")
      .replace(/\d/g, (d) => FA_DIGITS[d]);

  function getState(stu) {
    if (!stu) return null;
    const durMonths = Math.max(0, Number(stu.durationMonths) || 0);
    const durText = durMonths > 0 ? ` (${toFa(durMonths)} ماهه)` : "";
    const rawPlan = (stu.planName || "").trim();
    const planLabel =
      rawPlan && rawPlan !== "فاقد طرح فعال" && rawPlan !== "فاقد طرح"
        ? ` — ${rawPlan}`
        : "";

    if (stu.expiresAt) {
      const expMs = new Date(stu.expiresAt).getTime();
      if (!Number.isNaN(expMs)) {
        const diffMs = expMs - Date.now();
        if (diffMs <= 0) {
          return {
            state: "expired",
            label: "تایمر اعتبار طرح دانش‌آموز (نیازمند پیگیری تمدید):",
            text: "منقضی شده (۰ روز باقی‌مانده) — تماس جهت تمدید طرح",
            shortText: "۰ روز (منقضی شده)",
          };
        }
        const totalSec = Math.floor(diffMs / 1000);
        const days = Math.floor(totalSec / 86400);
        const hours = Math.floor((totalSec % 86400) / 3600);
        const mins = Math.floor((totalSec % 3600) / 60);
        const secs = totalSec % 60;
        const timeStr =
          days > 0
            ? `${toFa(days)} روز و ${faPad(hours)} ساعت و ${faPad(mins)} دقیقه و ${faPad(secs)} ثانیه`
            : hours > 0
              ? `${faPad(hours)} ساعت و ${faPad(mins)} دقیقه و ${faPad(secs)} ثانیه`
              : `${faPad(mins)} دقیقه و ${faPad(secs)} ثانیه`;

        if (diffMs <= 5 * 86400000) {
          return {
            state: "warning",
            label: `تایمر اعتبار طرح دانش‌آموز (در حال اتمام${planLabel}):`,
            text: `فقط ${timeStr} باقی‌مانده${durText} — یادآوری تمدید`,
            shortText: `${timeStr} باقی‌مانده${durText}`,
          };
        }
        return {
          state: "active",
          label: `تایمر اعتبار طرح دانش‌آموز (همگام با پروفایل${planLabel}):`,
          text: `${timeStr} باقی‌مانده${durText}`,
          shortText: `${timeStr} باقی‌مانده${durText}`,
        };
      }
    }

    const remDays = Math.max(0, Number(stu.remainingDays) || 0);
    if (remDays <= 0) {
      return {
        state: "expired",
        label: "تایمر اعتبار طرح دانش‌آموز (نیازمند پیگیری تمدید):",
        text: "فاقد طرح فعال / منقضی شده",
        shortText: "۰ روز (فاقد طرح فعال)",
      };
    }
    if (remDays <= 5) {
      return {
        state: "warning",
        label: `تایمر اعتبار طرح دانش‌آموز (در حال اتمام${planLabel}):`,
        text: `فقط ${toFa(remDays)} روز باقی‌مانده${durText} — یادآوری تمدید`,
        shortText: `${toFa(remDays)} روز باقی‌مانده${durText}`,
      };
    }
    return {
      state: "active",
      label: `تایمر اعتبار طرح دانش‌آموز (همگام با پروفایل${planLabel}):`,
      text: `${toFa(remDays)} روز باقی‌مانده${durText}`,
      shortText: `${toFa(remDays)} روز باقی‌مانده${durText}`,
    };
  }

  function applyBoxStyles(boxEl, state) {
    if (state === "expired") {
      boxEl.className =
        "p-3 rounded-2xl border-2 border-rose-500 bg-rose-50 text-rose-950 flex items-center justify-between transition";
      return {
        labelClass: "text-[10px] font-bold text-rose-700 block",
        valueClass: "text-xs font-black text-rose-900 mt-0.5 block tabular-nums",
      };
    }
    if (state === "warning") {
      boxEl.className =
        "p-3 rounded-2xl border-2 border-amber-500 bg-amber-50 text-amber-950 flex items-center justify-between transition";
      return {
        labelClass: "text-[10px] font-bold text-amber-800 block",
        valueClass: "text-xs font-black text-amber-900 mt-0.5 block tabular-nums",
      };
    }
    boxEl.className =
      "p-3 rounded-2xl border border-emerald-300 bg-emerald-50/70 text-emerald-950 flex items-center justify-between transition";
    return {
      labelClass: "text-[10px] font-bold text-emerald-800 block",
      valueClass: "text-xs font-black text-emerald-900 mt-0.5 block tabular-nums",
    };
  }

  function renderBox(boxEl, stu) {
    if (!boxEl) return;
    if (!stu) {
      boxEl.classList.add("hidden");
      return;
    }
    const st = getState(stu);
    if (!st) {
      boxEl.classList.add("hidden");
      return;
    }
    boxEl.classList.remove("hidden");
    const needRebuild =
      boxEl.dataset.timerState !== st.state ||
      !boxEl.querySelector("[data-timer-label]") ||
      !boxEl.querySelector("[data-timer-value]");

    if (needRebuild) {
      const classes = applyBoxStyles(boxEl, st.state);
      boxEl.innerHTML = "";
      const wrap = document.createElement("div");
      const labelEl = document.createElement("span");
      labelEl.setAttribute("data-timer-label", "1");
      labelEl.className = classes.labelClass;
      const valueEl = document.createElement("strong");
      valueEl.setAttribute("data-timer-value", "1");
      valueEl.className = classes.valueClass;
      wrap.appendChild(labelEl);
      wrap.appendChild(valueEl);
      boxEl.appendChild(wrap);
      boxEl.dataset.timerState = st.state;
    }

    const labelEl = boxEl.querySelector("[data-timer-label]");
    const valueEl = boxEl.querySelector("[data-timer-value]");
    if (labelEl && labelEl.textContent !== st.label) labelEl.textContent = st.label;
    if (valueEl && valueEl.textContent !== st.text) valueEl.textContent = st.text;
  }

  function findStudentById(selectedId) {
    if (typeof advisorStudents === "undefined" || !Array.isArray(advisorStudents) || advisorStudents.length === 0) {
      return null;
    }
    if (selectedId) {
      const matched = advisorStudents.find((s) => String(s.id) === String(selectedId));
      if (matched) return matched;
    }
    return advisorStudents[0];
  }

  function refreshSupporter() {
    const box = document.getElementById("supporter-student-timer-box");
    if (!box) return;
    const sel = document.getElementById("supporter-student-select");
    const fallbackId = typeof supporterSelectedStudentId !== "undefined" ? supporterSelectedStudentId : null;
    renderBox(box, findStudentById((sel && sel.value) || fallbackId));
  }

  function refreshAdvisor() {
    const box = document.getElementById("advisor-student-timer-box");
    if (!box) return;
    const sel = document.getElementById("advisor-plan-student-select");
    const fallbackId = typeof advisorSelectedStudentId !== "undefined" ? advisorSelectedStudentId : null;
    renderBox(box, findStudentById((sel && sel.value) || fallbackId));
  }

  function refreshStudent() {
    const el = document.getElementById("student-countdown-text");
    if (!el) return;
    if (typeof hasActiveStudentSubscription !== "undefined" && !hasActiveStudentSubscription) return;
    const stu = findStudentById("s1");
    if (!stu) return;
    const st = getState(stu);
    if (st && el.textContent !== st.shortText) el.textContent = st.shortText;
  }

  function formatText(stu) {
    const st = getState(stu);
    return st ? st.shortText : "۰ روز (فاقد طرح فعال)";
  }

  function tick() {
    refreshSupporter();
    refreshAdvisor();
    refreshStudent();
  }

  window.MetadarsPlanTimer = {
    getState,
    formatText,
    renderBox,
    refreshSupporter,
    refreshAdvisor,
    refreshStudent,
    tick,
  };

  if (window.__metadarsPlanTimerInterval) {
    clearInterval(window.__metadarsPlanTimerInterval);
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", tick);
  } else {
    tick();
  }
  window.__metadarsPlanTimerInterval = setInterval(tick, 1000);
})();
