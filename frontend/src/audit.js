const errorBox = document.getElementById("error");

async function api(path, options = {}) {
  const response = await fetch(path, { credentials: "same-origin", ...options });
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

function runLink(multiRunId) {
  const link = el("a", multiRunId);
  link.href = `/evidence.html?multi_run_id=${encodeURIComponent(multiRunId)}`;
  return link;
}

function shortDigest(value) {
  const text = String(value || "");
  return text.length > 18 ? `${text.slice(0, 18)}…` : text;
}

function revokeButton(record) {
  if (record.state !== "active") return "";
  const button = el("button", "撤销");
  button.addEventListener("click", async () => {
    if (!window.confirm(`撤销 approval ${record.approval_id}?`)) return;
    const reason = window.prompt("撤销原因（可选）", "");
    if (reason === null) return;
    try {
      await api(`/api/bio/approvals/${encodeURIComponent(record.approval_id)}/revoke`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reason }),
      });
      await load();
    } catch (error) {
      errorBox.textContent = error.message;
    }
  });
  return button;
}

function renderRows(node, headers, rows) {
  node.replaceChildren();
  if (!rows.length) {
    node.appendChild(el("div", "empty", "暂无数据。"));
    return;
  }
  node.appendChild(table(headers, rows));
}

async function load() {
  errorBox.textContent = "";
  try {
    const [adjudications, conflicts, queue, bioReport] = await Promise.all([
      api("/api/rag/audit/adjudications?limit=200"),
      api("/api/rag/audit/conflicts?limit=200"),
      api("/api/audit/queue?limit=200"),
      api("/api/bio/platform/audit-report?limit=50"),
    ]);
    const aBox = document.getElementById("adjudications");
    const cBox = document.getElementById("conflicts");
    aBox.replaceChildren();
    cBox.replaceChildren();
    if (!adjudications.adjudications.length) aBox.appendChild(el("div", "empty", "还没有人工裁决。"));
    else
      aBox.appendChild(
        table(
          ["时间", "multi run", "query", "rag", "decision", "decided_by", "note"],
          adjudications.adjudications.map((item) => [
            item.created_at,
            runLink(item.multi_run_id),
            item.query,
            item.rag_id,
            item.decision,
            item.decided_by,
            item.note,
          ])
        )
      );
    if (!conflicts.conflicts.length) cBox.appendChild(el("div", "empty", "还没有冲突标记。"));
    else
      cBox.appendChild(
        table(
          ["时间", "multi run", "query", "rag", "flagged_by", "note"],
          conflicts.conflicts.map((item) => [
            item.created_at,
            runLink(item.multi_run_id),
            item.query,
            item.rag_id,
            item.flagged_by,
            item.note,
          ])
        )
      );
    const qBox = document.getElementById("audit-queue");
    qBox.replaceChildren();
    if (!queue.events.length) qBox.appendChild(el("div", "empty", "还没有审计异常。"));
    else
      qBox.appendChild(
        table(
          ["时间", "source", "status", "reasons", "query", "操作"],
          queue.events.map((item) => [
            item.created_at,
            item.source,
            item.status,
            (item.reasons || []).join(", "),
            item.query,
            actionButtons(item.queue_id),
          ])
        )
      );
    const chain = bioReport.audit_chain || {};
    document.getElementById("bio-audit-summary").textContent =
      `workspace=${bioReport.workspace_id || ""}; chain_ok=${chain.ok}; ` +
      `events=${(bioReport.recent?.audit_events || []).length}; ` +
      `gate_counts=${JSON.stringify(bioReport.gate_counts || {})}`;
    renderRows(
      document.getElementById("bio-runs"),
      ["run_id", "status", "tool", "tier", "parameter_stale", "memory_hints", "created_at"],
      (bioReport.recent?.runs || []).map((item) => {
        const hints = Array.isArray(item.parameter_memory) ? item.parameter_memory : [];
        const memories = hints.reduce(
          (total, hint) => total + (Array.isArray(hint.memories) ? hint.memories.length : 0),
          0,
        );
        return [
          item.run_id,
          item.status,
          `${item.tool_id}@${item.tool_version}`,
          item.validation_tier,
          item.parameter_stale_status,
          `${hints.length}/${memories}`,
          item.created_at,
        ];
      }),
    );
    renderRows(
      document.getElementById("bio-run-memory-hints"),
      ["run_id", "parameter", "memory_id", "value", "outcome", "dataset", "created_at"],
      (bioReport.recent?.runs || []).flatMap((run) =>
        (Array.isArray(run.parameter_memory) ? run.parameter_memory : []).flatMap((hint) =>
          (Array.isArray(hint.memories) ? hint.memories : []).map((memory) => [
            run.run_id,
            hint.parameter_name,
            memory.memory_id,
            JSON.stringify(memory.value),
            memory.outcome,
            memory.dataset_id,
            memory.created_at,
          ]),
        ),
      ),
    );
    renderRows(
      document.getElementById("bio-approvals"),
      ["approval_id", "actor", "action", "target", "scope", "signature_status", "effective_state", "revocation_reason", "expires_at", "操作"],
      (bioReport.recent?.approvals || []).map((item) => [
        item.approval_id,
        item.actor_id,
        item.action,
        `${item.target_type}:${item.target_id}`,
        item.scope,
        item.signature_status,
        item.effective_state,
        item.revocation_reason,
        item.expires_at,
        revokeButton(item),
      ]),
    );
    renderRows(
      document.getElementById("bio-derivations"),
      ["derivation_id", "status", "test_status", "parameter_digest", "created_at"],
      (bioReport.recent?.code_derivations || []).map((item) => [
        item.derivation_id,
        item.status,
        item.test_status,
        shortDigest(item.parameter_digest),
        item.created_at,
      ]),
    );
    renderRows(
      document.getElementById("bio-tool-releases"),
      ["tool", "release_status", "derivation_id", "parameter_digest", "updated_at"],
      (bioReport.recent?.tool_releases || []).map((item) => [
        `${item.tool_id}@${item.version}`,
        item.release_status,
        item.derivation_id,
        shortDigest(item.parameter_digest),
        item.updated_at,
      ]),
    );
    renderRows(
      document.getElementById("bio-audit-events"),
      ["created_at", "action", "aggregate", "actor", "result", "gate_status", "approval_id", "run_id", "checkpoint_id"],
      (bioReport.recent?.audit_events || []).map((item) => [
        item.created_at,
        item.action,
        `${item.aggregate_type}:${item.aggregate_id}`,
        item.actor_id,
        item.result,
        item.gate_status,
        item.approval_id,
        item.run_id,
        item.checkpoint_id,
      ]),
    );
    renderRows(
      document.getElementById("bio-parameter-memory"),
      ["memory_id", "tool", "parameter", "value", "dataset", "outcome", "status", "reason", "expires_at", "created_at"],
      (bioReport.recent?.parameter_memories || []).map((item) => [
        item.memory_id,
        `${item.tool_id}@${item.tool_version}`,
        item.parameter_name,
        JSON.stringify(item.value),
        item.dataset_id,
        item.outcome,
        item.status,
        item.reason,
        item.expires_at,
        item.created_at,
      ]),
    );
  } catch (error) {
    if (String(error.message).includes("401")) {
      window.location.replace("/login.html");
      return;
    }
    errorBox.textContent = error.message;
  }
}

function actionButtons(queueId) {
  const box = el("span");
  for (const status of ["reviewed", "dismissed"]) {
    const button = el("button", status);
    button.style.marginRight = "6px";
    button.addEventListener("click", async () => {
      await api(`/api/audit/queue/${encodeURIComponent(queueId)}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status }),
      });
      await load();
    });
    box.appendChild(button);
  }
  return box;
}

load();
