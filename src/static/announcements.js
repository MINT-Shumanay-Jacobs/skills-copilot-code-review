export function initializeAnnouncements(onSessionExpired) {
  const banner = document.getElementById("announcement-banner");
  const feed = document.getElementById("announcement-feed");
  const feedError = document.getElementById("announcement-feed-error");
  const manage = document.getElementById("manage-announcements");
  const dialog = document.getElementById("announcements-dialog");
  const close = document.getElementById("close-announcements");
  const controls = document.getElementById("announcement-controls");
  const overview = document.getElementById("announcement-overview");
  const list = document.getElementById("announcement-list");
  const add = document.getElementById("add-announcement");
  const retry = document.getElementById("retry-announcements");
  const feedback = document.getElementById("announcement-feedback");
  const form = document.getElementById("announcement-form");
  const formTitle = document.getElementById("announcement-form-title");
  const message = document.getElementById("announcement-message");
  const start = document.getElementById("announcement-start");
  const expiration = document.getElementById("announcement-expiration");
  const cancel = document.getElementById("cancel-announcement");
  const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeZone: "UTC" });
  let editingId = null;
  let editorTrigger = null;
  let feedRequest = 0;

  function textElement(tag, text, className) {
    const element = document.createElement(tag);
    element.textContent = text;
    if (className) element.className = className;
    return element;
  }

  function action(label, className, handler) {
    const button = textElement("button", label, className);
    button.type = "button";
    button.addEventListener("click", handler);
    return button;
  }

  async function refreshFeed() {
    const request = ++feedRequest;
    try {
      const response = await fetch("/announcements");
      if (!response.ok) throw new Error(`Feed request failed (${response.status})`);
      const announcements = await response.json();
      if (request !== feedRequest) return;
      feed.replaceChildren(...announcements.map(({ message }) => textElement("li", message)));
      banner.hidden = announcements.length === 0;
      feedError.hidden = true;
    } catch (error) {
      console.error("Could not load announcements:", error);
      if (request !== feedRequest) return;
      banner.hidden = true;
      feedError.hidden = false;
      feedError.textContent = "School announcements could not be loaded.";
    }
  }

  function showFeedback(text, type = "info") {
    feedback.className = `message ${type}`;
    feedback.textContent = text;
  }

  function showOverview() {
    form.hidden = true;
    overview.hidden = false;
    editingId = null;
  }

  function validateEditor() {
    message.setCustomValidity(message.value.trim() ? "" : "Enter an announcement message.");
    expiration.setCustomValidity(start.value && expiration.value && expiration.value < start.value
      ? "Choose an expiration date on or after the start date."
      : "");
  }

  function openEditor(trigger, announcement) {
    editorTrigger = trigger;
    editingId = announcement?.id ?? null;
    formTitle.textContent = editingId ? "Edit announcement" : "New announcement";
    message.value = announcement?.message ?? "";
    start.value = announcement?.start_date ?? "";
    expiration.value = announcement?.expiration_date ?? "";
    validateEditor();
    showFeedback("");
    overview.hidden = true;
    form.hidden = false;
    message.focus();
  }

  function renderList(announcements) {
    list.replaceChildren();
    if (!announcements.length) {
      list.append(textElement("li", "No announcements yet. Create one to share a message.", "announcement-empty"));
      return;
    }
    for (const announcement of announcements) {
      const item = document.createElement("li");
      const status = textElement("span", announcement.status, `announcement-status ${announcement.status.toLowerCase()}`);
      const text = textElement("p", announcement.message, "announcement-text");
      const dates = textElement("p",
        `${announcement.start_date ? `Starts ${dateFormat.format(new Date(announcement.start_date))}` : "No start date"} · Expires ${dateFormat.format(new Date(announcement.expiration_date))}`,
        "announcement-meta");
      const actions = document.createElement("div");
      actions.className = "announcement-actions";
      actions.append(
        action("Edit", "announcement-secondary", (event) => openEditor(event.currentTarget, announcement)),
        action("Delete", "announcement-danger", () => {
          if (window.confirm("Delete this announcement? This cannot be undone.")) {
            saveChange(`/announcements/${announcement.id}`, "DELETE", "Announcement deleted.");
          }
        })
      );
      item.append(status, text, dates, actions);
      list.append(item);
    }
  }

  async function requestManagement(url, options) {
    const response = await fetch(url, options);
    if (response.status === 401) {
      onSessionExpired();
    } else if (!response.ok) {
      throw new Error(`Announcement request failed (${response.status})`);
    }
    return response;
  }

  async function loadList(successMessage) {
    retry.hidden = true;
    list.replaceChildren();
    try {
      const response = await requestManagement("/announcements/manage");
      if (response.ok) {
        renderList(await response.json());
        showFeedback(successMessage ?? "", "success");
      }
    } catch (error) {
      console.error("Could not load the announcement list:", error);
      retry.hidden = false;
      showFeedback(`${successMessage ? `${successMessage} ` : ""}Could not load the list. Select Retry to try again.`, "error");
    }
  }

  async function refreshList() {
    if (controls.disabled) return;
    controls.disabled = true;
    showFeedback("Loading announcements…");
    try {
      await loadList();
    } finally {
      controls.disabled = false;
    }
  }

  async function saveChange(url, method, successMessage, body) {
    if (controls.disabled) return;
    controls.disabled = true;
    showFeedback(method === "DELETE" ? "Deleting announcement…" : "Saving announcement…");
    let saved = false;
    try {
      const response = await requestManagement(url, {
        method,
        ...(body && { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
      });
      if (!response.ok) return;
      saved = true;
      showOverview();
      await Promise.all([loadList(successMessage), refreshFeed()]);
    } catch (error) {
      console.error("Could not change the announcement:", error);
      showFeedback(`Could not ${method === "DELETE" ? "delete" : "save"} the announcement. Please try again.`, "error");
    } finally {
      controls.disabled = false;
      if (dialog.open) (saved ? add : form.hidden ? close : message).focus();
    }
  }

  manage.addEventListener("click", () => {
    dialog.showModal();
    if (!controls.disabled) {
      showOverview();
      refreshList();
    }
  });
  close.addEventListener("click", () => dialog.close());
  retry.addEventListener("click", refreshList);
  add.addEventListener("click", () => openEditor(add));
  cancel.addEventListener("click", () => {
    showOverview();
    showFeedback("");
    editorTrigger.focus();
  });
  form.addEventListener("input", validateEditor);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    saveChange(editingId ? `/announcements/${editingId}` : "/announcements",
      editingId ? "PUT" : "POST", editingId ? "Announcement updated." : "Announcement created.", {
        message: message.value.trim(),
        start_date: start.value || null,
        expiration_date: expiration.value,
      });
  });

  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) refreshFeed();
  });
  refreshFeed();

  return {
    setSignedIn(signedIn) {
      manage.classList.toggle("hidden", !signedIn);
      if (!signedIn) {
        dialog.close();
        showOverview();
        list.replaceChildren();
        form.reset();
        showFeedback("");
      }
    },
  };
}
