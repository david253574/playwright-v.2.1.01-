// ==UserScript==
// @name         X Autonomous Bot Assistant (Local Save)
// @namespace    https://x.com/
// @version      2.3.0
// @description  Autonomous X signup assistant with HeroSMS/TelegramSMS + Python Bot Timer Controller (saves profiles locally to the bot)
// @match        https://x.com/*
// @match        https://twitter.com/*
// @grant        GM_xmlhttpRequest
// @grant        GM.xmlHttpRequest
// @grant        GM_cookie
// @grant        GM.cookie
// @connect      sms.15.204.121.17.nip.io
// @connect      *.vercel.app
// @connect      127.0.0.1
// @connect      localhost
// @run-at       document-idle
// ==/UserScript==

(function() {
  'use strict';

  // === CONFIGURATION ===
  const CONFIG = {
    fullName: "Alex Rivera",
    birthMonth: "May",
    birthDay: "15",
    birthYear: "1998",
    defaultPassword: "07058478793David=.",
    useHeroSMS: true,
    heroSmsBaseUrl: "https://sms.15.204.121.17.nip.io",
    useTelegramBridge: false,
    telegramBridgeUrl: "http://127.0.0.1:8765",
    monitorUrl: "http://127.0.0.1:8766",
    manualPhoneNumber: "",
    defaultWebsite: "",
    setupProfileOnHome: true,
    // Vercel + Supabase Relay (leave empty to use local 127.0.0.1:8765)
    relayUrl: "",
    userToken: ""
  };

  // === STATE ===
  const STATE = {
    activeRentalId: null,
    phoneNumber: null,
    isRequestingNumber: false,
    isPollingCode: false,
    codeFound: false,
    phoneSubmitted: false,
    credsSubmitted: false,
    isDone: false,
    isRunning: false,
    createdUsername: null,
    pollStartTime: 0,
    lastStep: "",
    sessionCookie: "",
    // Monitor state
    heartbeat: 0,
    startTime: Date.now(),
    currentStep: "Waiting for signup page...",
    lastError: null,
    errorCount: 0,
    logs: [],
    panelCollapsed: false,
    lastTelemetryPing: 0,
    authToken: null,
    ct0: null,
    blueprint: null,
    profileSetupDone: false,
    profileSetupStartedAt: 0,
    signupStarted: false,
    sessionCompleteSent: false,
    manualPaused: false,
    botControl: {
      connected: false,
      command: "run",
      sessionId: "",
      browser: "",
      deadlineTs: 0,
      remainingMs: null,
      lastPollAt: 0
    }
  };

  const PERSIST_KEYS = [
    "activeRentalId", "phoneNumber", "codeFound", "credsSubmitted",
    "isDone", "createdUsername", "sessionCookie", "authToken", "ct0", "blueprint",
    "profileSetupDone", "profileSetupStartedAt", "signupStarted"
  ];

  function saveState() {
    try {
      const snap = {};
      for (const k of PERSIST_KEYS) snap[k] = STATE[k];
      sessionStorage.setItem("xam_state_v1", JSON.stringify(snap));
    } catch (e) {}
  }

  function loadState() {
    try {
      const raw = sessionStorage.getItem("xam_state_v1");
      if (!raw) return;
      const snap = JSON.parse(raw);
      for (const k of PERSIST_KEYS) {
        if (k in snap && snap[k] !== undefined && snap[k] !== null) {
          STATE[k] = snap[k];
        }
      }
    } catch (e) {}
  }
  loadState();

  function getConfiguredWebsite() {
    try {
      const saved = (localStorage.getItem("xam_custom_website") || "").trim();
      if (saved) return saved;
    } catch (_) {}
    if (STATE.botControl && STATE.botControl.website) return String(STATE.botControl.website).trim();
    return (CONFIG.defaultWebsite || "").trim();
  }

  function generateRandomIdentity() {
    const firstNames = [
      "Chloe", "Mia", "Sophia", "Hailey", "Emma", "Bella", "Lily", "Zoe", "Maya", "Elena",
      "Ava", "Scarlett", "Harper", "Aria", "Layla", "Ella", "Luna", "Stella", "Nora", "Hazel",
      "Aurora", "Penelope", "Ivy", "Willow", "Claire", "Ruby", "Alice", "Daisy", "Fiona", "Serena",
      "Hannah", "Amber", "Jade", "Brooke", "Sienna", "Grace", "Sofia", "Audrey", "Natalie", "Savannah",
      "Leah", "Clara"
    ];
    const lastNames = [
      "Brooks", "Hayes", "Foster", "Bennett", "Parker", "Reed", "Morgan", "Cooper", "Bailey", "Ward",
      "Coleman", "Jenkins", "Perry", "Powell", "Long", "Patterson", "Hughes", "Flores", "Butler", "Simmons",
      "Bryant", "Griffin", "Russell", "Diaz", "Myers", "Ford", "Hamilton", "Graham", "Wallace", "Woods"
    ];
    const months = [
      "January", "February", "March", "April", "May", "June",
      "July", "August", "September", "October", "November", "December"
    ];
    const FEMALE_BIOS = [
      "18 ☆ college is ruining me",
      "₍^. .^₎♡ soft purrs & sweet thoughts 18 ♡ i reply here ↓",
      "18 ⋆˙⟡ innocent face, mischievous mind ౾ॖ",
      "just an 18yo college girl trying her best ♡ i reply faster here ↓",
      "18 ☆ sleepy college freshman ⋆˙⟡ whispers & sweet secrets ↓",
      "₍^. .^₎ shy 18yo student ♡ always texting back here ↓",
      "18 ⋆ student by day, sweet mess by night ☆ link below ↓",
      "college is tough but i'm sweeter 18 ♡ click below ↓",
      "₍^. .^₎♡ 18 | cute, clumsy & a little needy ☆ say hi ↓",
      "18 ⋆˙⟡ study breaks & cute thoughts ♡ all my secrets below ↓",
      "dorm room diaries 18 ☆ check out the link ↓",
      "₍^. .^₎ soft babygirl vibes 18 ♡ exclusively chatting here ↓",
      "18 ⋆ tired student, sweet sweetheart ♡ let's talk below ↓",
      "18 ☆ too shy for college, just right for you ♡ link ↓",
      "sweet & petite 18 ౾ॖ i'm waiting for you here ↓",
      "18 ⋆˙⟡ college girl by day, cute kitten by night ₍^. .^₎♡ ↓",
      "18 ☆ surviving finals on iced coffee and attention ♡ click below ↓",
      "soft spoken 18yo college girl ♡ your favorite distraction ↓",
      "18 ⋆ sweet smiles & cozy dorm nights ☆ reply here ↓",
      "₍^. .^₎♡ 18 | sweet little secret ↓",
      "18 ⋆ dorm room angel ౾ॖ tap the link below ↓",
      "just 18 ☆ soft blankets & sweet dreams ♡ chat with me ↓"
    ];
    const pick = arr => arr[Math.floor(Math.random() * arr.length)];
    const first = pick(firstNames);
    const last = pick(lastNames);
    const f = first.toLowerCase();
    const l = last.toLowerCase();
    const n2 = Math.floor(10 + Math.random() * 89);
    const n3 = Math.floor(100 + Math.random() * 899);
    const n4 = Math.floor(1000 + Math.random() * 8999);
    const handlePatterns = [
      `${f}_${l}${n2}`,
      `${f}${l}_${n3}`,
      `${f[0]}_${l}${n4}`,
      `${f}${l[0]}_${n4}`,
      `${f}.${l}`.replace(".", "") + `${n3}`
    ];
    const username = pick(handlePatterns).replace(/[^a-z0-9_]/g, "").slice(0, 15);
    return {
      fullName: `${first} ${last}`,
      username,
      birthMonth: pick(months),
      birthDay: String(Math.floor(1 + Math.random() * 28)),
      birthYear: String(Math.floor(1990 + Math.random() * 14)),
      bio: pick(FEMALE_BIOS),
      website: getConfiguredWebsite()
    };
  }

  function ensureIdentity() {
    const activeWebsite = getConfiguredWebsite();
    if (!STATE.blueprint || !STATE.blueprint.fullName || !STATE.blueprint.username) {
      STATE.blueprint = generateRandomIdentity();
      saveState();
    } else if (!STATE.blueprint.bio || (!STATE.blueprint.website && activeWebsite)) {
      const fresh = generateRandomIdentity();
      if (!STATE.blueprint.bio) STATE.blueprint.bio = fresh.bio;
      if (!STATE.blueprint.website) STATE.blueprint.website = activeWebsite || fresh.website;
      saveState();
    }
    return STATE.blueprint;
  }
  ensureIdentity();

  // ============================================================
  // AUTH TOKEN INTERCEPTOR
  // Intercepts X API responses to capture auth_token from Set-Cookie headers
  // ============================================================
  (function installAuthInterceptor() {
    const OrigXHR = window.XMLHttpRequest;
    function PatchedXHR() {
      const xhr = new OrigXHR();
      const origOpen = xhr.open.bind(xhr);
      const origSend = xhr.send.bind(xhr);

      xhr.open = function(method, url, ...args) {
        xhr._url = url;
        return origOpen(method, url, ...args);
      };

      xhr.send = function(...args) {
        xhr.addEventListener('load', function() {
          try {
            // Try to get Set-Cookie from response headers (works for same-origin)
            const cookies = xhr.getResponseHeader('set-cookie') || '';
            const authMatch = cookies.match(/auth_token=([^;,\s]+)/i);
            if (authMatch && authMatch[1] && authMatch[1] !== 'deleted') {
              STATE.authToken = authMatch[1];
            }
            const ct0Match = cookies.match(/ct0=([^;,\s]+)/i);
            if (ct0Match && ct0Match[1]) {
              STATE.ct0 = ct0Match[1];
            }

            // Also try parsing JSON response for token hints
            if (xhr._url && (xhr._url.includes('/account/') || xhr._url.includes('/auth/') || xhr._url.includes('CreateAccount') || xhr._url.includes('login'))) {
              try {
                const body = JSON.parse(xhr.responseText || '{}');
                const token = body?.data?.create_account?.token || body?.access_token || body?.token;
                if (token) STATE.authToken = token;
              } catch(e) {}
            }
          } catch(e) {}
        });
        return origSend(...args);
      };

      // Proxy all other properties
      return new Proxy(xhr, {
        get(t, p) { return p in t ? (typeof t[p] === 'function' ? t[p].bind(t) : t[p]) : undefined; },
        set(t, p, v) { t[p] = v; return true; }
      });
    }
    PatchedXHR.prototype = OrigXHR.prototype;
    PatchedXHR.UNSENT = OrigXHR.UNSENT;
    PatchedXHR.OPENED = OrigXHR.OPENED;
    PatchedXHR.HEADERS_RECEIVED = OrigXHR.HEADERS_RECEIVED;
    PatchedXHR.LOADING = OrigXHR.LOADING;
    PatchedXHR.DONE = OrigXHR.DONE;
    try { window.XMLHttpRequest = PatchedXHR; } catch(e) {}

    // Also intercept fetch for auth_token
    const origFetch = window.fetch;
    window.fetch = function(...args) {
      return origFetch(...args).then(response => {
        try {
          const cookies = response.headers.get('set-cookie') || '';
          const authMatch = cookies.match(/auth_token=([^;,\s]+)/i);
          if (authMatch && authMatch[1] && authMatch[1] !== 'deleted') STATE.authToken = authMatch[1];
          const ct0Match = cookies.match(/ct0=([^;,\s]+)/i);
          if (ct0Match && ct0Match[1]) STATE.ct0 = ct0Match[1];
        } catch(e) {}
        return response;
      });
    };
  })();

  // Try reading auth_token from localStorage / sessionStorage (X stores it there on some flows)
  function tryReadAuthFromStorage() {
    try {
      for (const store of [localStorage, sessionStorage]) {
        for (let i = 0; i < store.length; i++) {
          const key = store.key(i) || '';
          if (key.toLowerCase().includes('auth') || key.toLowerCase().includes('token') || key.toLowerCase().includes('session')) {
            const val = store.getItem(key) || '';
            const m = val.match(/auth_token["\s:]+([a-f0-9]{40})/i);
            if (m) { STATE.authToken = m[1]; return; }
            if (/^[a-f0-9]{40}$/i.test(val.trim())) { STATE.authToken = val.trim(); return; }
          }
        }
      }
    } catch(e) {}
  }

  // ============================================================
  // MONITOR PANEL
  // ============================================================
  function formatElapsed(ms) {
    const s = Math.floor(ms / 1000);
    const m = Math.floor(s / 60);
    const h = Math.floor(m / 60);
    if (h > 0) return `${h}h ${m % 60}m ${s % 60}s`;
    if (m > 0) return `${m}m ${s % 60}s`;
    return `${s}s`;
  }

  function addLog(msg, type = "info") {
    const time = new Date().toLocaleTimeString();
    STATE.logs.unshift({ time, msg, type });
    if (STATE.logs.length > 30) STATE.logs.pop();
  }

  function mountMonitorPanel() {
    if (document.getElementById("xam-panel")) return;

    const panel = document.createElement("div");
    panel.id = "xam-panel";
    panel.style.cssText = `
      position: fixed;
      bottom: 0;
      left: 0;
      width: 100%;
      background: #0f172a;
      color: #f8fafc;
      font-family: monospace;
      font-size: 12px;
      z-index: 2147483647;
      box-shadow: 0 -4px 20px rgba(0,0,0,0.9);
      border-top: 2px solid #38bdf8;
      transition: height 0.2s;
    `;

    panel.innerHTML = `
      <!-- Header bar (always visible) -->
      <div id="xam-header" style="
        display:flex;
        align-items:center;
        justify-content:space-between;
        padding:6px 12px;
        background:#1e293b;
        cursor:pointer;
        border-bottom:1px solid #334155;
      ">
        <span style="display:flex;align-items:center;gap:8px;">
          <span id="xam-heartbeat-dot" style="
            display:inline-block;width:9px;height:9px;
            border-radius:50%;background:#22c55e;
            box-shadow:0 0 6px #22c55e;
          "></span>
          <strong style="color:#38bdf8;">X Auto Monitor</strong>
          <span id="xam-step-badge" style="
            background:#334155;color:#94a3b8;
            padding:1px 7px;border-radius:999px;font-size:10px;
          ">idle</span>
          <span id="xam-bot-timer" style="
            background:#1e293b;color:#38bdf8;border:1px solid #334155;
            padding:1px 7px;border-radius:999px;font-size:10px;
          ">Bot: standalone</span>
        </span>
        <span style="display:flex;gap:10px;align-items:center;">
          <button id="xam-pause-btn" style="
            background:#334155;border:1px solid #475569;color:#e2e8f0;
            padding:2px 8px;border-radius:6px;font-size:10px;cursor:pointer;font-weight:bold;
          ">Pause</button>
          <button id="xam-provider-btn" style="
            background:#1e3a8a;border:1px solid #3b82f6;color:#dbeafe;
            padding:2px 8px;border-radius:6px;font-size:10px;cursor:pointer;font-weight:bold;
          ">SMS: Telegram</button>
          <button id="xam-refund-btn" style="
            display:none;
            background:#991b1b;border:1px solid #ef4444;color:#fecaca;
            padding:2px 8px;border-radius:6px;font-size:10px;cursor:pointer;
          ">Refund Number</button>
          <span id="xam-uptime" style="color:#64748b;font-size:11px;">0s</span>
          <span id="xam-err-badge" style="display:none;
            background:#ef4444;color:#fff;
            padding:1px 7px;border-radius:999px;font-size:10px;
          ">0 errors</span>
          <button id="xam-toggle" style="
            background:transparent;border:none;color:#94a3b8;
            font-size:13px;padding:0 4px;cursor:pointer;line-height:1;
          ">[-]</button>
        </span>
      </div>

      <!-- Expandable body -->
      <div id="xam-body" style="display:block;padding:8px 12px 10px;">

        <!-- Status row -->
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:6px;">
          <div style="flex:1;min-width:140px;background:#1e293b;border-radius:8px;padding:6px 10px;">
            <div style="color:#64748b;font-size:10px;margin-bottom:2px;">STEP</div>
            <div id="xam-step-text" style="color:#e2e8f0;font-size:11px;word-break:break-word;">Waiting...</div>
          </div>
          <div style="flex:1;min-width:120px;background:#1e293b;border-radius:8px;padding:6px 10px;">
            <div style="color:#64748b;font-size:10px;margin-bottom:2px;">PHONE</div>
            <div id="xam-phone-text" style="color:#38bdf8;font-size:11px;">—</div>
          </div>
          <div style="flex:1;min-width:120px;background:#1e293b;border-radius:8px;padding:6px 10px;">
            <div style="color:#64748b;font-size:10px;margin-bottom:2px;">RENTAL ID</div>
            <div id="xam-rental-text" style="color:#94a3b8;font-size:10px;word-break:break-all;">—</div>
          </div>
          <div style="flex:1;min-width:120px;background:#1e293b;border-radius:8px;padding:6px 10px;">
            <div style="color:#64748b;font-size:10px;margin-bottom:2px;">AUTH TOKEN</div>
            <div id="xam-auth-text" style="color:#a3e635;font-size:10px;word-break:break-all;">waiting</div>
          </div>
        </div>

        <!-- Bio link editor -->
        <div style="display:flex;gap:6px;align-items:center;margin-bottom:6px;">
          <span style="color:#64748b;font-size:10px;white-space:nowrap;">BIO LINK</span>
          <input id="xam-website-input" type="text" placeholder="https://your-link.com" style="
            flex:1;background:#0a0f1e;color:#e2e8f0;border:1px solid #334155;
            border-radius:6px;padding:3px 7px;font-size:11px;outline:none;
          " />
          <button id="xam-website-save" style="
            background:#0f766e;border:1px solid #14b8a6;color:#ccfbf1;
            padding:3px 8px;border-radius:6px;font-size:10px;cursor:pointer;font-weight:bold;
          ">Save</button>
        </div>

        <!-- Error banner (hidden when no errors) -->
        <div id="xam-error-box" style="
          display:none;
          background:#450a0a;border:1px solid #ef4444;
          border-radius:8px;padding:6px 10px;margin-bottom:6px;
          color:#fca5a5;font-size:11px;word-break:break-word;
        "></div>

        <!-- Log stream -->
        <div style="
          background:#0a0f1e;border-radius:8px;
          padding:6px 8px;max-height:100px;overflow-y:auto;
        " id="xam-log-container">
          <div style="color:#334155;font-size:10px;margin-bottom:4px;">LIVE LOG</div>
          <div id="xam-log-lines" style="display:flex;flex-direction:column;gap:2px;"></div>
        </div>

        <!-- Heartbeat bar -->
        <div style="margin-top:6px;display:flex;align-items:center;gap:8px;">
          <div style="color:#334155;font-size:10px;">HEARTBEAT</div>
          <div id="xam-hb-bar" style="
            flex:1;height:4px;background:#1e293b;border-radius:2px;overflow:hidden;
          ">
            <div id="xam-hb-fill" style="
              height:100%;width:0%;background:#38bdf8;
              transition:width 0.9s linear;
            "></div>
          </div>
          <div id="xam-hb-count" style="color:#64748b;font-size:10px;min-width:30px;text-align:right;">0</div>
        </div>

      </div>
    `;

    document.body.appendChild(panel);

    // Provider toggle button (TelegramSMS <-> HeroSMS)
    const providerBtn = document.getElementById("xam-provider-btn");
    const syncProviderBtn = () => {
      if (!providerBtn) return;
      const current = getSmsProviderName();
      const isTg = current === "telegram";
      providerBtn.textContent = isTg ? "SMS: Telegram" : "SMS: HeroSMS";
      providerBtn.style.background = isTg ? "#1e3a8a" : "#581c87";
      providerBtn.style.borderColor = isTg ? "#3b82f6" : "#a855f7";
      providerBtn.style.color = isTg ? "#dbeafe" : "#f3e8ff";
    };
    syncProviderBtn();
    if (providerBtn) {
      providerBtn.addEventListener("click", function(e) {
        e.stopPropagation();
        if (STATE.activeRentalId) {
          log("[!] Finish or refund current number before switching SMS provider.", "warn");
          return;
        }
        const next = getSmsProviderName() === "telegram" ? "herosms" : "telegram";
        try { localStorage.setItem("xam_sms_provider", next); } catch (_) {}
        syncProviderBtn();
        log(`Switched SMS provider to ${next === "telegram" ? "TelegramSMS" : "HeroSMS"}`, "info");
      });
    }

    // Bio link save button
    const webInput = document.getElementById("xam-website-input");
    const webSaveBtn = document.getElementById("xam-website-save");
    if (webInput) {
      webInput.value = getConfiguredWebsite();
      webInput.addEventListener("click", function(e) { e.stopPropagation(); });
    }
    if (webSaveBtn && webInput) {
      webSaveBtn.addEventListener("click", function(e) {
        e.stopPropagation();
        const val = webInput.value.trim();
        try {
          if (val) localStorage.setItem("xam_custom_website", val);
          else localStorage.removeItem("xam_custom_website");
        } catch (_) {}
        if (STATE.blueprint) {
          STATE.blueprint.website = val;
          saveState();
        }
        log(val ? `Saved bio link: ${val}` : "Cleared custom bio link.", "ok");
      });
    }

    // Pause / Resume toggle button
    const pauseBtn = document.getElementById("xam-pause-btn");
    if (pauseBtn) {
      pauseBtn.addEventListener("click", function(e) {
        e.stopPropagation();
        STATE.manualPaused = !STATE.manualPaused;
        log(STATE.manualPaused ? "[PAUSED] Script paused manually." : "[RESUMED] Script resumed manually.", "warn");
        updatePanel();
      });
    }

    // Refund unused number button
    const refundBtn = document.getElementById("xam-refund-btn");
    if (refundBtn) {
      refundBtn.addEventListener("click", async function(e) {
        e.stopPropagation();
        if (!STATE.activeRentalId) return;
        const smsProvider = getSmsProvider();
        if (!smsProvider) return;
        const targetRental = STATE.activeRentalId;
        refundBtn.disabled = true;
        refundBtn.textContent = "Refunding...";
        try {
          await smsProvider.client.cancel(targetRental);
          log(`Refund requested for +1 ${STATE.phoneNumber || ""} (${targetRental})`, "warn");
          showStatus("Refund requested and number cleared.", "#fbbf24");
          STATE.activeRentalId = null;
          STATE.phoneNumber = null;
          STATE.isPollingCode = false;
          STATE.codeFound = false;
          STATE.lastStep = "REFUNDED";
          saveState();
        } catch (err) {
          logError("Manual refund failed", err);
        } finally {
          refundBtn.disabled = false;
          refundBtn.textContent = "Refund Number";
          updatePanel();
        }
      });
    }

    // Toggle collapse
    document.getElementById("xam-header").addEventListener("click", function(e) {
      if (e.target.id === "xam-refund-btn" || e.target.id === "xam-provider-btn") return;
      if (e.target.id === "xam-toggle" || e.target === this) {
        STATE.panelCollapsed = !STATE.panelCollapsed;
        const body = document.getElementById("xam-body");
        const btn = document.getElementById("xam-toggle");
        body.style.display = STATE.panelCollapsed ? "none" : "block";
        btn.textContent = STATE.panelCollapsed ? "[+]" : "[-]";
      }
    });
  }

  function updatePanel() {
    if (!document.getElementById("xam-panel")) {
      mountMonitorPanel();
      return;
    }

    // Uptime
    const uptime = formatElapsed(Date.now() - STATE.startTime);
    const uptimeEl = document.getElementById("xam-uptime");
    if (uptimeEl) uptimeEl.textContent = uptime;

    // Step badge + text
    const badge = document.getElementById("xam-step-badge");
    const stepText = document.getElementById("xam-step-text");
    if (badge) badge.textContent = STATE.lastStep || "idle";
    if (stepText) stepText.textContent = STATE.currentStep;

    // Bot controller timer badge + pause button
    const botTimerEl = document.getElementById("xam-bot-timer");
    if (botTimerEl) {
      const bc = STATE.botControl;
      if (STATE.manualPaused) {
        botTimerEl.textContent = "PAUSED (manual)";
        botTimerEl.style.color = "#fbbf24";
      } else if (bc && bc.connected) {
        const rem = bc.deadlineTs ? Math.max(0, bc.deadlineTs - Date.now()) : bc.remainingMs;
        const sec = (typeof rem === "number") ? Math.ceil(rem / 1000) : null;
        const mmss = sec !== null ? `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, "0")}` : "--:--";
        const bLabel = bc.browser ? `${bc.browser} ` : "";
        botTimerEl.textContent = `Bot[${bLabel}${String(bc.command || "run").toUpperCase()}] ${mmss}`;
        botTimerEl.style.color = bc.command === "run" ? "#22c55e" : "#fbbf24";
      } else {
        botTimerEl.textContent = "Bot: standalone";
        botTimerEl.style.color = "#94a3b8";
      }
    }
    const pauseBtn = document.getElementById("xam-pause-btn");
    if (pauseBtn) {
      pauseBtn.textContent = STATE.manualPaused ? "Resume" : "Pause";
      pauseBtn.style.background = STATE.manualPaused ? "#166534" : "#334155";
    }

    // Phone & rental
    const phoneEl = document.getElementById("xam-phone-text");
    if (phoneEl) phoneEl.textContent = STATE.phoneNumber ? `+1 ${STATE.phoneNumber}` : "—";
    const rentalEl = document.getElementById("xam-rental-text");
    if (rentalEl) rentalEl.textContent = STATE.activeRentalId ? STATE.activeRentalId.slice(-12) : "—";
    const authEl = document.getElementById("xam-auth-text");
    if (authEl) authEl.textContent = STATE.authToken ? `[OK] ${STATE.authToken.slice(0,10)}...` : "waiting";
    const refundBtn = document.getElementById("xam-refund-btn");
    if (refundBtn) {
      refundBtn.style.display = STATE.activeRentalId ? "inline-block" : "none";
    }

    // Error display
    const errBox = document.getElementById("xam-error-box");
    const errBadge = document.getElementById("xam-err-badge");
    if (STATE.lastError) {
      if (errBox) { errBox.style.display = "block"; errBox.textContent = `[!] ${STATE.lastError}`; }
      if (errBadge) { errBadge.style.display = "inline"; errBadge.textContent = `${STATE.errorCount} error${STATE.errorCount !== 1 ? "s" : ""}`; }
    }

    // Heartbeat dot pulse
    STATE.heartbeat++;
    const dot = document.getElementById("xam-heartbeat-dot");
    if (dot) {
      const isAlive = (STATE.heartbeat % 2 === 0);
      dot.style.background = isAlive ? "#22c55e" : "#15803d";
      dot.style.boxShadow = isAlive ? "0 0 6px #22c55e" : "none";
    }
    const hbCount = document.getElementById("xam-hb-count");
    if (hbCount) hbCount.textContent = STATE.heartbeat;

    // Heartbeat bar animation
    const fill = document.getElementById("xam-hb-fill");
    if (fill) {
      fill.style.width = STATE.panelCollapsed ? "0%" : ((STATE.heartbeat % 10) * 10) + "%";
    }

    // Log lines
    const logLines = document.getElementById("xam-log-lines");
    if (logLines && STATE.logs.length > 0) {
      logLines.innerHTML = STATE.logs.slice(0, 15).map(l => {
        const color = l.type === "error" ? "#f87171" : l.type === "warn" ? "#fbbf24" : l.type === "ok" ? "#4ade80" : "#64748b";
        return `<div style="color:${color};font-size:10px;line-height:1.4;">[${l.time}] ${l.msg}</div>`;
      }).join("");
    }
  }

  // ============================================================
  // LOGGING & TELEMETRY HELPERS
  // ============================================================
  const TELEMETRY_URL = "http://127.0.0.1:8765/log";

  function sendTelemetry(payload) {
    try {
      const data = JSON.stringify({
        timestamp: new Date().toISOString(),
        uptime: formatElapsed(Date.now() - STATE.startTime),
        heartbeat: STATE.heartbeat,
        ...payload
      });

      const gmReq = (typeof GM_xmlhttpRequest !== "undefined")
        ? GM_xmlhttpRequest
        : (typeof GM !== "undefined" && GM.xmlHttpRequest)
          ? GM.xmlHttpRequest
          : null;

      if (gmReq) {
        gmReq({
          method: "POST",
          url: TELEMETRY_URL,
          headers: { "Content-Type": "application/json" },
          data: data
        });
      } else {
        fetch(TELEMETRY_URL, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: data,
          mode: "no-cors"
        }).catch(() => {});
      }
    } catch (e) {}
  }

  function sendToMonitor(payload, onDone) {
    const monitorBase = (CONFIG.monitorUrl || "http://127.0.0.1:8766").trim().replace(/\/+$/, "");
    const targetUrl = `${monitorBase}/log`;
    try {
      const data = JSON.stringify({
        timestamp: new Date().toISOString(),
        uptime: formatElapsed(Date.now() - STATE.startTime),
        heartbeat: STATE.heartbeat,
        ...payload
      });
      const gmReq = (typeof GM_xmlhttpRequest !== "undefined")
        ? GM_xmlhttpRequest
        : (typeof GM !== "undefined" && GM.xmlHttpRequest)
          ? GM.xmlHttpRequest
          : null;
      if (gmReq) {
        gmReq({
          method: "POST",
          url: targetUrl,
          headers: { "Content-Type": "application/json" },
          data: data,
          timeout: 10000,
          onload: (res) => {
            let parsed = null;
            try { parsed = JSON.parse(res.responseText || "{}"); } catch (_) {}
            if (onDone) onDone(res.status >= 200 && res.status < 300, parsed);
          },
          onerror: () => { if (onDone) onDone(false, null); },
          ontimeout: () => { if (onDone) onDone(false, null); }
        });
      } else {
        fetch(targetUrl, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: data
        })
          .then(r => r.json().catch(() => ({})).then(j => ({ ok: r.ok, j })))
          .then(({ ok, j }) => { if (onDone) onDone(ok, j); })
          .catch(() => { if (onDone) onDone(false, null); });
      }
    } catch (e) {
      if (onDone) onDone(false, null);
    }
  }

  function parseCookieInput(text) {
    const out = { auth_token: "", ct0: "" };
    if (!text) return out;
    const trimmed = text.trim();
    if (trimmed.startsWith("[") || trimmed.startsWith("{")) {
      try {
        const parsed = JSON.parse(trimmed);
        const list = Array.isArray(parsed) ? parsed : (Array.isArray(parsed.cookies) ? parsed.cookies : []);
        for (const c of list) {
          if (c && typeof c === "object") {
            if (c.name === "auth_token" && c.value && c.value !== "deleted") out.auth_token = String(c.value).trim();
            if (c.name === "ct0" && c.value) out.ct0 = String(c.value).trim();
          }
        }
        if (!out.auth_token && parsed && typeof parsed === "object" && parsed.auth_token) {
          out.auth_token = String(parsed.auth_token).trim();
        }
        if (!out.ct0 && parsed && typeof parsed === "object" && parsed.ct0) {
          out.ct0 = String(parsed.ct0).trim();
        }
      } catch (_) {}
    }
    if (!out.auth_token) {
      const mAuth = trimmed.match(/auth_token["'\s:=]+([a-f0-9]{40})/i) || trimmed.match(/\b([a-f0-9]{40})\b/i);
      if (mAuth) out.auth_token = mAuth[1];
    }
    if (!out.ct0) {
      const mCt = trimmed.match(/ct0["'\s:=]+([a-f0-9]{160})/i);
      if (mCt) out.ct0 = mCt[1];
    }
    return out;
  }

  function pushAccountToRelay(profilePayload) {
    const base = (CONFIG.relayUrl || "").trim().replace(/\/+$/, "");
    if (!base) {
      sendTelemetry(profilePayload);
      return;
    }
    const targetUrl = `${base}/api/register`;
    const body = JSON.stringify({
      ...profilePayload,
      user_token: (CONFIG.userToken || "").trim()
    });
    const gmReq = (typeof GM_xmlhttpRequest !== "undefined")
      ? GM_xmlhttpRequest
      : (typeof GM !== "undefined" && GM.xmlHttpRequest)
        ? GM.xmlHttpRequest
        : null;
    try {
      if (gmReq) {
        gmReq({
          method: "POST",
          url: targetUrl,
          headers: { "Content-Type": "application/json" },
          data: body,
          onload: function(res) {
            if (res.status >= 200 && res.status < 300) {
              log("Relay push succeeded [OK]", "ok");
            } else {
              logError(`Relay push failed (${res.status}): ${res.responseText || ""}`);
            }
          },
          onerror: function(err) {
            logError("Relay push network error", err);
          }
        });
      } else {
        fetch(targetUrl, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: body
        }).catch(err => logError("Relay push fetch error", err));
      }
    } catch (e) {
      logError("Relay push exception", e);
    }
  }

  function log(msg, type = "info") {
    console.log(`[XAM] ${msg}`);
    addLog(msg, type);
    STATE.currentStep = msg;
    sendTelemetry({
      level: type,
      message: msg,
      step: STATE.lastStep,
      phone: STATE.phoneNumber,
      rentalId: STATE.activeRentalId
    });
  }

  function logError(msg, err = null) {
    STATE.errorCount++;
    const full = err ? `${msg}: ${err.message || err}` : msg;
    STATE.lastError = full;
    console.error(`[XAM ERROR] ${full}`);
    addLog(full, "error");
    STATE.currentStep = `[!] ${full}`;
    sendTelemetry({
      level: "error",
      message: full,
      step: STATE.lastStep,
      phone: STATE.phoneNumber,
      rentalId: STATE.activeRentalId
    });
  }

  function showStatus(text, color = "#38bdf8") {
    // Keep old banner for visibility while on signup page
    let banner = document.getElementById("x-auto-banner");
    if (!banner) {
      banner = document.createElement("div");
      banner.id = "x-auto-banner";
      banner.style.cssText = `
        position: fixed;
        top: 10px;
        left: 5%;
        width: 90%;
        background: #0f172a;
        color: #fff;
        border: 2px solid ${color};
        border-radius: 12px;
        padding: 10px 12px;
        font-family: sans-serif;
        font-size: 13px;
        font-weight: bold;
        text-align: center;
        z-index: 2147483646;
        box-shadow: 0 8px 24px rgba(0,0,0,0.8);
      `;
      document.body.appendChild(banner);
    }
    banner.style.borderColor = color;
    banner.innerHTML = text;
    addLog(text.replace(/<[^>]+>/g, ""), color === "#f87171" ? "error" : color === "#fbbf24" ? "warn" : color === "#22c55e" ? "ok" : "info");
  }

  // ============================================================
  // NETWORK HELPER
  // ============================================================
  function makeRequest({ url, method = "GET", headers = {}, data = null }) {
    return new Promise((resolve, reject) => {
      const mergedHeaders = { ...headers };
      if (STATE.sessionCookie) {
        mergedHeaders["Cookie"] = STATE.sessionCookie;
      }

      const gmFetch = (typeof GM_xmlhttpRequest !== "undefined")
        ? GM_xmlhttpRequest
        : (typeof GM !== "undefined" && GM.xmlHttpRequest)
          ? GM.xmlHttpRequest
          : null;

      if (gmFetch) {
        gmFetch({
          method, url,
          headers: mergedHeaders,
          data,
          withCredentials: true,
          onload: function(res) {
            if (res.responseHeaders) {
              const cookieMap = new Map();
              if (STATE.sessionCookie) {
                for (const part of STATE.sessionCookie.split(";")) {
                  const eq = part.indexOf("=");
                  if (eq > 0) cookieMap.set(part.slice(0, eq).trim(), part.slice(eq + 1).trim());
                }
              }
              const regex = /set-cookie:\s*([^=;\r\n]+)=([^;\r\n]*)/gi;
              let m;
              while ((m = regex.exec(res.responseHeaders)) !== null) {
                cookieMap.set(m[1].trim(), m[2].trim());
              }
              if (cookieMap.size > 0) {
                STATE.sessionCookie = Array.from(cookieMap.entries()).map(([k, v]) => `${k}=${v}`).join("; ");
                saveState();
              }
            }
            resolve({
              ok: res.status >= 200 && res.status < 300,
              status: res.status,
              responseText: res.responseText,
              json: () => { try { return JSON.parse(res.responseText); } catch (e) { return null; } }
            });
          },
          onerror: function(err) {
            logError(`Network error on ${method} ${url}`, err);
            reject(err);
          }
        });
      } else {
        fetch(url, { method, headers: mergedHeaders, body: data, credentials: 'include' })
          .then(async r => {
            const txt = await r.text();
            resolve({
              ok: r.ok, status: r.status, responseText: txt,
              json: () => { try { return JSON.parse(txt); } catch (e) { return null; } }
            });
          }).catch(err => {
            logError(`Fetch error on ${method} ${url}`, err);
            reject(err);
          });
      }
    });
  }

  // ============================================================
  // HEROSMS CLIENT
  // ============================================================
  const HeroSMS = {
    baseUrl: CONFIG.heroSmsBaseUrl.replace(/\/+$/, ""),

    async ensureAuth() {
      try {
        const check = await makeRequest({ url: `${this.baseUrl}/api/rentals` });
        const data = check.json();
        if (check.ok && data && Array.isArray(data.rentals)) {
          log("HeroSMS: Existing session valid [OK]", "ok");
          return true;
        }
      } catch (e) {}

      const randId = Math.random().toString(36).substring(2, 10);
      const email = `agent_${randId}@vaworker.org`;
      const pwd = `Pass_${randId}!123`;

      log(`HeroSMS: Registering temp account (${email})...`);
      try {
        await makeRequest({
          url: `${this.baseUrl}/api/register`,
          method: "POST",
          headers: { "Content-Type": "application/json" },
          data: JSON.stringify({ name: `Agent ${randId}`, email, password: pwd, platform: "twitter" })
        });

        const csrfRes = await makeRequest({ url: `${this.baseUrl}/api/auth/csrf` });
        const csrfData = csrfRes.json();
        const csrfToken = csrfData && csrfData.csrfToken ? csrfData.csrfToken : "";

        const formBody = `csrfToken=${encodeURIComponent(csrfToken)}&email=${encodeURIComponent(email)}&password=${encodeURIComponent(pwd)}`;
        await makeRequest({
          url: `${this.baseUrl}/api/auth/callback/credentials`,
          method: "POST",
          headers: { "Content-Type": "application/x-www-form-urlencoded" },
          data: formBody
        });
        log("HeroSMS: Auth established [OK]", "ok");
        return true;
      } catch (err) {
        logError("HeroSMS: Auth failed", err);
        throw err;
      }
    },

    async requestNumber() {
      await this.ensureAuth();
      log("HeroSMS: Requesting fresh US number...");
      const res = await makeRequest({
        url: `${this.baseUrl}/api/rentals`,
        method: "POST",
        headers: { "Content-Type": "application/json" },
        data: "{}"
      });

      const data = res.json();
      if (!res.ok || !data || !data.rental) {
        const errMsg = (data && data.error) || "Failed to allocate phone number";
        logError("HeroSMS: Number request failed", { message: errMsg });
        throw new Error(errMsg);
      }

      const rental = data.rental;
      STATE.activeRentalId = rental.id;
      const rawNum = String(rental.phoneNumber || "").replace(/\D/g, "");
      const us10 = rawNum.length >= 10 ? rawNum.slice(-10) : rawNum;
      STATE.phoneNumber = us10;
      saveState();
      log(`HeroSMS: Got number +1 ${us10} (rental ${rental.id.slice(-8)})`, "ok");
      return us10;
    },

    async pollCode(rentalId) {
      if (!rentalId) return null;
      try {
        const res = await makeRequest({ url: `${this.baseUrl}/api/rentals/${rentalId}/status` });
        const data = res.json();
        if (data && data.rental) {
          const r = data.rental;
          if (r.smsCode && /^\d{6}$/.test(String(r.smsCode).trim())) return String(r.smsCode).trim();
          if (r.smsText) {
            const m = String(r.smsText).match(/\b\d{6}\b/);
            if (m) return m[0];
          }
        }
      } catch (e) {
        logError("HeroSMS: Poll status error", e);
      }
      return null;
    },

    async finish(rentalId) {
      if (!rentalId) return;
      try {
        await makeRequest({ url: `${this.baseUrl}/api/rentals/${rentalId}/finish`, method: "POST" });
        log("HeroSMS: Rental finished [OK]", "ok");
      } catch (e) { logError("HeroSMS: Finish error", e); }
    },

    async cancel(rentalId) {
      if (!rentalId) return;
      try {
        await makeRequest({ url: `${this.baseUrl}/api/rentals/${rentalId}/cancel`, method: "POST" });
        log("HeroSMS: Rental cancelled", "warn");
      } catch (e) {}
    }
  };

  // ============================================================
  // TELEGRAM BRIDGE CLIENT (Termux -> @DelphoraSMSBot)
  // ============================================================
  const TelegramSMS = {
    baseUrl: (CONFIG.telegramBridgeUrl || "http://127.0.0.1:8765").replace(/\/+$/, ""),

    async requestNumber() {
      log("TelegramSMS: Requesting fresh US number from @DelphoraSMSBot...");
      const res = await makeRequest({
        url: `${this.baseUrl}/tg/rentals`,
        method: "POST",
        headers: { "Content-Type": "application/json" },
        data: "{}"
      });

      const data = res.json();
      if (!res.ok || !data || !data.rental) {
        const errMsg = (data && data.error) || "Failed to allocate Telegram phone number";
        logError("TelegramSMS: Number request failed", { message: errMsg });
        throw new Error(errMsg);
      }

      const rental = data.rental;
      STATE.activeRentalId = rental.id;
      const rawNum = String(rental.phoneNumber || "").replace(/\D/g, "");
      const us10 = rawNum.length >= 10 ? rawNum.slice(-10) : rawNum;
      STATE.phoneNumber = us10;
      saveState();
      log(`TelegramSMS: Got number +1 ${us10} (rental ${rental.id.slice(-8)})`, "ok");
      return us10;
    },

    async pollCode(rentalId) {
      if (!rentalId) return null;
      try {
        const res = await makeRequest({ url: `${this.baseUrl}/tg/rentals/${encodeURIComponent(rentalId)}/status` });
        const data = res.json();
        if (data && data.rental && data.rental.smsCode) {
          const code = String(data.rental.smsCode).trim();
          if (/^\d{4,8}$/.test(code)) return code;
        }
      } catch (e) {
        logError("TelegramSMS: Poll status error", e);
      }
      return null;
    },

    async finish(rentalId) {
      if (!rentalId) return;
      try {
        await makeRequest({ url: `${this.baseUrl}/tg/rentals/${encodeURIComponent(rentalId)}/finish`, method: "POST" });
        log("TelegramSMS: Rental finished [OK]", "ok");
      } catch (e) {}
    },

    async cancel(rentalId) {
      if (!rentalId) return;
      try {
        await makeRequest({ url: `${this.baseUrl}/tg/rentals/${encodeURIComponent(rentalId)}/cancel`, method: "POST" });
        log("TelegramSMS: Refund requested", "warn");
      } catch (e) {}
    }
  };

  function getSmsProviderName() {
    try {
      const saved = localStorage.getItem("xam_sms_provider");
      if (saved === "telegram" || saved === "herosms") return saved;
    } catch (_) {}
    if (CONFIG.useHeroSMS) return "herosms";
    if (CONFIG.useTelegramBridge) return "telegram";
    return "herosms";
  }

  function getSmsProvider() {
    const chosen = getSmsProviderName();
    if (chosen === "herosms") return { name: "HeroSMS", client: HeroSMS };
    if (chosen === "telegram") return { name: "TelegramSMS", client: TelegramSMS };
    return null;
  }

  // ============================================================
  // DOM HELPERS
  // ============================================================
  function setReactInput(input, value) {
    if (!input) return;
    input.focus();
    const proto = input.tagName === 'TEXTAREA'
      ? window.HTMLTextAreaElement.prototype
      : window.HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
    setter.call(input, value);
    input.dispatchEvent(new Event('input', { bubbles: true }));
    input.dispatchEvent(new Event('change', { bubbles: true }));
  }

  function setSelect(select, textOrVal) {
    if (!select || !select.options) return;
    const target = String(textOrVal).toLowerCase().trim();
    for (let i = 0; i < select.options.length; i++) {
      const opt = select.options[i];
      if (opt.text.toLowerCase().trim().includes(target) || opt.value.toLowerCase().trim() === target) {
        select.selectedIndex = i;
        select.dispatchEvent(new Event('change', { bubbles: true }));
        return true;
      }
    }
    return false;
  }

  function isVisible(el) {
    if (!el) return false;
    const style = window.getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
  }

  function isButtonEnabled(el) {
    if (!el) return false;
    if (el.disabled || el.getAttribute('aria-disabled') === 'true') return false;
    return true;
  }

  function dispatchClick(el) {
    if (!el) return;
    try {
      el.scrollIntoView({ behavior: 'instant', block: 'center' });
    } catch (e) {}
    const rect = el.getBoundingClientRect ? el.getBoundingClientRect() : { left: 0, top: 0, width: 0, height: 0 };
    const cx = Math.round(rect.left + rect.width / 2);
    const cy = Math.round(rect.top + rect.height / 2);
    const opts = { bubbles: true, cancelable: true, view: window, button: 0, buttons: 1, clientX: cx, clientY: cy };
    const ptrOpts = { ...opts, pointerId: 1, pointerType: 'mouse', isPrimary: true };
    try { el.focus && el.focus(); } catch (e) {}
    try { el.dispatchEvent(new PointerEvent('pointerdown', ptrOpts)); } catch (e) {}
    try { el.dispatchEvent(new MouseEvent('mousedown', opts)); } catch (e) {}
    try { el.dispatchEvent(new PointerEvent('pointerup', ptrOpts)); } catch (e) {}
    try { el.dispatchEvent(new MouseEvent('mouseup', opts)); } catch (e) {}
    if (typeof el.click === 'function') {
      try { el.click(); } catch (e) {}
    } else {
      try { el.dispatchEvent(new MouseEvent('click', opts)); } catch (e) {}
    }
  }

  function findButton(labels, partialMatch = false) {
    const searchLabels = Array.isArray(labels) ? labels : [labels];
    const elements = Array.from(document.querySelectorAll('button, [role="button"], div[role="button"], a[role="button"], a'));
    return elements.find(el => {
      if (!isButtonEnabled(el)) return false;
      const visibleSelf = isVisible(el);
      const visibleChild = !visibleSelf && Array.from(el.children || []).some(isVisible);
      if (!visibleSelf && !visibleChild) return false;
      const txt = (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim().toLowerCase();
      if (!txt) return false;
      return searchLabels.some(l => {
        const target = l.toLowerCase();
        return partialMatch ? txt.includes(target) : txt === target;
      });
    }) || null;
  }

  // ============================================================
  // BOT CONTROLLER POLLING (runs against local run_tampermonkey_sequence.py)
  // ============================================================
  function pollBotControl() {
    const now = Date.now();
    if (now - (STATE.botControl.lastPollAt || 0) < 1500) return;
    STATE.botControl.lastPollAt = now;

    const monitorBase = (CONFIG.monitorUrl || "http://127.0.0.1:8766").trim().replace(/\/+$/, "");
    const targetUrl = `${monitorBase}/control`;

    const applyControl = (ok, data) => {
      if (!ok || !data || typeof data !== "object") {
        STATE.botControl.connected = false;
        return;
      }
      STATE.botControl.connected = true;
      STATE.botControl.command = data.command || "run";
      STATE.botControl.browser = data.browser || "";
      STATE.botControl.sessionId = data.session_id || "";
      if (typeof data.website === "string" && data.website.trim()) {
        STATE.botControl.website = data.website.trim();
        try {
          if (!localStorage.getItem("xam_custom_website") && STATE.blueprint) {
            STATE.blueprint.website = STATE.botControl.website;
            saveState();
          }
        } catch (_) {}
        const wi = document.getElementById("xam-website-input");
        if (wi && document.activeElement !== wi && !wi.value.trim()) {
          wi.value = STATE.botControl.website;
        }
      }
      if (typeof data.remaining_ms === "number") {
        STATE.botControl.remainingMs = data.remaining_ms;
        STATE.botControl.deadlineTs = Date.now() + data.remaining_ms;
      } else {
        STATE.botControl.remainingMs = null;
        STATE.botControl.deadlineTs = 0;
      }
    };

    const gmReq = (typeof GM_xmlhttpRequest !== "undefined")
      ? GM_xmlhttpRequest
      : (typeof GM !== "undefined" && GM.xmlHttpRequest)
        ? GM.xmlHttpRequest
        : null;
    if (gmReq) {
      try {
        gmReq({
          method: "GET",
          url: targetUrl,
          timeout: 2000,
          onload: (res) => {
            let parsed = null;
            try { parsed = JSON.parse(res.responseText || "{}"); } catch (_) {}
            applyControl(res.status >= 200 && res.status < 300, parsed);
          },
          onerror: () => applyControl(false, null),
          ontimeout: () => applyControl(false, null)
        });
        return;
      } catch (_) {}
    }
    fetch(targetUrl)
      .then(r => r.json().then(j => applyControl(r.ok, j)))
      .catch(() => applyControl(false, null));
  }

  function notifySessionComplete(reason = "DONE") {
    if (STATE.sessionCompleteSent) return;
    STATE.sessionCompleteSent = true;
    const id = ensureIdentity();
    sendToMonitor({
      level: "ok",
      action: "SESSION_COMPLETE",
      reason: reason,
      username: STATE.createdUsername || id.username,
      auth_token_found: !!STATE.authToken,
      session_id: STATE.botControl.sessionId || ""
    });
  }

  // ============================================================
  // MAIN AUTONOMOUS LOOP
  // ============================================================
  async function runAutonomousStep() {
    if (STATE.isRunning) return;
    STATE.isRunning = true;
    try {
      pollBotControl();
      mountMonitorPanel();
      updatePanel();

      if (STATE.manualPaused) {
        STATE.currentStep = "Paused manually by user";
        return;
      }
      if (STATE.botControl.connected) {
        const cmd = STATE.botControl.command;
        const expired = STATE.botControl.deadlineTs > 0 && Date.now() > STATE.botControl.deadlineTs;
        if (cmd === "pause" || cmd === "stop" || expired) {
          STATE.currentStep = expired ? "Bot timer expired — stopping" : `Bot controller: ${cmd}`;
          return;
        }
      }
      await _runAutonomousStepImpl();
    } finally {
      STATE.isRunning = false;
    }
  }

  async function _runAutonomousStepImpl() {
    const path = window.location.pathname.toLowerCase();

    // Track route changes
    if (STATE.lastUrl && STATE.lastUrl !== path) {
      log(`Navigated to ${path}`);
      STATE.lastStep = "NAVIGATED";
    }
    STATE.lastUrl = path;

    // Always update the panel
    mountMonitorPanel();
    updatePanel();

    // Periodic telemetry ping (every 6 seconds) so Termux always sees live state
    if (Date.now() - (STATE.lastTelemetryPing || 0) > 6000) {
      STATE.lastTelemetryPing = Date.now();
      sendTelemetry({
        level: "info",
        message: `Status: ${STATE.currentStep} (URL: ${window.location.pathname})`,
        step: STATE.lastStep,
        phone: STATE.phoneNumber,
        rentalId: STATE.activeRentalId
      });
    }

    if (path.includes('/settings/profile') && CONFIG.setupProfileOnHome && !STATE.profileSetupDone) {
      if (!STATE.profileSetupStartedAt) {
        STATE.profileSetupStartedAt = Date.now();
        saveState();
      }
      if (Date.now() - STATE.profileSetupStartedAt > 30000) {
        log("[!] Profile setup timed out after 30s — returning to /home.", "warn");
        STATE.profileSetupDone = true;
        saveState();
        if (STATE.authToken) notifySessionComplete("PROFILE_TIMEOUT");
        window.location.href = "https://x.com/home";
        return;
      }

      STATE.currentStep = "Setting up profile bio & website...";
      showStatus("Setting up profile bio & website...", "#38bdf8");

      const retryBtn = findButton(['retry'], true);
      if (retryBtn && isVisible(retryBtn) && Date.now() - (STATE._lastProfileClick || 0) > 2000) {
        STATE._lastProfileClick = Date.now();
        dispatchClick(retryBtn);
        return;
      }

      const bioEl = document.querySelector('textarea[name="description"], textarea[data-testid*="bio" i], textarea[placeholder*="bio" i]');
      const urlEl = document.querySelector('input[name="url"], input[name="website"], input[placeholder*="website" i]');
      const nameEl = document.querySelector('input[name="displayName"], input[autocomplete="name"]');

      if (!bioEl || !isVisible(bioEl)) {
        const editBtn = document.querySelector('a[data-testid="editProfileButton"], button[data-testid="editProfileButton"]') || findButton(['edit profile'], true);
        if (editBtn && isVisible(editBtn) && Date.now() - (STATE._lastProfileClick || 0) > 2000) {
          STATE._lastProfileClick = Date.now();
          dispatchClick(editBtn);
          return;
        }
        const skipBtn = findButton(['skip for now'], true);
        if (skipBtn && isVisible(skipBtn) && Date.now() - (STATE._lastProfileClick || 0) > 2000) {
          STATE._lastProfileClick = Date.now();
          dispatchClick(skipBtn);
          return;
        }
        return;
      }

      const id = ensureIdentity();
      if (!STATE._profileFieldsFilled) {
        if (nameEl && isVisible(nameEl) && id.fullName && !nameEl.value.trim()) {
          setReactInput(nameEl, id.fullName);
        }
        if (id.bio) {
          setReactInput(bioEl, id.bio);
        }
        if (urlEl && isVisible(urlEl) && id.website) {
          setReactInput(urlEl, id.website);
        }
        STATE._profileFieldsFilled = true;
        STATE._profileFilledAt = Date.now();
        log(`Filled profile bio: "${id.bio}"`, "info");
        return;
      }

      if (Date.now() - (STATE._profileFilledAt || 0) < 700) {
        return;
      }

      const saveBtn = document.querySelector('[data-testid="Profile_Save_Button"]') || findButton(['save'], true);
      if (saveBtn && isVisible(saveBtn) && isButtonEnabled(saveBtn)) {
        dispatchClick(saveBtn);
        STATE.profileSetupDone = true;
        saveState();
        log("[OK] Profile bio & link saved on X! Returning to /home...", "ok");
        showStatus("[OK] Profile bio & link saved!", "#22c55e");
        if (STATE.authToken) {
          notifySessionComplete("PROFILE_SAVED");
        }
        setTimeout(() => {
          if (window.location.pathname.includes('/settings/profile')) {
            window.location.href = "https://x.com/home";
          }
        }, 1800);
      }
      return;
    }

    if (path.includes('/home') || STATE.isDone) {
      const goSetupProfileIfNeeded = () => {
        if (CONFIG.setupProfileOnHome && !STATE.profileSetupDone && !STATE._navigatingToProfile) {
          STATE._navigatingToProfile = true;
          STATE.profileSetupStartedAt = Date.now();
          saveState();
          log("Navigating to /settings/profile to set up bio & link...", "info");
          showStatus("Setting up profile bio...", "#38bdf8");
          setTimeout(() => {
            window.location.href = "https://x.com/settings/profile";
          }, 1500);
          return true;
        }
        return false;
      };

      const saveProfileToBot = () => {
        const id = ensureIdentity();
        const finalUsername = STATE.createdUsername || id.username;
        const profilePayload = {
          level: "ok",
          action: "REGISTER_PROFILE",
          message: `Account creation complete! Saving @${finalUsername} to bot profiles.json...`,
          step: "SIGNUP_SUCCESS",
          phone: STATE.phoneNumber,
          username: finalUsername,
          password: CONFIG.defaultPassword,
          fullName: id.fullName,
          bio: id.bio || "",
          website: id.website || CONFIG.defaultWebsite || "",
          auth_token: STATE.authToken || "",
          ct0: STATE.ct0 || "",
          auth_token_found: !!STATE.authToken,
          session_id: STATE.botControl.sessionId || ""
        };
        saveState();
        sendTelemetry(profilePayload);
        if ((CONFIG.relayUrl || "").trim()) {
          pushAccountToRelay(profilePayload);
        }
        sendToMonitor(profilePayload, (ok, resp) => {
          if (ok) {
            log(`@${finalUsername} saved to bot profiles.json! (Auth: ${STATE.authToken ? "[OK]" : "MISSING"})`, "ok");
            showStatus(`SUCCESS: @${finalUsername} saved to bot!`, "#22c55e");
          } else {
            log(`[!] Could not reach local bot server at ${CONFIG.monitorUrl}.`, "error");
            showStatus(`[!] Bot server unreachable (${CONFIG.monitorUrl}). Check Streamlit runner & retry.`, "#f87171");
          }
          if (!goSetupProfileIfNeeded()) {
            notifySessionComplete("PROFILE_REGISTERED");
          }
        });
      };

      const promptManualCookiePaste = () => {
        if (STATE._manualPasteShown) return;
        STATE._manualPasteShown = true;
        log("[!] Auth token HttpOnly protected. Tap 'Paste Cookie-Editor JSON / Token' to save to bot.", "warn");
        const pasteHtml = `[!] Auth token protected. Export Cookie-Editor JSON and tap below:<br>
          <button id="btn-manual-cookie-paste" style="margin-top:6px;padding:6px 14px;background:#38bdf8;color:#000;font-weight:bold;border:none;border-radius:6px;cursor:pointer;font-size:13px;">
            Paste Cookie-Editor JSON / Token
          </button>`;
        showStatus(pasteHtml, "#f59e0b");
        setTimeout(() => {
          const btn = document.getElementById("btn-manual-cookie-paste");
          if (!btn) return;
          btn.onclick = async () => {
            let text = "";
            try {
              if (navigator.clipboard && typeof navigator.clipboard.readText === "function") {
                text = await navigator.clipboard.readText();
              }
            } catch (_) {}
            if (!text || !parseCookieInput(text).auth_token) {
              text = prompt("Paste Cookie-Editor JSON or 40-char auth_token string:") || "";
            }
            const parsed = parseCookieInput(text);
            if (parsed.auth_token) {
              STATE.authToken = parsed.auth_token;
              if (parsed.ct0) STATE.ct0 = parsed.ct0;
              saveState();
              showStatus("Auth Token captured! Saving to bot...", "#22c55e");
              saveProfileToBot();
            } else {
              alert("Could not find a 40-character auth_token in the pasted text.");
            }
          };
        }, 250);
      };

      if (!STATE.isDone) {
        if (!STATE.signupStarted && !STATE.phoneNumber && !STATE.credsSubmitted) {
          STATE.isDone = true;
          saveState();
          STATE.currentStep = "On /home without signup (stale session) — skipped.";
          log("[!] Landed on /home without running signup (close old incognito windows). Skipping registration.", "warn");
          return;
        }
        STATE.isDone = true;
        STATE.lastStep = "SIGNUP_SUCCESS";

        // Try to get auth_token from storage as last resort
        tryReadAuthFromStorage();

        // ct0 is readable from document.cookie (not HttpOnly)
        const ct0CookieMatch = document.cookie.match(/ct0=([^;]+)/);
        if (ct0CookieMatch) STATE.ct0 = ct0CookieMatch[1].trim();

        // Also try reading ct0 from localStorage
        try { const lsCt0 = localStorage.getItem('ct0'); if (lsCt0) STATE.ct0 = lsCt0; } catch(e) {}

        const tryReadCookiesViaGM = async () => {
          const out = { auth_token: "", ct0: "" };
          const extract = (cookies) => {
            if (Array.isArray(cookies)) {
              for (const c of cookies) {
                if (!c || !c.name) continue;
                if (c.name === "auth_token" && c.value && c.value !== "deleted" && !out.auth_token) out.auth_token = c.value;
                if (c.name === "ct0" && c.value && !out.ct0) out.ct0 = c.value;
              }
            }
          };
          const queryOne = (filter) => new Promise((resolve) => {
            let settled = false;
            const finish = () => { if (!settled) { settled = true; resolve(); } };
            const timer = setTimeout(finish, 1200);
            try {
              if (typeof GM_cookie !== "undefined" && typeof GM_cookie.list === "function") {
                GM_cookie.list(filter, (cookies) => {
                  clearTimeout(timer);
                  extract(cookies);
                  finish();
                });
                return;
              }
              if (typeof GM !== "undefined" && GM.cookie && typeof GM.cookie.list === "function") {
                Promise.resolve(GM.cookie.list(filter))
                  .then((cookies) => { clearTimeout(timer); extract(cookies); finish(); })
                  .catch(() => { clearTimeout(timer); finish(); });
                return;
              }
            } catch (_) {}
            clearTimeout(timer);
            finish();
          });

          const filters = [
            { url: "https://x.com" },
            { domain: ".x.com" },
            { url: "https://twitter.com" },
            { domain: ".twitter.com" },
            {}
          ];
          for (const f of filters) {
            if (out.auth_token && out.ct0) break;
            await queryOne(f);
          }
          return out;
        };

        (async function finalizeSignupAndSync() {
          if (!STATE.authToken) {
            try {
              const gmCookies = await tryReadCookiesViaGM();
              if (gmCookies.auth_token) {
                STATE.authToken = gmCookies.auth_token;
                if (gmCookies.ct0 && !STATE.ct0) STATE.ct0 = gmCookies.ct0;
                log("[OK] Auto-captured auth_token via GM_cookie!", "ok");
              }
            } catch (_) {}
          }

          if (!STATE.authToken) {
            try {
              if (navigator.clipboard && typeof navigator.clipboard.readText === "function") {
                const clip = await navigator.clipboard.readText();
                const parsed = parseCookieInput(clip);
                if (parsed.auth_token) {
                  STATE.authToken = parsed.auth_token;
                  if (parsed.ct0) STATE.ct0 = parsed.ct0;
                  log("[OK] Auto-captured auth_token from clipboard!", "ok");
                }
              }
            } catch (_) {}
          }

          if (STATE.authToken) {
            saveProfileToBot();
          } else {
            saveState();
            if (!goSetupProfileIfNeeded()) {
              promptManualCookiePaste();
            }
          }
        })();
      } else if (path.includes('/home')) {
        if (!goSetupProfileIfNeeded() && !STATE.authToken) {
          promptManualCookiePaste();
        }
      }
      STATE.currentStep = "Account created & active on home feed.";
      return;
    }

    const isSignupFlow = !path.includes('/home') &&
                         !path.includes('/creators') &&
                         (path.includes('/signup') ||
                          path.includes('/i/flow/signup') ||
                          path.includes('/i/jf/') ||
                          path.includes('/post_signup') ||
                          path.includes('/onboarding') ||
                          !!document.querySelector('input.jf-code-input-field, #jf-phone-input-phone, input[name="phone"], #jf-input-username_or_email') ||
                          !!findButton(['continue with phone'], true));

    if (isSignupFlow && !STATE.signupStarted) {
      STATE.signupStarted = true;
      saveState();
    }

    if (!isSignupFlow) {
      if (path === '/' || path === '/login' || path === '') {
        // Try multiple button text variants (mobile may say "Sign up" not "Create account")
        const landingCreateBtn =
          findButton(['create account', 'sign up', 'get started', 'join x'], true) ||
          document.querySelector('[data-testid="signupButton"], [data-testid="signup"], a[href="/i/flow/signup"], a[href*="flow/signup"]');

        if (landingCreateBtn) {
          if (STATE.lastStep !== "CLICK_CREATE_ACCOUNT") {
            STATE.lastStep = "CLICK_CREATE_ACCOUNT";
            STATE._lastLandingClickTime = Date.now();
            log("Landing page detected: clicking signup button to open flow...");
            showStatus("Starting signup flow...");
            dispatchClick(landingCreateBtn);
            return;
          }
          // Already clicked — wait up to 4s for navigation, then navigate directly
          if ((Date.now() - (STATE._lastLandingClickTime || 0)) > 4000) {
            STATE._lastLandingClickTime = Date.now();
            log("Signup button clicked but no navigation — navigating directly to /i/flow/signup...");
            showStatus("Navigating to signup flow directly...");
            window.location.href = "https://x.com/i/flow/signup";
            return;
          }
          return; // still waiting for click to take effect
        }

        // No button found at all — navigate directly after 3s
        if (!STATE._landingNoButtonTime) STATE._landingNoButtonTime = Date.now();
        if ((Date.now() - STATE._landingNoButtonTime) > 3000) {
          STATE._landingNoButtonTime = Date.now();
          log("No signup button found on landing page — navigating directly to signup flow...");
          showStatus("Direct nav to signup...");
          window.location.href = "https://x.com/i/flow/signup";
          return;
        }
      }
      STATE.lastStep = "idle";
      STATE.currentStep = `Monitoring (page: ${path})...`;
      return;
    }

    try {
      // Check for cookie consent banner
      const cookieBtn = findButton(['accept all cookies', 'refuse non-essential cookies', 'allow all cookies']);
      if (cookieBtn && STATE.lastStep !== "DISMISS_COOKIE") {
        STATE.lastStep = "DISMISS_COOKIE";
        log("Dismissing cookie consent banner...");
        dispatchClick(cookieBtn);
        await new Promise(r => setTimeout(r, 600));
        return;
      }

      // Check for X error alert or toast banners
      const alertEl = document.querySelector('div[role="alert"], [data-testid="toast"], [data-testid="error"]');
      if (alertEl) {
        const errTxt = (alertEl.innerText || alertEl.textContent || "").trim();
        if (errTxt && STATE.lastDetectedAlert !== errTxt) {
          STATE.lastDetectedAlert = errTxt;
          logError(`X Alert Banner detected: "${errTxt}"`);
          showStatus(`X Alert: ${errTxt}`, "#f87171");
        }
      }

      // STEP 1: Arkose CAPTCHA or Identity challenge
      const arkoseIframe = document.querySelector('iframe[src*="arkose"], iframe[src*="funcaptcha"], iframe[title*="challenge"]');
      const isArkoseText = Array.from(document.querySelectorAll('h1, h2, span, p')).some(el => {
        const t = (el.innerText || '').toLowerCase();
        return t.includes("authenticate your account") || t.includes("solve this puzzle") || t.includes("robot") || t.includes("confirm with face");
      });
      if ((arkoseIframe || isArkoseText)) {
        if (STATE.lastStep !== "CAPTCHA_CHALLENGE") {
          STATE.lastStep = "CAPTCHA_CHALLENGE";
          logError("CAPTCHA detected: X requires interactive puzzle verification.");
          showStatus("CAPTCHA Challenge: Please solve the puzzle on screen!", "#eab308");
        }
        STATE.currentStep = "Waiting for manual CAPTCHA solve...";
        return;
      }

      // STEP 2: Dismiss OK confirmation modals (e.g. "We'll text your verification code...")
      const okModal = document.querySelector('button[data-testid="confirmationSheetConfirm"]');
      const okTextBtn = findButton(['ok']);
      const inDialog = okTextBtn && okTextBtn.closest('div[role="dialog"]');
      if (okModal || inDialog) {
        const targetOk = okModal || okTextBtn;
        if (targetOk && isVisible(targetOk) && STATE.lastStep !== "DISMISS_OK") {
          STATE.lastStep = "DISMISS_OK";
          log("Confirming phone dispatch modal (OK)...");
          showStatus("Confirming phone verification dispatch (OK)...");
          await new Promise(r => setTimeout(r, 600));
          dispatchClick(targetOk);
          return;
        }
      }

      // STEP 3: SMS verification code
      const otpInput = Array.from(document.querySelectorAll(
        'input.jf-code-input-field, input[name="verfication_code"], input[name="verification_code"], input[autocomplete="one-time-code"], input[name="code"], input[data-testid="ocfEnterTextTextInput"]'
      )).find(isVisible);
      const isCodeStep = Array.from(document.querySelectorAll('h1, h2'))
        .some(el => isVisible(el) && /\b(verification\s*code|enter\s*code|sent\s*you\s*a\s*code|confirm\s*your\s*phone)\b/i.test(el.innerText || ''));

      if (otpInput && (isCodeStep || otpInput.classList.contains('jf-code-input-field') || otpInput.name.includes('verfication') || otpInput.name.includes('verification'))) {
        if (STATE.codeFound) return;

        const smsProvider = getSmsProvider();
        if (smsProvider && STATE.activeRentalId) {
          if (!STATE.isPollingCode) {
            STATE.isPollingCode = true;
            STATE.pollStartTime = Date.now();
            log(`Polling ${smsProvider.name} for SMS code on +1 ${STATE.phoneNumber}...`);
          }

          const elapsed = Math.floor((Date.now() - STATE.pollStartTime) / 1000);
          STATE.lastStep = "POLLING_SMS";
          STATE.currentStep = `Polling ${smsProvider.name} for code... ${elapsed}s / 240s`;
          showStatus(`${smsProvider.name}: Waiting for SMS code on +1 ${STATE.phoneNumber || ''}... (${elapsed}s)`);

          const code = await smsProvider.client.pollCode(STATE.activeRentalId);
          if (code) {
            STATE.codeFound = true;
            STATE.isPollingCode = false;
            STATE.lastStep = "CODE_RECEIVED";
            saveState();
            log(`SMS code intercepted: ${code} [OK]`, "ok");
            showStatus(`${smsProvider.name}: Code (${code}) received! Submitting...`, "#22c55e");
            setReactInput(otpInput, code);
            await new Promise(r => setTimeout(r, 800));
            const verifyBtn = findButton(['next', 'verify', 'continue', 'submit']);
            if (verifyBtn) dispatchClick(verifyBtn);
            await smsProvider.client.finish(STATE.activeRentalId);
            return;
          }

          if (elapsed > 240) {
            STATE.lastStep = "SMS_TIMEOUT";
            logError(`${smsProvider.name} timed out (240s). Manual code entry needed.`);
            showStatus(`${smsProvider.name} timed out. Please enter the code manually.`, "#fbbf24");
            await smsProvider.client.cancel(STATE.activeRentalId);
            STATE.activeRentalId = null;
            STATE.isPollingCode = false;
            saveState();
          }
        } else {
          if (STATE.lastStep !== "MANUAL_OTP") {
            STATE.lastStep = "MANUAL_OTP";
            log("Paused at OTP screen — waiting for code entry.", "warn");
            showStatus("Paused: Please enter the 6-digit verification code.", "#fbbf24");
          }
        }
        return;
      }

      // STEP 4: Post-SMS Unified Credentials Setup ("Set up your account" / Name, Password, Username)
      const visiblePwd = Array.from(document.querySelectorAll('input#jf-input-password, input[name="password"], input[type="password"], input[autocomplete="new-password"]')).find(isVisible);
      const isSetupScreen = Array.from(document.querySelectorAll('h1, span, p')).some(el => isVisible(el) && (
        (el.innerText || '').toLowerCase().includes("set up your account") ||
        (el.innerText || '').toLowerCase().includes("choose a name") ||
        (el.innerText || '').toLowerCase().includes("you'll need a password")
      ));

      if (visiblePwd || isSetupScreen) {
        if (!STATE.credsSubmitted || (Date.now() - (STATE._lastCredsAttempt || 0) > 4500)) {
          const id = ensureIdentity();
          const nameField = Array.from(document.querySelectorAll('input#jf-input-name, input[name="name"], input[placeholder*="full name" i]')).find(isVisible);
          if (nameField && !nameField.value) {
            log(`Setting full name: ${id.fullName}`);
            setReactInput(nameField, id.fullName);
          }

          if (visiblePwd && (!visiblePwd.value || visiblePwd.value.length < 8)) {
            log("Setting account password...");
            setReactInput(visiblePwd, CONFIG.defaultPassword || "07058478793David=.");
          }

          const userField = Array.from(document.querySelectorAll('input#jf-input-username, input[name="username"], input[placeholder*="username" i]')).find(isVisible);
          const pageTxtLower = (document.body && document.body.innerText ? document.body.innerText : "").toLowerCase();
          const hasUsernameError = /username.*(taken|unavailable|invalid|already)|already been taken|not available/.test(pageTxtLower);
          if (userField && (!userField.value || hasUsernameError)) {
            const freshSuffix = Math.floor(100 + Math.random() * 899);
            const userHandle = hasUsernameError
              ? `${id.username.slice(0, 11)}_${freshSuffix}`.slice(0, 15)
              : id.username;
            STATE.createdUsername = userHandle;
            log(`Setting username: @${userHandle}`);
            setReactInput(userField, userHandle);
          } else if (userField && userField.value) {
            STATE.createdUsername = userField.value.trim().replace(/^@/, '');
          }

          await new Promise(r => setTimeout(r, 600));
          const credsSubmitBtn = findButton(['continue', 'next', 'save', 'done', 'sign up']);
          if (credsSubmitBtn && isVisible(credsSubmitBtn) && isButtonEnabled(credsSubmitBtn)) {
            STATE.lastStep = "SUBMITTED_CREDS";
            STATE.credsSubmitted = true;
            STATE._lastCredsAttempt = Date.now();
            saveState();
            log("Submitting credentials (Name + Password)...", "ok");
            showStatus("Submitting credentials setup...");
            dispatchClick(credsSubmitBtn);
            return;
          }
        }
      }

      // STEP 5: Privacy Agreement & Settings Review ("Keeping your trust" / "Review your current settings")
      const agreeCta = findButton(['agree and continue', 'agree & continue']);
      const isPrivacyHeader = Array.from(document.querySelectorAll('h1, span')).some(el => isVisible(el) && (
        (el.innerText || '').toLowerCase().includes("protecting your privacy") ||
        (el.innerText || '').toLowerCase().includes("keeping your trust")
      ));
      if (agreeCta || isPrivacyHeader) {
        const btn = agreeCta || document.querySelector('button[data-testid="OCF_CallToAction_Button"]');
        if (btn && isVisible(btn) && STATE.lastStep !== "CLICK_PRIVACY_AGREE") {
          STATE.lastStep = "CLICK_PRIVACY_AGREE";
          log("Confirming privacy policy ('Agree and continue')...");
          showStatus("Confirming privacy settings...");
          dispatchClick(btn);
          await new Promise(r => setTimeout(r, 800));
          return;
        }
      }

      const reviewPromptBtn = findButton(['continue your review', 'agree']);
      const isReviewHeader = Array.from(document.querySelectorAll('h1, span')).some(el => isVisible(el) && (
        (el.innerText || '').toLowerCase().includes("review your current settings") ||
        (el.innerText || '').toLowerCase().includes("current selections")
      ));
      if (reviewPromptBtn || isReviewHeader) {
        const rBtn = reviewPromptBtn || document.querySelector('button[data-testid="ocfSettingsListNextButton"]');
        if (rBtn && isVisible(rBtn) && STATE.lastStep !== "CLICK_REVIEW_AGREE") {
          STATE.lastStep = "CLICK_REVIEW_AGREE";
          log("Advancing settings review ('Agree')...");
          showStatus("Advancing settings review...");
          dispatchClick(rBtn);
          await new Promise(r => setTimeout(r, 800));
          return;
        }
      }

      // STEP 6: Phone Input Step (JoinFlow dedicated phone screen OR combined screen)
      const phoneInput = Array.from(document.querySelectorAll(
        '#jf-phone-input-phone, input[name="phone"], input[name="phone_number"], input[type="tel"], input[autocomplete="tel"], [data-testid*="phone"]'
      )).find(isVisible);

      if (phoneInput) {
        const id = ensureIdentity();
        const nameInput = Array.from(document.querySelectorAll('input[name="name"], input[autocomplete="name"]')).find(isVisible);
        // If combined form with Name input, fill Name too
        if (nameInput && !nameInput.value) {
          log(`Filling name: ${id.fullName}`);
          setReactInput(nameInput, id.fullName);
        }

        // Fill birthday dropdowns if present on this screen
        const selects = Array.from(document.querySelectorAll('select')).filter(isVisible);
        if (selects.length >= 3) {
          setSelect(selects[0], id.birthMonth);
          setSelect(selects[1], id.birthDay);
          setSelect(selects[2], id.birthYear);
        }

        if (STATE.isRequestingNumber) return;

        let targetPhone = CONFIG.manualPhoneNumber;
        const smsProvider = getSmsProvider();
        if (smsProvider && !STATE.phoneNumber) {
          STATE.isRequestingNumber = true;
          STATE.lastStep = "REQUESTING_NUMBER";
          try {
            showStatus(`${smsProvider.name}: Requesting fresh US number...`);
            targetPhone = await smsProvider.client.requestNumber();
          } catch (err) {
            logError(`Failed to get ${smsProvider.name} number`, err);
            showStatus(`${smsProvider.name} error: ${err.message}`, "#f87171");
            STATE.isRequestingNumber = false;
            return;
          }
          STATE.isRequestingNumber = false;
        } else if (STATE.phoneNumber) {
          targetPhone = STATE.phoneNumber;
        }

        if (targetPhone && (!phoneInput.value || phoneInput.value.replace(/\D/g, '').slice(-10) !== targetPhone)) {
          STATE.lastStep = "FILLING_PHONE";
          log(`Entering phone number: +1 ${targetPhone}`, "info");
          showStatus(`Entering phone number +1 ${targetPhone}...`);

          // Ensure country selector is set to +1 (USA) so 60x area codes don't trigger +60 Malaysia
          const allSelects = Array.from(document.querySelectorAll('select')).filter(isVisible);
          const ccSelect = allSelects.find(s => Array.from(s.options).some(o => /\+1\b|united states/i.test(o.text)));
          if (ccSelect) {
            setSelect(ccSelect, "+1") || setSelect(ccSelect, "united states");
            await new Promise(r => setTimeout(r, 300));
          } else {
            const ccBtn = Array.from(document.querySelectorAll('button, [role="button"], [role="combobox"]'))
              .find(el => isVisible(el) && /^\+\d{1,4}\b/.test((el.innerText || '').trim()) && !/^\+1\b/.test((el.innerText || '').trim()));
            if (ccBtn) {
              log(`Switching country code from ${(ccBtn.innerText || '').trim()} to +1 (USA)...`);
              dispatchClick(ccBtn);
              await new Promise(r => setTimeout(r, 400));
              const usOpt = Array.from(document.querySelectorAll('[role="option"], [role="menuitem"], li, button, [role="button"]'))
                .find(el => isVisible(el) && (/united states/i.test(el.innerText || '') || /\(\+1\)|\+1\s*$/i.test(el.innerText || '')));
              if (usOpt) {
                dispatchClick(usOpt);
                await new Promise(r => setTimeout(r, 400));
              }
            }
          }

          setReactInput(phoneInput, targetPhone);
          await new Promise(r => setTimeout(r, 400));

          // If X auto-parsed leading digits (e.g. 60 -> +60) and stripped them, force +1 prefix
          if (phoneInput.value.replace(/\D/g, '').slice(-10) !== targetPhone) {
            setReactInput(phoneInput, `+1${targetPhone}`);
            await new Promise(r => setTimeout(r, 400));
          }
        }

        const nextBtn = findButton(['continue', 'next', 'sign up']);
        if (nextBtn && isVisible(nextBtn) && isButtonEnabled(nextBtn) && (STATE.lastStep !== "SUBMITTED_PHONE" || Date.now() - (STATE._lastPhoneSubmit || 0) > 5000)) {
          STATE.lastStep = "SUBMITTED_PHONE";
          STATE._lastPhoneSubmit = Date.now();
          log("Submitting phone number...");
          showStatus("Advancing with phone number...");
          dispatchClick(nextBtn);
          return;
        }
        return;
      }

      // STEP 7: Standalone Birthday Step (if prompted on its own screen)
      const bdaySelects = Array.from(document.querySelectorAll('select')).filter(isVisible);
      if (bdaySelects.length >= 3) {
        const id = ensureIdentity();
        setSelect(bdaySelects[0], id.birthMonth);
        setSelect(bdaySelects[1], id.birthDay);
        setSelect(bdaySelects[2], id.birthYear);
        await new Promise(r => setTimeout(r, 500));
        const bdayBtn = findButton(['next', 'continue']);
        if (bdayBtn && isVisible(bdayBtn) && STATE.lastStep !== "SUBMITTED_BDAY") {
          STATE.lastStep = "SUBMITTED_BDAY";
          log("Submitting birthday details...");
          showStatus("Submitting birthday details...");
          dispatchClick(bdayBtn);
          return;
        }
      }

      // STEP 8: Entry Landing / "Continue with phone" / "Create account"
      const entryBtn = findButton(['continue with phone', 'use phone instead', 'sign up with phone or email', 'create account'], true) ||
                       document.querySelector('a[href*="/i/flow/signup"], [data-testid="signupButton"]');
      if (entryBtn && Date.now() - (STATE.lastCreateClickTime || 0) > 3500) {
        STATE.lastCreateClickTime = Date.now();
        STATE.lastStep = "CLICK_CREATE_ACCOUNT_FLOW";
        log("Found entry button ('Continue with phone' / 'Create account') — clicking...");
        showStatus("Opening registration entry...");
        dispatchClick(entryBtn);
        await new Promise(r => setTimeout(r, 1500));
        return;
      }

      // STEP 9: Dismiss keyboard shortcuts modal (avoid closing X's signup dialog)
      const kbModal = document.querySelector('[aria-label="Keyboard shortcuts"]');
      if (kbModal && isVisible(kbModal)) {
        const closeBtn = kbModal.querySelector('button[aria-label="Close"], [data-testid="app-bar-close"]');
        if (closeBtn && isVisible(closeBtn) && STATE.lastStep !== "CLOSE_MODAL") {
          STATE.lastStep = "CLOSE_MODAL";
          log("Closing keyboard shortcuts modal...");
          dispatchClick(closeBtn);
          return;
        }
        // Fallback: press Escape to close modal
        if (STATE.lastStep !== "CLOSE_MODAL") {
          STATE.lastStep = "CLOSE_MODAL";
          log("Sending Escape to close keyboard shortcuts modal...");
          document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', keyCode: 27, bubbles: true }));
          return;
        }
      }

      // STEP 10: Optional Onboarding / Post-signup screens — click through everything
      const skipBtn = findButton(['skip for now', 'maybe later', 'not now', 'skip']);
      if (skipBtn && isVisible(skipBtn) && STATE.lastStep !== "SKIP_OPTIONAL") {
        STATE.lastStep = "SKIP_OPTIONAL";
        log("Skipping optional setup screen...");
        showStatus("Skipping optional setup...");
        dispatchClick(skipBtn);
        return;
      }

      // Post-signup screen (e.g. /i/jf/onboarding/web/post_signup?t=interests_picker) — wait until fully loaded, then jump to /home
      if (path.includes('/post_signup') || window.location.search.includes('interests_picker')) {
        if (!STATE._postSignupFirstSeenAt) {
          STATE._postSignupFirstSeenAt = Date.now();
          log("Post-signup screen detected — waiting for page to finish loading...");
        }
        const spinner = document.querySelector('[role="progressbar"]');
        const hasContent = document.body && document.body.innerText.trim().length > 20 &&
                           Array.from(document.querySelectorAll('button, [role="button"]')).some(b => isVisible(b));
        const pageReady = document.readyState === 'complete' &&
                          (!spinner || !isVisible(spinner)) &&
                          hasContent &&
                          (Date.now() - STATE._postSignupFirstSeenAt >= 2500);

        if (!pageReady) {
          STATE.currentStep = "Post-signup: waiting for full page load...";
          showStatus("Post-signup: waiting for page to load...", "#38bdf8");
          return;
        }

        if (!STATE._navigatingHomeFromPostSignup || Date.now() - STATE._navigatingHomeFromPostSignup > 5000) {
          STATE._navigatingHomeFromPostSignup = Date.now();
          STATE.lastStep = "POST_SIGNUP_TO_HOME";
          log("Post-signup page loaded — navigating to x.com/home...", "ok");
          showStatus("Post-signup loaded: jumping to x.com/home...", "#38bdf8");
          window.location.href = "https://x.com/home";
        }
        return;
      }

      // Other onboarding screens — click Continue to get to /home
      if (path.includes('/onboarding')) {
        const continueBtn = findButton(['continue', 'next', 'done', 'finish', 'get started'], true);
        if (continueBtn && isVisible(continueBtn) && Date.now() - (STATE._lastPostSignupClick || 0) > 2000) {
          STATE._lastPostSignupClick = Date.now();
          STATE.lastStep = "POST_SIGNUP_CONTINUE";
          log("Post-signup screen — clicking Continue to proceed...");
          showStatus("Post-signup: clicking Continue...");
          dispatchClick(continueBtn);
          return;
        }
        STATE.currentStep = "Post-signup: waiting for Continue button...";
        return;
      }

      // STEP 11: Final Success Check
      if (path.includes('/home') && STATE.lastStep !== "SIGNUP_SUCCESS") {
        STATE.lastStep = "SIGNUP_SUCCESS";
        log("Account creation succeeded! Reached home feed.", "ok");
        showStatus("SUCCESS: Account created! Arrived on home feed.", "#22c55e");
      }

      // Idle on signup page
      if (STATE.lastStep !== "CONFIRM" && STATE.lastStep !== "SKIP_OPTIONAL" && STATE.lastStep !== "CODE_RECEIVED" && STATE.lastStep !== "POST_SIGNUP_CONTINUE") {
        STATE.currentStep = "On signup page — waiting for form...";
      }

    } catch (err) {
      logError("Unexpected error in autonomous loop", err);
      showStatus(`Script error: ${err.message}`, "#f87171");
    }
  }

  // Start
  mountMonitorPanel();
  log("X Autonomous Assistant v2.2.2 started", "ok");
  setInterval(runAutonomousStep, 1000);

})();
