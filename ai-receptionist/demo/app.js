/* Riverside Plumbing & Heating — offline AI receptionist demo. Fictional sample data. */
(function () {
  "use strict";

  var BUSINESS = {
    name: "Riverside Plumbing & Heating",
    ai_disclosure:
      "Just so you know, I am an AI receptionist for Riverside Plumbing & Heating. I can take job details and book a visit, or put you through to a person.",
    recording_notice: "Calls may be recorded for training and safety. Say stop recording if you do not consent.",
    postcodes: ["M1", "M2", "M3", "M4", "M14", "M15", "M16", "M20", "M21", "M32", "SK1", "SK2", "SK4", "WA14", "WA15"],
    suburbs: ["Parramatta", "Ryde", "Epping", "Hornby", "Strathfield"],
    emergency: ["emergency", "flood", "flooding", "burst", "gas leak", "gas smell", "no heating", "sewage"],
    handover: ["human", "person", "manager", "real person", "speak to someone", "talk to someone", "operator"],
    booking_link: "https://example.com/book/riverside-plumbing",
    textback:
      "Sorry we missed your call to Riverside Plumbing & Heating. Reply to this message with your job details, or book a visit here: https://example.com/book/riverside-plumbing"
  };

  function buildSlots() {
    var base = new Date(Date.UTC(2026, 3, 8, 9, 0, 0));
    var hours = [9, 11, 14];
    var out = [];
    for (var d = 0; d < 4; d++) {
      for (var h = 0; h < hours.length; h++) {
        var start = new Date(base.getTime());
        start.setUTCDate(base.getUTCDate() + d);
        start.setUTCHours(hours[h], 0, 0, 0);
        if (start.getUTCDay() === 0) continue;
        var id = "slot_" +
          start.getUTCFullYear() + "_" +
          String(start.getUTCMonth() + 1).padStart(2, "0") + "_" +
          String(start.getUTCDate()).padStart(2, "0") + "_" +
          String(start.getUTCHours()).padStart(2, "0");
        out.push({
          id: id,
          start: start,
          label: start.toLocaleString("en-GB", {
            weekday: "short", day: "2-digit", month: "short",
            hour: "2-digit", minute: "2-digit", timeZone: "UTC"
          }),
          booked: false,
          bookingName: null
        });
      }
    }
    return out;
  }

  var state = {
    step: "job_type",
    slots: {
      job_type: null, name: null, phone: null, postcode: null, suburb: null,
      in_service_area: null, job_description: null, urgency: null, slot_id: null
    },
    offered: [],
    calendar: buildSlots(),
    speak: false,
    awaitingCorrection: false,
    recentTextback: {}
  };

  var els = {
    transcript: document.getElementById("transcript"),
    input: document.getElementById("user-input"),
    send: document.getElementById("send-btn"),
    mic: document.getElementById("mic-btn"),
    hint: document.getElementById("speech-hint"),
    slots: document.getElementById("slots-panel"),
    calendar: document.getElementById("calendar-panel"),
    status: document.getElementById("call-status"),
    mute: document.getElementById("mute-voice"),
    missedBtn: document.getElementById("missed-btn"),
    missedPanel: document.getElementById("missed-panel")
  };

  function includesAny(text, list) {
    var lower = text.toLowerCase();
    for (var i = 0; i < list.length; i++) {
      if (lower.indexOf(list[i]) !== -1) return true;
    }
    return false;
  }

  function extractPhone(text) {
    var digits = String(text || "").replace(/[^\d+]/g, "");
    var only = digits.replace(/\D/g, "");
    if (only.length < 8) return null;
    if (digits.indexOf("+") === 0) return digits;
    if (only.charAt(0) === "0") return "+44" + only.slice(1);
    return only;
  }

  function extractPostcode(text) {
    var m = String(text || "").toUpperCase().match(/\b([A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}|[A-Z]{1,2}\d[A-Z\d]?)\b/);
    return m ? m[1].replace(/\s+/g, "") : null;
  }

  function extractName(text) {
    var cleaned = String(text || "").trim()
      .replace(/^(my name is|i am|i'm|this is|it's|its)\s+/i, "")
      .replace(/[.,!]+$/g, "");
    if (cleaned.length < 2) return null;
    if (extractPhone(cleaned) && cleaned.replace(/\d/g, "").trim().length < 2) return null;
    return cleaned.split(/\s+/).slice(0, 4).map(function (w) {
      return w.charAt(0).toUpperCase() + w.slice(1).toLowerCase();
    }).join(" ");
  }

  function inArea(postcode, suburb) {
    if (postcode) {
      var district = postcode.toUpperCase();
      for (var i = 0; i < BUSINESS.postcodes.length; i++) {
        if (district.indexOf(BUSINESS.postcodes[i]) === 0) return true;
      }
    }
    if (suburb) {
      for (var j = 0; j < BUSINESS.suburbs.length; j++) {
        if (suburb.toLowerCase().indexOf(BUSINESS.suburbs[j].toLowerCase()) !== -1) return true;
      }
    }
    return false;
  }

  function openSlots(limit) {
    var out = [];
    for (var i = 0; i < state.calendar.length; i++) {
      if (!state.calendar[i].booked) out.push(state.calendar[i]);
      if (out.length >= (limit || 3)) break;
    }
    return out;
  }

  function addBubble(role, text) {
    var div = document.createElement("div");
    div.className = "bubble " + role;
    var who = document.createElement("span");
    who.className = "who";
    who.textContent = role === "assistant" ? "Receptionist" : "You";
    div.appendChild(who);
    div.appendChild(document.createTextNode(text));
    els.transcript.appendChild(div);
    els.transcript.scrollTop = els.transcript.scrollHeight;
    if (role === "assistant" && state.speak && "speechSynthesis" in window) {
      try {
        window.speechSynthesis.cancel();
        var utter = new SpeechSynthesisUtterance(text);
        utter.lang = "en-GB";
        utter.rate = 1.02;
        window.speechSynthesis.speak(utter);
      } catch (e) { /* ignore */ }
    }
  }

  function renderSlots(flashKey) {
    var order = [
      ["job_type", "Job type"],
      ["name", "Name"],
      ["phone", "Phone"],
      ["postcode", "Postcode"],
      ["suburb", "Suburb"],
      ["in_service_area", "In area"],
      ["job_description", "Job"],
      ["urgency", "Urgency"],
      ["slot_id", "Slot"]
    ];
    els.slots.innerHTML = "";
    order.forEach(function (pair) {
      var row = document.createElement("div");
      var dt = document.createElement("dt");
      dt.textContent = pair[1];
      var dd = document.createElement("dd");
      var val = state.slots[pair[0]];
      if (val === null || val === undefined || val === "") {
        dd.textContent = "—";
        dd.className = "empty";
      } else {
        dd.textContent = String(val);
        if (flashKey === pair[0]) dd.className = "flash";
      }
      row.appendChild(dt);
      row.appendChild(dd);
      els.slots.appendChild(row);
    });
  }

  function renderCalendar() {
    els.calendar.innerHTML = "";
    state.calendar.slice(0, 8).forEach(function (slot) {
      var li = document.createElement("li");
      if (slot.booked) li.className = "booked";
      var left = document.createElement("span");
      left.textContent = slot.label;
      var tag = document.createElement("span");
      tag.className = "tag";
      tag.textContent = slot.booked ? ("Booked · " + (slot.bookingName || "yes")) : "Open";
      li.appendChild(left);
      li.appendChild(tag);
      els.calendar.appendChild(li);
    });
  }

  function say(text, intent) {
    addBubble("assistant", text);
    els.status.textContent = intent || state.step;
    renderSlots();
    renderCalendar();
    return { text: text, intent: intent || state.step };
  }

  function offerSlots() {
    var slots = openSlots(3);
    state.offered = slots;
    if (!slots.length) {
      state.step = "done";
      return say("I do not have an open visit slot right now. I will ask the owner to call you back.", "no_slots");
    }
    var listing = slots.map(function (s) { return s.id + " (" + s.label + ")"; }).join("; ");
    state.step = "offer_slots";
    return say("I can offer: " + listing + ". Which slot would you like?", "offer_slots");
  }

  function handle(text) {
    var raw = String(text || "").trim();
    if (!raw) return;
    addBubble("user", raw);
    var lower = raw.toLowerCase();

    if (includesAny(lower, BUSINESS.handover)) {
      state.step = "done";
      return say("I am connecting you with a person from our team now. Someone will follow up shortly.", "handoff");
    }

    if (/actually|sorry|i meant|correction|change (that|it|my)/i.test(raw) || state.awaitingCorrection) {
      var phoneFix = extractPhone(raw);
      if (phoneFix) {
        state.slots.phone = phoneFix;
        state.awaitingCorrection = false;
        renderSlots("phone");
        return say("Updated your number to " + phoneFix + ". Shall we continue?", "corrected_phone");
      }
      var pcFix = extractPostcode(raw);
      if (pcFix) {
        state.awaitingCorrection = false;
        state.step = "location";
        return handleLocation(pcFix);
      }
      if (/name/i.test(raw) || extractName(raw)) {
        var n = extractName(raw.replace(/actually|sorry|i meant|correction/ig, " "));
        if (n) {
          state.slots.name = n;
          state.awaitingCorrection = false;
          renderSlots("name");
          return say("Got it — I will use " + n + ". Continuing.", "corrected_name");
        }
      }
      if (/actually|correction|sorry/i.test(raw)) {
        state.awaitingCorrection = true;
        return say("No problem — what should I correct: name, phone, or postcode?", "await_correction");
      }
    }

    if (state.step === "job_type") return handleJobType(lower);
    if (state.step === "name") return handleName(raw);
    if (state.step === "phone") return handlePhone(raw);
    if (state.step === "location") return handleLocation(raw);
    if (state.step === "description") return handleDescription(raw);
    if (state.step === "urgency") return handleUrgency(lower);
    if (state.step === "offer_slots") return handleSlotChoice(raw, lower);
    if (state.step === "confirm") return handleConfirm(lower);
    return say("Are you calling about an emergency, or a routine job?", "job_type");
  }

  function handleJobType(lower) {
    if (includesAny(lower, BUSINESS.emergency) || lower.indexOf("emergency") !== -1) {
      state.slots.job_type = "emergency";
      state.slots.urgency = "emergency";
      state.step = "name";
      renderSlots("job_type");
      return say("Understood — that sounds urgent. If you smell gas, leave and call 0800 111 999. What is your name?", "emergency");
    }
    if (/routine|normal|booking|quote|visit|job|boiler|tap|leak/.test(lower)) {
      state.slots.job_type = "routine";
      state.step = "name";
      renderSlots("job_type");
      return say("Happy to help. What is your name?", "routine");
    }
    return say("Sorry — is this an emergency, or a routine job?", "clarify_job_type");
  }

  function handleName(text) {
    var name = extractName(text);
    if (!name) return say("Sorry, I did not catch your name. Please say it again.", "name");
    state.slots.name = name;
    state.step = "phone";
    renderSlots("name");
    return say("Thanks, " + name + ". What is the best callback number?", "got_name");
  }

  function handlePhone(text) {
    var phone = extractPhone(text);
    if (!phone) return say("I need a phone number with at least eight digits.", "phone");
    state.slots.phone = phone;
    state.step = "location";
    renderSlots("phone");
    return say("Got it. What is your postcode (or suburb)?", "got_phone");
  }

  function handleLocation(text) {
    var postcode = extractPostcode(text);
    var suburb = null;
    if (postcode) {
      state.slots.postcode = postcode.length > 3
        ? postcode.slice(0, -3) + " " + postcode.slice(-3)
        : postcode;
    } else {
      suburb = String(text || "").trim();
      state.slots.suburb = suburb;
    }
    var ok = inArea(state.slots.postcode, state.slots.suburb);
    state.slots.in_service_area = ok;
    renderSlots(postcode ? "postcode" : "suburb");
    if (!ok) {
      state.step = "done";
      return say("Thanks — that looks outside our usual service area. I will leave your details for the owner.", "out_of_area");
    }
    state.step = "description";
    var where = state.slots.postcode || state.slots.suburb;
    return say("Great, we cover " + where + ". Briefly, what is the job?", "in_area");
  }

  function handleDescription(text) {
    if (String(text || "").trim().length < 5) {
      return say("Please describe the problem in a short sentence.", "description");
    }
    state.slots.job_description = String(text).trim();
    renderSlots("job_description");
    if (state.slots.job_type === "emergency") {
      state.step = "done";
      return say("I am escalating this emergency to a person on the team now. Stay safe.", "handoff");
    }
    state.step = "urgency";
    return say("How urgent is this — today, this week, or flexible?", "got_description");
  }

  function handleUrgency(lower) {
    if (/today|asap|urgent|emergency/.test(lower)) state.slots.urgency = "today";
    else if (/flex|whenever|no rush|anytime/.test(lower)) state.slots.urgency = "flexible";
    else state.slots.urgency = "this_week";
    renderSlots("urgency");
    return offerSlots();
  }

  function handleSlotChoice(text, lower) {
    var slotId = null;
    var m = String(text).toLowerCase().match(/\bslot_[a-z0-9_]+\b/);
    if (m) slotId = m[0];
    else if (lower.indexOf("first") !== -1 && state.offered[0]) slotId = state.offered[0].id;
    else if (lower.indexOf("second") !== -1 && state.offered[1]) slotId = state.offered[1].id;
    else if (lower.indexOf("third") !== -1 && state.offered[2]) slotId = state.offered[2].id;
    if (!slotId) return say("Please choose a slot by id, or say first/second/third.", "clarify_slot");
    state.slots.slot_id = slotId;
    state.step = "confirm";
    renderSlots("slot_id");
    var label = slotId;
    state.offered.forEach(function (s) { if (s.id === slotId) label = s.label; });
    return say("Confirm booking " + label + " for " + state.slots.name + "? Say yes or no.", "confirm_prompt");
  }

  function handleConfirm(lower) {
    if (/no|cancel|stop|wait/.test(lower)) {
      state.slots.slot_id = null;
      return offerSlots();
    }
    if (!/yes|yeah|yep|confirm|ok|please/.test(lower)) {
      return say("Please say yes to confirm, or no to pick another slot.", "confirm");
    }
    var slot = null;
    for (var i = 0; i < state.calendar.length; i++) {
      if (state.calendar[i].id === state.slots.slot_id) { slot = state.calendar[i]; break; }
    }
    if (!slot || slot.booked) {
      say("That slot is no longer free. Let me offer others.", "booking_conflict");
      return offerSlots();
    }
    slot.booked = true;
    slot.bookingName = state.slots.name;
    state.step = "done";
    renderCalendar();
    return say(
      "Booked. " + state.slots.name + ", we will visit at " + slot.label +
      ". I have sent a summary to the owner.",
      "booked"
    );
  }

  function startCall() {
    els.transcript.innerHTML = "";
    var text = "Hello, thanks for calling " + BUSINESS.name + ". " +
      BUSINESS.ai_disclosure + " " + BUSINESS.recording_notice +
      " Are you calling about an emergency, or a routine job?";
    state.step = "job_type";
    say(text, "greeting");
  }

  function simulateMissed() {
    var phone = state.slots.phone || "+447700900555";
    var now = Date.now();
    var key = phone.replace(/\D/g, "");
    var last = state.recentTextback[key];
    var payload;
    if (last && now - last < 120 * 60 * 1000) {
      payload = {
        decision: "deduped",
        owner_notification: "Missed call from " + phone + " skipped — already texted within 2 hours.",
        message: null
      };
    } else {
      state.recentTextback[key] = now;
      payload = {
        decision: "sent",
        message: { channel: "sms", dry_run: true, to: phone, body: BUSINESS.textback },
        owner_notification: "Missed call from " + phone + ". Text-back dry-run sent via sms."
      };
    }
    els.missedPanel.hidden = false;
    els.missedPanel.textContent =
      "Decision: " + payload.decision + "\n\n" +
      (payload.message ? ("SMS to " + payload.message.to + ":\n" + payload.message.body + "\n\n") : "") +
      "Owner notice:\n" + payload.owner_notification;
  }

  // Speech recognition (where supported)
  var Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  var recognition = null;
  if (Recognition) {
    recognition = new Recognition();
    recognition.lang = "en-GB";
    recognition.interimResults = false;
    recognition.continuous = false;
    recognition.onresult = function (event) {
      var said = event.results[0][0].transcript;
      els.input.value = said;
      handle(said);
      els.input.value = "";
    };
    recognition.onerror = function () {
      els.hint.textContent = "Speech recognition failed — type instead.";
      els.mic.classList.remove("listening");
    };
    recognition.onend = function () { els.mic.classList.remove("listening"); };
    els.hint.textContent = "Mic available — tap to speak, or type.";
  } else {
    els.hint.textContent = "Speech recognition not supported here — type your replies.";
    els.mic.disabled = true;
  }

  els.send.addEventListener("click", function () {
    var value = els.input.value;
    els.input.value = "";
    handle(value);
  });
  els.input.addEventListener("keydown", function (e) {
    if (e.key === "Enter") {
      e.preventDefault();
      els.send.click();
    }
  });
  els.mic.addEventListener("click", function () {
    if (!recognition) return;
    try {
      els.mic.classList.add("listening");
      recognition.start();
    } catch (e) {
      els.hint.textContent = "Could not start the microphone — type instead.";
      els.mic.classList.remove("listening");
    }
  });
  els.mute.addEventListener("click", function () {
    state.speak = !state.speak;
    els.mute.setAttribute("aria-pressed", state.speak ? "true" : "false");
    els.mute.textContent = state.speak ? "Voice on" : "Voice";
    if (!state.speak && "speechSynthesis" in window) window.speechSynthesis.cancel();
  });
  els.missedBtn.addEventListener("click", simulateMissed);

  renderSlots();
  renderCalendar();
  startCall();
})();
