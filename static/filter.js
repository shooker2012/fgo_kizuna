const filterState = {
  selected: new Set(),
};

const els = {
  ceGrid: document.getElementById("ceGrid"),
  selectAllBtn: document.getElementById("selectAllBtn"),
  clearBtn: document.getElementById("clearBtn"),
  matchMode: document.getElementById("matchMode"),
  formMode: document.getElementById("formMode"),
  classFilter: document.getElementById("classFilter"),
  rarityFilter: document.getElementById("rarityFilter"),
  searchInput: document.getElementById("searchInput"),
  resultCount: document.getElementById("resultCount"),
  resultHint: document.getElementById("resultHint"),
  servantGrid: document.getElementById("servantGrid"),
  showUnowned: document.getElementById("showUnowned"),
  showMaxBond: document.getElementById("showMaxBond"),
};

function formMatchesCe(form, ce) {
  const traits = new Set(form.traits);
  return ce.groups.some((group) => group.every((traitId) => traits.has(traitId)));
}

function evaluateServant(servant, selectedCes, matchMode, formMode) {
  if (!selectedCes.length) {
    return { matched: true, full: true, hits: [], partialForms: [] };
  }

  const formHits = servant.forms.map((form) => {
    const hits = selectedCes.filter((ce) => formMatchesCe(form, ce));
    const ok = matchMode === "all" ? hits.length === selectedCes.length : hits.length > 0;
    return { form, hits, ok };
  });

  const matchedForms = formHits.filter((item) => item.ok);
  const matched = formMode === "all" ? matchedForms.length === formHits.length && formHits.length > 0 : matchedForms.length > 0;
  const hitIds = new Set();
  matchedForms.forEach((item) => item.hits.forEach((ce) => hitIds.add(ce.collectionNo)));
  const hits = selectedCes.filter((ce) => hitIds.has(ce.collectionNo));
  const full = matchedForms.length === formHits.length;
  return {
    matched,
    full,
    hits,
    partialForms: matchedForms.map((item) => item.form.label),
    previewFace: matchedForms[0]?.form.face || servant.face,
  };
}

function renderCes() {
  els.ceGrid.innerHTML = state.data.ces.map((ce) => {
    const selected = filterState.selected.has(ce.collectionNo) ? "selected" : "";
    return `
      <button class="ce-card ${selected}" data-ce="${ce.collectionNo}" type="button">
        <img src="${ce.face}" alt="${ce.name}" />
        <div>
          <h3>${ce.name}</h3>
          <p>No.${ce.collectionNo} · ${ce.traitText}</p>
          <p>${ce.detail}</p>
        </div>
      </button>
    `;
  }).join("");
}

function fillClassFilter() {
  const labels = [];
  const seen = new Set();
  state.data.servants.forEach((servant) => {
    if (!seen.has(servant.className)) {
      seen.add(servant.className);
      labels.push(servant);
    }
  });
  els.classFilter.innerHTML = `<option value="">全部职阶</option>` + labels.map((servant) => (
    `<option value="${servant.className}">${servant.classLabel}</option>`
  )).join("");
}

function currentFilters() {
  return {
    matchMode: els.matchMode.value,
    formMode: els.formMode.value,
    className: els.classFilter.value,
    rarity: els.rarityFilter.value,
    keyword: els.searchInput.value.trim().toLowerCase(),
  };
}

function renderServants() {
  const selectedCes = state.data.ces.filter((ce) => filterState.selected.has(ce.collectionNo));
  const filters = currentFilters();
  const rows = [];

  state.data.servants.forEach((servant) => {
    if (filters.className && servant.className !== filters.className) return;
    if (filters.rarity !== "" && String(servant.rarity) !== filters.rarity) return;
    if (filters.keyword && !matchesKeyword(servantSearchText(servant), filters.keyword)) return;
    const result = evaluateServant(servant, selectedCes, filters.matchMode, filters.formMode);
    if (!result.matched) return;
    if (!visibleInResults(servant, els.showUnowned.checked, els.showMaxBond.checked)) return;
    rows.push({ servant, result });
  });

  rows.sort((a, b) => {
    const rank = resultRank(a.servant) - resultRank(b.servant);
    if (rank) return rank;
    return (a.servant.collectionNo || 9999) - (b.servant.collectionNo || 9999);
  });

  els.resultCount.textContent = String(rows.length);
  if (!selectedCes.length) {
    els.resultHint.textContent = "尚未选择礼装，当前显示全部从者。未持有和满绊会排在后面。";
  } else if (filters.matchMode === "all") {
    els.resultHint.textContent = `需同时满足：${selectedCes.map((ce) => ce.traitText).join(" + ")}`;
  } else {
    els.resultHint.textContent = `满足任意一张：${selectedCes.map((ce) => ce.name).join("、")}`;
  }

  if (!rows.length) {
    els.servantGrid.innerHTML = `<div class="empty">没有从者符合当前筛选条件。</div>`;
    return;
  }

  els.servantGrid.innerHTML = rows.map(({ servant, result }) => {
    const no = servant.collectionNo > 0 ? `No.${servant.collectionNo}` : `ID ${servant.id}`;
    const tags = result.hits.map((ce) => `<span class="tag">${ce.traitText}</span>`).join("");
    const formTag = selectedCes.length
      ? `<span class="tag ${result.full ? "full" : "partial"}">${result.full ? "全形态可吃到" : "部分形态可吃到"}</span>`
      : "";
    const ownTag = servantOwned(servant) ? "" : `<span class="tag partial">未持有</span>`;
    const maxTag = servantMaxBond(servant) ? `<span class="tag">满绊</span>` : "";
    const formText = !result.full && result.partialForms.length
      ? `<p>适用形态：${result.partialForms.join("、")}</p>`
      : "";
    const dim = (!servantOwned(servant) || servantMaxBond(servant)) ? "dim" : "";
    return `
      <article class="servant-card ${dim}">
        ${servantFaceHtml({ ...servant, face: result.previewFace || servant.face })}
        <h3>${servant.name}</h3>
        <p>${no} · ${servantMetaText(servant)} · cost ${servant.cost}</p>
        ${formText}
        <div class="tags">${ownTag}${maxTag}${formTag}${tags}</div>
      </article>
    `;
  }).join("");
}

function refreshFilterViews() {
  renderServantRoster();
  renderServants();
}

function bindFilterEvents() {
  els.ceGrid.addEventListener("click", (event) => {
    const card = event.target.closest("[data-ce]");
    if (!card) return;
    const id = Number(card.dataset.ce);
    if (filterState.selected.has(id)) filterState.selected.delete(id);
    else filterState.selected.add(id);
    renderCes();
    renderServants();
  });

  els.selectAllBtn.addEventListener("click", () => {
    state.data.ces.forEach((ce) => filterState.selected.add(ce.collectionNo));
    renderCes();
    renderServants();
  });

  els.clearBtn.addEventListener("click", () => {
    filterState.selected.clear();
    renderCes();
    renderServants();
  });

  ["matchMode", "formMode", "classFilter", "rarityFilter"].forEach((id) => {
    els[id].addEventListener("change", renderServants);
  });
  els.searchInput.addEventListener("input", renderServants);
  els.showUnowned.addEventListener("change", () => {
    saveStore({ showUnowned: els.showUnowned.checked, showMaxBond: els.showMaxBond.checked });
    renderServants();
  });
  els.showMaxBond.addEventListener("change", () => {
    saveStore({ showUnowned: els.showUnowned.checked, showMaxBond: els.showMaxBond.checked });
    renderServants();
  });
  bindServantRoster(refreshFilterViews);
}

async function loadFilter() {
  await fetchDataset();
  const stored = applyStoredRoster();
  if (typeof stored.showUnowned === "boolean") els.showUnowned.checked = stored.showUnowned;
  if (typeof stored.showMaxBond === "boolean") els.showMaxBond.checked = stored.showMaxBond;
  fillClassFilter();
  renderCes();
  refreshFilterViews();
}

bindFilterEvents();
bindRefresh(loadFilter);
loadFilter().catch((err) => {
  document.getElementById("metaCard").textContent = `载入失败：${err.message}`;
});
