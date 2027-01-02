/* Cedar & Key Home Services — browser demo of the Lead-to-CRM engine.
   Invented example data only. Mirrors the Python pipeline offline — no API keys. */
(function () {
  "use strict";

  var HOT_KEYWORDS = [
    "urgent", "asap", "today", "emergency", "leak", "flood",
    "no power", "ready to book", "quote today", "call me now"
  ];
  var WARM_KEYWORDS = [
    "interested", "looking", "quote", "estimate", "booking", "plumber",
    "electrician", "cleaning", "maintenance", "renovation", "inspection",
    "price", "available", "this week"
  ];
  var OWNERS = [
    { id: "owner_priya", name: "Priya Chandran", regions: ["sg"], services: ["cleaning", "maintenance", "inspection"] },
    { id: "owner_james", name: "James Whitaker", regions: ["uk"], services: ["plumber", "plumbing", "electrician", "electrical", "leak", "power"] },
    { id: "owner_mia", name: "Mia Nguyen", regions: ["au"], services: ["renovation", "maintenance", "quote", "inspection"] },
    { id: "owner_alex", name: "Alex Morgan", regions: ["uk", "sg", "au"], services: [] }
  ];
  var SOURCE_BONUS = {
    website_form: 5, email: 4, whatsapp: 5, meta_lead_ads: 6,
    facebook_lead_ads: 6, csv_import: 3, manual: 2
  };

  var SAMPLE = [
    { source: "website_form", raw_id: "web_uk_101", name: "Helen Cartwright", email: "helen.cartwright@example.com", phone: "07700 900123", region: "uk", interest: "Emergency plumbing", message: "Urgent leak under the kitchen sink — need a plumber today if possible.", received_at: "2026-06-14T08:20:00+00:00" },
    { source: "website_form", raw_id: "web_sg_102", name: "Wei Ling Tan", email: "weiling.tan@example.com", phone: "91234567", region: "sg", interest: "Flat deep clean", message: "Looking for a full flat cleaning before move-in next week. Can you share a quote?", received_at: "2026-06-15T03:10:00+00:00" },
    { source: "website_form", raw_id: "web_au_103", name: "Oliver Bennett", email: "oliver.bennett@example.com", phone: "0412 345 678", region: "au", interest: "Electrical inspection", message: "Need an electrician to inspect outdoor power points before a renovation.", received_at: "2026-06-16T01:45:00+00:00" },
    { source: "email", raw_id: "em_uk_201", name: "Helen Cartwright", email: "helen.cartwright@example.com", phone: "+44 7700 900123", region: "uk", interest: "Emergency plumbing", message: "Following up on my website form — the leak is getting worse. Please call ASAP.", received_at: "2026-06-14T09:05:00+00:00" },
    { source: "email", raw_id: "em_au_202", name: "Grace Okonkwo", email: "grace.okonkwo@example.com", phone: "+61 400 111 222", region: "au", interest: "Quarterly maintenance", message: "Interested in a recurring maintenance plan for a small rental property in Brisbane.", received_at: "2026-06-17T04:30:00+00:00" },
    { source: "whatsapp", raw_id: "wa_uk_302", name: "Samir Patel", email: "", phone: "+447700900456", region: "uk", interest: "No power in garage", message: "Emergency: no power in the garage since this morning. Can someone come today?", received_at: "2026-06-18T07:40:00+00:00" },
    { source: "whatsapp", raw_id: "wa_au_303", name: "Chloe Martin", email: "chloe.martin@example.com", phone: "04 8765 4321", region: "au", interest: "Bathroom renovation quote", message: "Looking for a renovation quote for a small bathroom. Available for a call this week?", received_at: "2026-06-19T02:15:00+00:00" },
    { source: "meta_lead_ads", raw_id: "meta_uk_401", name: "Priya Shah", email: "priya.shah@example.com", phone: "+44 7700 900789", region: "uk", interest: "Boiler service", message: "Boiler service", received_at: "2026-06-16T10:22:00+00:00" },
    { source: "meta_lead_ads", raw_id: "meta_sg_402", name: "Daniel Lim", email: "daniel.lim@example.com", phone: "+65 8234 5678", region: "sg", interest: "Aircon maintenance", message: "Aircon maintenance", received_at: "2026-06-17T09:05:00+00:00" },
    { source: "meta_lead_ads", raw_id: "meta_au_403", name: "Oliver Bennett", email: "oliver.bennett@example.com", phone: "+61 412 345 678", region: "au", interest: "Electrical inspection", message: "Electrical inspection", received_at: "2026-06-13T06:50:00+00:00" }
  ];

  var AS_OF = new Date(Date.UTC(2026, 5, 20));
  var inbox = SAMPLE.slice();
  var lastLeads = [];

  function clean(value) {
    return String(value == null ? "" : value).replace(/\s+/g, " ").trim();
  }

  function normaliseEmail(value) {
    return clean(value).toLowerCase();
  }

  function normalisePhone(value, regionHint) {
    var digits = clean(value).replace(/[^\d+]/g, "");
    if (!digits) return "";
    if (digits.indexOf("00") === 0) digits = "+" + digits.slice(2);
    var bare = digits.replace(/\D/g, "");
    var hint = clean(regionHint).toLowerCase();
    if (digits.charAt(0) === "+") return "+" + bare;
    if (bare.indexOf("44") === 0 && bare.length >= 11) return "+" + bare;
    if (bare.indexOf("65") === 0 && bare.length >= 10) return "+" + bare;
    if (bare.indexOf("61") === 0 && bare.length >= 11) return "+" + bare;
    if (hint === "uk" || (bare.indexOf("07") === 0 && bare.length === 11)) {
      return "+44" + (bare.charAt(0) === "0" ? bare.slice(1) : bare);
    }
    if (hint === "au" || (bare.indexOf("04") === 0 && bare.length === 10)) {
      return "+61" + (bare.charAt(0) === "0" ? bare.slice(1) : bare);
    }
    if (hint === "sg" || (bare.length === 8 && "689".indexOf(bare.charAt(0)) !== -1)) {
      return "+65" + bare;
    }
    if (hint === "uk" && bare) return "+44" + bare.replace(/^0/, "");
    if (hint === "au" && bare) return "+61" + bare.replace(/^0/, "");
    if (hint === "sg" && bare) return "+65" + bare;
    return bare.length >= 10 ? "+" + bare : bare;
  }

  function parseWhen(value) {
    var t = Date.parse(clean(value));
    if (isNaN(t)) return new Date(Date.UTC(2026, 5, 15, 9, 0, 0));
    return new Date(t);
  }

  function isoDate(d) {
    return d.toISOString().slice(0, 10);
  }

  function dedupeKey(enq) {
    if (enq.email && enq.email.indexOf("@") !== -1) return "email:" + enq.email;
    if (enq.phone) return "phone:" + enq.phone;
    return "name:" + clean(enq.name).toLowerCase() + "|" + clean(enq.message).slice(0, 48).toLowerCase();
  }

  function scoreEnquiry(enq) {
    var text = (enq.message + " " + enq.interest).toLowerCase();
    var score = 10;
    if (enq.email && enq.email.indexOf("@") !== -1) score += 12;
    if (enq.phone) score += 12;
    if (enq.name) score += 8;
    if (enq.region === "uk" || enq.region === "sg" || enq.region === "au") score += 4;
    if (enq.interest) score += 4;
    if (HOT_KEYWORDS.some(function (k) { return text.indexOf(k) !== -1; })) score += 35;
    else if (WARM_KEYWORDS.some(function (k) { return text.indexOf(k) !== -1; })) score += 16;
    score += SOURCE_BONUS[enq.source] || 2;
    score = Math.max(0, Math.min(100, score));
    var priority = score >= 75 ? "hot" : score >= 50 ? "warm" : "cold";
    return { score: score, priority: priority };
  }

  function chooseOwner(enq, index) {
    var text = (enq.message + " " + enq.interest).toLowerCase();
    var region = clean(enq.region).toLowerCase();
    var specialists = OWNERS.filter(function (o) { return o.id !== "owner_alex"; });
    var i, owner;
    for (i = 0; i < specialists.length; i++) {
      owner = specialists[i];
      if (region && owner.regions.indexOf(region) !== -1 &&
          owner.services.some(function (s) { return text.indexOf(s) !== -1; })) {
        return owner;
      }
    }
    for (i = 0; i < specialists.length; i++) {
      owner = specialists[i];
      if (region && owner.regions.indexOf(region) !== -1) return owner;
    }
    for (i = 0; i < specialists.length; i++) {
      owner = specialists[i];
      if (owner.services.some(function (s) { return text.indexOf(s) !== -1; })) return owner;
    }
    return OWNERS[index % OWNERS.length];
  }

  function draftReply(enq, ownerName) {
    var first = enq.name ? enq.name.split(/\s+/)[0] : "there";
    var interest = enq.interest || "your enquiry";
    var place = { uk: "the UK", sg: "Singapore", au: "Australia" }[enq.region] || "your area";
    return "Hello " + first + ", thank you for contacting Cedar & Key Home Services about " + interest +
      ". I’m " + ownerName + ". I cover " + place + " and can confirm availability and a next step. When would be a good time for a short call?";
  }

  function followupDates(receivedAt, asOf) {
    var received = parseWhen(receivedAt);
    var day0 = new Date(Date.UTC(received.getUTCFullYear(), received.getUTCMonth(), received.getUTCDate()));
    var day2 = new Date(day0.getTime() + 2 * 86400000);
    var day5 = new Date(day0.getTime() + 5 * 86400000);
    var today = asOf || AS_OF;
    var alerts = [];
    if (today > day0) alerts.push("day0_overdue");
    if (today > day2) alerts.push("day2_overdue");
    if (today > day5) alerts.push("day5_overdue");
    return { day0: isoDate(day0), day2: isoDate(day2), day5: isoDate(day5), overdue: alerts.join("|") };
  }

  function normaliseRow(raw) {
    var region = clean(raw.region || raw.country).toLowerCase();
    return {
      source: clean(raw.source) || "manual",
      raw_id: clean(raw.raw_id || raw.id || raw.lead_id || ("row_" + Date.now())),
      name: clean(raw.name || raw.full_name),
      email: normaliseEmail(raw.email),
      phone: normalisePhone(raw.phone || raw.phone_number || raw.from, region),
      region: region,
      interest: clean(raw.interest || raw.service),
      message: clean(raw.message || raw.text || raw.body || raw.notes),
      received_at: clean(raw.received_at || raw.submitted_at || raw.created_time) || new Date().toISOString()
    };
  }

  function processEnquiries(rows) {
    var seen = {};
    var leads = [];
    var duplicates = 0;
    var sourceCounts = {};
    var priorityCounts = {};
    var kept = 0;
    rows.forEach(function (raw) {
      var enq = normaliseRow(raw);
      sourceCounts[enq.source] = (sourceCounts[enq.source] || 0) + 1;
      var key = dedupeKey(enq);
      if (seen[key]) {
        duplicates += 1;
        return;
      }
      seen[key] = true;
      var scored = scoreEnquiry(enq);
      var owner = chooseOwner(enq, kept);
      var schedule = followupDates(enq.received_at, AS_OF);
      leads.push({
        lead_id: "lead_" + String(kept + 1).padStart(4, "0"),
        name: enq.name || "Unknown",
        email: enq.email,
        phone: enq.phone,
        source: enq.source,
        region: enq.region,
        interest: enq.interest,
        message: enq.message,
        received_at: enq.received_at,
        score: scored.score,
        priority: scored.priority,
        assigned_owner_name: owner.name,
        draft_reply: draftReply(enq, owner.name),
        followup_day0: schedule.day0,
        followup_day2: schedule.day2,
        followup_day5: schedule.day5,
        overdue_alerts: schedule.overdue
      });
      priorityCounts[scored.priority] = (priorityCounts[scored.priority] || 0) + 1;
      kept += 1;
    });
    leads.sort(function (a, b) {
      if (b.score !== a.score) return b.score - a.score;
      return a.received_at < b.received_at ? -1 : 1;
    });
    return { leads: leads, duplicates: duplicates, sourceCounts: sourceCounts, priorityCounts: priorityCounts };
  }

  function exportCsv(leads) {
    var headers = [
      "lead_id", "priority", "score", "name", "email", "phone", "source", "region",
      "interest", "assigned_owner_name", "followup_day0", "followup_day2", "followup_day5",
      "overdue_alerts", "draft_reply"
    ];
    function esc(v) {
      var s = String(v == null ? "" : v);
      if (/[",\n]/.test(s)) return '"' + s.replace(/"/g, '""') + '"';
      return s;
    }
    var lines = [headers.join(",")];
    leads.forEach(function (row) {
      lines.push(headers.map(function (h) { return esc(row[h]); }).join(","));
    });
    return lines.join("\n") + "\n";
  }

  function parseCsv(text) {
    var lines = text.replace(/\r\n/g, "\n").replace(/\r/g, "\n").split("\n").filter(function (l) { return clean(l); });
    if (!lines.length) return [];
    var headers = lines[0].split(",").map(function (h) { return clean(h).toLowerCase(); });
    var rows = [];
    for (var i = 1; i < lines.length; i++) {
      var cols = lines[i].match(/("([^"]|"")*"|[^,]*)/g) || [];
      var obj = {};
      headers.forEach(function (h, idx) {
        var cell = cols[idx] || "";
        cell = cell.replace(/^"/, "").replace(/"$/, "").replace(/""/g, '"');
        obj[h] = cell;
      });
      rows.push(obj);
    }
    return rows;
  }

  function render(result) {
    lastLeads = result.leads;
    var body = document.getElementById("leads-body");
    var cards = document.getElementById("leads-cards");
    var stats = document.getElementById("stats");
    var status = document.getElementById("status");
    var exportBtn = document.getElementById("export-btn");
    if (!result.leads.length) {
      body.innerHTML = '<tr><td colspan="9">No leads yet — add a form entry, import data, or load the sample set.</td></tr>';
      if (cards) cards.innerHTML = "<p class='muted'>No leads yet — add a form entry, import data, or load the sample set.</p>";
      stats.hidden = true;
      exportBtn.disabled = true;
      status.textContent = "No leads to show.";
      return;
    }
    body.innerHTML = result.leads.map(function (l) {
      return "<tr>" +
        '<td><span class="pill ' + l.priority + '">' + l.priority + "</span></td>" +
        "<td>" + l.score + "</td>" +
        "<td>" + escapeHtml(l.name) + "<div class='muted'>" + escapeHtml(l.email || l.phone) + "</div></td>" +
        "<td>" + escapeHtml(l.source) + (l.region ? " · " + l.region.toUpperCase() : "") + "</td>" +
        "<td>" + escapeHtml(l.interest || "—") + "</td>" +
        "<td>" + escapeHtml(l.assigned_owner_name) + "</td>" +
        '<td class="dates">' + l.followup_day0 + " · " + l.followup_day2 + " · " + l.followup_day5 + "</td>" +
        "<td>" + (l.overdue_alerts ? '<span class="warn">' + escapeHtml(l.overdue_alerts) + "</span>" : "—") + "</td>" +
        "<td class='reply' title=\"" + escapeHtml(l.draft_reply) + "\">" + escapeHtml(l.draft_reply) + "</td>" +
        "</tr>";
    }).join("");
    if (cards) {
      cards.innerHTML = result.leads.map(function (l) {
        return '<article class="lead-card">' +
          '<div class="lead-card-top">' +
          "<h3>" + escapeHtml(l.name) + "</h3>" +
          '<span class="pill ' + l.priority + '">' + l.priority + " · " + l.score + "</span>" +
          "</div>" +
          "<dl>" +
          "<div><dt>Contact</dt><dd>" + escapeHtml(l.email || l.phone || "—") + "</dd></div>" +
          "<div><dt>Source</dt><dd>" + escapeHtml(l.source) + (l.region ? " · " + l.region.toUpperCase() : "") + "</dd></div>" +
          "<div><dt>Interest</dt><dd>" + escapeHtml(l.interest || "—") + "</dd></div>" +
          "<div><dt>Owner</dt><dd>" + escapeHtml(l.assigned_owner_name) + "</dd></div>" +
          "<div><dt>Follow-ups</dt><dd class='dates'>D0 " + l.followup_day0 + "<br>D2 " + l.followup_day2 + "<br>D5 " + l.followup_day5 + "</dd></div>" +
          "<div><dt>Overdue</dt><dd>" + (l.overdue_alerts ? '<span class="warn">' + escapeHtml(l.overdue_alerts) + "</span>" : "—") + "</dd></div>" +
          "<div><dt>Draft reply</dt><dd>" + escapeHtml(l.draft_reply) + "</dd></div>" +
          "</dl></article>";
      }).join("");
    }
    stats.hidden = false;
    stats.innerHTML =
      '<div class="stat"><strong>' + result.leads.length + "</strong><span>Leads kept</span></div>" +
      '<div class="stat"><strong>' + result.duplicates + "</strong><span>Duplicates skipped</span></div>" +
      '<div class="stat"><strong>' + (result.priorityCounts.hot || 0) + "</strong><span>Hot</span></div>" +
      '<div class="stat"><strong>' + (result.priorityCounts.warm || 0) + "</strong><span>Warm</span></div>" +
      '<div class="stat"><strong>' + (result.priorityCounts.cold || 0) + "</strong><span>Cold</span></div>";
    exportBtn.disabled = false;
    status.textContent = "Processed " + Object.keys(result.sourceCounts).reduce(function (n, k) { return n + result.sourceCounts[k]; }, 0) +
      " enquiries → " + result.leads.length + " leads (" + result.duplicates + " duplicates skipped).";
  }

  function escapeHtml(s) {
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function runPipeline() {
    render(processEnquiries(inbox));
  }

  function onFormSubmit(ev) {
    ev.preventDefault();
    var form = ev.target;
    var row = {
      source: form.source.value || "manual",
      name: form.name.value,
      email: form.email.value,
      phone: form.phone.value,
      region: form.region.value,
      interest: form.interest.value,
      message: form.message.value,
      received_at: new Date().toISOString(),
      raw_id: "form_" + Date.now()
    };
    inbox.unshift(row);
    form.reset();
    runPipeline();
    document.getElementById("status").textContent = "Added lead for " + (row.name || "Unknown") + " and re-ran the pipeline.";
  }

  function onImport() {
    var raw = document.getElementById("import-area").value;
    var status = document.getElementById("status");
    var importStatus = document.getElementById("import-status");
    function setImportMessage(msg) {
      if (importStatus) importStatus.textContent = msg;
      status.textContent = msg;
    }
    if (!clean(raw)) {
      setImportMessage("Paste CSV or JSON first.");
      return;
    }
    var rows;
    try {
      if (clean(raw).charAt(0) === "[" || clean(raw).charAt(0) === "{") {
        var parsed = JSON.parse(raw);
        rows = Array.isArray(parsed) ? parsed : (parsed.enquiries || parsed.leads || parsed.messages || parsed.emails || []);
      } else {
        rows = parseCsv(raw);
      }
    } catch (err) {
      setImportMessage("Could not parse import: " + err.message);
      return;
    }
    if (!rows.length) {
      setImportMessage("Import contained no rows.");
      return;
    }
    rows.forEach(function (r) { inbox.push(r); });
    runPipeline();
    setImportMessage("Imported " + rows.length + " row(s) and re-ran the pipeline.");
  }

  function onExport() {
    if (!lastLeads.length) return;
    var blob = new Blob([exportCsv(lastLeads)], { type: "text/csv;charset=utf-8" });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = "cedar-key-leads.csv";
    a.click();
    URL.revokeObjectURL(url);
  }

  function onResetSample() {
    inbox = SAMPLE.slice();
    document.getElementById("import-area").value = "";
    runPipeline();
  }

  document.getElementById("lead-form").addEventListener("submit", onFormSubmit);
  document.getElementById("import-btn").addEventListener("click", onImport);
  document.getElementById("export-btn").addEventListener("click", onExport);
  document.getElementById("sample-btn").addEventListener("click", onResetSample);
  document.getElementById("run-btn").addEventListener("click", runPipeline);

  // Expose for tests / console
  window.LeadToCrmDemo = {
    normalisePhone: normalisePhone,
    normaliseEmail: normaliseEmail,
    dedupeKey: dedupeKey,
    scoreEnquiry: scoreEnquiry,
    chooseOwner: chooseOwner,
    draftReply: draftReply,
    followupDates: followupDates,
    processEnquiries: processEnquiries,
    exportCsv: exportCsv
  };

  runPipeline();
})();
