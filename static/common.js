const STORE_KEY = "chaldea-roster-v1";

const state = {
  data: null,
  servantOwned: {},
  servantMaxBond: {},
  ceOwned: {},
  servantOwnUndo: null,
  ceOwnUndo: null,
};

let memoryStore = {};
let storeReady = null;
let saveTimer = null;
let saveChain = Promise.resolve();

function readLocalStore() {
  try {
    return JSON.parse(localStorage.getItem(STORE_KEY) || "{}");
  } catch (err) {
    return {};
  }
}

function storeHasData(data) {
  if (!data || typeof data !== "object") return false;
  return !!(
    data.servantOwned
    || data.servantMaxBond
    || data.ceOwned
    || data.optimizeSettings
    || typeof data.showUnowned === "boolean"
    || typeof data.showMaxBond === "boolean"
  );
}

async function loadRemoteStore() {
  const resp = await fetch("/api/save");
  const payload = await resp.json();
  if (!payload.ok) throw new Error(payload.error || "读取存档失败");
  return payload.data && typeof payload.data === "object" ? payload.data : {};
}

async function writeRemoteStore(data) {
  const resp = await fetch("/api/save", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  const payload = await resp.json();
  if (!payload.ok) throw new Error(payload.error || "保存失败");
}

async function initStore() {
  const remote = await loadRemoteStore();
  const local = readLocalStore();
  if (storeHasData(remote)) {
    memoryStore = remote;
  } else if (storeHasData(local)) {
    memoryStore = local;
    await writeRemoteStore(memoryStore);
  } else {
    memoryStore = {};
  }
  localStorage.setItem(STORE_KEY, JSON.stringify(memoryStore));
  return memoryStore;
}

function ensureStore() {
  if (!storeReady) storeReady = initStore();
  return storeReady;
}

function loadStore() {
  return memoryStore;
}

function flushStore() {
  const snapshot = memoryStore;
  saveChain = saveChain.then(() => writeRemoteStore(snapshot)).catch((err) => {
    console.error(err);
  });
  return saveChain;
}

function scheduleSave() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => {
    flushStore();
  }, 200);
}

function saveStore(extra) {
  memoryStore = {
    ...memoryStore,
    servantOwned: state.servantOwned,
    servantMaxBond: state.servantMaxBond,
    ceOwned: state.ceOwned,
    servantOwnUndo: state.servantOwnUndo,
    ceOwnUndo: state.ceOwnUndo,
    ...(extra || {}),
  };
  localStorage.setItem(STORE_KEY, JSON.stringify(memoryStore));
  scheduleSave();
}

function applyStoredRoster() {
  const stored = loadStore();
  state.servantOwned = stored.servantOwned || {};
  state.servantMaxBond = stored.servantMaxBond || {};
  state.ceOwned = stored.ceOwned || {};
  state.servantOwnUndo = stored.servantOwnUndo || null;
  state.ceOwnUndo = stored.ceOwnUndo || null;
  refreshUndoButtons();
  return stored;
}

function refreshUndoButtons() {
  const servantBtn = document.getElementById("undoServantOwnBtn");
  const ceBtn = document.getElementById("undoCeOwnBtn");
  if (servantBtn) servantBtn.classList.toggle("hidden", !state.servantOwnUndo);
  if (ceBtn) ceBtn.classList.toggle("hidden", !state.ceOwnUndo);
}

function confirmAction(message) {
  return new Promise((resolve) => {
    let overlay = document.getElementById("confirmOverlay");
    if (!overlay) {
      overlay = document.createElement("div");
      overlay.id = "confirmOverlay";
      overlay.className = "overlay hidden";
      overlay.innerHTML = `
        <div class="dialog confirm-dialog">
          <h2>请确认</h2>
          <p id="confirmMessage"></p>
          <div class="dialog-actions">
            <button class="text-btn" id="confirmCancelBtn" type="button">取消</button>
            <button class="btn" id="confirmOkBtn" type="button">确认</button>
          </div>
        </div>
      `;
      document.body.appendChild(overlay);
    }
    const messageEl = document.getElementById("confirmMessage");
    const okBtn = document.getElementById("confirmOkBtn");
    const cancelBtn = document.getElementById("confirmCancelBtn");
    messageEl.textContent = message;
    overlay.classList.remove("hidden");

    const finish = (value) => {
      overlay.classList.add("hidden");
      okBtn.onclick = null;
      cancelBtn.onclick = null;
      overlay.onclick = null;
      document.removeEventListener("keydown", onKey);
      resolve(value);
    };
    const onKey = (event) => {
      if (event.key === "Escape") finish(false);
    };
    okBtn.onclick = () => finish(true);
    cancelBtn.onclick = () => finish(false);
    overlay.onclick = (event) => {
      if (event.target === overlay) finish(false);
    };
    document.addEventListener("keydown", onKey);
    cancelBtn.focus();
  });
}

window.addEventListener("beforeunload", () => {
  if (!storeReady) return;
  clearTimeout(saveTimer);
  const body = JSON.stringify(memoryStore);
  if (navigator.sendBeacon) {
    navigator.sendBeacon("/api/save", new Blob([body], { type: "application/json" }));
  }
});

function servantOwned(servant) {
  return state.servantOwned[servant.id] !== false;
}

function servantMaxBond(servant) {
  return !!state.servantMaxBond[servant.id];
}

function ceOwned(ce) {
  if (Object.prototype.hasOwnProperty.call(state.ceOwned, ce.collectionNo)) {
    return !!state.ceOwned[ce.collectionNo];
  }
  return ce.defaultOwned !== false;
}

function resultRank(servant) {
  const owned = servantOwned(servant);
  const maxBond = servantMaxBond(servant);
  if (owned && !maxBond) return 0;
  if (owned && maxBond) return 1;
  if (!owned && !maxBond) return 2;
  return 3;
}

function visibleInResults(servant, showUnowned, showMaxBond) {
  if (!servantOwned(servant) && !showUnowned) return false;
  if (servantMaxBond(servant) && !showMaxBond) return false;
  return true;
}

function compactSearch(text) {
  if (typeof normalizeSearch === "function") return normalizeSearch(text);
  return String(text || "").toLowerCase().replace(/\s+/g, "");
}

function servantSearchText(servant) {
  const aliasMap = window.SERVANT_ALIASES || {};
  const aliases = [
    ...(aliasMap[servant.collectionNo] || []),
    ...(typeof aliasesFromRules === "function" ? aliasesFromRules(servant, window.SERVANT_NAME_RULES) : []),
  ];
  return compactSearch(`${servant.name}${servant.collectionNo}${servant.classLabel}${aliases.join("")}`);
}

function ceSearchText(ce) {
  const aliasMap = window.CE_ALIASES || {};
  const aliases = [
    ...(aliasMap[ce.collectionNo] || []),
    ...(typeof aliasesFromRules === "function" ? aliasesFromRules(ce, window.CE_NAME_RULES) : []),
  ];
  return compactSearch(`${ce.name}${ce.collectionNo}${ce.traitText || ""}${aliases.join("")}`);
}

function matchesKeyword(haystack, keyword) {
  const needle = compactSearch(keyword);
  return !needle || haystack.includes(needle);
}

const CLASS_ICON_IDS = {
  saber: 1,
  archer: 2,
  lancer: 3,
  rider: 4,
  caster: 5,
  assassin: 6,
  berserker: 7,
  shielder: 8,
  ruler: 9,
  alterEgo: 10,
  avenger: 11,
  moonCancer: 23,
  foreigner: 25,
  pretender: 28,
  beast: 33,
  beastEresh: 33,
  unBeastOlgaMarie: 40,
};

const CLASS_LABEL_TO_NAME = {
  剑阶: "saber",
  弓阶: "archer",
  枪阶: "lancer",
  骑阶: "rider",
  术阶: "caster",
  杀阶: "assassin",
  狂阶: "berserker",
  盾阶: "shielder",
  尺阶: "ruler",
  仇阶: "avenger",
  他人格: "alterEgo",
  月癌: "moonCancer",
  降临者: "foreigner",
  伪装者: "pretender",
  兽阶: "beast",
  "兽阶（埃列什）": "beastEresh",
  非兽阶: "unBeastOlgaMarie",
};

function servantById(id) {
  return state.data.servants.find((item) => item.id === id);
}

function servantClassName(servant) {
  if (!servant) return "";
  return servant.className || CLASS_LABEL_TO_NAME[servant.classLabel] || "";
}

function classIconBucket(rarity) {
  const value = Number(rarity) || 0;
  if (value <= 0) return 0;
  if (value <= 2) return 1;
  if (value === 3) return 2;
  return 3;
}

function servantClassIcon(servant) {
  const classId = CLASS_ICON_IDS[servantClassName(servant)] || 12;
  return `https://static.atlasacademy.io/CN/ClassIcons/class${classIconBucket(servant && servant.rarity)}_${classId}.png`;
}

function servantMetaText(servant) {
  if (!servant) return "";
  const rarity = servant.rarity != null ? `${servant.rarity}星` : "";
  return [servant.classLabel, rarity].filter(Boolean).join(" · ");
}

function servantFaceHtml(servant, extraAttrs) {
  if (!servant) return "";
  return `
    <div class="face-wrap">
      <img class="face" src="${servant.face}" alt="${servant.name}" ${extraAttrs || ""} />
      <img class="class-icon" src="${servantClassIcon(servant)}" alt="${servant.classLabel || "职阶"}" />
    </div>
  `;
}

function equipByNo(no) {
  return state.data.equips.find((item) => item.collectionNo === no);
}

function ceIsReward(ce) {
  if (!ce) return false;
  if (typeof ce.rewardCe === "boolean") return ce.rewardCe;
  return !!(ce.bond || ce.rate || ce.flat);
}

function ceFreeOnSlot(slot, ces, ceIndex) {
  const ce = ces[ceIndex];
  if (!ce) return false;
  if (slot.support) return true;
  return !!(slot.grand && ceIsReward(ce) && (ceIndex === 1 || ces.length === 1));
}

function renderMeta(meta) {
  const card = document.getElementById("metaCard");
  if (!card) return;
  const latest = meta.latestServant || {};
  card.innerHTML = `
    <div><strong>国服数据</strong> · ${meta.servantCount} 名从者</div>
    <div>最新收录 No.${latest.collectionNo || "-"} ${latest.name || ""}</div>
    <div>数据时间 ${meta.dataTimeText || "-"}</div>
    <div>特性牵绊礼装 ${meta.ceCount} 张 · 常用羁绊礼装 ${meta.bondCeCount || 0} 张</div>
  `;
}

function renderServantRoster() {
  const roster = document.getElementById("servantRoster");
  if (!roster) return;
  const keyword = (document.getElementById("rosterSearch").value || "").trim().toLowerCase();
  const filter = document.getElementById("rosterOwnFilter").value;
  const rows = state.data.servants.filter((servant) => {
    if (keyword && !matchesKeyword(servantSearchText(servant), keyword)) return false;
    if (filter === "owned" && !servantOwned(servant)) return false;
    if (filter === "unowned" && servantOwned(servant)) return false;
    if (filter === "max" && !servantMaxBond(servant)) return false;
    return true;
  });
  roster.innerHTML = rows.map((servant) => {
    const no = servant.collectionNo > 0 ? `No.${servant.collectionNo}` : `ID ${servant.id}`;
    return `
      <div class="roster-row">
        ${servantFaceHtml(servant)}
        <div>
          <strong>${servant.name}</strong>
          <p>${no} · ${servantMetaText(servant)} · cost ${servant.cost}</p>
        </div>
        <label class="check"><input type="checkbox" data-own-servant="${servant.id}" ${servantOwned(servant) ? "checked" : ""} /> 持有</label>
        <label class="check"><input type="checkbox" data-max-servant="${servant.id}" ${servantMaxBond(servant) ? "checked" : ""} /> 满绊</label>
      </div>
    `;
  }).join("") || `<div class="empty">没有符合条件的从者。</div>`;
}

function bindServantRoster(onChange) {
  const roster = document.getElementById("servantRoster");
  if (!roster) return;
  document.getElementById("rosterSearch").addEventListener("input", renderServantRoster);
  document.getElementById("rosterOwnFilter").addEventListener("change", renderServantRoster);
  roster.addEventListener("change", (event) => {
    const own = event.target.closest("[data-own-servant]");
    const max = event.target.closest("[data-max-servant]");
    if (own) {
      state.servantOwned[Number(own.dataset.ownServant)] = own.checked;
      state.servantOwnUndo = null;
    }
    if (max) state.servantMaxBond[Number(max.dataset.maxServant)] = max.checked;
    saveStore();
    refreshUndoButtons();
    if (onChange) onChange();
  });
  document.getElementById("ownAllServantsBtn").addEventListener("click", async () => {
    const ok = await confirmAction("确定将全部从者标记为持有吗？这会覆盖当前的持有状态。确认后仍可撤销。");
    if (!ok) return;
    state.servantOwnUndo = { ...state.servantOwned };
    state.data.servants.forEach((servant) => { state.servantOwned[servant.id] = true; });
    saveStore();
    refreshUndoButtons();
    if (onChange) onChange();
  });
  document.getElementById("clearServantsBtn").addEventListener("click", async () => {
    const ok = await confirmAction("确定将全部从者标记为未持有吗？这会覆盖当前的持有状态。确认后仍可撤销。");
    if (!ok) return;
    state.servantOwnUndo = { ...state.servantOwned };
    state.data.servants.forEach((servant) => { state.servantOwned[servant.id] = false; });
    saveStore();
    refreshUndoButtons();
    if (onChange) onChange();
  });
  const undoBtn = document.getElementById("undoServantOwnBtn");
  if (undoBtn) {
    undoBtn.addEventListener("click", () => {
      if (!state.servantOwnUndo) return;
      state.servantOwned = { ...state.servantOwnUndo };
      state.servantOwnUndo = null;
      saveStore();
      refreshUndoButtons();
      if (onChange) onChange();
    });
  }
  refreshUndoButtons();
}

function bindRefresh(reload) {
  const btn = document.getElementById("refreshBtn");
  if (!btn) return;
  btn.addEventListener("click", async () => {
    btn.disabled = true;
    btn.textContent = "正在同步…";
    try {
      const resp = await fetch("/api/refresh", { method: "POST" });
      const payload = await resp.json();
      if (!payload.ok) throw new Error(payload.error || "同步失败");
      await reload();
    } catch (err) {
      alert(`同步失败：${err.message}`);
    } finally {
      btn.disabled = false;
      btn.textContent = "同步最新国服数据";
    }
  });
}

async function fetchDataset() {
  await ensureStore();
  const resp = await fetch("/api/dataset");
  const data = await resp.json();
  if (data.error) throw new Error(data.error);
  state.data = data;
  applyStoredRoster();
  renderMeta(data.meta);
  return data;
}
