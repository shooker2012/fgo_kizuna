function blankSlots() {
  return Array.from({ length: 6 }, (_, index) => ({
    servantId: null,
    ceIds: index === 1 ? [910] : [],
    grand: false,
    support: index === 1,
  }));
}

const optState = {
  slots: blankSlots(),
  selectedSlot: 1,
  servantKeyword: "",
  ceKeyword: "",
  lastOpt: null,
  resultIndex: 0,
};

const els = {
  ceRosterSearch: document.getElementById("ceRosterSearch"),
  ceRosterScope: document.getElementById("ceRosterScope"),
  ceRoster: document.getElementById("ceRoster"),
  ownCommonCesBtn: document.getElementById("ownCommonCesBtn"),
  resetCeOwnBtn: document.getElementById("resetCeOwnBtn"),
  teamCost: document.getElementById("teamCost"),
  baseBond: document.getElementById("baseBond"),
  partyBoard: document.getElementById("partyBoard"),
  slotEditor: document.getElementById("slotEditor"),
  optimizeBtn: document.getElementById("optimizeBtn"),
  optBond: document.getElementById("optBond"),
  optHint: document.getElementById("optHint"),
  optResult: document.getElementById("optResult"),
  showUnowned: document.getElementById("showUnowned"),
  showMaxBond: document.getElementById("showMaxBond"),
  detailOverlay: document.getElementById("detailOverlay"),
  detailDialog: document.getElementById("detailDialog"),
  contextMenu: document.getElementById("contextMenu"),
};

function currentSlot() {
  return optState.slots[optState.selectedSlot];
}

function ceCapacity(slot) {
  return slot.grand ? 2 : 1;
}

function normalizeGrands() {
  let keptOwnGrand = false;
  optState.slots.forEach((slot) => {
    if (slot.support || !slot.grand) return;
    if (keptOwnGrand) {
      slot.grand = false;
      slot.ceIds = slot.ceIds.slice(0, 1);
      return;
    }
    keptOwnGrand = true;
  });
}

function sanitizeSlots(raw) {
  if (!Array.isArray(raw) || raw.length !== 6) return blankSlots();
  const slots = raw.map((slot) => ({
    servantId: slot && slot.servantId ? Number(slot.servantId) : null,
    ceIds: Array.isArray(slot && slot.ceIds) ? slot.ceIds.map(Number).filter((no) => no > 0) : [],
    grand: !!(slot && slot.grand),
    support: !!(slot && slot.support),
  }));
  if (slots.filter((slot) => slot.support).length !== 1) {
    slots.forEach((slot, index) => { slot.support = index === 1; });
  }
  slots.forEach((slot) => {
    slot.ceIds = slot.ceIds.slice(0, slot.grand ? 2 : 1);
  });
  return slots;
}

function saveOptimizeSettings() {
  saveStore({
    optimizeSettings: {
      teamCost: Number(els.teamCost.value) || 114,
      baseBond: Number(els.baseBond.value) || 1000,
      selectedSlot: optState.selectedSlot,
      slots: optState.slots,
    },
  });
}

function restoreOptimizeSettings(stored) {
  const settings = stored && stored.optimizeSettings;
  if (!settings) return;
  if (settings.teamCost) els.teamCost.value = String(settings.teamCost);
  if (settings.baseBond) els.baseBond.value = String(settings.baseBond);
  optState.slots = sanitizeSlots(settings.slots);
  normalizeGrands();
  const selected = Number(settings.selectedSlot);
  optState.selectedSlot = selected >= 0 && selected < 6 ? selected : 1;
}

function renderCeRoster() {
  const keyword = els.ceRosterSearch.value.trim();
  const scope = els.ceRosterScope.value;
  const rows = state.data.equips.filter((ce) => {
    if (keyword && !matchesKeyword(ceSearchText(ce), keyword)) return false;
    if (scope === "bond" && !ce.commonBond) return false;
    if (scope === "owned" && !ceOwned(ce)) return false;
    if (scope === "unowned" && ceOwned(ce)) return false;
    return true;
  }).slice(0, 300);
  els.ceRoster.innerHTML = rows.map((ce) => {
    const effect = ce.bond
      ? `${ce.rate ? `${ce.rate}%` : ""}${ce.flat ? ` +${ce.flat}` : ""} · ${ce.traitText}`
      : "无羁绊加成";
    return `
      <div class="roster-row">
        <img src="${ce.face}" alt="${ce.name}" />
        <div>
          <strong>${ce.name}</strong>
          <p>No.${ce.collectionNo} · cost ${ce.cost} · ${effect}</p>
        </div>
        <label class="check"><input type="checkbox" data-own-ce="${ce.collectionNo}" ${ceOwned(ce) ? "checked" : ""} /> 持有</label>
      </div>
    `;
  }).join("") || `<div class="empty">没有符合条件的礼装。</div>`;
}

function slotTitle(index, slot) {
  const row = index < 3 ? "前排" : "后排";
  const tags = [];
  if (slot.support) tags.push("助战");
  if (slot.grand) tags.push("冠位");
  return `${row} · 位置 ${index + 1}${tags.length ? ` · ${tags.join(" / ")}` : ""}`;
}

function renderPartyBoard() {
  els.partyBoard.innerHTML = optState.slots.map((slot, index) => {
    const servant = slot.servantId ? servantById(slot.servantId) : null;
    const ces = slot.ceIds.map((no) => equipByNo(no)).filter(Boolean);
    const capacity = ceCapacity(slot);
    const ceHtml = Array.from({ length: capacity }, (_, ceIndex) => {
      const ce = ces[ceIndex];
      const free = ceFreeOnSlot(slot, ces, ceIndex);
      return ce
        ? `<img src="${ce.face}" alt="${ce.name}" title="${ce.name}${free ? " · 不占 cost" : ""}" data-slot-ce="${ce.collectionNo}" data-slot-index="${index}" />`
        : `<span class="ce-empty"></span>`;
    }).join("");
    const badges = `${slot.support ? `<span class="slot-badge">助战</span>` : ""}${slot.grand ? `<span class="slot-badge" style="top:28px">冠位</span>` : ""}`;
    return `
      <button class="party-slot ${optState.selectedSlot === index ? "selected" : ""} ${servant ? "" : "empty"} ${slot.support ? "support" : ""}" data-slot="${index}" type="button">
        ${badges}
        <div class="ce-row">${ceHtml}</div>
        ${servant ? servantFaceHtml(servant, `data-slot-servant="${servant.id}" data-slot-index="${index}"`) : `<div class="empty">空位</div>`}
        <h3${servant ? ` data-slot-servant="${servant.id}" data-slot-index="${index}"` : ""}>${servant ? servant.name : "未设置"}</h3>
        <p${servant ? ` data-slot-servant="${servant.id}" data-slot-index="${index}"` : ""}>${servant ? servantMetaText(servant) : slotTitle(index, slot)}</p>
        ${servant ? `<p>${slotTitle(index, slot)}</p>` : ""}
      </button>
    `;
  }).join("");
}

function servantPicksForSlot() {
  const slot = currentSlot();
  const servantKeyword = optState.servantKeyword.trim();
  if (!servantKeyword) return [];
  const usedServants = new Set(optState.slots.filter((item, index) => index !== optState.selectedSlot && !item.support && item.servantId).map((item) => item.servantId));
  return state.data.servants.filter((item) => {
    if (!slot.support && !servantOwned(item)) return false;
    if (!slot.support && usedServants.has(item.id)) return false;
    return matchesKeyword(servantSearchText(item), servantKeyword);
  }).slice(0, 12);
}

function cePicksForSlot() {
  const slot = currentSlot();
  const ceKeyword = optState.ceKeyword.trim();
  if (!ceKeyword) return [];
  const usedOwnCes = new Set(optState.slots.flatMap((item, index) => (
    index === optState.selectedSlot || item.support ? [] : item.ceIds
  )));
  return state.data.equips.filter((ce) => {
    if (slot.ceIds.includes(ce.collectionNo)) return false;
    if (!slot.support && !ceOwned(ce)) return false;
    if (!slot.support && usedOwnCes.has(ce.collectionNo)) return false;
    if (slot.grand && slot.ceIds.length >= 1 && !ceIsReward(ce)) return false;
    return matchesKeyword(ceSearchText(ce), ceKeyword);
  }).slice(0, 12);
}

function renderSlotPicks() {
  const servantList = document.getElementById("servantPickList");
  const ceList = document.getElementById("cePickList");
  if (servantList) {
    servantList.innerHTML = servantPicksForSlot().map((item) => (
      `<button class="pick" data-pick-servant="${item.id}" type="button">${item.name} · ${servantMetaText(item)} · cost ${item.cost}${servantMaxBond(item) ? " · 满绊" : ""}</button>`
    )).join("");
  }
  if (ceList) {
    ceList.innerHTML = cePicksForSlot().map((ce) => (
      `<button class="pick" data-pick-ce="${ce.collectionNo}" type="button">${ce.name} · cost ${ce.cost}${ce.bond ? " · 羁绊" : ""}${ceIsReward(ce) ? " · 报酬" : ""}</button>`
    )).join("");
  }
}

function renderSlotEditor() {
  const slot = currentSlot();
  const servant = slot.servantId ? servantById(slot.servantId) : null;
  const slotCes = slot.ceIds.map((no) => equipByNo(no)).filter(Boolean);
  const ceChips = slot.ceIds.map((no, ceIndex) => {
    const ce = equipByNo(no);
    const free = ceFreeOnSlot(slot, slotCes, ceIndex);
    const tag = slot.grand && ceIndex === 1 ? " · 报酬" : "";
    return `<button class="chip" data-remove-ce="${no}" type="button">${ce ? ce.name : no}${tag}${free ? " · 不占 cost" : ""} ×</button>`;
  }).join("");
  els.slotEditor.innerHTML = `
    <div class="panel-head">
      <h2>${slotTitle(optState.selectedSlot, slot)}</h2>
      <div class="panel-actions">
        <button class="text-btn" id="toggleSupportBtn" type="button">${slot.support ? "当前助战" : "设为助战"}</button>
        <button class="text-btn" id="toggleGrandBtn" type="button">${slot.grand ? "取消冠位" : "设为冠位"}</button>
        <button class="text-btn" id="clearSlotBtn" type="button">清空此位</button>
      </div>
    </div>
    <p class="hint">${servant ? `当前从者：${servant.name} · ${servantMetaText(servant)}` : "当前从者：未设置，计算时会补位。"} 礼装 ${slot.ceIds.length} / ${ceCapacity(slot)}${slot.grand ? "。第二张须为报酬提升礼装，且不占 cost" : ""}。</p>
    <div class="chip-row">${servant ? `<button class="chip" id="clearServantBtn" type="button">${servant.name} ×</button>` : ""}${ceChips}</div>
    <div class="filters">
      <label class="grow">
        搜索从者
        <input id="slotServantSearch" type="text" value="${optState.servantKeyword}" placeholder="${slot.support ? "助战从者可不持有，也可留空" : "名称、编号或黑话，例如 呆毛"}" autocomplete="off" />
        <div class="pick-list" id="servantPickList"></div>
      </label>
      <label class="grow">
        搜索礼装
        <input id="slotCeSearch" type="text" value="${optState.ceKeyword}" placeholder="${slot.grand && slot.ceIds.length >= 1 ? "第二张须为报酬提升礼装，例如 午茶 / 午餐" : (slot.support ? "助战礼装可不持有，也可留空后自动补" : "名称、编号或黑话，例如 午茶")}" autocomplete="off" />
        <div class="pick-list" id="cePickList"></div>
      </label>
    </div>
  `;
  renderSlotPicks();
}

function hideMenu() {
  els.contextMenu.classList.add("hidden");
  els.contextMenu.innerHTML = "";
}

function openServantMenu(event, id, slotIndex) {
  const servant = servantById(id);
  if (!servant) return;
  els.contextMenu.dataset.kind = "servant";
  els.contextMenu.dataset.id = String(id);
  if (!Number.isInteger(slotIndex)) delete els.contextMenu.dataset.slot;
  else els.contextMenu.dataset.slot = String(slotIndex);
  const items = [
    { id: "toggle-own", label: servantOwned(servant) ? "标记为未持有" : "标记为持有" },
    { id: "toggle-max", label: servantMaxBond(servant) ? "取消满绊" : "标记为满绊" },
  ];
  if (Number.isInteger(slotIndex)) items.push({ id: "remove-servant", label: "删除从者" });
  showMenu(event.pageX, event.pageY, items);
}

function openCeMenu(event, no, slotIndex) {
  const ce = equipByNo(no);
  if (!ce) return;
  els.contextMenu.dataset.kind = "ce";
  els.contextMenu.dataset.id = String(no);
  if (!Number.isInteger(slotIndex)) delete els.contextMenu.dataset.slot;
  else els.contextMenu.dataset.slot = String(slotIndex);
  const items = [
    { id: "toggle-own", label: ceOwned(ce) ? "标记为未持有" : "标记为持有" },
  ];
  if (Number.isInteger(slotIndex)) items.push({ id: "unequip-ce", label: "卸下礼装" });
  showMenu(event.pageX, event.pageY, items);
}

function showMenu(x, y, items) {
  els.contextMenu.innerHTML = items.map((item) => (
    `<button type="button" data-menu="${item.id}">${item.label}</button>`
  )).join("");
  els.contextMenu.classList.remove("hidden");
  els.contextMenu.style.left = `${x}px`;
  els.contextMenu.style.top = `${y}px`;
}

function openBreakdown(servantId, planIndex) {
  const pack = optState.lastOpt;
  if (!pack || !pack.ok) return;
  const results = pack.results || [pack];
  const result = results[planIndex] || results[0];
  if (!result) return;
  const item = (result.servants || []).find((row) => row.id === servantId);
  if (!item) return;
  const breakdown = item.breakdown || {};
  const sources = (breakdown.sources || []).map((source) => {
    const place = source.support ? "助战" : "己方";
    const value = source.matched
      ? `${source.rate || 0}%${source.flat ? ` +${source.flat}` : ""}`
      : "未生效";
    return `<li><strong>${place} · ${source.name}</strong> · ${value}<br /><span>${source.reason}</span></li>`;
  }).join("") || "<li>没有礼装加成。</li>";
  const formula = breakdown.gainsBond
    ? `基础 ${breakdown.baseBond} + 位置 ${breakdown.posBonus} = ${breakdown.afterPos}；再乘以 1 + 礼装 ${breakdown.ceRate}% + 满绊引导 ${breakdown.bond15Rate}% ，最后加上固定点数 ${breakdown.flat}。`
    : "该从者当前不获得羁绊。";
  els.detailDialog.innerHTML = `
    <div class="panel-head">
      <h2>${item.name} 的加成构成</h2>
      <button class="text-btn" id="closeDetailBtn" type="button">关闭</button>
    </div>
    <p>${item.row} · ${item.formLabel} · 最终羁绊 ${item.bond}</p>
    <p>${formula}</p>
    <ul class="source-list">${sources}</ul>
  `;
  els.detailOverlay.classList.remove("hidden");
}

function renderFormation(slots) {
  return `<div class="party-board">${(slots || []).map((slot) => {
    const servant = slot.servant;
    const ces = slot.ces || [];
    const capacity = slot.grand ? 2 : 1;
    const ceHtml = Array.from({ length: capacity }, (_, ceIndex) => {
      const ce = ces[ceIndex];
      return ce
        ? `<img src="${ce.face}" alt="${ce.name}" title="${ce.name}${ce.freeCost ? " · 不占 cost" : ""}" data-result-ce="${ce.collectionNo}" />`
        : `<span class="ce-empty"></span>`;
    }).join("");
    const servantAttr = servant && !slot.support ? `data-result-servant="${servant.id}"` : "";
    const badges = `${slot.support ? `<span class="slot-badge">助战</span>` : ""}${slot.grand ? `<span class="slot-badge" style="top:28px">冠位</span>` : ""}`;
    const title = `${slot.row} · 位置 ${slot.index + 1}${slot.support ? " · 助战" : ""}${slot.grand ? " · 冠位" : ""}`;
    const detail = servant && servant.bond != null
      ? `羁绊 ${servant.bond}`
      : (slot.support ? "助战" : "空位");
    return `
      <article class="party-slot ${servant ? "" : "empty"} ${slot.support ? "support" : ""} ${servant && !slot.support ? "clickable" : ""}" ${servantAttr}>
        ${badges}
        <div class="ce-row">${ceHtml}</div>
        ${servant ? servantFaceHtml(servant) : `<div class="empty">${slot.support ? "助战未指定" : "空位"}</div>`}
        <h3>${servant ? servant.name : (slot.support ? "助战" : "未设置")}</h3>
        <p>${servant ? servantMetaText(servant) : title}</p>
        ${servant ? `<p>${title}</p>` : ""}
        <p>${detail}</p>
      </article>
    `;
  }).join("")}</div>`;
}

function renderOptResult() {
  const pack = optState.lastOpt;
  if (!pack) {
    els.optResult.innerHTML = "";
    return;
  }
  if (!pack.ok) {
    els.optBond.textContent = "-";
    els.optHint.textContent = pack.error || "计算失败";
    els.optResult.innerHTML = `<div class="empty">${pack.error || "计算失败"}</div>`;
    return;
  }
  const results = pack.results || [pack];
  const best = results[0];
  els.optBond.textContent = String(best.totalBond);
  els.optHint.textContent = `共 ${results.length} 个方案。点击从者查看构成，右键从者或礼装可改持有状态。`;

  const plans = results.map((item, index) => `
    <article class="plan-card" data-plan-index="${index}">
      <div class="plan-head">
        <strong>方案 ${index + 1}</strong>
        <span>羁绊 ${item.totalBond} · cost ${item.totalCost} / ${pack.teamCost} · 从者 ${item.servantCost} · 礼装 ${item.ceCost}</span>
      </div>
      ${renderFormation(item.formation)}
    </article>
  `).join("");

  els.optResult.innerHTML = `
    <div class="plan-result-list">${plans}</div>
    <p class="hint">${(pack.notes || []).join(" ")}</p>
  `;
}

function refreshOptimizeViews() {
  renderServantRoster();
  renderCeRoster();
  renderPartyBoard();
  renderSlotEditor();
  renderOptResult();
  saveOptimizeSettings();
}

function bindOptimizeEvents() {
  els.showUnowned.addEventListener("change", () => {
    saveStore({ showUnowned: els.showUnowned.checked, showMaxBond: els.showMaxBond.checked });
    renderOptResult();
  });
  els.showMaxBond.addEventListener("change", () => {
    saveStore({ showUnowned: els.showUnowned.checked, showMaxBond: els.showMaxBond.checked });
    renderOptResult();
  });
  els.teamCost.addEventListener("input", saveOptimizeSettings);
  els.baseBond.addEventListener("input", saveOptimizeSettings);
  els.ceRosterSearch.addEventListener("input", renderCeRoster);
  els.ceRosterScope.addEventListener("change", renderCeRoster);

  els.ceRoster.addEventListener("change", (event) => {
    const own = event.target.closest("[data-own-ce]");
    if (!own) return;
    state.ceOwned[Number(own.dataset.ownCe)] = own.checked;
    state.ceOwnUndo = null;
    saveStore();
    refreshUndoButtons();
    refreshOptimizeViews();
  });
  els.ownCommonCesBtn.addEventListener("click", async () => {
    const ok = await confirmAction("确定将常用羁绊礼装全部标记为持有吗？确认后仍可撤销。");
    if (!ok) return;
    state.ceOwnUndo = { ...state.ceOwned };
    state.data.equips.forEach((ce) => {
      if (ce.commonBond) state.ceOwned[ce.collectionNo] = true;
    });
    saveStore();
    refreshUndoButtons();
    refreshOptimizeViews();
  });
  els.resetCeOwnBtn.addEventListener("click", async () => {
    const ok = await confirmAction("确定恢复礼装的默认持有状态吗？这会覆盖当前的礼装持有设置。确认后仍可撤销。");
    if (!ok) return;
    state.ceOwnUndo = { ...state.ceOwned };
    state.ceOwned = {};
    saveStore();
    refreshUndoButtons();
    refreshOptimizeViews();
  });
  const undoCeBtn = document.getElementById("undoCeOwnBtn");
  if (undoCeBtn) {
    undoCeBtn.addEventListener("click", () => {
      if (!state.ceOwnUndo) return;
      state.ceOwned = { ...state.ceOwnUndo };
      state.ceOwnUndo = null;
      saveStore();
      refreshUndoButtons();
      refreshOptimizeViews();
    });
  }

  els.partyBoard.addEventListener("click", (event) => {
    const slot = event.target.closest("[data-slot]");
    if (!slot) return;
    optState.selectedSlot = Number(slot.dataset.slot);
    optState.servantKeyword = "";
    optState.ceKeyword = "";
    renderPartyBoard();
    renderSlotEditor();
  });
  els.partyBoard.addEventListener("contextmenu", (event) => {
    const ceCard = event.target.closest("[data-slot-ce]");
    const servantCard = event.target.closest("[data-slot-servant]");
    if (!servantCard && !ceCard) return;
    event.preventDefault();
    if (ceCard) {
      openCeMenu(event, Number(ceCard.dataset.slotCe), Number(ceCard.dataset.slotIndex));
      return;
    }
    openServantMenu(event, Number(servantCard.dataset.slotServant), Number(servantCard.dataset.slotIndex));
  });

  els.slotEditor.addEventListener("compositionstart", (event) => {
    if (event.target.id === "slotServantSearch" || event.target.id === "slotCeSearch") {
      event.target.dataset.composing = "1";
    }
  });
  els.slotEditor.addEventListener("compositionend", (event) => {
    if (event.target.id === "slotServantSearch") {
      delete event.target.dataset.composing;
      optState.servantKeyword = event.target.value;
      renderSlotPicks();
    }
    if (event.target.id === "slotCeSearch") {
      delete event.target.dataset.composing;
      optState.ceKeyword = event.target.value;
      renderSlotPicks();
    }
  });
  els.slotEditor.addEventListener("input", (event) => {
    if (event.isComposing || event.target.dataset.composing === "1") return;
    if (event.target.id === "slotServantSearch") {
      optState.servantKeyword = event.target.value;
      renderSlotPicks();
    }
    if (event.target.id === "slotCeSearch") {
      optState.ceKeyword = event.target.value;
      renderSlotPicks();
    }
  });

  els.slotEditor.addEventListener("click", (event) => {
    const slot = currentSlot();
    if (event.target.id === "toggleSupportBtn") {
      if (!slot.support) {
        optState.slots.forEach((item) => { item.support = false; });
        slot.support = true;
        normalizeGrands();
      }
      refreshOptimizeViews();
      return;
    }
    if (event.target.id === "toggleGrandBtn") {
      if (slot.grand) {
        slot.grand = false;
        slot.ceIds = slot.ceIds.slice(0, 1);
      } else {
        if (!slot.support) {
          optState.slots.forEach((item) => {
            if (item.support) return;
            item.grand = false;
            item.ceIds = item.ceIds.slice(0, 1);
          });
        }
        slot.grand = true;
      }
      refreshOptimizeViews();
      return;
    }
    if (event.target.id === "clearSlotBtn") {
      slot.servantId = null;
      slot.ceIds = [];
      refreshOptimizeViews();
      return;
    }
    if (event.target.id === "clearServantBtn") {
      slot.servantId = null;
      refreshOptimizeViews();
      return;
    }
    const removeCe = event.target.closest("[data-remove-ce]");
    if (removeCe) {
      slot.ceIds = slot.ceIds.filter((no) => no !== Number(removeCe.dataset.removeCe));
      refreshOptimizeViews();
      return;
    }
    const pickServant = event.target.closest("[data-pick-servant]");
    if (pickServant) {
      slot.servantId = Number(pickServant.dataset.pickServant);
      optState.servantKeyword = "";
      refreshOptimizeViews();
      return;
    }
    const pickCe = event.target.closest("[data-pick-ce]");
    if (pickCe && slot.ceIds.length < ceCapacity(slot)) {
      const ce = equipByNo(Number(pickCe.dataset.pickCe));
      if (slot.grand && slot.ceIds.length >= 1 && !ceIsReward(ce)) return;
      slot.ceIds.push(Number(pickCe.dataset.pickCe));
      optState.ceKeyword = "";
      refreshOptimizeViews();
    }
  });

  els.optResult.addEventListener("click", (event) => {
    const card = event.target.closest("[data-result-servant]");
    if (!card) return;
    const plan = card.closest("[data-plan-index]");
    openBreakdown(Number(card.dataset.resultServant), plan ? Number(plan.dataset.planIndex) : 0);
  });
  els.optResult.addEventListener("contextmenu", (event) => {
    const ceCard = event.target.closest("[data-result-ce]");
    const servantCard = event.target.closest("[data-result-servant]");
    if (!servantCard && !ceCard) return;
    event.preventDefault();
    if (ceCard) {
      openCeMenu(event, Number(ceCard.dataset.resultCe));
      return;
    }
    if (servantCard) {
      openServantMenu(event, Number(servantCard.dataset.resultServant));
    }
  });
  els.contextMenu.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-menu]");
    if (!btn) return;
    const kind = els.contextMenu.dataset.kind;
    const id = Number(els.contextMenu.dataset.id);
    const slotIndex = Number(els.contextMenu.dataset.slot);
    const slot = Number.isInteger(slotIndex) ? optState.slots[slotIndex] : null;
    if (kind === "servant") {
      const servant = servantById(id);
      if (btn.dataset.menu === "toggle-own") {
        state.servantOwned[id] = !servantOwned(servant);
        state.servantOwnUndo = null;
      }
      if (btn.dataset.menu === "toggle-max") state.servantMaxBond[id] = !servantMaxBond(servant);
      if (btn.dataset.menu === "remove-servant" && slot) slot.servantId = null;
    } else if (kind === "ce") {
      if (btn.dataset.menu === "toggle-own") {
        const ce = equipByNo(id);
        state.ceOwned[id] = !ceOwned(ce);
        state.ceOwnUndo = null;
      }
      if (btn.dataset.menu === "unequip-ce" && slot) {
        slot.ceIds = slot.ceIds.filter((no) => no !== id);
      }
    }
    saveStore();
    refreshUndoButtons();
    hideMenu();
    refreshOptimizeViews();
  });
  document.addEventListener("click", (event) => {
    if (!event.target.closest("#contextMenu")) hideMenu();
    if (event.target.id === "detailOverlay" || event.target.id === "closeDetailBtn") {
      els.detailOverlay.classList.add("hidden");
    }
  });

  els.optimizeBtn.addEventListener("click", async () => {
    els.optimizeBtn.disabled = true;
    els.optimizeBtn.textContent = "计算中…";
    els.optHint.textContent = "正在补齐空位，并搜索多组羁绊方案…";
    try {
      const payload = {
        teamCost: Number(els.teamCost.value),
        baseBond: Number(els.baseBond.value),
        slots: optState.slots,
        ownedServantIds: state.data.servants.filter(servantOwned).map((item) => item.id),
        maxBondServantIds: state.data.servants.filter(servantMaxBond).map((item) => item.id),
        ownedCeIds: state.data.equips.filter(ceOwned).map((item) => item.collectionNo),
      };
      const resp = await fetch("/api/optimize", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      optState.lastOpt = await resp.json();
      optState.resultIndex = 0;
      saveOptimizeSettings();
      renderOptResult();
    } catch (err) {
      optState.lastOpt = { ok: false, error: err.message };
      renderOptResult();
    } finally {
      els.optimizeBtn.disabled = false;
      els.optimizeBtn.textContent = "计算编队";
    }
  });

  bindServantRoster(refreshOptimizeViews);
}

async function loadOptimize() {
  await fetchDataset();
  const stored = applyStoredRoster();
  if (typeof stored.showUnowned === "boolean") els.showUnowned.checked = stored.showUnowned;
  if (typeof stored.showMaxBond === "boolean") els.showMaxBond.checked = stored.showMaxBond;
  restoreOptimizeSettings(stored);
  refreshOptimizeViews();
}

bindOptimizeEvents();
bindRefresh(loadOptimize);
loadOptimize().catch((err) => {
  document.getElementById("metaCard").textContent = `载入失败：${err.message}`;
});
