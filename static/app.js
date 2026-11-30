(() => {
  const state = {
    urlValid: false,
    isPlaylistOnly: false,
    playlistId: "",
    normalizedUrl: "",
    lastCompletedDir: "",
    mode: "full",
    format: "mp4",
    duration: 0,
    downloading: false,
    queueRunning: false,
    queueStopRequested: false,
    taskId: null,
    pollTimer: null,
    infoTimer: null,
    lastFetchedUrl: "",
    ytdlpInstalled: true,
    ffmpegInstalled: true,
    installPollTimer: null,
    playlistEntries: [],
    queue: [],
    availableSubtitles: [],
    selectedSubLangs: new Set(["zh-Hant"]),
  };

  const $ = (id) => document.getElementById(id);
  const urlInput = $("urlInput");
  const pasteBtn = $("pasteBtn");
  const clearBtn = $("clearBtn");
  const urlFeedback = $("urlFeedback");
  const loadPlaylistBtn = $("loadPlaylistBtn");
  const previewCard = $("previewCard");
  const previewThumb = $("previewThumb");
  const previewDuration = $("previewDuration");
  const previewTitle = $("previewTitle");
  const previewChannel = $("previewChannel");
  const themeBtn = $("themeBtn");
  const iconMoon = $("iconMoon");
  const iconSun = $("iconSun");

  const playlistPanel = $("playlistPanel");
  const playlistTitle = $("playlistTitle");
  const playlistCount = $("playlistCount");
  const playlistList = $("playlistList");
  const playlistSelectedInfo = $("playlistSelectedInfo");
  const plSelectAllBtn = $("plSelectAllBtn");
  const plDeselectAllBtn = $("plDeselectAllBtn");
  const plCloseBtn = $("plCloseBtn");
  const plAddQueueBtn = $("plAddQueueBtn");

  const segBtns = document.querySelectorAll(".seg-btn");
  const segmentPanel = $("segmentPanel");
  const timelineWrap = $("timelineWrap");
  const startSlider = $("startSlider");
  const endSlider = $("endSlider");
  const sliderRange = $("sliderRange");
  const timelineStartLbl = $("timelineStartLbl");
  const timelineEndLbl = $("timelineEndLbl");
  const timelineSpanLbl = $("timelineSpanLbl");
  const startInput = $("startInput");
  const endInput = $("endInput");
  const timeFeedback = $("timeFeedback");

  const formatCards = document.querySelectorAll(".format-card");
  const qualityWrap = $("qualityWrap");
  const qualitySelect = $("qualitySelect");
  const thumbToggle = $("thumbToggle");
  const subToggle = $("subToggle");
  const subSummary = $("subSummary");
  const subPanel = $("subPanel");
  const subFilterInput = $("subFilterInput");
  const subClearBtn = $("subClearBtn");
  const subLangGrid = $("subLangGrid");

  const filenameInput = $("filenameInput");
  const extBadge = $("extBadge");
  const outputDirInput = $("outputDirInput");
  const browseBtn = $("browseBtn");

  const downloadBtn = $("downloadBtn");
  const addQueueBtn = $("addQueueBtn");
  const cancelBtn = $("cancelBtn");
  const progressArea = $("progressArea");
  const progressPhase = $("progressPhase");
  const progressStat = $("progressStat");
  const progressFill = $("progressFill");
  const progressSub = $("progressSub");

  const noticeBox = $("noticeBox");
  const noticeText = $("noticeText");
  const noticeOpenBtn = $("noticeOpenBtn");
  const appVersionLbl = $("appVersionLbl");

  const queueSection = $("queueSection");
  const queueCountLbl = $("queueCountLbl");
  const queueList = $("queueList");
  const startQueueBtn = $("startQueueBtn");
  const stopQueueBtn = $("stopQueueBtn");
  const clearDoneQueueBtn = $("clearDoneQueueBtn");

  const historyBtn = $("historyBtn");
  const historyModal = $("historyModal");
  const closeHistoryBtn = $("closeHistoryBtn");
  const historyList = $("historyList");
  const clearHistoryBtn = $("clearHistoryBtn");

  const conflictModal = $("conflictModal");
  const closeConflictBtn = $("closeConflictBtn");
  const conflictDesc = $("conflictDesc");
  const conflictRenameBtn = $("conflictRenameBtn");
  const conflictOverwriteBtn = $("conflictOverwriteBtn");
  const conflictCancelBtn = $("conflictCancelBtn");

  const appUpdateModal = $("appUpdateModal");
  const closeAppUpdateBtn = $("closeAppUpdateBtn");
  const appUpdateDesc = $("appUpdateDesc");
  const appUpdateNotes = $("appUpdateNotes");
  const appUpdateStatus = $("appUpdateStatus");
  const appUpdateYesBtn = $("appUpdateYesBtn");
  const appUpdateNoBtn = $("appUpdateNoBtn");

  const envBtn = $("envBtn");
  const envDot = $("envDot");
  const envModal = $("envModal");
  const closeModalBtn = $("closeModalBtn");
  const ytdlpStatus = $("ytdlpStatus");
  const ytdlpBadge = $("ytdlpBadge");
  const ffmpegStatus = $("ffmpegStatus");
  const ffmpegBadge = $("ffmpegBadge");
  const updateMsg = $("updateMsg");
  const setupToolsBtn = $("setupToolsBtn");
  const checkUpdateBtn = $("checkUpdateBtn");
  const installUpdateBtn = $("installUpdateBtn");
  const installProgressArea = $("installProgressArea");
  const installPhase = $("installPhase");
  const installPct = $("installPct");
  const installFill = $("installFill");

  const VIDEO_ID_RE = /^[\w-]{11}$/;
  const PLAYLIST_ID_RE = /^[\w-]{10,}$/;
  const TIME_HMS_RE = /^(\d{2}):([0-5]\d):([0-5]\d)$/;
  const VALID_HOSTS = new Set([
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtu.be",
  ]);

  function validateYouTubeUrl(raw) {
    const trimmed = (raw || "").trim();
    if (!trimmed) return { valid: false, empty: true, isPlaylistOnly: false, playlistId: "" };
    const candidate = /^https?:\/\//i.test(trimmed) ? trimmed : "https://" + trimmed;
    let parsed;
    try {
      parsed = new URL(candidate);
    } catch {
      return { valid: false, empty: false, isPlaylistOnly: false, playlistId: "" };
    }
    const host = parsed.hostname.toLowerCase();
    if (!VALID_HOSTS.has(host)) return { valid: false, empty: false, isPlaylistOnly: false, playlistId: "" };

    const parts = parsed.pathname.split("/").filter(Boolean);
    const listParam = parsed.searchParams.get("list") || "";
    const playlistId = PLAYLIST_ID_RE.test(listParam) ? listParam : "";
    let id = "";

    if (host === "youtu.be" || host === "www.youtu.be") {
      if (parts[0] && VIDEO_ID_RE.test(parts[0])) id = parts[0];
    } else if (parts[0] === "watch") {
      const v = parsed.searchParams.get("v") || "";
      if (VIDEO_ID_RE.test(v)) id = v;
    } else if (parts[0] === "playlist" && playlistId) {
      return {
        valid: true,
        empty: false,
        videoId: "",
        playlistId,
        isPlaylistOnly: true,
        normalized: `https://www.youtube.com/playlist?list=${playlistId}`,
      };
    } else if (["shorts", "embed", "live"].includes(parts[0]) && parts[1] && VIDEO_ID_RE.test(parts[1])) {
      id = parts[1];
    }

    if (!id) return { valid: false, empty: false, isPlaylistOnly: false, playlistId: "" };
    return {
      valid: true,
      empty: false,
      videoId: id,
      playlistId,
      isPlaylistOnly: false,
      normalized: `https://www.youtube.com/watch?v=${id}`,
    };
  }

  function parseTimeToSeconds(str) {
    const s = (str || "").trim();
    const m = s.match(TIME_HMS_RE);
    if (!m) return null;
    return Number(m[1]) * 3600 + Number(m[2]) * 60 + Number(m[3]);
  }

  function formatSecondsHMS(totalSec) {
    const sec = Math.max(0, Math.floor(totalSec));
    const h = Math.floor(sec / 3600);
    const m = Math.floor((sec % 3600) / 60);
    const s = sec % 60;
    const pad = (n) => String(n).padStart(2, "0");
    return `${pad(h)}:${pad(m)}:${pad(s)}`;
  }

  function formatTimeMask(rawValue, isDeleting) {
    const digits = (rawValue || "").replace(/\D/g, "").slice(0, 6);
    if (!digits) return "";
    if (digits.length < 2) return digits;
    if (digits.length === 2) return isDeleting ? digits : `${digits}:`;
    if (digits.length < 4) return `${digits.slice(0, 2)}:${digits.slice(2)}`;
    if (digits.length === 4) {
      return isDeleting
        ? `${digits.slice(0, 2)}:${digits.slice(2)}`
        : `${digits.slice(0, 2)}:${digits.slice(2)}:`;
    }
    return `${digits.slice(0, 2)}:${digits.slice(2, 4)}:${digits.slice(4, 6)}`;
  }

  const DEFAULT_SUBTITLES = [
    { code: "zh-Hant", label: "繁體中文", auto: false },
    { code: "zh-Hans", label: "簡體中文", auto: false },
    { code: "en", label: "英文", auto: false },
    { code: "ja", label: "日文", auto: false },
    { code: "ko", label: "韓文", auto: false },
  ];

  function getActiveSubtitleList() {
    return state.availableSubtitles.length ? state.availableSubtitles : DEFAULT_SUBTITLES;
  }

  function updateSubSummary() {
    if (!subToggle.checked) {
      subSummary.textContent = state.availableSubtitles.length
        ? `此影片提供 ${state.availableSubtitles.length} 種語言字幕`
        : "";
      return;
    }
    const count = state.selectedSubLangs.size;
    subSummary.textContent = count > 0 ? `已選 ${count} 種語言` : "請至少勾選一種語言";
  }

  function renderSubtitleOptions() {
    const list = getActiveSubtitleList();
    const kw = (subFilterInput.value || "").trim().toLowerCase();
    subLangGrid.innerHTML = "";

    const filtered = list.filter((item) => {
      if (!kw) return true;
      return item.label.toLowerCase().includes(kw) || item.code.toLowerCase().includes(kw);
    });

    if (!filtered.length) {
      subLangGrid.innerHTML = '<span class="hint-text">找不到符合的字幕語言</span>';
      updateSubSummary();
      return;
    }

    filtered.forEach((item) => {
      const chip = document.createElement("label");
      const isSelected = state.selectedSubLangs.has(item.code);
      chip.className = `sub-chip${isSelected ? " selected" : ""}`;

      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = isSelected;
      cb.disabled = state.downloading || state.queueRunning;
      cb.addEventListener("change", () => {
        if (cb.checked) {
          state.selectedSubLangs.add(item.code);
        } else {
          state.selectedSubLangs.delete(item.code);
        }
        chip.classList.toggle("selected", cb.checked);
        updateSubSummary();
      });

      const txt = document.createElement("span");
      txt.textContent = item.label === item.code ? item.code : `${item.label} (${item.code})`;
      chip.append(cb, txt);

      if (item.auto) {
        const autoTag = document.createElement("span");
        autoTag.className = "sub-auto-tag";
        autoTag.textContent = "自動";
        chip.appendChild(autoTag);
      }

      subLangGrid.appendChild(chip);
    });

    updateSubSummary();
  }

  function setAvailableSubtitles(subs) {
    state.availableSubtitles = Array.isArray(subs) ? subs : [];
    const list = getActiveSubtitleList();
    const validCodes = new Set(list.map((s) => s.code));
    const kept = [...state.selectedSubLangs].filter((c) => validCodes.has(c));
    if (kept.length > 0) {
      state.selectedSubLangs = new Set(kept);
    } else if (list.length > 0) {
      const preferred = ["zh-Hant", "zh-TW", "zh-HK", "zh-Hans", "zh-CN", "zh", "en"];
      const match = preferred.find((c) => validCodes.has(c)) || list[0].code;
      state.selectedSubLangs = new Set([match]);
    } else {
      state.selectedSubLangs = new Set();
    }
    renderSubtitleOptions();
  }

  function getSubtitlePayload() {
    const langs = [...state.selectedSubLangs];
    const list = getActiveSubtitleList();
    const byCode = new Map(list.map((s) => [s.code, s]));
    let hasManual = false;
    let hasAuto = false;
    langs.forEach((c) => {
      const item = byCode.get(c);
      if (item && item.auto) {
        hasAuto = true;
      } else {
        hasManual = true;
      }
    });
    return {
      enabled: subToggle.checked && langs.length > 0,
      langs,
      has_manual: hasManual,
      has_auto: hasAuto,
    };
  }

  const CONNECTION_HINT = "請檢查網路狀態或終端機視窗是否不小心關閉。";

  function showNotice(type, text, showOpenFolder = false) {
    noticeBox.className = `notice ${type}`;
    noticeText.textContent = text;
    noticeOpenBtn.classList.toggle("hidden", !showOpenFolder);
    noticeBox.classList.remove("hidden");
  }

  function hideNotice() {
    noticeBox.classList.add("hidden");
  }

  function validateTimes() {
    if (state.mode !== "segment") {
      startInput.classList.remove("invalid");
      endInput.classList.remove("invalid");
      return true;
    }
    const s = parseTimeToSeconds(startInput.value);
    const e = parseTimeToSeconds(endInput.value);

    startInput.classList.toggle("invalid", s === null);
    endInput.classList.toggle("invalid", e === null);

    if (s === null || e === null) {
      timeFeedback.textContent = "時間格式不正確，請輸入完整的 hh:mm:ss（分與秒須在 00–59 之間）。";
      timeFeedback.className = "time-hint err";
      return false;
    }
    if (state.duration > 0 && s >= state.duration) {
      startInput.classList.add("invalid");
      timeFeedback.textContent = `開始時間超出影片總長度（${formatSecondsHMS(state.duration)}）。`;
      timeFeedback.className = "time-hint err";
      return false;
    }
    if (state.duration > 0 && e > state.duration) {
      endInput.classList.add("invalid");
      timeFeedback.textContent = `結束時間超出影片總長度（${formatSecondsHMS(state.duration)}）。`;
      timeFeedback.className = "time-hint err";
      return false;
    }
    if (e <= s) {
      endInput.classList.add("invalid");
      timeFeedback.textContent = "結束時間必須晚於開始時間。";
      timeFeedback.className = "time-hint err";
      return false;
    }

    timeFeedback.textContent = `已選取 ${formatSecondsHMS(e - s)} 片段（可於下方自訂檔名；若留空將自動標註時間區間）。`;
    timeFeedback.className = "time-hint";
    return true;
  }

  function updateSliderVisual() {
    if (state.duration <= 0) return;
    const s = Number(startSlider.value);
    const e = Number(endSlider.value);
    const leftPct = (s / state.duration) * 100;
    const rightPct = (e / state.duration) * 100;
    sliderRange.style.left = `${leftPct}%`;
    sliderRange.style.width = `${Math.max(0, rightPct - leftPct)}%`;
    timelineStartLbl.textContent = formatSecondsHMS(s);
    timelineEndLbl.textContent = formatSecondsHMS(e);
    timelineSpanLbl.textContent = `片段長度 ${formatSecondsHMS(Math.max(0, e - s))}`;
    startSlider.style.zIndex = s >= state.duration * 0.9 ? "4" : "2";
    endSlider.style.zIndex = "3";
  }

  function setupTimeline(durationSec) {
    state.duration = durationSec;
    if (durationSec > 1) {
      timelineWrap.classList.remove("hidden");
      startSlider.max = String(durationSec);
      endSlider.max = String(durationSec);
      const curS = parseTimeToSeconds(startInput.value);
      const curE = parseTimeToSeconds(endInput.value);
      const validS = curS !== null && curS <= durationSec ? curS : 0;
      const validE = curE !== null && curE <= durationSec ? curE : 0;
      startSlider.value = String(validS);
      endSlider.value = String(validE);
      updateSliderVisual();
    } else {
      timelineWrap.classList.add("hidden");
    }
    refreshDownloadButton();
  }

  function toolsReady() {
    return state.ytdlpInstalled && state.ffmpegInstalled;
  }

  function refreshDownloadButton() {
    const timesOk = validateTimes();
    const canSingle = state.urlValid && !state.isPlaylistOnly && timesOk && toolsReady();
    downloadBtn.disabled = state.downloading || state.queueRunning || !canSingle;
    addQueueBtn.disabled = !canSingle;
    startQueueBtn.disabled = state.downloading || state.queueRunning || !toolsReady() || !state.queue.some((q) => q.status === "pending");
  }

  async function fetchVideoInfo(normalizedUrl) {
    if (state.lastFetchedUrl === normalizedUrl) return;
    state.lastFetchedUrl = normalizedUrl;

    previewCard.classList.remove("hidden");
    previewThumb.src = "";
    previewDuration.textContent = "";
    previewTitle.textContent = "正在讀取影片資訊…";
    previewChannel.textContent = "";

    try {
      const resp = await fetch("/api/video-info", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: normalizedUrl }),
      });
      const data = await resp.json();
      if (state.lastFetchedUrl !== normalizedUrl) return;

      if (data.info_available) {
        previewTitle.textContent = data.title || "未命名影片";
        previewChannel.textContent = data.uploader || "";
        if (data.safe_filename || data.title) {
          filenameInput.value = data.safe_filename || data.title;
        }
        if (data.thumbnail) {
          previewThumb.src = data.thumbnail;
        }
        if (data.duration > 0) {
          previewDuration.textContent = formatSecondsHMS(data.duration);
          setupTimeline(data.duration);
        } else {
          previewDuration.textContent = "";
          setupTimeline(0);
        }
        setAvailableSubtitles(data.available_subtitles || []);
      } else {
        previewTitle.textContent = data.message || "無法預覽影片資訊（仍可嘗試下載）";
        previewChannel.textContent = "";
        setupTimeline(0);
        setAvailableSubtitles([]);
      }
    } catch {
      if (state.lastFetchedUrl === normalizedUrl) {
        previewCard.classList.add("hidden");
      }
    }
  }

  async function fetchPlaylistInfo(urlToLoad) {
    playlistPanel.classList.remove("hidden");
    playlistTitle.textContent = "正在讀取播放清單…";
    playlistCount.textContent = "";
    playlistList.innerHTML = "";
    playlistSelectedInfo.textContent = "載入中…";
    plAddQueueBtn.disabled = true;

    try {
      const resp = await fetch("/api/playlist-info", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: urlToLoad }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        playlistTitle.textContent = data.error || "無法讀取播放清單";
        playlistSelectedInfo.textContent = "";
        return;
      }

      state.playlistEntries = data.entries || [];
      playlistTitle.textContent = data.playlist_title || "YouTube 播放清單";
      playlistCount.textContent = `共 ${state.playlistEntries.length} 部`;
      renderPlaylistItems();
      } catch {
        playlistTitle.textContent = "無法讀取播放清單，請檢查網路狀態或終端機視窗是否不小心關閉。";
        playlistSelectedInfo.textContent = "";
      }
  }

  function updatePlaylistSelectedCount() {
    const checked = playlistList.querySelectorAll('input[type="checkbox"]:checked').length;
    playlistSelectedInfo.textContent = `已選取 ${checked} 部影片`;
    plAddQueueBtn.disabled = checked === 0 || !toolsReady();
  }

  function renderPlaylistItems() {
    playlistList.innerHTML = "";
    if (!state.playlistEntries.length) {
      playlistList.innerHTML = '<div class="history-empty">播放清單中沒有可下載的影片。</div>';
      updatePlaylistSelectedCount();
      return;
    }

    state.playlistEntries.forEach((entry, idx) => {
      const lbl = document.createElement("label");
      lbl.className = "pl-item";
      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = true;
      cb.dataset.index = String(idx);
      cb.addEventListener("change", updatePlaylistSelectedCount);

      const titleSpan = document.createElement("span");
      titleSpan.className = "pl-item-title";
      titleSpan.textContent = `${idx + 1}. ${entry.title}`;

      const durSpan = document.createElement("span");
      durSpan.className = "pl-item-dur";
      durSpan.textContent = entry.duration > 0 ? formatSecondsHMS(entry.duration) : "";

      lbl.append(cb, titleSpan, durSpan);
      playlistList.appendChild(lbl);
    });
    updatePlaylistSelectedCount();
  }

  function onUrlChange() {
    const val = urlInput.value;
    clearBtn.classList.toggle("hidden", !val.trim());
    hideNotice();

    const check = validateYouTubeUrl(val);
    state.urlValid = check.valid;
    state.isPlaylistOnly = Boolean(check.isPlaylistOnly);
    state.playlistId = check.playlistId || "";
    state.normalizedUrl = check.normalized || "";

    loadPlaylistBtn.classList.toggle("hidden", !(check.valid && !check.isPlaylistOnly && check.playlistId));

    if (check.empty) {
      urlFeedback.textContent = "";
      urlFeedback.className = "field-feedback";
      previewCard.classList.add("hidden");
      playlistPanel.classList.add("hidden");
      state.lastFetchedUrl = "";
      filenameInput.value = "";
      setupTimeline(0);
      setAvailableSubtitles([]);
    } else if (check.valid && check.isPlaylistOnly) {
      urlFeedback.textContent = "✓ 偵測到 YouTube 播放清單";
      urlFeedback.className = "field-feedback ok";
      previewCard.classList.add("hidden");
      state.lastFetchedUrl = "";
      filenameInput.value = "";
      setupTimeline(0);
      setAvailableSubtitles([]);
      clearTimeout(state.infoTimer);
      state.infoTimer = setTimeout(() => fetchPlaylistInfo(check.normalized), 300);
    } else if (check.valid) {
      urlFeedback.textContent = "✓ 有效的 YouTube 連結";
      urlFeedback.className = "field-feedback ok";
      playlistPanel.classList.add("hidden");
      clearTimeout(state.infoTimer);
      state.infoTimer = setTimeout(() => fetchVideoInfo(check.normalized), 350);
    } else {
      urlFeedback.textContent = "✕ 不是有效的 YouTube 連結";
      urlFeedback.className = "field-feedback err";
      previewCard.classList.add("hidden");
      playlistPanel.classList.add("hidden");
      state.lastFetchedUrl = "";
      setupTimeline(0);
      setAvailableSubtitles([]);
    }

    refreshDownloadButton();
  }

  urlInput.addEventListener("input", onUrlChange);

  loadPlaylistBtn.addEventListener("click", () => {
    if (!state.playlistId) return;
    fetchPlaylistInfo(`https://www.youtube.com/playlist?list=${state.playlistId}`);
  });

  plSelectAllBtn.addEventListener("click", () => {
    playlistList.querySelectorAll('input[type="checkbox"]').forEach((cb) => {
      cb.checked = true;
    });
    updatePlaylistSelectedCount();
  });

  plDeselectAllBtn.addEventListener("click", () => {
    playlistList.querySelectorAll('input[type="checkbox"]').forEach((cb) => {
      cb.checked = false;
    });
    updatePlaylistSelectedCount();
  });

  plCloseBtn.addEventListener("click", () => {
    playlistPanel.classList.add("hidden");
  });

  plAddQueueBtn.addEventListener("click", () => {
    const checkedBoxes = playlistList.querySelectorAll('input[type="checkbox"]:checked');
    let added = 0;
    checkedBoxes.forEach((cb) => {
      const entry = state.playlistEntries[Number(cb.dataset.index)];
      if (!entry) return;
      state.queue.push({
        uid: `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
        url: entry.url,
        title: entry.title,
        filename: entry.safe_filename || "",
        mode: "full",
        start: "",
        end: "",
        format: state.format,
        quality: qualitySelect.value,
        output_dir: outputDirInput.value.trim(),
        subtitles: getSubtitlePayload(),
        thumbnail: thumbToggle.checked,
        status: "pending",
        statusText: "等待中",
      });
      added += 1;
    });
    if (added > 0) {
      playlistPanel.classList.add("hidden");
      renderQueue();
      showNotice("ok", `已將 ${added} 部影片加入下載佇列，點選下方「開始佇列」即可依序下載。`);
    }
  });

  pasteBtn.addEventListener("click", async () => {
    try {
      const text = await navigator.clipboard.readText();
      if (text) {
        urlInput.value = text.trim();
        onUrlChange();
      }
    } catch {
      urlInput.focus();
      showNotice("err", "瀏覽器未授權剪貼簿存取，請直接在輸入框按 Ctrl+V 貼上。");
    }
  });

  clearBtn.addEventListener("click", () => {
    urlInput.value = "";
    onUrlChange();
    urlInput.focus();
  });

  segBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      if (state.downloading || state.queueRunning) return;
      state.mode = btn.dataset.mode;
      segBtns.forEach((b) => {
        const active = b === btn;
        b.classList.toggle("active", active);
        b.setAttribute("aria-checked", String(active));
      });

      const isSeg = state.mode === "segment";
      segmentPanel.classList.toggle("collapsed", !isSeg);
      segmentPanel.setAttribute("aria-hidden", String(!isSeg));
      refreshDownloadButton();
    });
  });

  startSlider.addEventListener("input", () => {
    let s = Number(startSlider.value);
    const e = Number(endSlider.value);
    if (s >= e) {
      s = Math.max(0, e - 1);
      startSlider.value = String(s);
    }
    startInput.value = formatSecondsHMS(s);
    updateSliderVisual();
    refreshDownloadButton();
  });

  endSlider.addEventListener("input", () => {
    const s = Number(startSlider.value);
    let e = Number(endSlider.value);
    if (e <= s) {
      e = Math.min(state.duration, s + 1);
      endSlider.value = String(e);
    }
    endInput.value = formatSecondsHMS(e);
    updateSliderVisual();
    refreshDownloadButton();
  });

  function syncSlidersFromText() {
    if (state.duration > 0) {
      const s = parseTimeToSeconds(startInput.value);
      const e = parseTimeToSeconds(endInput.value);
      if (s !== null && s <= state.duration) startSlider.value = String(s);
      if (e !== null && e <= state.duration) endSlider.value = String(e);
      updateSliderVisual();
    }
    refreshDownloadButton();
  }

  function bindTimeInput(el) {
    el.addEventListener("focus", () => {
      if (el.value === "00:00:00") {
        el.select();
      }
    });

    el.addEventListener("input", (e) => {
      const isDeleting = e.inputType === "deleteContentBackward" || e.inputType === "deleteContentForward";
      const formatted = formatTimeMask(el.value, isDeleting);
      if (el.value !== formatted) {
        el.value = formatted;
      }
      syncSlidersFromText();
    });

    el.addEventListener("blur", () => {
      if (!el.value.trim()) {
        el.value = "00:00:00";
        syncSlidersFromText();
      }
    });
  }

  bindTimeInput(startInput);
  bindTimeInput(endInput);

  formatCards.forEach((card) => {
    card.addEventListener("click", () => {
      if (state.downloading || state.queueRunning) return;
      state.format = card.dataset.format;
      formatCards.forEach((c) => {
        const active = c === card;
        c.classList.toggle("active", active);
        c.setAttribute("aria-checked", String(active));
      });
      qualityWrap.classList.toggle("hidden", state.format !== "mp4");
      extBadge.textContent = `.${state.format}`;
    });
  });

  subToggle.addEventListener("change", () => {
    subPanel.classList.toggle("hidden", !subToggle.checked);
    renderSubtitleOptions();
  });

  subFilterInput.addEventListener("input", renderSubtitleOptions);

  subClearBtn.addEventListener("click", () => {
    state.selectedSubLangs.clear();
    renderSubtitleOptions();
  });

  browseBtn.addEventListener("click", async () => {
    browseBtn.disabled = true;
    try {
      const resp = await fetch("/api/choose-folder", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ current_dir: outputDirInput.value }),
      });
      const data = await resp.json();
      if (data.path) {
        outputDirInput.value = data.path;
      }
    } finally {
      browseBtn.disabled = false;
    }
  });

  async function openFolder(path) {
    const resp = await fetch("/api/open-folder", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path }),
    });
    if (!resp.ok) {
      const data = await resp.json().catch(() => ({}));
      showNotice("err", data.error || "無法開啟該資料夾。");
    }
  }

  async function openFile(path) {
    const resp = await fetch("/api/open-file", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path }),
    });
    if (!resp.ok) {
      const data = await resp.json().catch(() => ({}));
      showNotice("err", data.error || "無法開啟該檔案。");
    }
  }

  noticeOpenBtn.addEventListener("click", () => openFolder(state.lastCompletedDir || outputDirInput.value));

  function setDownloadingUI(active) {
    state.downloading = active;
    urlInput.disabled = active;
    pasteBtn.disabled = active;
    clearBtn.disabled = active;
    startInput.disabled = active;
    endInput.disabled = active;
    startSlider.disabled = active;
    endSlider.disabled = active;
    qualitySelect.disabled = active;
    thumbToggle.disabled = active;
    subToggle.disabled = active;
    subFilterInput.disabled = active;
    subClearBtn.disabled = active;
    filenameInput.disabled = active;
    outputDirInput.disabled = active;
    browseBtn.disabled = active;
    renderSubtitleOptions();

    downloadBtn.textContent = active ? "下載中…" : "開始下載";
    cancelBtn.classList.toggle("hidden", !active);
    refreshDownloadButton();
  }

  function runSingleTaskAndWait(payload, onProgress) {
    return new Promise(async (resolve) => {
      progressArea.classList.remove("hidden");
      progressPhase.textContent = "準備下載…";
      progressStat.textContent = payload.mode === "segment" ? "處理中" : "0%";
      progressFill.style.width = "0%";
      progressFill.classList.toggle("indeterminate", payload.mode === "segment");
      progressSub.textContent = "";

      try {
        const resp = await fetch("/api/download", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await resp.json();
        if (!resp.ok) {
          resolve({ status: "error", error: data.error || "無法啟動下載。" });
          return;
        }
        state.taskId = data.task_id;
        let pollFailCount = 0;
        state.pollTimer = setInterval(async () => {
          if (!state.taskId) return;
          try {
            const pResp = await fetch(`/api/progress?task_id=${encodeURIComponent(state.taskId)}`);
            if (!pResp.ok) return;
            pollFailCount = 0;
            const task = await pResp.json();

            progressPhase.textContent = task.phase || "處理中…";
            if (task.indeterminate) {
              progressFill.classList.add("indeterminate");
              progressStat.textContent = "處理中";
            } else {
              progressFill.classList.remove("indeterminate");
              progressFill.style.width = `${task.percent || 0}%`;
              progressStat.textContent = `${Math.round(task.percent || 0)}%`;
            }

            const subParts = [];
            if (task.speed) subParts.push(`速度 ${task.speed}`);
            if (task.eta) subParts.push(`剩餘 ${task.eta}`);
            progressSub.textContent = subParts.join(" · ");

            if (onProgress) onProgress(task);

            if (["done", "cancelled", "error"].includes(task.status)) {
              clearInterval(state.pollTimer);
              state.pollTimer = null;
              state.taskId = null;
              resolve(task);
            }
          } catch {
            pollFailCount += 1;
            if (pollFailCount >= 3) {
              clearInterval(state.pollTimer);
              state.pollTimer = null;
              state.taskId = null;
              resolve({ status: "error", error: `與本機程式連線中斷，${CONNECTION_HINT}` });
            }
          }
        }, 350);
      } catch {
        resolve({ status: "error", error: `無法連線到本機程式，${CONNECTION_HINT}` });
      }
    });
  }

  function askConflictResolution(conflictInfo) {
    return new Promise((resolve) => {
      conflictDesc.textContent = `資料夾中已存在相同檔名：「${conflictInfo.final_filename}」。\n要自動改存為「${conflictInfo.suggested_filename}」，還是覆蓋原檔案？`;
      conflictRenameBtn.textContent = `自動改名 (${conflictInfo.suggested_name})`;
      conflictModal.classList.remove("hidden");

      const cleanup = (result) => {
        conflictModal.classList.add("hidden");
        conflictRenameBtn.onclick = null;
        conflictOverwriteBtn.onclick = null;
        conflictCancelBtn.onclick = null;
        closeConflictBtn.onclick = null;
        conflictModal.onclick = null;
        resolve(result);
      };

      conflictRenameBtn.onclick = () => cleanup({ action: "rename", name: conflictInfo.suggested_name });
      conflictOverwriteBtn.onclick = () => cleanup({ action: "overwrite" });
      conflictCancelBtn.onclick = () => cleanup({ action: "cancel" });
      closeConflictBtn.onclick = () => cleanup({ action: "cancel" });
      conflictModal.onclick = (e) => {
        if (e.target === conflictModal) cleanup({ action: "cancel" });
      };
    });
  }

  downloadBtn.addEventListener("click", async () => {
    hideNotice();
    if (!validateTimes()) return;

    let chosenFilename = filenameInput.value.trim();
    let overwrite = false;
    const subPayload = getSubtitlePayload();
    const wantThumb = thumbToggle.checked;
    const isMultiFile = Boolean(subPayload.enabled || wantThumb);

    if (chosenFilename) {
      downloadBtn.disabled = true;
      try {
        const chkResp = await fetch("/api/check-filename", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            output_dir: outputDirInput.value.trim(),
            filename: chosenFilename,
            format: state.format,
            multi_file: isMultiFile,
          }),
        });
        if (chkResp.ok) {
          const chk = await chkResp.json();
          if (chk.exists) {
            refreshDownloadButton();
            const decision = await askConflictResolution(chk);
            if (decision.action === "cancel") {
              filenameInput.focus();
              return;
            }
            if (decision.action === "rename") {
              chosenFilename = decision.name;
              filenameInput.value = decision.name;
            } else if (decision.action === "overwrite") {
              overwrite = true;
            }
          }
        }
      } catch {
      }
    }

    const payload = {
      url: state.normalizedUrl || urlInput.value.trim(),
      mode: state.mode,
      start: startInput.value.trim(),
      end: endInput.value.trim(),
      format: state.format,
      quality: qualitySelect.value,
      output_dir: outputDirInput.value.trim(),
      filename: chosenFilename,
      overwrite,
      subtitles: subPayload,
      thumbnail: wantThumb,
    };

    setDownloadingUI(true);
    const result = await runSingleTaskAndWait(payload);
    setDownloadingUI(false);

    if (result.status === "done") {
      state.lastCompletedDir = result.output_dir || outputDirInput.value.trim();
      const nameHint = result.filename ? `「${result.filename}」` : "";
      const folderHint = result.output_dir && result.output_dir !== outputDirInput.value.trim() ? "（已收納於同名資料夾）" : "";
      const warnHint = result.warning ? `（註：${result.warning}）` : "";
      showNotice("ok", `下載完成！${nameHint} 已儲存${folderHint}${warnHint}。`, true);
    } else if (result.status === "cancelled") {
      progressArea.classList.add("hidden");
      showNotice("err", "已取消下載。");
    } else {
      const reason = result.error || "無法完成下載。";
      const suffix = reason.includes("終端機") ? "" : `（${CONNECTION_HINT}）`;
      showNotice("err", `下載失敗：${reason}${suffix}`);
    }
  });

  addQueueBtn.addEventListener("click", () => {
    if (!validateTimes()) return;
    const title = filenameInput.value.trim() || previewTitle.textContent.trim() || urlInput.value.trim();
    state.queue.push({
      uid: `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
      url: state.normalizedUrl || urlInput.value.trim(),
      title,
      filename: filenameInput.value.trim(),
      mode: state.mode,
      start: startInput.value.trim(),
      end: endInput.value.trim(),
      format: state.format,
      quality: qualitySelect.value,
      output_dir: outputDirInput.value.trim(),
      subtitles: getSubtitlePayload(),
      thumbnail: thumbToggle.checked,
      status: "pending",
      statusText: "等待中",
    });
    renderQueue();
    showNotice("ok", `已加入佇列：「${title}」`);
  });

  function renderQueue() {
    queueSection.classList.toggle("hidden", state.queue.length === 0);
    const pendingCount = state.queue.filter((q) => q.status === "pending").length;
    const doneCount = state.queue.filter((q) => q.status === "done").length;
    queueCountLbl.textContent = `共 ${state.queue.length} 項（已完成 ${doneCount} / 待下載 ${pendingCount}）`;

    queueList.innerHTML = "";
    state.queue.forEach((item) => {
      const row = document.createElement("div");
      row.className = "queue-item";

      const main = document.createElement("div");
      main.className = "queue-item-main";
      const t = document.createElement("div");
      t.className = "queue-item-title";
      t.textContent = item.title || item.url;
      const meta = document.createElement("div");
      meta.className = "queue-item-meta";
      const subTag = item.subtitles?.enabled ? " · 含字幕" : "";
      const thumbTag = item.thumbnail ? " · 含封面" : "";
      const segTag = item.mode === "segment" ? ` · ${item.start}~${item.end}` : "";
      meta.textContent = `${item.format.toUpperCase()}${segTag}${thumbTag}${subTag}`;
      main.append(t, meta);

      const right = document.createElement("div");
      right.className = "queue-item-right";
      const badge = document.createElement("span");
      badge.className = `env-badge ${item.status === "done" ? "ok" : item.status === "error" ? "err" : ""}`;
      badge.textContent = item.statusText || "等待中";
      right.appendChild(badge);

      if (item.status !== "running") {
        const rm = document.createElement("button");
        rm.type = "button";
        rm.className = "inline-btn";
        rm.textContent = "移除";
        rm.addEventListener("click", () => {
          state.queue = state.queue.filter((q) => q.uid !== item.uid);
          renderQueue();
        });
        right.appendChild(rm);
      }

      row.append(main, right);
      queueList.appendChild(row);
    });

    startQueueBtn.classList.toggle("hidden", state.queueRunning);
    stopQueueBtn.classList.toggle("hidden", !state.queueRunning);
    refreshDownloadButton();
  }

  startQueueBtn.addEventListener("click", async () => {
    if (state.queueRunning || state.downloading) return;
    hideNotice();
    state.queueRunning = true;
    state.queueStopRequested = false;
    setDownloadingUI(true);
    renderQueue();

    let okCount = 0;
    let errCount = 0;

    for (const item of state.queue) {
      if (state.queueStopRequested) break;
      if (item.status !== "pending") continue;

      item.status = "running";
      item.statusText = "下載中…";
      renderQueue();

      let finalName = item.filename || "";
      const itemMulti = Boolean(item.subtitles?.enabled || item.thumbnail);
      if (finalName) {
        try {
          const chkResp = await fetch("/api/check-filename", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              output_dir: item.output_dir,
              filename: finalName,
              format: item.format,
              multi_file: itemMulti,
            }),
          });
          if (chkResp.ok) {
            const chk = await chkResp.json();
            if (chk.exists && chk.suggested_name) {
              finalName = chk.suggested_name;
            }
          }
        } catch {
        }
      }

      const result = await runSingleTaskAndWait(
        {
          url: item.url,
          mode: item.mode,
          start: item.start,
          end: item.end,
          format: item.format,
          quality: item.quality,
          output_dir: item.output_dir,
          filename: finalName,
          overwrite: false,
          subtitles: item.subtitles,
          thumbnail: Boolean(item.thumbnail),
        },
        (task) => {
          item.statusText = task.indeterminate ? "處理中" : `${Math.round(task.percent || 0)}%`;
          renderQueue();
        }
      );

      if (result.status === "done") {
        item.status = "done";
        item.statusText = "完成";
        okCount += 1;
      } else if (result.status === "cancelled") {
        item.status = "pending";
        item.statusText = "已停止";
        state.queueStopRequested = true;
      } else {
        item.status = "error";
        item.statusText = "失敗";
        errCount += 1;
      }
      renderQueue();
    }

    state.queueRunning = false;
    setDownloadingUI(false);
    renderQueue();

    if (state.queueStopRequested) {
      showNotice("err", `已停止佇列（已完成 ${okCount} 項）。`);
    } else if (errCount > 0) {
      showNotice("err", `佇列執行完畢：成功 ${okCount} 項，失敗 ${errCount} 項。`, okCount > 0);
    } else if (okCount > 0) {
      showNotice("ok", `佇列全部完成！共下載 ${okCount} 項檔案。`, true);
    }
  });

  stopQueueBtn.addEventListener("click", async () => {
    state.queueStopRequested = true;
    if (state.taskId) {
      await fetch("/api/cancel", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ task_id: state.taskId }),
      });
    }
  });

  clearDoneQueueBtn.addEventListener("click", () => {
    state.queue = state.queue.filter((q) => q.status !== "done");
    renderQueue();
  });

  cancelBtn.addEventListener("click", async () => {
    state.queueStopRequested = true;
    if (!state.taskId) return;
    cancelBtn.disabled = true;
    try {
      await fetch("/api/cancel", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ task_id: state.taskId }),
      });
      progressPhase.textContent = "正在取消下載…";
    } finally {
      cancelBtn.disabled = false;
    }
  });

  async function loadHistory() {
    historyList.innerHTML = '<div class="history-empty">載入中…</div>';
    try {
      const resp = await fetch("/api/history");
      const data = await resp.json();
      const items = data.items || [];
      if (!items.length) {
        historyList.innerHTML = '<div class="history-empty">尚無下載紀錄。</div>';
        return;
      }
      historyList.innerHTML = "";
      items.forEach((item) => {
        const row = document.createElement("div");
        row.className = "history-item";

        const main = document.createElement("div");
        main.className = "history-main";
        const name = document.createElement("div");
        name.className = "history-name";
        name.textContent = item.filename || item.title;
        const sub = document.createElement("div");
        sub.className = "history-sub";
        const subMark = item.subtitles ? " · 字幕" : "";
        const thumbMark = item.thumbnail ? " · 封面" : "";
        sub.textContent = `${item.format || ""}${thumbMark}${subMark} · ${item.time || ""}`;
        main.append(name, sub);

        const btns = document.createElement("div");
        btns.className = "history-btns";

        if (item.file_exists && item.filepath) {
          const openF = document.createElement("button");
          openF.type = "button";
          openF.className = "inline-btn";
          openF.textContent = "開啟檔案";
          openF.addEventListener("click", () => openFile(item.filepath));
          btns.appendChild(openF);
        }

        if (item.output_dir) {
          const openD = document.createElement("button");
          openD.type = "button";
          openD.className = "inline-btn";
          openD.textContent = "資料夾";
          openD.addEventListener("click", () => openFolder(item.output_dir));
          btns.appendChild(openD);
        }

        row.append(main, btns);
        historyList.appendChild(row);
      });
    } catch {
      historyList.innerHTML = '<div class="history-empty">無法讀取下載紀錄。</div>';
    }
  }

  historyBtn.addEventListener("click", () => {
    historyModal.classList.remove("hidden");
    loadHistory();
  });

  closeHistoryBtn.addEventListener("click", () => {
    historyModal.classList.add("hidden");
  });

  historyModal.addEventListener("click", (e) => {
    if (e.target === historyModal) historyModal.classList.add("hidden");
  });

  clearHistoryBtn.addEventListener("click", async () => {
    await fetch("/api/history/clear", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    loadHistory();
  });

  async function loadConfig() {
    try {
      const resp = await fetch("/api/config");
      const cfg = await resp.json();
      if (cfg.app_version) {
        appVersionLbl.textContent = `v${cfg.app_version}`;
      }
      if (!outputDirInput.value) {
        outputDirInput.value = cfg.default_output_dir || "";
      }
      state.ytdlpInstalled = Boolean(cfg.yt_dlp_installed);
      state.ffmpegInstalled = Boolean(cfg.ffmpeg_installed);

      if (cfg.yt_dlp_installed) {
        ytdlpStatus.textContent = `版本 ${cfg.yt_dlp_version || "已安裝"}`;
        ytdlpBadge.textContent = "正常";
        ytdlpBadge.className = "env-badge ok";
      } else {
        ytdlpStatus.textContent = "尚未下載（可一鍵從官方取得）";
        ytdlpBadge.textContent = "缺少";
        ytdlpBadge.className = "env-badge err";
      }

      if (cfg.ffmpeg_installed) {
        ffmpegStatus.textContent = cfg.ffmpeg_path;
        ffmpegBadge.textContent = "正常";
        ffmpegBadge.className = "env-badge ok";
      } else {
        ffmpegStatus.textContent = "尚未下載（可一鍵取得官方 LGPL 版）";
        ffmpegBadge.textContent = "缺少";
        ffmpegBadge.className = "env-badge err";
      }

      const missingAny = !cfg.yt_dlp_installed || !cfg.ffmpeg_installed;
      setupToolsBtn.classList.toggle("hidden", !missingAny);
      envDot.className = `status-dot ${missingAny ? "warn" : "ok"}`;

      if (missingAny) {
        const missingNames = [];
        if (!cfg.yt_dlp_installed) missingNames.push("yt-dlp");
        if (!cfg.ffmpeg_installed) missingNames.push("ffmpeg");
        showNotice("err", `首次使用偵測到缺少 ${missingNames.join("、")}，請點選右上角「環境與更新」一鍵從官方來源下載。`);
      } else {
        hideNotice();
      }
      refreshDownloadButton();
    } catch {
      showNotice("err", `無法讀取伺服器設定，${CONNECTION_HINT}`);
    }
  }

  function startInstallPolling() {
    clearInterval(state.installPollTimer);
    installProgressArea.classList.remove("hidden");
    setupToolsBtn.disabled = true;
    checkUpdateBtn.disabled = true;
    installUpdateBtn.disabled = true;

    state.installPollTimer = setInterval(async () => {
      try {
        const resp = await fetch("/api/install-progress");
        const st = await resp.json();
        installPhase.textContent = st.phase || "下載中…";
        installPct.textContent = `${Math.round(st.percent || 0)}%`;
        installFill.style.width = `${st.percent || 0}%`;

        if (st.status === "done") {
          clearInterval(state.installPollTimer);
          state.installPollTimer = null;
          setupToolsBtn.disabled = false;
          checkUpdateBtn.disabled = false;
          installUpdateBtn.disabled = false;
          installUpdateBtn.classList.add("hidden");
          updateMsg.textContent = st.phase || "元件已安裝完成！";
          await loadConfig();
        } else if (st.status === "error") {
          clearInterval(state.installPollTimer);
          state.installPollTimer = null;
          setupToolsBtn.disabled = false;
          checkUpdateBtn.disabled = false;
          installUpdateBtn.disabled = false;
          updateMsg.textContent = `下載失敗：${st.error || "請確認網路連線。"}`;
        }
      } catch {
      }
    }, 350);
  }

  envBtn.addEventListener("click", () => {
    envModal.classList.remove("hidden");
  });

  closeModalBtn.addEventListener("click", () => {
    envModal.classList.add("hidden");
  });

  envModal.addEventListener("click", (e) => {
    if (e.target === envModal) envModal.classList.add("hidden");
  });

  setupToolsBtn.addEventListener("click", async () => {
    updateMsg.textContent = "正在從官方 GitHub 下載缺少的元件至本機 bin/ 資料夾…";
    try {
      const resp = await fetch("/api/install-tools", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          yt_dlp: !state.ytdlpInstalled,
          ffmpeg: !state.ffmpegInstalled,
        }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        updateMsg.textContent = data.error || "無法啟動下載。";
        return;
      }
      startInstallPolling();
    } catch {
      updateMsg.textContent = `與本機伺服器連線失敗，${CONNECTION_HINT}`;
    }
  });

  checkUpdateBtn.addEventListener("click", async () => {
    checkUpdateBtn.disabled = true;
    updateMsg.textContent = "正在查詢官方 GitHub 最新版本…";
    try {
      const resp = await fetch("/api/check-update");
      const data = await resp.json();
      if (!resp.ok) {
        updateMsg.textContent = data.error || "檢查更新失敗。";
      } else {
        updateMsg.textContent = data.message;
        installUpdateBtn.classList.toggle("hidden", !data.need_update);
      }
    } catch {
      updateMsg.textContent = `檢查更新失敗，${CONNECTION_HINT}`;
    } finally {
      checkUpdateBtn.disabled = false;
    }
  });

  installUpdateBtn.addEventListener("click", async () => {
    updateMsg.textContent = "正在從官方 GitHub 下載最新版 yt-dlp.exe…";
    try {
      const resp = await fetch("/api/update-ytdlp", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
      const data = await resp.json();
      if (!resp.ok) {
        updateMsg.textContent = data.error || "無法啟動更新。";
        return;
      }
      startInstallPolling();
    } catch {
      updateMsg.textContent = `更新失敗，${CONNECTION_HINT}`;
    }
  });

  function closeAppUpdateModal() {
    appUpdateModal.classList.add("hidden");
  }

  closeAppUpdateBtn.addEventListener("click", closeAppUpdateModal);
  appUpdateNoBtn.addEventListener("click", closeAppUpdateModal);
  appUpdateModal.addEventListener("click", (e) => {
    if (e.target === appUpdateModal && !appUpdateYesBtn.disabled) {
      closeAppUpdateModal();
    }
  });

  appUpdateYesBtn.addEventListener("click", async () => {
    appUpdateYesBtn.disabled = true;
    appUpdateNoBtn.disabled = true;
    appUpdateStatus.textContent = "正在從 GitHub 下載並更新，請稍候…";
    appUpdateStatus.classList.remove("hidden");

    try {
      const resp = await fetch("/api/app-update-apply", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
      const data = await resp.json();
      if (!resp.ok) {
        appUpdateStatus.textContent = data.error || "更新失敗，請稍後再試。";
        appUpdateYesBtn.disabled = false;
        appUpdateNoBtn.disabled = false;
      } else {
        appUpdateDesc.textContent = data.message || "更新完成！請關閉黑色視窗並重新執行 start.bat。";
        appUpdateStatus.classList.add("hidden");
        appUpdateNotes.classList.add("hidden");
        appUpdateYesBtn.classList.add("hidden");
        appUpdateNoBtn.disabled = false;
        appUpdateNoBtn.textContent = "知道了";
      }
    } catch {
      appUpdateStatus.textContent = `更新失敗，${CONNECTION_HINT}`;
      appUpdateYesBtn.disabled = false;
      appUpdateNoBtn.disabled = false;
    }
  });

  async function checkAppUpdateOnStart() {
    try {
      const resp = await fetch("/api/app-update-check");
      if (!resp.ok) return;
      const data = await resp.json();
      if (!data.configured || !data.has_update) return;

      appUpdateDesc.textContent = `有新版本（v${data.current_version} → v${data.latest_version}），請問要更新嗎？`;
      if (data.notes) {
        appUpdateNotes.textContent = data.notes;
        appUpdateNotes.classList.remove("hidden");
      } else {
        appUpdateNotes.classList.add("hidden");
      }
      appUpdateStatus.classList.add("hidden");
      appUpdateYesBtn.classList.remove("hidden");
      appUpdateYesBtn.disabled = false;
      appUpdateNoBtn.disabled = false;
      appUpdateNoBtn.textContent = "不要";
      appUpdateModal.classList.remove("hidden");
    } catch {
    }
  }

  function applyTheme(theme) {
    const isDark = theme === "dark";
    if (isDark) {
      document.documentElement.setAttribute("data-theme", "dark");
    } else {
      document.documentElement.removeAttribute("data-theme");
    }
    iconMoon.classList.toggle("hidden", isDark);
    iconSun.classList.toggle("hidden", !isDark);
    try {
      localStorage.setItem("yt_d_theme", isDark ? "dark" : "light");
    } catch {
    }
  }

  themeBtn.addEventListener("click", () => {
    const cur = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
    applyTheme(cur === "dark" ? "light" : "dark");
  });

  try {
    const savedTheme = localStorage.getItem("yt_d_theme");
    if (savedTheme === "dark") {
      applyTheme("dark");
    }
  } catch {
  }

  renderSubtitleOptions();
  loadConfig();
  checkAppUpdateOnStart();
})();
