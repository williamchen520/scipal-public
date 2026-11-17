const errorBox = document.getElementById("error");
const listBox = document.getElementById("list");
const detailBox = document.getElementById("detail");

async function api(path) {
  const response = await fetch(path, { credentials: "same-origin" });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.error || `请求失败 (${response.status})`);
  return body;
}

function el(tag, text) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  return node;
}

function table(headers, rows) {
  const node = document.createElement("table");
  const head = document.createElement("tr");
  for (const header of headers) head.appendChild(el("th", header));
  node.appendChild(head);
  for (const row of rows) {
    const tr = document.createElement("tr");
    for (const cell of row) {
      const td = document.createElement("td");
      if (cell instanceof Node) td.appendChild(cell);
      else td.textContent = cell ?? "";
      tr.appendChild(td);
    }
    node.appendChild(tr);
  }
  return node;
}

function answerLink(answerId, text) {
  const link = el("a", text || answerId);
  link.href = "#";
  link.addEventListener("click", (event) => {
    event.preventDefault();
    loadDetail(answerId);
  });
  return link;
}

async function loadList() {
  listBox.replaceChildren();
  const body = await api("/api/audit/ledgers?limit=100");
  if (!body.ledgers.length) {
    listBox.appendChild(el("div", "empty", "还没有账本。先跑一次 QA，并开启 SCIPAL_EVIDENCE_LEDGER=on。"));
    return;
  }
  listBox.appendChild(
    table(
      ["时间", "answer_id", "query", "证据", "高优先", "config", "snapshot"],
      body.ledgers.map((row) => {
        const summary = row.summary || {};
        return [
          row.created_at,
          answerLink(row.answer_id),
          row.query,
          summary.evidence ?? "",
          summary.high_priority ?? "",
          row.config_id,
          row.corpus_snapshot_id,
        ];
      })
    )
  );
}

async function loadDetail(answerId) {
  detailBox.replaceChildren();
  const ledger = await api(`/api/audit/ledgers/${encodeURIComponent(answerId)}`);
  detailBox.appendChild(el("div", "hint", `${ledger.query} · ${ledger.answer_id}`));
  const summary = ledger.summary || {};
  detailBox.appendChild(
    table(
      ["claims", "uncited", "unknown", "evidence", "cited", "high"],
      [[summary.claims ?? 0, summary.uncited_claims ?? 0, summary.unknown_evidence_claims ?? 0, summary.evidence ?? 0, summary.cited_evidence ?? 0, summary.high_priority ?? 0]]
    )
  );

  const claims = ledger.claims || [];
  if (claims.length) {
    detailBox.appendChild(el("h2", "Claims"));
    detailBox.appendChild(
      table(
        ["status", "claim", "cited sentence ids"],
        claims.map((claim) => [
          claim.support_status,
          claim.text,
          (claim.cited_sentence_ids || []).join(", "),
        ])
      )
    );
  }

  detailBox.appendChild(el("h2", "Evidence"));
  const evidenceTable = table(
    ["priority", "cited", "score", "sentence", "paper", "section / page", "text"],
    (ledger.evidence || []).map((item) => {
      const priority = el("span", item.review_priority);
      priority.className = `badge ${item.review_priority}`;
      return [
        priority,
        item.cited ? "yes" : "no",
        item.rerank_score ?? item.retrieval_score ?? "",
        item.sentence_id,
        item.title || item.paper_id,
        `${item.section || ""} / ${item.page ?? ""}`,
        item.text,
      ];
    })
  );
  const evidenceRows = evidenceTable.querySelectorAll("tr");
  (ledger.evidence || []).forEach((item, index) => {
    if (item.review_priority === "high") evidenceRows[index + 1]?.classList.add("high");
  });
  detailBox.appendChild(evidenceTable);
}

async function load() {
  errorBox.textContent = "";
  try {
    await loadList();
  } catch (error) {
    if (String(error.message).includes("401")) {
      window.location.replace("/login.html");
      return;
    }
    errorBox.textContent = error.message;
  }
}

load();
