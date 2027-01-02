/* Palm Grove Properties — browser demo of lead follow-up automation.
   Sample / fictional data only. Mirrors the Python CLI pipeline offline. */
(function () {
  "use strict";

  var HOT_KEYWORDS = [
    "urgent", "asap", "today", "this week", "viewing", "budget",
    "ready to move", "cash buyer", "mortgage approved", "investor"
  ];
  var WARM_KEYWORDS = [
    "interested", "looking", "rent", "buy", "villa", "apartment",
    "studio", "price", "available"
  ];
  var AGENTS = [
    { id: "agent_sara", name: "Sara Al Maktoum", focus: "sales" },
    { id: "agent_omar", name: "Omar Haddad", focus: "rentals" },
    { id: "agent_leila", name: "Leila Farouk", focus: "general" }
  ];

  var SAMPLE = [
    {
      source: "website_form", raw_id: "web_1001", name: "Aisha Rahman",
      email: "aisha.rahman@example.com", phone: "+971 50 100 2001",
      interest: "2-bed apartment Marina",
      message: "Looking to rent a 2-bed apartment near Dubai Marina. Budget around AED 120,000 per year. Can we arrange a viewing this week?",
      received_at: "2026-03-10T08:15:00+00:00"
    },
    {
      source: "website_form", raw_id: "web_1002", name: "James Whitfield",
      email: "james.whitfield@example.com", phone: "+971 52 333 4411",
      interest: "Villa purchase Arabian Ranches",
      message: "Cash buyer interested in a 4-bed villa. Mortgage not needed. Please call today if possible.",
      received_at: "2026-03-11T11:40:00+00:00"
    },
    {
      source: "website_form", raw_id: "web_1003", name: "Noor Al Hashimi",
      email: "noor.hashimi@example.com", phone: "0505556677",
      interest: "Studio Business Bay",
      message: "Is a furnished studio available in Business Bay for April move-in?",
      received_at: "2026-03-12T07:05:00+00:00"
    },
    {
      source: "whatsapp", raw_id: "wa_9001", name: "Aisha Rahman",
      email: "aisha.rahman@example.com", phone: "971501002001",
      interest: "2-bed apartment Marina",
      message: "Hi, following up on my website form — still interested in Marina rental viewing.",
      received_at: "2026-03-10T09:02:00+00:00"
    },
    {
      source: "whatsapp", raw_id: "wa_9002", name: "Khalid Mansoor",
      email: "", phone: "+971 55 222 8899",
      interest: "3-bed JLT rental",
      message: "Urgent: need a 3-bed for my family in JLT starting next month. What is available?",
      received_at: "2026-03-13T16:20:00+00:00"
    },
    {
      source: "whatsapp", raw_id: "wa_9003", name: "Elena Costa",
      email: "elena.costa@example.com", phone: "+971 58 111 2233",
      interest: "Off-plan studio",
      message: "Investor looking to buy a studio off-plan. Please share price list.",
      received_at: "2026-03-14T10:11:00+00:00"
    },
    {
      source: "instagram_dm", raw_id: "ig_7001", name: "@marina.views.seeker",
      email: "james.whitfield@example.com", phone: "+971523334411",
      interest: "Villa Arabian Ranches",
      message: "Saw your villa Reel — still available? Ready to move on a viewing ASAP.",
      received_at: "2026-03-11T12:05:00+00:00"
    },
    {
      source: "instagram_dm", raw_id: "ig_7002", name: "@bay.studio.hunt",
      email: "", phone: "",
      interest: "Studio rental",
      message: "Do you have any studio listings under 70k?",
      received_at: "2026-03-12T18:40:00+00:00"
    },
    {
      source: "instagram_dm", raw_id: "ig_7003", name: "@family.home.dxb",
      email: "fatima.s@example.com", phone: "971567778899",
      interest: "Townhouse rental",
      message: "Looking for a quiet 3-bed townhouse for rent near schools.",
      received_at: "2026-03-09T14:00:00+00:00"
    }
  ];

  var AS_OF = new Date(Date.UTC(2026, 2, 15));
  var lastLeads = [];

  function clean(value) {
    return String(value || "").replace(/\s+/g, " ").trim();
  }

  function normalisePhone(value) {
    var digits = clean(value).replace(/[^\d+]/g, "");
    if (!digits) return "";
    if (digits.indexOf("00") === 0) digits = "+" + digits.slice(2);
    if (digits.indexOf("971") === 0 && digits.charAt(0) !== "+") digits = "+" + digits;
    if (digits.indexOf("05") === 0 && digits.replace(/\D/g, "").length === 10) {
      digits = "+971" + digits.slice(1);
    }
    return digits;
  }

  function normaliseEmail(value) {
    return clean(value).toLowerCase();
  }

  function parseDate(iso) {
    var d = new Date(iso);
    return isNaN(d.getTime()) ? new Date(Date.UTC(2026, 2, 10)) : d;
  }

  function addDays(d, n) {
    var out = new Date(d.getTime());
    out.setUTCDate(out.getUTCDate() + n);
    return out;
  }

  function isoDate(d) {
    return d.toISOString().slice(0, 10);
  }

  function dedupeKey(e) {
    if (e.email) return "email:" + e.email;
    if (e.phone) return "phone:" + e.phone;
    return "name:" + e.name.toLowerCase() + "|" + e.message.slice(0, 40).toLowerCase();
  }

  function scoreEnquiry(e) {
    var text = (e.message + " " + e.interest).toLowerCase();
    var score = 20;
    if (e.email && e.email.indexOf("@") > 0) score += 15;
    if (e.phone) score += 15;
    if (e.name) score += 10;
    if (HOT_KEYWORDS.some(function (k) { return text.indexOf(k) !== -1; })) score += 35;
    else if (WARM_KEYWORDS.some(function (k) { return text.indexOf(k) !== -1; })) score += 20;
    if (e.source === "whatsapp") score += 5;
    if (e.source === "website_form") score += 8;
    score = Math.max(0, Math.min(100, score));
    var priority = score >= 75 ? "hot" : score >= 50 ? "warm" : "cold";
    return { score: score, priority: priority };
  }

  function chooseAgent(e, index) {
    var text = (e.message + " " + e.interest).toLowerCase();
    if (/(rent|rental|lease|tenant)/.test(text)) return AGENTS[1];
    if (/(buy|purchase|investor|mortgage|sale)/.test(text)) return AGENTS[0];
    return AGENTS[index % AGENTS.length];
  }

  function draftReply(e, agentName) {
    var interest = e.interest || "your enquiry";
    var first = e.name ? e.name.replace(/^@/, "").split(/\s+/)[0] : "there";
    return (
      "Hello " + first + ", thank you for contacting Palm Grove Properties about " +
      interest + ". I’m " + agentName +
      ". I can share current options and arrange a viewing that suits you. When would be a good time for a quick call?"
    );
  }

  function followups(receivedAt) {
    var received = parseDate(receivedAt);
    var day0 = new Date(Date.UTC(received.getUTCFullYear(), received.getUTCMonth(), received.getUTCDate()));
    var day2 = addDays(day0, 2);
    var day5 = addDays(day0, 5);
    var alerts = [];
    if (AS_OF > day0) alerts.push("day0");
    if (AS_OF > day2) alerts.push("day2");
    if (AS_OF > day5) alerts.push("day5");
    return {
      day0: isoDate(day0),
      day2: isoDate(day2),
      day5: isoDate(day5),
      overdue: alerts
    };
  }

  function process(raw) {
    var seen = {};
    var leads = [];
    var duplicates = 0;
    var sources = {};
    raw.forEach(function (item) {
      var e = {
        source: item.source,
        raw_id: item.raw_id,
        name: clean(item.name),
        email: normaliseEmail(item.email),
        phone: normalisePhone(item.phone),
        interest: clean(item.interest),
        message: clean(item.message),
        received_at: item.received_at
      };
      sources[e.source] = (sources[e.source] || 0) + 1;
      var key = dedupeKey(e);
      if (seen[key]) {
        duplicates += 1;
        return;
      }
      var scored = scoreEnquiry(e);
      var agent = chooseAgent(e, leads.length);
      var schedule = followups(e.received_at);
      seen[key] = true;
      leads.push({
        lead_id: "lead_" + String(leads.length + 1).padStart(4, "0"),
        name: e.name || "Unknown",
        email: e.email,
        phone: e.phone,
        source: e.source,
        interest: e.interest,
        message: e.message,
        received_at: e.received_at,
        score: scored.score,
        priority: scored.priority,
        assigned_agent_name: agent.name,
        draft_reply: draftReply(e, agent.name),
        followup_day0: schedule.day0,
        followup_day2: schedule.day2,
        followup_day5: schedule.day5,
        overdue_alerts: schedule.overdue.join("|")
      });
    });
    leads.sort(function (a, b) {
      if (b.score !== a.score) return b.score - a.score;
      return a.received_at < b.received_at ? -1 : 1;
    });
    return { leads: leads, duplicates: duplicates, sources: sources, total: raw.length };
  }

  function escapeHtml(s) {
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function render(result) {
    var body = document.getElementById("leads-body");
    var stats = document.getElementById("stats");
    var status = document.getElementById("status");
    var csvBtn = document.getElementById("csv-btn");

    stats.hidden = false;
    stats.innerHTML =
      '<div class="stat"><strong>' + result.total + '</strong><span>Enquiries in</span></div>' +
      '<div class="stat"><strong>' + result.leads.length + '</strong><span>Leads kept</span></div>' +
      '<div class="stat"><strong>' + result.duplicates + '</strong><span>Duplicates skipped</span></div>' +
      '<div class="stat"><strong>' + result.leads.filter(function (l) { return l.overdue_alerts; }).length + '</strong><span>With overdue alerts</span></div>';

    body.innerHTML = result.leads.map(function (l) {
      return (
        "<tr>" +
        '<td><span class="badge ' + l.priority + '">' + l.priority + "</span></td>" +
        "<td>" + l.score + "</td>" +
        "<td>" + escapeHtml(l.name) + "<br><small>" + escapeHtml(l.email || l.phone || "—") + "</small></td>" +
        "<td>" + escapeHtml(l.source) + "</td>" +
        "<td>" + escapeHtml(l.interest || "—") + "</td>" +
        "<td>" + escapeHtml(l.assigned_agent_name) + "</td>" +
        '<td class="dates">D0 ' + l.followup_day0 + " · D2 " + l.followup_day2 + " · D5 " + l.followup_day5 + "</td>" +
        "<td>" + (l.overdue_alerts ? '<span class="alert">' + escapeHtml(l.overdue_alerts) + "</span>" : "—") + "</td>" +
        '<td class="draft" title="' + escapeHtml(l.draft_reply) + '">' + escapeHtml(l.draft_reply) + "</td>" +
        "</tr>"
      );
    }).join("");

    var cards = document.getElementById("leads-cards");
    if (cards) {
      cards.innerHTML = result.leads.map(function (l) {
        return '<article class="lead-card">' +
          '<div class="lead-card-top">' +
          "<h3>" + escapeHtml(l.name) + "</h3>" +
          '<span class="badge ' + l.priority + '">' + l.priority + " · " + l.score + "</span>" +
          "</div>" +
          "<dl>" +
          "<div><dt>Contact</dt><dd>" + escapeHtml(l.email || l.phone || "—") + "</dd></div>" +
          "<div><dt>Source</dt><dd>" + escapeHtml(l.source) + "</dd></div>" +
          "<div><dt>Interest</dt><dd>" + escapeHtml(l.interest || "—") + "</dd></div>" +
          "<div><dt>Agent</dt><dd>" + escapeHtml(l.assigned_agent_name) + "</dd></div>" +
          "<div><dt>Follow-ups</dt><dd class='dates'>D0 " + l.followup_day0 + "<br>D2 " + l.followup_day2 + "<br>D5 " + l.followup_day5 + "</dd></div>" +
          "<div><dt>Overdue</dt><dd>" + (l.overdue_alerts ? '<span class="alert">' + escapeHtml(l.overdue_alerts) + "</span>" : "—") + "</dd></div>" +
          "<div><dt>Draft reply</dt><dd>" + escapeHtml(l.draft_reply) + "</dd></div>" +
          "</dl></article>";
      }).join("");
    }

    status.textContent =
      "Pipeline complete for fictional Palm Grove Properties (as-of 2026-03-15). Nothing was emailed or messaged.";
    csvBtn.disabled = false;
    lastLeads = result.leads;
  }

  function toCsv(rows) {
    if (!rows.length) return "";
    var keys = Object.keys(rows[0]);
    function cell(v) {
      var s = String(v == null ? "" : v);
      if (/[",\n]/.test(s)) return '"' + s.replace(/"/g, '""') + '"';
      return s;
    }
    return [keys.join(",")].concat(rows.map(function (r) {
      return keys.map(function (k) { return cell(r[k]); }).join(",");
    })).join("\n");
  }

  document.getElementById("run-btn").addEventListener("click", function () {
    render(process(SAMPLE));
  });

  document.getElementById("csv-btn").addEventListener("click", function () {
    if (!lastLeads.length) return;
    var blob = new Blob([toCsv(lastLeads)], { type: "text/csv;charset=utf-8" });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = "palm-grove-leads-demo.csv";
    a.click();
    URL.revokeObjectURL(url);
  });
})();
