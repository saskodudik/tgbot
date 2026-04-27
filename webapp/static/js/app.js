(() => {
  const tg = window.Telegram?.WebApp;
  if (tg) {
    tg.ready();
    tg.expand();
  }

  // Показуємо анімацію завантаження тільки один раз при першому открытті
  const hasShownWelcome = sessionStorage.getItem("welcomeAnimationShown");
  if (!hasShownWelcome) {
    sessionStorage.setItem("welcomeAnimationShown", "true");
    // Прихова завантажувач через 2.5 сек
    setTimeout(() => {
      const loadingScreen = document.getElementById("loadingScreen");
      if (loadingScreen) {
        loadingScreen.classList.add("hidden");
      }
    }, 2500);
  } else {
    // Якщо анімація вже була показана, прихуймо завантажувач відразу
    const loadingScreen = document.getElementById("loadingScreen");
    if (loadingScreen) {
      loadingScreen.classList.add("hidden");
    }
  }

  const state = {
    telegramId: null,
    name: "Student",
    username: "",
    isAdmin: false,
    groupId: null,
  };

  const page = document.body.dataset.page;
  const mainAdminId = Number(document.body.dataset.mainAdminId || 0);

  function getUserFromTelegram() {
    const tgUser = tg?.initDataUnsafe?.user;
    if (!tgUser) {
      const initData = tg?.initData;
      if (initData) {
        try {
          const params = new URLSearchParams(initData);
          const rawUser = params.get("user");
          if (rawUser) {
            const parsed = JSON.parse(rawUser);
            state.telegramId = parsed.id || null;
            state.username = parsed.username || "";
            state.name = [parsed.first_name, parsed.last_name].filter(Boolean).join(" ") || "Student";
            console.log("[DEBUG] Got user from initData:", state);
            return;
          }
        } catch (e) {
          console.error("[DEBUG] Error parsing initData:", e);
        }
      }

      // Fallback для дебагу
      const query = new URLSearchParams(window.location.search);
      const queryTelegramId = Number(query.get("telegram_id") || 0);
      if (queryTelegramId) {
        state.telegramId = queryTelegramId;
        state.username = query.get("username") || "";
        state.name = query.get("name") || "Student";
        console.log("[DEBUG] Got user from query params:", state);
        return;
      }
      
      console.error("[DEBUG] No Telegram context found. tg object:", tg);
      return;
    }

    state.telegramId = tgUser.id || null;
    state.username = tgUser.username || "";
    state.name = [tgUser.first_name, tgUser.last_name].filter(Boolean).join(" ") || "Student";
    console.log("[DEBUG] Got user from initDataUnsafe:", state);
  }

  async function api(url, options = {}) {
    const headers = Object.assign({}, options.headers || {});
    if (state.telegramId) {
      headers["X-Telegram-Id"] = String(state.telegramId);
    }

    const response = await fetch(url, { ...options, headers });
    const data = await response.json().catch(() => ({}));

    if (!response.ok || data.ok === false) {
      throw new Error(data.error || data.message || "Request failed");
    }

    return data;
  }

  function setText(id, text) {
    const el = document.getElementById(id);
    if (el) {
      el.textContent = text;
    }
  }

  function showToast(message) {
    const stack = document.getElementById("toastStack");
    if (!stack) return;
    const toast = document.createElement("div");
    toast.className = "toast";
    toast.textContent = message;
    stack.appendChild(toast);
    setTimeout(() => toast.remove(), 2600);
  }

  function formatDateUk(value) {
    if (!value) return "";
    const parsed = new Date(`${value}T00:00:00`);
    if (Number.isNaN(parsed.getTime())) {
      return value;
    }
    return parsed.toLocaleDateString("uk-UA", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
    });
  }

  function toggleBroadcastInputs(modeSelect, imageInput, textArea) {
    if (!modeSelect || !imageInput || !textArea) return;
    const mode = modeSelect.value || "photo_text";
    if (mode === "text") {
      imageInput.classList.add("hidden");
      imageInput.value = "";
    } else {
      imageInput.classList.remove("hidden");
    }
    if (mode === "photo") {
      textArea.placeholder = "Текст не потрібен для цього режиму";
    } else {
      textArea.placeholder = "Текст повідомлення";
    }
  }

  function toggleBroadcastTargetInputs(targetSelect, groupSelect, courseSelect) {
    if (!targetSelect || !groupSelect || !courseSelect) return;
    const target = targetSelect.value || "all";
    groupSelect.classList.toggle("hidden", target !== "group");
    courseSelect.classList.toggle("hidden", target !== "course");
  }

  function readValue(id, fallbackPrompt) {
    const el = document.getElementById(id);
    if (el && "value" in el) {
      return String(el.value || "").trim();
    }
    if (fallbackPrompt) {
      const value = prompt(fallbackPrompt);
      return value ? value.trim() : "";
    }
    return "";
  }

  function readChecked(id) {
    const el = document.getElementById(id);
    if (el && "checked" in el) {
      return Boolean(el.checked);
    }
    return false;
  }

  function applyTheme(theme) {
    const value = theme === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", value);
    try {
      localStorage.setItem("theme", value);
    } catch (_) {
      // no-op
    }
  }

  function initThemeToggle() {
    let saved = "";
    try {
      saved = localStorage.getItem("theme") || "";
    } catch (_) {
      saved = "";
    }
    if (!saved) {
      const tgTheme = tg?.colorScheme === "dark" ? "dark" : "light";
      saved = tgTheme;
    }
    applyTheme(saved);

    const btn = document.getElementById("themeToggleBtn");
    if (btn) {
      btn.addEventListener("click", () => {
        const current = document.documentElement.getAttribute("data-theme") || "light";
        applyTheme(current === "dark" ? "light" : "dark");
        showToast(`Тема: ${current === "dark" ? "Світла" : "Темна"}`);
      });
    }
  }

  function toggleAdminTab() {
    const tab = document.getElementById("adminTab");
    if (!tab) {
      return;
    }

    tab.classList.toggle("hidden", !state.isAdmin);
    const nav = tab.closest(".bottom-nav");
    if (nav) {
      nav.classList.toggle("no-admin", !state.isAdmin);
    }
  }

  function persistIdentityInLinks() {
    if (!state.telegramId) return;

    const links = document.querySelectorAll("a[href^='/']");
    links.forEach((link) => {
      try {
        const url = new URL(link.getAttribute("href"), window.location.origin);
        if (!url.searchParams.get("telegram_id")) {
          url.searchParams.set("telegram_id", String(state.telegramId));
        }
        if (state.name && !url.searchParams.get("name")) {
          url.searchParams.set("name", state.name);
        }
        if (state.username && !url.searchParams.get("username")) {
          url.searchParams.set("username", state.username);
        }
        link.setAttribute("href", `${url.pathname}${url.search}`);
      } catch (_) {
        // no-op
      }
    });
  }

  function ensureRegistrationModal() {
    let modal = document.getElementById("registrationModal");
    if (modal) return modal;

    modal = document.createElement("div");
    modal.className = "modal";
    modal.id = "registrationModal";
    modal.innerHTML = `
      <div class="modal-card">
        <h3 class="section-title">Реєстрація</h3>
        <p class="subtle">Оберіть вашу групу, щоб продовжити.</p>
        <select id="registrationGroupSelect"></select>
        <div class="quick-actions">
          <button id="registrationSaveBtn" class="primary-btn" type="button">Підтвердити</button>
        </div>
      </div>
    `;
    document.body.appendChild(modal);
    return modal;
  }

  async function openRegistrationIfNeeded() {
    if (state.groupId) return;
    if (!state.telegramId) return;

    const modal = ensureRegistrationModal();
    const select = modal.querySelector("#registrationGroupSelect");
    const saveBtn = modal.querySelector("#registrationSaveBtn");

    if (!select || !saveBtn) return;

    try {
      const result = await api("/api/groups");
      const groups = result.groups || [];
      select.innerHTML = "";
      if (!groups.length) {
        const option = document.createElement("option");
        option.value = "";
        option.textContent = "Групи відсутні";
        select.append(option);
      } else {
        groups.forEach((group) => {
          const option = document.createElement("option");
          option.value = String(group.id);
          option.textContent = group.name;
          select.append(option);
        });
      }
    } catch (error) {
      showToast(`Помилка: ${error.message}`);
    }

    modal.classList.add("active");
    saveBtn.onclick = async () => {
      try {
        const groupId = Number(select.value || 0);
        if (!groupId) {
          showToast("Оберіть групу.");
          return;
        }
        await api("/api/settings/group", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ telegram_id: state.telegramId, group_id: groupId }),
        });
        state.groupId = groupId;
        modal.classList.remove("active");
        setText("settingsStatus", "Групу збережено.");
        showToast("Реєстрація завершена.");
      } catch (error) {
        showToast(`Помилка: ${error.message}`);
      }
    };
  }

  async function bootstrapUser() {
    getUserFromTelegram();

    if (!state.telegramId) {
      const errorMsg = "❌ Немає Telegram контексту. Переконайтесь що:\n1. Відкриваєте через кнопку /start у боті\n2. Або передайте telegram_id у URL (?telegram_id=ИД)";
      setText("userMeta", errorMsg);
      console.error("[DEBUG] No telegramId found. State:", state);
      throw new Error("telegram_id is required");
    }

    console.log("[DEBUG] Bootstrap user with:", { telegramId: state.telegramId, name: state.name });

    const params = new URLSearchParams({
      telegram_id: String(state.telegramId),
      name: state.name,
    });

    console.log("[DEBUG] Calling /api/me with params:", params.toString());
    
    try {
      const payload = await api(`/api/me?${params.toString()}`);
      console.log("[DEBUG] /api/me response:", payload);
      
      state.isAdmin = Boolean(payload.is_admin);
      state.groupId = payload.user?.group_id || null;

      if (document.getElementById("userMeta")) {
        const usernamePart = state.username ? ` (@${state.username})` : "";
        setText("userMeta", `${state.name}${usernamePart}`);
      }

      persistIdentityInLinks();
      toggleAdminTab();
    } catch (error) {
      console.error("[DEBUG] Error in bootstrapUser:", error);
      throw error;
    }
  }

  async function loadGroupsToSelects(selectIds) {
    const result = await api("/api/groups");
    const groups = result.groups || [];

    selectIds.forEach((id) => {
      const select = document.getElementById(id);
      if (!select) {
        return;
      }

      select.innerHTML = "";
      if (!groups.length) {
        const option = document.createElement("option");
        option.value = "";
        option.textContent = "Групи відсутні";
        select.append(option);
        return;
      }

      groups.forEach((group) => {
        const option = document.createElement("option");
        option.value = String(group.id);
        option.textContent = group.name;
        select.append(option);
      });

      if (state.groupId && selectIds.includes("groupSelect")) {
        select.value = String(state.groupId);
      }
    });
  }

  async function initSettingsPage() {
    await loadGroupsToSelects(["groupSelect"]);

    const button = document.getElementById("saveGroupBtn");
    const select = document.getElementById("groupSelect");
    if (!button || !select) {
      return;
    }

    button.addEventListener("click", async () => {
      try {
        const groupId = Number(select.value);
        if (!groupId) {
          throw new Error("Оберіть групу");
        }

        await api("/api/settings/group", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ telegram_id: state.telegramId, group_id: groupId }),
        });

        state.groupId = groupId;
        setText("settingsStatus", "Групу збережено.");
      } catch (error) {
        setText("settingsStatus", `Помилка: ${error.message}`);
      }
    });
  }

  async function initSchedulePage() {
    const lessonsPanel = document.getElementById("lessonsPanel");
    const bellsPanel = document.getElementById("bellsPanel");
    const tabLessons = document.getElementById("tabLessons");
    const tabBells = document.getElementById("tabBells");

    function activateTab(target) {
      const lessonsActive = target === "lessons";
      lessonsPanel?.classList.toggle("hidden", !lessonsActive);
      lessonsPanel?.classList.toggle("active-panel", lessonsActive);
      bellsPanel?.classList.toggle("hidden", lessonsActive);
      bellsPanel?.classList.toggle("active-panel", !lessonsActive);
      tabLessons?.classList.toggle("active", lessonsActive);
      tabBells?.classList.toggle("active", !lessonsActive);
    }

    async function loadScheduleForGroup() {
      setText("scheduleTitle", "Розклад");

      try {
        const params = new URLSearchParams({ telegram_id: String(state.telegramId) });
        const data = await api(`/api/schedule?${params.toString()}`);
        const imagePath = data.schedule?.image_path;

        const container = document.getElementById("schedulePreview");
        if (container && imagePath) {
          container.innerHTML = `<img src="${imagePath}" alt="Розклад занять" />`;
        }
        setText("scheduleStatus", "Розклад занять завантажено.");
      } catch (error) {
        const container = document.getElementById("schedulePreview");
        if (container) {
          if (error.message === "group_not_selected") {
            container.innerHTML = "<p>Виберіть групу, щоб побачити розклад.</p>";
          } else {
            container.innerHTML = "<p>Фото розкладу відсутнє.</p>";
          }
        }
        setText(
          "scheduleStatus",
          error.message === "group_not_selected"
            ? "Виберіть групу у вкладці Налаштування."
            : `Помилка: ${error.message}`
        );
      }
    }

    async function loadBellSchedule() {
      const container = document.getElementById("bellSchedulePreview");
      try {
        const data = await api("/api/bell_schedule");
        const imagePath = data.bell_schedule?.image_path;
        if (container && imagePath) {
          container.innerHTML = `<img src="${imagePath}" alt="Розклад дзвінків" />`;
        }
        setText("scheduleStatus", "Розклад дзвінків завантажено.");
      } catch (error) {
        if (container) {
          container.innerHTML = "<p>Фото розкладу дзвінків відсутнє.</p>";
        }
        setText("scheduleStatus", `Помилка: ${error.message}`);
      }
    }

    tabLessons?.addEventListener("click", () => {
      activateTab("lessons");
    });

    tabBells?.addEventListener("click", async () => {
      activateTab("bells");
      await loadBellSchedule();
    });

    activateTab("lessons");

    if (!state.groupId) {
      const container = document.getElementById("schedulePreview");
      if (container) {
        container.innerHTML = "<p>Виберіть групу, щоб побачити розклад.</p>";
      }
      setText("scheduleTitle", "Розклад занять");
      setText("scheduleStatus", "Виберіть групу у вкладці Налаштування.");
      return;
    }

    await loadScheduleForGroup();
  }

  async function initChangesPage() {
    const container = document.getElementById("changesPreview");
    try {
      const data = await api("/api/changes");
      const imagePath = data.changes?.image_path;
      const dayFor = data.changes?.day_for;
      if (container && imagePath) {
        const label = dayFor ? `Зміни на ${dayFor}` : "Актуальні зміни";
        container.innerHTML = `<p>${label}</p><img src="${imagePath}" alt="Зміни на завтра" />`;
      }
      setText("changesStatus", "Зміни завантажено.");
    } catch (error) {
      if (container) {
        container.innerHTML = "<p>Зміни ще не опубліковано.</p>";
      }
      setText("changesStatus", `Помилка: ${error.message}`);
    }
  }

  async function initAdminPage() {
    if (!state.isAdmin) {
      setText("adminStatus", "Доступ заборонено. Ви не адміністратор.");
      return;
    }

    const addAdminCard = document.getElementById("addAdminCard");
    if (addAdminCard) {
      addAdminCard.classList.toggle("hidden", state.telegramId !== mainAdminId);
    }

    const groupSelectIds = ["deleteGroupSelect", "scheduleGroupSelect", "broadcastGroupSelect"];
    await loadGroupsToSelects(groupSelectIds);

    async function refreshBellPreview() {
      const bellPreview = document.getElementById("bellAdminPreview");
      if (!bellPreview) return;
      try {
        const data = await api("/api/bell_schedule");
        bellPreview.innerHTML = `<img src="${data.bell_schedule.image_path}" alt="Розклад дзвінків" />`;
      } catch (error) {
        bellPreview.innerHTML = "<p>Фото розкладу дзвінків не завантажено.</p>";
      }
    }

    async function refreshChangesPreview() {
      const changesPreview = document.getElementById("changesAdminPreview");
      if (!changesPreview) return;
      try {
        const data = await api("/api/changes");
        changesPreview.innerHTML = `<img src="${data.changes.image_path}" alt="Зміни на завтра" />`;
      } catch (error) {
        changesPreview.innerHTML = "<p>Фото змін не завантажено.</p>";
      }
    }

    document.getElementById("addGroupBtn")?.addEventListener("click", async () => {
      const input = document.getElementById("newGroupName");
      const name = input?.value?.trim();
      if (!name) {
        showToast("Введіть назву групи.");
        return;
      }

      try {
        await api("/api/admin/groups", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name, telegram_id: state.telegramId }),
        });
        if (input) input.value = "";
        await loadGroupsToSelects(groupSelectIds);
        showToast("Групу додано.");
      } catch (error) {
        showToast(`Помилка: ${error.message}`);
      }
    });

    document.getElementById("addAdminBtn")?.addEventListener("click", async () => {
      const input = document.getElementById("newAdminId");
      const rawId = input?.value?.trim();
      const adminId = Number(rawId || 0);
      if (!adminId) {
        showToast("Введіть Telegram ID.");
        return;
      }

      try {
        await api("/api/admins", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ telegram_id: adminId }),
        });
        if (input) input.value = "";
        showToast("Адміна додано.");
      } catch (error) {
        showToast(`Помилка: ${error.message}`);
      }
    });

    document.getElementById("listAdminsBtn")?.addEventListener("click", async () => {
      try {
        const data = await api("/api/admins");
        const container = document.getElementById("adminsListContainer");
        if (container) {
          if (!container.classList.contains("hidden")) {
            container.classList.add("hidden");
            showToast("Список адмінів закрито.");
            return;
          }
          container.classList.remove("hidden");
          container.innerHTML = data.admins
            .map((admin) => {
              const name = admin.name ? ` — ${admin.name}` : " — без профілю";
              const isMainAdmin = admin.telegram_id === mainAdminId;
              const canRemove = state.telegramId === mainAdminId && !isMainAdmin;
              const removeBtn = canRemove
                ? `<button class="icon-btn admin-remove-btn" data-admin-id="${admin.telegram_id}" type="button" aria-label="Remove admin"><i data-lucide="trash-2"></i></button>`
                : "";
              return `<div class="settings-item"><div>${admin.telegram_id}${name}</div>${removeBtn}</div>`;
            })
            .join("");
        }
        showToast("Список адмінів оновлено.");
        if (window.lucide?.createIcons) {
          window.lucide.createIcons();
        }
      } catch (error) {
        showToast(`Помилка: ${error.message}`);
      }
    });

    document.getElementById("adminsListContainer")?.addEventListener("click", async (event) => {
      const btn = event.target.closest(".admin-remove-btn");
      if (!btn) return;
      const adminId = Number(btn.dataset.adminId || 0);
      if (!adminId) return;

      try {
        await api(`/api/admins/${adminId}`, { method: "DELETE" });
        showToast("Адміна видалено.");
        btn.closest(".settings-item")?.remove();
      } catch (error) {
        showToast(`Помилка: ${error.message}`);
      }
    });

    document.getElementById("deleteGroupBtn")?.addEventListener("click", async () => {
      const select = document.getElementById("deleteGroupSelect");
      const groupId = Number(select?.value || 0);
      if (!groupId) {
        showToast("Оберіть групу для видалення.");
        return;
      }

      try {
        await api(`/api/admin/groups/${groupId}?telegram_id=${state.telegramId}`, { method: "DELETE" });
        await loadGroupsToSelects(groupSelectIds);
        showToast("Групу видалено.");
      } catch (error) {
        showToast(`Помилка: ${error.message}`);
      }
    });

    document.getElementById("uploadScheduleBtn")?.addEventListener("click", async () => {
      const groupId = Number(document.getElementById("scheduleGroupSelect")?.value || 0);
      const fileInput = document.getElementById("scheduleImageInput");
      const file = fileInput?.files?.[0];

      if (!groupId || !file) {
        showToast("Оберіть групу та файл.");
        return;
      }

      try {
        const formData = new FormData();
        formData.append("telegram_id", String(state.telegramId));
        formData.append("group_id", String(groupId));
        formData.append("image", file);

        const resp = await api("/admin/upload_schedule", { method: "POST", body: formData });
        showToast(resp.message || "Розклад успішно завантажено");
        if (fileInput) fileInput.value = "";
      } catch (error) {
        showToast(`Помилка: ${error.message}`);
      }
    });

    document.getElementById("deleteScheduleBtn")?.addEventListener("click", async () => {
      const groupId = Number(document.getElementById("scheduleGroupSelect")?.value || 0);
      if (!groupId) {
        showToast("Оберіть групу для видалення.");
        return;
      }

      try {
        await api("/admin/delete_schedule", {
          method: "DELETE",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ telegram_id: state.telegramId, group_id: groupId }),
        });
        showToast("Розклад видалено.");
      } catch (error) {
        showToast(`Помилка: ${error.message}`);
      }
    });

    document.getElementById("uploadBellBtn")?.addEventListener("click", async () => {
      const fileInput = document.getElementById("bellImageInput");
      const file = fileInput?.files?.[0];
      if (!file) {
        showToast("Оберіть файл для розкладу дзвінків.");
        return;
      }

      try {
        const formData = new FormData();
        formData.append("telegram_id", String(state.telegramId));
        formData.append("image", file);

        const resp = await api("/admin/upload_bell_schedule", { method: "POST", body: formData });
        showToast(resp.message || "Розклад дзвінків успішно завантажено");
        if (fileInput) fileInput.value = "";
        await refreshBellPreview();
      } catch (error) {
        showToast(`Помилка: ${error.message}`);
      }
    });

    document.getElementById("uploadChangesBtn")?.addEventListener("click", async () => {
      const fileInput = document.getElementById("changesImageInput");
      const file = fileInput?.files?.[0];
      if (!file) {
        showToast("Оберіть файл для змін.");
        return;
      }

      try {
        const formData = new FormData();
        formData.append("telegram_id", String(state.telegramId));
        formData.append("image", file);

        const resp = await api("/admin/upload_changes", { method: "POST", body: formData });
        showToast(resp.message || "Зміни успішно завантажено");
        if (fileInput) fileInput.value = "";
        await refreshChangesPreview();
      } catch (error) {
        showToast(`Помилка: ${error.message}`);
      }
    });

    document.getElementById("deleteBellBtn")?.addEventListener("click", async () => {
      try {
        await api("/admin/delete_bell_schedule", {
          method: "DELETE",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ telegram_id: state.telegramId }),
        });
        await refreshBellPreview();
        showToast("Розклад дзвінків видалено.");
      } catch (error) {
        showToast(`Помилка: ${error.message}`);
      }
    });

    document.getElementById("broadcastBtn")?.addEventListener("click", async () => {
      const textArea = document.getElementById("broadcastText");
      const modeSelect = document.getElementById("broadcastMode");
      const targetSelect = document.getElementById("broadcastTarget");
      const groupSelect = document.getElementById("broadcastGroupSelect");
      const courseSelect = document.getElementById("broadcastCourseSelect");
      const imageInput = document.getElementById("broadcastImageInput");
      const text = textArea?.value?.trim();
      const mode = modeSelect?.value || "photo_text";
      const target = targetSelect?.value || "all";
      const groupId = Number(groupSelect?.value || 0);
      const course = Number(courseSelect?.value || 0);
      const imageFile = imageInput?.files?.[0];

      try {
        if (target === "group" && !groupId) {
          showToast("Оберіть групу для розсилки.");
          return;
        }
        if (target === "course" && !course) {
          showToast("Оберіть курс для розсилки.");
          return;
        }

        let result;
        if (mode === "text") {
          if (!text) {
            showToast("Введіть текст для розсилки.");
            return;
          }
          result = await api("/api/admin/broadcast", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              telegram_id: state.telegramId,
              text,
              target,
              group_id: target === "group" ? groupId : undefined,
              course: target === "course" ? course : undefined,
            }),
          });
        } else if (mode === "photo") {
          if (!imageFile) {
            showToast("Оберіть фото для розсилки.");
            return;
          }
          const formData = new FormData();
          formData.append("telegram_id", String(state.telegramId));
          formData.append("image", imageFile);
          formData.append("mode", "photo");
          formData.append("target", target);
          if (target === "group") {
            formData.append("group_id", String(groupId));
          } else if (target === "course") {
            formData.append("course", String(course));
          }
          result = await api("/api/admin/broadcast", { method: "POST", body: formData });
        } else {
          if (!imageFile || !text) {
            showToast("Для фото+текст потрібні і фото, і текст.");
            return;
          }
          const formData = new FormData();
          formData.append("telegram_id", String(state.telegramId));
          formData.append("image", imageFile);
          formData.append("text", text);
          formData.append("mode", "photo_text");
          formData.append("target", target);
          if (target === "group") {
            formData.append("group_id", String(groupId));
          } else if (target === "course") {
            formData.append("course", String(course));
          }
          result = await api("/api/admin/broadcast", { method: "POST", body: formData });
        }
        if (textArea) textArea.value = "";
        if (imageInput) imageInput.value = "";
        showToast(`Розсилку виконано: ${result.sent}/${result.total}.`);
      } catch (error) {
        showToast(`Помилка: ${error.message}`);
      }
    });

    const modeSelect = document.getElementById("broadcastMode");
    const imageInput = document.getElementById("broadcastImageInput");
    const textArea = document.getElementById("broadcastText");
    if (modeSelect && imageInput && textArea) {
      toggleBroadcastInputs(modeSelect, imageInput, textArea);
      modeSelect.addEventListener("change", () => toggleBroadcastInputs(modeSelect, imageInput, textArea));
    }

    const targetSelect = document.getElementById("broadcastTarget");
    const groupSelect = document.getElementById("broadcastGroupSelect");
    const courseSelect = document.getElementById("broadcastCourseSelect");
    if (targetSelect && groupSelect && courseSelect) {
      toggleBroadcastTargetInputs(targetSelect, groupSelect, courseSelect);
      targetSelect.addEventListener("change", () =>
        toggleBroadcastTargetInputs(targetSelect, groupSelect, courseSelect)
      );
    }

    await refreshBellPreview();
    await refreshChangesPreview();
  }

  function initStudentAdminActions() {
    const listBtn = document.getElementById("listStudentsBtn");
    if (listBtn) {
      listBtn.addEventListener("click", async () => {
        try {
          const container = document.getElementById("studentsListContainer");
          if (container && !container.classList.contains("hidden")) {
            container.classList.add("hidden");
            showToast("Список студентів закрито.");
            return;
          }

          const data = await api("/api/students");
          if (container) {
            container.classList.remove("hidden");
            container.innerHTML = data.students
              .map(
                (s) =>
                  `<div class="settings-item"><div>${s.first_name} ${s.last_name}</div><div class="hint">ID ${s.id} - TG ${s.telegram_id} - ${s.group_name || "без групи"}</div></div>`
              )
              .join("");
          }
          showToast("Список студентів оновлено.");
        } catch (error) {
          showToast(`Помилка: ${error.message}`);
        }
      });
    }

    // about button is handled on settings page
  }

  function initSettingsExtras() {
    const aboutBtn = document.getElementById("aboutBtn");
    if (aboutBtn) {
      aboutBtn.addEventListener("click", async () => {
        try {
          const data = await api("/api/about");
          const container = document.getElementById("aboutContainer");
          if (container) {
            if (!container.classList.contains("hidden")) {
              container.classList.add("hidden");
              showToast("Блок закрито.");
              return;
            }
            container.innerHTML = `Версія: ${data.version}<br>Підтримка: ${data.support}<br>Політика: ${data.policy}`;
            container.classList.remove("hidden");
            showToast("Інформація про додаток оновлена.");
          } else {
            showToast(`Версія: ${data.version}`);
          }
        } catch (error) {
          showToast(`Помилка: ${error.message}`);
        }
      });
    }
  }

  async function initHomePage() {
    const weekTypeCard = document.getElementById("weekTypeCard");
    const weekTypeInfoHome = document.getElementById("weekTypeInfoHome");
    const weekTypeQuickLabel = document.getElementById("weekTypeQuickLabel");
    if (!weekTypeCard || !weekTypeInfoHome || !weekTypeQuickLabel) {
      return;
    }

    let loaded = false;

    weekTypeCard.addEventListener("click", async (event) => {
      event.preventDefault();
      const isHidden = weekTypeInfoHome.classList.contains("hidden");
      weekTypeInfoHome.classList.toggle("hidden", !isHidden);

      if (!isHidden || loaded) {
        return;
      }

      try {
        const data = await api("/api/week_type");
        const weekInfo = data.week_info;
        weekTypeQuickLabel.textContent = weekInfo
          ? `Зараз ${weekInfo.current_label}.`
          : "Статус тижня Ч/З недоступний.";
        loaded = true;
      } catch (error) {
        weekTypeQuickLabel.textContent = "Не вдалося завантажити статус Ч/З.";
      }
    });
  }

  async function init() {
    if (window.lucide?.createIcons) {
      window.lucide.createIcons();
    }
    initThemeToggle();

    try {
      await bootstrapUser();
      await openRegistrationIfNeeded();

      if (!state.telegramId) {
        return;
      }

      if (page === "settings") {
        await initSettingsPage();
        initSettingsExtras();
      } else if (page === "home") {
        await initHomePage();
      } else if (page === "changes") {
        await initChangesPage();
      } else if (page === "schedule") {
        await initSchedulePage();
      } else if (page === "admin") {
        await initAdminPage();
        initStudentAdminActions();
      }
    } catch (error) {
      const target =
        document.getElementById("userMeta") ||
        document.getElementById("settingsStatus") ||
        document.getElementById("scheduleStatus") ||
        document.getElementById("adminStatus");

      if (target) {
        target.textContent = `Помилка: ${error.message}`;
      }
    }

    document.body.classList.add("is-ready");
  }

  init();
})();
