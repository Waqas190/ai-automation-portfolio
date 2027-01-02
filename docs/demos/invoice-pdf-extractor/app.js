/* Offline browser demo mirroring the Python extractor (regex path only). */
import * as pdfjsLib from "https://cdn.jsdelivr.net/npm/pdfjs-dist@4.10.38/build/pdf.min.mjs";

pdfjsLib.GlobalWorkerOptions.workerSrc =
  "https://cdn.jsdelivr.net/npm/pdfjs-dist@4.10.38/build/pdf.worker.min.mjs";

const THRESHOLD = 0.7;

const XERO_COLUMNS = [
  "ContactName","EmailAddress","POAddressLine1","POAddressLine2","POAddressLine3","POAddressLine4",
  "POCity","PORegion","POPostalCode","POCountry","InvoiceNumber","InvoiceDate","DueDate","Total",
  "InventoryItemCode","Description","Quantity","UnitAmount","AccountCode","TaxType","TaxAmount",
  "TrackingName1","TrackingOption1","TrackingName2","TrackingOption2","Currency",
];

const QB_COLUMNS = [
  "Bill No.","Supplier","Bill Date","Due Date","Memo","Account","Line Description",
  "Line Amount","Line Tax Code","Line Tax Amount","Currency",
];

const GENERIC_COLUMNS = [
  "doc_type","supplier","invoice_number","invoice_date","due_date","currency","description",
  "quantity","unit_amount","line_total","subtotal","tax_label","tax_amount","tax_rate","total","needs_review",
];

const state = {
  text: "",
  doc: null,
  approved: false,
  fileName: "invoice.pdf",
};

const $ = (id) => document.getElementById(id);

function money(value) {
  if (value == null || value === "") return null;
  if (typeof value === "number") return value;
  const cleaned = String(value)
    .replace(/A\$/g, "")
    .replace(/S\$/g, "")
    .replace(/US\$/g, "")
    .replace(/£/g, "")
    .replace(/\$/g, "")
    .replace(/AUD|GBP|SGD|USD/gi, "")
    .replace(/,/g, "")
    .trim();
  const n = Number(cleaned);
  return Number.isFinite(n) ? n : null;
}

function normaliseDate(raw) {
  const text = String(raw).trim();
  const months = {jan:"01",feb:"02",mar:"03",apr:"04",may:"05",jun:"06",jul:"07",aug:"08",sep:"09",oct:"10",nov:"11",dec:"12"};
  let m = text.match(/^(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{2,4})$/i);
  if (m) {
    let year = m[3];
    if (year.length === 2) year = "20" + year;
    return `${year}-${months[m[2].toLowerCase().slice(0,3)]}-${String(m[1]).padStart(2,"0")}`;
  }
  if (/^\d{4}-\d{2}-\d{2}$/.test(text)) return text;
  m = text.match(/^(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})$/);
  if (m) {
    let a = +m[1], b = +m[2], c = m[3];
    if (c.length === 2) c = "20" + c;
    let day, month;
    if (a > 12) { day = a; month = b; }
    else if (b > 12) { day = b; month = a; }
    else { day = a; month = b; }
    return `${c}-${String(month).padStart(2,"0")}-${String(day).padStart(2,"0")}`;
  }
  return text;
}

function fmtDmy(iso) {
  if (!iso) return "";
  const m = String(iso).match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (m) return `${m[3]}/${m[2]}/${m[1]}`;
  return String(iso);
}

function field(value, confidence) {
  return { value, confidence, source: "regex" };
}

function extractDocument(text) {
  const doc = {
    doc_type: "invoice",
    supplier: null,
    invoice_number: null,
    invoice_date: null,
    due_date: null,
    currency: null,
    line_items: [],
    subtotal: null,
    tax_label: null,
    tax_amount: null,
    tax_rate: null,
    total: null,
    validation_errors: [],
    review_reasons: [],
    needs_review: false,
    raw_text: text,
  };

  if (!text || text.trim().length < 20) {
    doc.needs_review = true;
    doc.review_reasons.push("Little or no extractable text (possible scanned PDF)");
    return doc;
  }

  const hasQuote = /\bQUOTATIONS?\b|\bQUOTE\b|\bQuote\s+Number\b|\bQT[-/]/i.test(text);
  const hasInvoice = /\bTAX\s+INVOICE\b|\bINVOICE\b|\bInvoice\s+Number\b|\bINV[-/]/i.test(text);
  if (hasQuote && !hasInvoice) doc.doc_type = "quote";
  else if (hasQuote && hasInvoice) {
    const q = text.search(/\bQUOTATIONS?\b|\bQUOTE\b/i);
    const i = text.search(/\bINVOICE\b/i);
    if (q >= 0 && (i < 0 || q < i)) doc.doc_type = "quote";
  }

  let m = text.match(/(?:From|Supplier|Vendor|Bill\s+From|Issued\s+by)\s*[:\-]\s*(.+)/i);
  if (m) doc.supplier = field(m[1].trim().split("\n")[0].slice(0, 120), 0.92);
  else {
    for (const line of text.split(/\n/)) {
      const cleaned = line.trim();
      if (!cleaned || /^(invoice|quote|quotation|tax\s+invoice|page\s+\d)/i.test(cleaned)) continue;
      const conf = /\b(Ltd|Limited|Pty|Pte|LLC|LLP|Inc|Co\.|Company)\b/i.test(cleaned) ? 0.9 : 0.7;
      doc.supplier = field(cleaned.slice(0, 120), conf);
      break;
    }
  }

  m = text.match(/(?:Invoice\s*(?:Number|No\.?|#)|Quote\s*(?:Number|No\.?|#)|Bill\s*(?:Number|No\.?|#))\s*[:\-#]?\s*([A-Z0-9][A-Z0-9\-/]{2,})/i);
  if (m && !["NUMBER","NO","DATE","TOTAL"].includes(m[1].toUpperCase())) {
    doc.invoice_number = field(m[1].toUpperCase(), 0.93);
  } else {
    m = text.match(/\b((?:INV|QT|BILL)[-/][A-Z0-9][A-Z0-9\-/]*)\b/i);
    if (m) doc.invoice_number = field(m[1].toUpperCase(), 0.85);
  }

  const dateToken = "(\\d{1,2}[/-]\\d{1,2}[/-]\\d{2,4}|\\d{4}-\\d{2}-\\d{2}|\\d{1,2}\\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\\s+\\d{2,4})";
  m = text.match(new RegExp("(?:Due\\s+Date|Payment\\s+Due|Valid\\s+Until|Expiry\\s+Date)\\s*[:\\-]?\\s*" + dateToken, "i"));
  if (m) doc.due_date = field(normaliseDate(m[1]), 0.88);
  m = text.match(new RegExp("(?:Invoice\\s+Date|Issue\\s+Date|Date\\s+Issued|Quote\\s+Date|(?<!Due\\s)(?<!Expiry\\s)(?<!Valid\\s)Date)\\s*[:\\-]?\\s*" + dateToken, "i"));
  if (m) doc.invoice_date = field(normaliseDate(m[1]), 0.9);
  if (!doc.invoice_date) {
    m = text.match(new RegExp("(?:Invoice|Quote)\\s+(?:Number|No\\.?)\\s*[:\\-]?\\s*[A-Z0-9\\-/]+\\s*\\|\\s*" + dateToken, "i"));
    if (m) doc.invoice_date = field(normaliseDate(m[1]), 0.85);
  }
  if (!doc.invoice_date) {
    m = text.match(new RegExp("\\bdated\\s+" + dateToken, "i"));
    if (m) doc.invoice_date = field(normaliseDate(m[1]), 0.8);
  }

  if (/\bGBP\b|£/i.test(text)) doc.currency = field("GBP", 0.95);
  else if (/\bAUD\b|A\$/i.test(text)) doc.currency = field("AUD", 0.95);
  else if (/\bSGD\b|S\$/i.test(text)) doc.currency = field("SGD", 0.95);

  const amount = "[£$A]?S?\\$?\\s*-?\\d{1,3}(?:,\\d{3})*(?:\\.\\d{2})?";
  const lineRe = new RegExp("^(.+?)\\s+(\\d+(?:\\.\\d+)?)\\s+(" + amount + ")\\s+(" + amount + ")\\s*$", "gim");
  let lm;
  while ((lm = lineRe.exec(text)) !== null) {
    const desc = lm[1].trim();
    if (/^(description|item|qty|quantity|unit|amount|total|subtotal|vat|gst)/i.test(desc)) continue;
    const qty = Number(lm[2]);
    const unit = money(lm[3]);
    const total = money(lm[4]);
    if (unit == null || total == null) continue;
    let conf = 0.85;
    if (Math.abs(qty * unit - total) > 0.05) conf = 0.55;
    doc.line_items.push({ description: desc.slice(0, 200), quantity: qty, unit_amount: unit, line_total: total, confidence: conf });
  }

  m = text.match(new RegExp("(?:Sub[\\s-]?total|Net\\s+Amount|Net\\s+Total)\\s*[:\\-]?\\s*(" + amount + ")", "i"));
  if (m) doc.subtotal = field(money(m[1]), 0.9);

  m = text.match(new RegExp("(VAT|GST|Tax)\\s*(?:\\(?\\s*([\\d.]+)\\s*%\\s*\\)?|@\\s*([\\d.]+)\\s*%)?\\s*[:\\-]?\\s*(" + amount + ")", "i"));
  if (m) {
    const label = m[1].toUpperCase().includes("GST") ? "GST" : (m[1].toUpperCase().includes("VAT") ? "VAT" : "Tax");
    doc.tax_label = field(label, 0.88);
    const rate = m[2] || m[3];
    if (rate) doc.tax_rate = field(Number(rate), 0.9);
    doc.tax_amount = field(money(m[4]), 0.88);
  }

  const totalMatches = [...text.matchAll(new RegExp("(?:Grand\\s+Total|Amount\\s+Due|Invoice\\s+Total|Quote\\s+Total|(?<![A-Za-z])Total)\\s*[:\\-]?\\s*(" + amount + ")", "gi"))];
  if (totalMatches.length) {
    doc.total = field(money(totalMatches[totalMatches.length - 1][1]), 0.92);
  }

  return validate(doc);
}

function validate(doc) {
  const errors = [];
  const reasons = [];
  if (doc.line_items.length && doc.subtotal && doc.subtotal.value != null) {
    const lineSum = Math.round(doc.line_items.reduce((s, i) => s + i.line_total, 0) * 100) / 100;
    if (Math.abs(lineSum - doc.subtotal.value) > 0.05) {
      const msg = `Line items sum ${lineSum.toFixed(2)} != subtotal ${doc.subtotal.value.toFixed(2)}`;
      errors.push(msg); reasons.push(msg);
    }
  }
  if (doc.subtotal?.value != null && doc.tax_amount?.value != null && doc.total?.value != null) {
    const expected = Math.round((doc.subtotal.value + doc.tax_amount.value) * 100) / 100;
    if (Math.abs(expected - doc.total.value) > 0.05) {
      const msg = `Subtotal + tax ${expected.toFixed(2)} != total ${doc.total.value.toFixed(2)}`;
      errors.push(msg); reasons.push(msg);
    }
  }
  if (doc.invoice_date?.value && doc.due_date?.value && doc.due_date.value < doc.invoice_date.value) {
    const msg = `Due date ${doc.due_date.value} is before invoice date ${doc.invoice_date.value}`;
    errors.push(msg); reasons.push(msg);
  }
  for (const name of ["supplier","invoice_number","invoice_date","currency","total"]) {
    if (!doc[name] || doc[name].value == null || doc[name].value === "") reasons.push(`Missing field: ${name}`);
    else if (doc[name].confidence < THRESHOLD) reasons.push(`Low confidence on ${name}: ${doc[name].confidence.toFixed(2)}`);
  }
  doc.validation_errors = errors;
  doc.review_reasons = [...new Set(reasons)];
  doc.needs_review = doc.review_reasons.length > 0;
  return doc;
}

function confClass(conf, forcedBad) {
  if (forcedBad) return "bad";
  if (conf >= 0.85) return "good";
  if (conf >= THRESHOLD) return "warn";
  return "bad";
}

function renderFields(doc) {
  const list = $("field-list");
  const entries = [
    ["Doc type", doc.doc_type, 1],
    ["Supplier", doc.supplier?.value, doc.supplier?.confidence],
    ["Number", doc.invoice_number?.value, doc.invoice_number?.confidence],
    ["Invoice date", doc.invoice_date?.value, doc.invoice_date?.confidence],
    ["Due date", doc.due_date?.value, doc.due_date?.confidence],
    ["Currency", doc.currency?.value, doc.currency?.confidence],
    ["Subtotal", doc.subtotal?.value, doc.subtotal?.confidence],
    ["Tax", doc.tax_amount?.value, doc.tax_amount?.confidence],
    ["Tax rate", doc.tax_rate?.value, doc.tax_rate?.confidence],
    ["Total", doc.total?.value, doc.total?.confidence],
  ];
  list.innerHTML = entries.map(([label, value, conf]) => {
    const missing = value == null || value === "";
    const cls = confClass(conf || 0, missing || (doc.validation_errors.length && label === "Total"));
    return `<div class="field ${cls}"><span class="label">${label}</span><span class="value">${missing ? "—" : value}</span><span class="conf">${missing ? "n/a" : Number(conf).toFixed(2)}</span></div>`;
  }).join("");

  const lines = $("line-items");
  if (!doc.line_items.length) {
    lines.innerHTML = "<p class='hint'>No line items detected.</p>";
  } else {
    lines.innerHTML = `<table><thead><tr><th>Description</th><th>Qty</th><th>Unit</th><th>Line</th><th>Conf</th></tr></thead><tbody>${
      doc.line_items.map((item) => `<tr class="${confClass(item.confidence)}"><td>${escapeHtml(item.description)}</td><td>${item.quantity}</td><td>${item.unit_amount}</td><td>${item.line_total}</td><td>${item.confidence.toFixed(2)}</td></tr>`).join("")
    }</tbody></table>`;
  }

  const val = $("validation");
  if (doc.review_reasons.length) {
    val.hidden = false;
    val.innerHTML = `<strong>Needs human review</strong><ul>${doc.review_reasons.map((r) => `<li>${escapeHtml(r)}</li>`).join("")}</ul>`;
  } else {
    val.hidden = true;
    val.innerHTML = "";
  }
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c]));
}

function renderReviewForm(doc) {
  const form = $("review-form");
  const fields = [
    ["doc_type","Document type", doc.doc_type],
    ["supplier","Supplier", doc.supplier?.value || ""],
    ["invoice_number","Invoice / quote number", doc.invoice_number?.value || ""],
    ["invoice_date","Invoice date (YYYY-MM-DD)", doc.invoice_date?.value || ""],
    ["due_date","Due date (YYYY-MM-DD)", doc.due_date?.value || ""],
    ["currency","Currency", doc.currency?.value || ""],
    ["subtotal","Subtotal", doc.subtotal?.value ?? ""],
    ["tax_label","Tax label", doc.tax_label?.value || ""],
    ["tax_amount","Tax amount", doc.tax_amount?.value ?? ""],
    ["tax_rate","Tax rate %", doc.tax_rate?.value ?? ""],
    ["total","Total", doc.total?.value ?? ""],
  ];
  form.innerHTML = fields.map(([name, label, value]) =>
    `<label>${label}<input name="${name}" value="${escapeHtml(value)}"></label>`
  ).join("") + `<label class="full">Line items JSON<textarea name="line_items" rows="5">${escapeHtml(JSON.stringify(doc.line_items, null, 2))}</textarea></label>`;
}

async function pdfToText(data) {
  // Clone bytes so pdf.js transfer/detach does not break re-extract.
  const bytes = data instanceof Uint8Array ? data.slice() : new Uint8Array(data);
  const loadingTask = pdfjsLib.getDocument({ data: bytes });
  const pdf = await loadingTask.promise;
  const parts = [];
  for (let i = 1; i <= pdf.numPages; i++) {
    const page = await pdf.getPage(i);
    const content = await page.getTextContent();
    const lineMap = new Map();
    for (const item of content.items) {
      const y = Math.round(item.transform[5]);
      const x = item.transform[4];
      if (!lineMap.has(y)) lineMap.set(y, []);
      lineMap.get(y).push({ x, str: item.str });
    }
    const ys = [...lineMap.keys()].sort((a, b) => b - a);
    for (const y of ys) {
      const chunks = lineMap.get(y).sort((a, b) => a.x - b.x).map((c) => c.str);
      parts.push(chunks.join(" ").replace(/\s+/g, " ").trim());
    }
    parts.push("");
  }
  return parts.join("\n").trim();
}

function csvEscape(value) {
  const s = value == null ? "" : String(value);
  if (/[",\n]/.test(s)) return `"${s.replace(/"/g, '""')}"`;
  return s;
}

function toCsv(columns, rows) {
  return [columns.join(",")].concat(rows.map((row) => columns.map((c) => csvEscape(row[c])).join(","))).join("\n") + "\n";
}

function taxType(doc) {
  const currency = doc.currency?.value || "";
  const rate = doc.tax_rate?.value;
  if (currency === "AUD") return rate ? `${rate}% GST on Expenses` : "GST on Expenses";
  if (currency === "SGD") return rate ? `${rate}% GST` : "SR CAAS";
  return rate ? `${rate}% (VAT on Expenses)` : "20% (VAT on Expenses)";
}

function qbTax(doc) {
  const currency = doc.currency?.value || "";
  const rate = doc.tax_rate?.value;
  if (currency === "AUD" || currency === "SGD") return rate ? `GST${Number(rate)}` : "GST";
  return rate ? `VAT${Number(rate)}` : "VAT20";
}

function buildExports(doc) {
  const lines = doc.line_items.length ? doc.line_items : [{
    description: `${doc.doc_type} ${doc.invoice_number?.value || ""}`.trim(),
    quantity: 1,
    unit_amount: doc.subtotal?.value ?? doc.total?.value ?? "",
    line_total: doc.subtotal?.value ?? doc.total?.value ?? "",
  }];

  const generic = lines.map((item) => ({
    doc_type: doc.doc_type,
    supplier: doc.supplier?.value || "",
    invoice_number: doc.invoice_number?.value || "",
    invoice_date: doc.invoice_date?.value || "",
    due_date: doc.due_date?.value || "",
    currency: doc.currency?.value || "",
    description: item.description,
    quantity: item.quantity,
    unit_amount: item.unit_amount,
    line_total: item.line_total,
    subtotal: doc.subtotal?.value ?? "",
    tax_label: doc.tax_label?.value || "",
    tax_amount: doc.tax_amount?.value ?? "",
    tax_rate: doc.tax_rate?.value ?? "",
    total: doc.total?.value ?? "",
    needs_review: doc.needs_review,
  }));

  const xero = lines.map((item, idx) => {
    const row = Object.fromEntries(XERO_COLUMNS.map((c) => [c, ""]));
    row.ContactName = doc.supplier?.value || "";
    row.InvoiceNumber = doc.invoice_number?.value || "";
    row.InvoiceDate = fmtDmy(doc.invoice_date?.value);
    row.DueDate = fmtDmy(doc.due_date?.value || doc.invoice_date?.value);
    row.Total = doc.total?.value ?? "";
    row.Description = item.description;
    row.Quantity = item.quantity;
    row.UnitAmount = item.unit_amount;
    row.AccountCode = "429";
    row.TaxType = taxType(doc);
    row.TaxAmount = idx === 0 ? (doc.tax_amount?.value ?? "") : "";
    row.Currency = doc.currency?.value || "";
    return row;
  });

  const qb = lines.map((item, idx) => ({
    "Bill No.": doc.invoice_number?.value || "",
    Supplier: doc.supplier?.value || "",
    "Bill Date": fmtDmy(doc.invoice_date?.value),
    "Due Date": fmtDmy(doc.due_date?.value || doc.invoice_date?.value),
    Memo: `${doc.doc_type} import`,
    Account: "Office Expenses",
    "Line Description": item.description,
    "Line Amount": item.line_total,
    "Line Tax Code": qbTax(doc),
    "Line Tax Amount": idx === 0 ? (doc.tax_amount?.value ?? "") : "",
    Currency: doc.currency?.value || "",
  }));

  return {
    generic: toCsv(GENERIC_COLUMNS, generic),
    xero: toCsv(XERO_COLUMNS, xero),
    qb: toCsv(QB_COLUMNS, qb),
  };
}

function download(filename, content) {
  const blob = new Blob([content], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function showExtracted() {
  $("workspace").hidden = false;
  $("pdf-text").textContent = state.text || "(no text)";
  renderFields(state.doc);
  state.approved = !state.doc.needs_review;
  if (state.doc.needs_review) {
    $("review").hidden = false;
    renderReviewForm(state.doc);
    $("export").hidden = true;
  } else {
    $("review").hidden = true;
    $("export").hidden = false;
  }
}

async function handlePdfBytes(bytes, fileName) {
  $("status").textContent = "Reading PDF…";
  state.fileName = fileName || "invoice.pdf";
  state.text = await pdfToText(bytes);
  state.doc = extractDocument(state.text);
  $("status").textContent = state.doc.needs_review
    ? "Extracted — please review highlighted fields."
    : "Extracted — ready to download.";
  showExtracted();
}

async function loadManifest() {
  try {
    const res = await fetch("./samples/manifest.json");
    if (!res.ok) throw new Error("missing manifest");
    const data = await res.json();
    const select = $("sample-select");
    for (const sample of data.samples || []) {
      const opt = document.createElement("option");
      opt.value = sample.pdf;
      opt.textContent = sample.label || sample.id;
      select.appendChild(opt);
    }
  } catch (err) {
    console.warn("Sample manifest unavailable", err);
  }
}

function wire() {
  const fileInput = $("file-input");
  const extractBtn = $("extract-btn");
  let pendingBytes = null;

  fileInput.addEventListener("change", async () => {
    const file = fileInput.files?.[0];
    if (!file) return;
    pendingBytes = new Uint8Array(await file.arrayBuffer());
    state.fileName = file.name;
    extractBtn.disabled = false;
    $("sample-select").value = "";
    $("status").textContent = `Ready: ${file.name}`;
  });

  $("sample-select").addEventListener("change", async (ev) => {
    const url = ev.target.value;
    if (!url) return;
    $("status").textContent = "Loading sample…";
    const res = await fetch(url);
    pendingBytes = new Uint8Array(await res.arrayBuffer());
    state.fileName = url.split("/").pop() || "sample.pdf";
    extractBtn.disabled = false;
    await handlePdfBytes(pendingBytes, state.fileName);
  });

  extractBtn.addEventListener("click", async () => {
    if (!pendingBytes) return;
    try {
      await handlePdfBytes(pendingBytes, state.fileName);
    } catch (err) {
      console.error(err);
      $("status").textContent = "Could not read that PDF. Try another sample or re-upload the file.";
    }
  });

  $("review-form").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const data = new FormData(ev.target);
    const doc = state.doc;
    const set = (name, numeric = false) => {
      const raw = data.get(name);
      if (raw == null) return;
      const value = numeric ? money(raw) : String(raw);
      if (!doc[name] || typeof doc[name] !== "object" || Array.isArray(doc[name])) {
        if (name === "doc_type") doc.doc_type = String(raw);
        else doc[name] = field(value, 1);
      } else {
        doc[name].value = value;
        doc[name].confidence = 1;
        doc[name].source = "human";
      }
    };
    set("doc_type");
    set("supplier");
    set("invoice_number");
    set("invoice_date");
    set("due_date");
    set("currency");
    set("subtotal", true);
    set("tax_label");
    set("tax_amount", true);
    set("tax_rate", true);
    set("total", true);
    try {
      const lines = JSON.parse(String(data.get("line_items") || "[]"));
      doc.line_items = lines.map((item) => ({
        description: item.description || "",
        quantity: Number(item.quantity || 0),
        unit_amount: Number(item.unit_amount || 0),
        line_total: Number(item.line_total || 0),
        confidence: 1,
      }));
    } catch {
      $("status").textContent = "Line items JSON could not be parsed.";
      return;
    }
    doc.validation_errors = [];
    doc.review_reasons = [];
    doc.needs_review = false;
    state.approved = true;
    renderFields(doc);
    $("review").hidden = true;
    $("export").hidden = false;
    $("status").textContent = "Approved — downloads unlocked.";
  });

  $("dl-generic").addEventListener("click", () => {
    const files = buildExports(state.doc);
    download("export_generic.csv", files.generic);
  });
  $("dl-xero").addEventListener("click", () => {
    const files = buildExports(state.doc);
    download("export_xero_bills.csv", files.xero);
  });
  $("dl-qb").addEventListener("click", () => {
    const files = buildExports(state.doc);
    download("export_quickbooks_bills.csv", files.qb);
  });
}

loadManifest();
wire();
