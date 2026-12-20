const $ = (id) => document.getElementById(id);

function el(tag, text) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  return node;
}

function table(headers, rows) {
  const node = el("table");
  const head = el("tr");
  for (const header of headers) head.appendChild(el("th", header));
  node.appendChild(head);
  for (const row of rows) {
    const tr = el("tr");
    for (const value of row) tr.appendChild(el("td", value ?? ""));
    node.appendChild(tr);
  }
  return node;
}

function clear(node) {
  node.replaceChildren();
}

function showJson(node, value) {
  node.appendChild(el("pre", JSON.stringify(value, null, 2)));
}

function renderSummary(bundle) {
  const profile = bundle.profile || {};
  const ruleSet = bundle.rules || {};
  $("package-summary").textContent =
    `package=${profile.package_name || ""}; version=${profile.version || ""}; ` +
    `snapshot=${profile.snapshot_id || ""}; commit=${profile.commit || ""}; ` +
    `language=${profile.language || ""}; ` +
    `bundle_digest=${bundle.bundle_digest || ""}`;
  const box = $("rule-summary");
  clear(box);
  const status = el("div", `rules=${ruleSet.status || "unknown"}; blocking=${(ruleSet.blocking || []).join(",") || "none"}`);
  status.className = `pill ${ruleSet.status === "passed" ? "pass" : "fail"}`;
  box.appendChild(status);
  box.appendChild(table(
    ["rule", "status", "required", "message"],
    (ruleSet.rules || []).map((item) => [
      item.id, item.status, item.required ? "yes" : "no", item.message,
    ]),
  ));
}

function renderGraph(graph) {
  const box = $("package-graph");
  clear(box);
  const nodes = graph.nodes || [];
  const edges = graph.edges || [];
  box.appendChild(el("p", `nodes=${nodes.length}; edges=${edges.length}; public_api=${(graph.public_api || []).length}`));
  box.appendChild(table(
    ["kind", "name", "path", "line", "public", "test"],
    nodes.map((node) => [
      node.kind, node.name, node.path, `${node.start_line}-${node.end_line}`,
      node.is_public ? "yes" : "", node.is_test ? "yes" : "",
    ]),
  ));
  box.appendChild(table(
    ["relation", "from", "to", "source", "confidence"],
    edges.map((edge) => [
      edge.relation, edge.src, edge.dst, edge.source, edge.confidence,
    ]),
  ));
}

function renderPlan(plan) {
  const box = $("refactor-plan");
  clear(box);
  box.appendChild(el("p",
    `operation=${plan.operation || ""}; status=${plan.status || ""}; ` +
    `source=${plan.source || ""}; target=${plan.target || ""}; ` +
    `writes_production=${plan.writes_production}; requires_approval=${plan.requires_approval}`));
  box.appendChild(table(
    ["field", "value"],
    [
      ["affected_files", (plan.affected_files || []).join(", ")],
      ["tests", (plan.tests || []).join(", ")],
      ["risks", (plan.risks || []).join(", ")],
      ["rule_gate", JSON.stringify(plan.rule_gate || {})],
      ["shim", JSON.stringify(plan.shim || null)],
    ],
  ));
  if (plan.steps && plan.steps.length) {
    box.appendChild(el("p", "steps:"));
    box.appendChild(table(["action", "detail"], plan.steps.map((step) => [step.action, step.detail])));
  }
  if (plan.import_rewrites && plan.import_rewrites.length) {
    box.appendChild(el("p", "import rewrites:"));
    showJson(box, plan.import_rewrites);
  }
}

function renderCompatibility(compat) {
  const box = $("compatibility");
  clear(box);
  const verdict = el("div", `verdict=${compat.verdict || "unknown"}; promotable=${compat.promotable}`);
  verdict.className = `pill ${String(compat.verdict || "").replace("blocked", "blocked").replace("breaking", "breaking")}`;
  box.appendChild(verdict);
  const diff = compat.api_diff || {};
  box.appendChild(table(
    ["API change", "values"],
    [
      ["added", (diff.public_api_added || []).join(", ")],
      ["removed", (diff.public_api_removed || []).join(", ")],
      ["changed", (diff.public_api_changed || []).join(", ")],
      ["deps added", (diff.dependencies_added || []).join(", ")],
      ["deps removed", (diff.dependencies_removed || []).join(", ")],
      ["breaking", String(diff.breaking)],
    ],
  ));
  const tests = compat.tests || {};
  const golden = compat.golden || {};
  box.appendChild(table(
    ["check", "provided", "passed", "failed"],
    [
      ["tests", String(tests.provided), String(tests.passed), (tests.failed || []).join(", ")],
      ["golden", String(golden.provided), String(golden.passed), (golden.failed || []).join(", ")],
    ],
  ));
  if (compat.reasons && compat.reasons.length) {
    box.appendChild(el("p", `reasons: ${compat.reasons.join("; ")}`));
  }
}

function renderGate(gate) {
  const box = $("proposal-gate");
  clear(box);
  if (!gate || !Object.keys(gate).length) {
    box.appendChild(el("p", "proposal gate: not provided"));
    return;
  }
  const status = el("div", `status=${gate.status || "unknown"}; promotion_ready=${Boolean(gate.promotion_ready)}`);
  status.className = `pill ${gate.status === "passed" ? "pass" : "fail"}`;
  box.appendChild(status);
  const tests = gate.tests || {};
  const golden = gate.golden || {};
  const bioRules = gate.bio_rules || {};
  const compatibility = gate.compatibility || {};
  box.appendChild(table(
    ["field", "value"],
    [
      ["blocking", (gate.blocking || []).join(", ") || "none"],
      ["pending", (gate.pending || []).join(", ") || "none"],
      ["warnings", (gate.warnings || []).join(", ") || "none"],
      ["bio_rules", bioRules.status || "not evaluated"],
      ["compatibility", compatibility.verdict || "not evaluated"],
      ["tests", `passed=${Boolean(tests.passed)}; attested=${Boolean(tests.attested)}`],
      ["golden", `passed=${Boolean(golden.passed)}`],
    ],
  ));
}

function renderArchitecture(diagnostics) {
  const box = $("architecture-diagnostics");
  clear(box);
  if (!diagnostics || !Object.keys(diagnostics).length) {
    box.appendChild(el("p", "architecture diagnostics: not provided"));
    return;
  }
  if (diagnostics.available === false) {
    box.appendChild(el("p", `available=false; reason=${diagnostics.reason || "unknown"}`));
    return;
  }
  const analysis = diagnostics.analysis || {};
  box.appendChild(table(
    ["field", "value"],
    [
      ["snapshot", diagnostics.snapshot_id || ""],
      ["commit", diagnostics.commit || ""],
      ["boundary_findings", String(diagnostics.boundary_findings ?? "not provided")],
      ["total_findings", String(diagnostics.total_findings ?? "not provided")],
      ["summary", JSON.stringify(diagnostics.summary || {})],
      ["analyzer", `${(analysis.analyzer || {}).name || ""} ${(analysis.analyzer || {}).version || ""}`],
      ["configDigest", analysis.configDigest || ""],
      ["coverage", JSON.stringify(analysis.coverage || {})],
    ],
  ));
  box.appendChild(table(
    ["id", "code", "severity", "message", "where"],
    (diagnostics.findings || []).map((item) => [
      item.id, item.code, item.severity, item.message, item.where,
    ]),
  ));
}

function renderBundle(bundle) {
  $("workbench").hidden = false;
  renderSummary(bundle);
  renderGraph(bundle.graph || {});
  renderPlan(bundle.plan || {});
  renderCompatibility(bundle.compatibility || {});
  renderGate(bundle.proposal_gate || {});
  renderArchitecture(bundle.architecture_diagnostics || {});
  $("decision").hidden = true;
}

function makeDecision(bundle, decision) {
  const profile = bundle.profile || {};
  return {
    decision,
    reason: $("decision-reason").value.trim(),
    package_name: profile.package_name || "",
    version: profile.version || "",
    snapshot_id: profile.snapshot_id || "",
    commit: profile.commit || "",
    bundle_digest: bundle.bundle_digest || "",
    decided_at: new Date().toISOString(),
    persisted_to_audit_chain: false,
  };
}

function downloadJson(name, value) {
  const blob = new Blob([JSON.stringify(value, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

let currentBundle = null;
let currentDecision = null;

async function loadBundleFromUrl(value) {
  const target = new URL(value, window.location.href);
  if (target.origin !== window.location.origin) {
    throw new Error("bundle URL must be same-origin");
  }
  const response = await fetch(target.toString(), { cache: "no-store" });
  if (!response.ok) {
    throw new Error(`bundle request failed: HTTP ${response.status}`);
  }
  const bundle = await response.json();
  currentBundle = bundle;
  currentDecision = null;
  $("workbench-error").textContent = "";
  renderBundle(bundle);
}

$("bundle-file").addEventListener("change", async (event) => {
  const file = event.target.files && event.target.files[0];
  if (!file) return;
  try {
    currentBundle = JSON.parse(await file.text());
    currentDecision = null;
    $("workbench-error").textContent = "";
    renderBundle(currentBundle);
  } catch (error) {
    $("workbench-error").textContent = `bundle parse failed: ${error.message}`;
  }
});
$("load-bundle").addEventListener("click", async () => {
  const value = $("bundle-url").value.trim();
  if (!value) return;
  try {
    await loadBundleFromUrl(value);
  } catch (error) {
    $("workbench-error").textContent = `bundle URL failed: ${error.message}`;
  }
});
const initialBundle = new URLSearchParams(window.location.search).get("bundle");
if (initialBundle) {
  $("bundle-url").value = initialBundle;
  loadBundleFromUrl(initialBundle).catch((error) => {
    $("workbench-error").textContent = `bundle URL failed: ${error.message}`;
  });
}
$("approve").addEventListener("click", () => {
  if (!currentBundle) return;
  currentDecision = makeDecision(currentBundle, "approved");
  $("decision").hidden = false;
  $("decision").textContent = JSON.stringify(currentDecision, null, 2);
});
$("reject").addEventListener("click", () => {
  if (!currentBundle) return;
  currentDecision = makeDecision(currentBundle, "rejected");
  $("decision").hidden = false;
  $("decision").textContent = JSON.stringify(currentDecision, null, 2);
});
$("download-decision").addEventListener("click", () => {
  if (!currentDecision) return;
  downloadJson("package-workbench-decision.json", currentDecision);
});
