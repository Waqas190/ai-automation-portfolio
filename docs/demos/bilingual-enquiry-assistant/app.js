/* Sand & Sea Car Hire — offline bilingual enquiry demo. Fictional sample data. */
(function () {
  "use strict";

  var KB = {
    business: { name: "Sand & Sea Car Hire" },
    entries: [
      {
        id: "hours", category: "hours",
        keywords: ["hours", "open", "time", "ساعات", "مواعيد"],
        answer_en: "We are open Saturday to Thursday, 08:00–20:00, and Friday 10:00–18:00 (Dubai time). Airport desk staff can meet evening flights by prior arrangement.",
        answer_ar: "نعمل من السبت إلى الخميس من 08:00 إلى 20:00، ويوم الجمعة من 10:00 إلى 18:00 (بتوقيت دبي). يمكن لموظف المطار استقبال الرحلات المسائية بترتيب مسبق."
      },
      {
        id: "prices_economy", category: "prices",
        keywords: ["economy", "price", "cheap", "daily", "اقتصادي", "سعر", "اسعار", "أسعار"],
        answer_en: "Economy cars start from AED 120 per day, including basic insurance and unlimited mileage within the UAE. Weekend rates may differ — ask for today’s quote.",
        answer_ar: "تبدأ السيارات الاقتصادية من 120 درهماً لليوم، وتشمل التأمين الأساسي وكيلاً غير محدود داخل الإمارات. قد تختلف أسعار نهاية الأسبوع — اطلب عرض اليوم."
      },
      {
        id: "prices_suv", category: "prices",
        keywords: ["suv", "4x4", "family", "price", "رباعي", "رباعية", "سعر"],
        answer_en: "SUV hire starts from AED 280 per day. Child seats are AED 25 per day if reserved in advance.",
        answer_ar: "يبدأ تأجير السيارة الرباعية من 280 درهماً لليوم. مقعد الأطفال بـ 25 درهماً لليوم عند الحجز مسبقاً."
      },
      {
        id: "documents", category: "documents",
        keywords: ["documents", "document", "licence", "license", "passport", "visa", "وثائق", "رخصة", "جواز"],
        answer_en: "Please bring a valid driving licence, passport, and a credit card in the main driver’s name. Visitors also need an entry stamp or residence visa page. Drivers must be 21+ (25+ for SUV).",
        answer_ar: "يرجى إحضار رخصة قيادة سارية، جواز السفر، وبطاقة ائتمان باسم السائق الرئيسي. يحتاج الزوار أيضاً ختم الدخول أو صفحة الإقامة. الحد الأدنى للعمر 21 سنة (25 للسيارة الرباعية)."
      },
      {
        id: "airport", category: "airport",
        keywords: ["airport", "dxb", "pickup", "terminal", "مطار", "استقبال"],
        answer_en: "Yes. DXB Terminals 1 and 3 meet-and-greet is free for bookings of 3+ days. Share your flight number at least 6 hours before landing.",
        answer_ar: "نعم. الاستقبال في مطار دبي مبنى 1 و3 مجاني للحجوزات من 3 أيام فأكثر. أرسل رقم الرحلة قبل الهبوط بـ 6 ساعات على الأقل."
      },
      {
        id: "deposit", category: "deposit",
        keywords: ["deposit", "security", "hold", "تأمين", "عربون"],
        answer_en: "A refundable hold of AED 1,000–2,000 is placed on the credit card depending on the car group. It is released after the car is returned undamaged (bank timing may take a few days).",
        answer_ar: "يتم حجز مبلغ تأمين مسترد بين 1,000 و2,000 درهم على بطاقة الائتمان حسب فئة السيارة، ويُرفع بعد إعادة السيارة دون أضرار (قد يستغرق البنك بضعة أيام)."
      },
      {
        id: "booking", category: "booking",
        keywords: ["book", "booking", "reserve", "reservation", "حجز", "احجز"],
        answer_en: "Tell me the dates, car group (economy or SUV), and pickup location (office, hotel, or DXB). I will draft a booking summary for a team member to confirm. This demo does not take payment.",
        answer_ar: "أخبرني بالتواريخ وفئة السيارة (اقتصادية أو رباعية) ومكان الاستلام (المكتب أو الفندق أو المطار). سأعد ملخص حجز ليقوم موظف بتأكيده. هذا العرض التجريبي لا يستلم دفعات."
      },
      {
        id: "cancellation", category: "cancellation",
        keywords: ["cancel", "cancellation", "refund", "الغاء", "إلغاء", "استرجاع"],
        answer_en: "Free cancellation up to 24 hours before pickup. Later cancellations may keep one day’s rate. No-shows are charged one day.",
        answer_ar: "إلغاء مجاني حتى 24 ساعة قبل الاستلام. الإلغاء المتأخر قد يخصم أجرة يوم واحد. عدم الحضور يُحسب يومًا واحدًا."
      },
      {
        id: "delivery", category: "delivery",
        keywords: ["delivery", "hotel", "deliver", "drop", "marina", "توصيل", "فندق", "مارينا"],
        answer_en: "Yes — hotel delivery in Dubai Marina, JBR, and Downtown is AED 40 each way when booked before 16:00 for same-day drop-off.",
        answer_ar: "نعم — توصيل الفنادق في دبي مارينا وجي بي آر وداون تاون بـ 40 درهماً لكل اتجاه عند الحجز قبل الساعة 16:00 للتوصيل في نفس اليوم."
      },
      {
        id: "payment", category: "payment",
        keywords: ["payment", "card", "cash", "pay", "دفع", "بطاقة", "نقدا"],
        answer_en: "We accept major credit cards for the rental and deposit. Cash can cover extras only; the security hold still needs a credit card.",
        answer_ar: "نقبل بطاقات الائتمان الرئيسية للأجرة والتأمين. يمكن دفع الإضافات نقداً فقط، بينما يتطلب مبلغ التأمين بطاقة ائتمان."
      }
    ]
  };

  var SYNONYMS = {
    price: ["price", "prices", "cost", "rate", "rates", "fee", "aed", "سعر", "اسعار", "أسعار", "تكلفة"],
    booking: ["book", "booking", "reserve", "reservation", "حجز", "احجز"],
    documents: ["document", "documents", "licence", "license", "passport", "visa", "وثائق", "رخصة", "جواز"],
    hours: ["hour", "hours", "open", "opening", "time", "ساعات", "مواعيد", "وقت"],
    airport: ["airport", "dxb", "terminal", "مطار"],
    deposit: ["deposit", "security", "تأمين", "عربون"],
    cancel: ["cancel", "cancellation", "refund", "الغاء", "إلغاء", "استرجاع"],
    suv: ["suv", "four", "4x4", "رباعي", "رباعية"],
    economy: ["economy", "cheap", "small", "اقتصادي", "اقتصادية", "رخيص"],
    delivery: ["delivery", "deliver", "drop", "hotel", "marina", "توصيل", "فندق", "مارينا"]
  };

  function detectLanguage(text) {
    var arabic = (text.match(/[\u0600-\u06FF]/g) || []).length;
    var latin = (text.match(/[A-Za-z]/g) || []).length;
    return arabic > latin ? "ar" : "en";
  }

  var STOPWORDS = {
    a:1, an:1, the:1, is:1, are:1, am:1, was:1, were:1, be:1, to:1, of:1, and:1, or:1,
    in:1, on:1, for:1, with:1, do:1, does:1, did:1, what:1, which:1, how:1, when:1,
    where:1, who:1, can:1, i:1, you:1, we:1, my:1, your:1, me:1, please:1,
    "عن":1, "في":1, "من":1, "على":1, "هل":1, "ما":1, "هذا":1, "هذه":1
  };

  function tokenize(text) {
    return (String(text || "").toLowerCase().match(/[a-z0-9\u0600-\u06FF]+/g) || [])
      .map(function (t) { return (t.indexOf("ال") === 0 && t.length > 3) ? t.slice(2) : t; })
      .filter(function (t) { return !STOPWORDS[t] && t.length > 1; });
  }

  function expand(tokens) {
    var set = {};
    tokens.forEach(function (t) { set[t] = true; });
    tokens.forEach(function (t) {
      Object.keys(SYNONYMS).forEach(function (key) {
        if (SYNONYMS[key].indexOf(t) !== -1) {
          SYNONYMS[key].forEach(function (s) { set[s] = true; });
        }
      });
    });
    return set;
  }

  function scoreEntry(querySet, entry) {
    var blob = [entry.category].concat(entry.keywords || []).concat([entry.answer_en, entry.answer_ar]).join(" ");
    var entrySet = expand(tokenize(blob));
    var overlap = 0;
    var keywordBonus = 0;
    var keywordSet = expand(tokenize((entry.keywords || []).join(" ")));
    Object.keys(querySet).forEach(function (t) {
      if (entrySet[t]) {
        overlap += 1;
        if (keywordSet[t]) keywordBonus += 0.15;
      }
    });
    if (!overlap) return 0;
    return overlap / Math.max(Object.keys(querySet).length, 1) + keywordBonus;
  }

  function retrieve(query) {
    var qset = expand(tokenize(query));
    return KB.entries.map(function (entry) {
      return { entry: entry, score: scoreEntry(qset, entry) };
    }).filter(function (x) { return x.score > 0; })
      .sort(function (a, b) { return b.score - a.score; });
  }

  function answer(query) {
    var text = String(query || "").trim();
    var lang = detectLanguage(text);
    if (!text) {
      return {
        language: lang,
        intent: "empty",
        answer: lang === "ar" ? "يرجى كتابة سؤال." : "Please type a question about prices, booking, or documents.",
        matched_id: null,
        confidence: 0
      };
    }
    var lower = text.toLowerCase();
    if (/human|agent|person|manager|staff|موظف|بشري|خدمة العملاء/.test(lower) || /موظف|بشري/.test(text)) {
      return {
        language: lang,
        intent: "handoff",
        answer: lang === "ar"
          ? "حسناً — سأحوّل طلبك إلى موظف من فريق ساند آند سي. يرجى ترك اسمك ورقم هاتفك."
          : "Of course — I will flag this for a Sand & Sea team member. Please leave your name and mobile number.",
        matched_id: null,
        confidence: 1
      };
    }
    var hits = retrieve(text);
    if (!hits.length || hits[0].score < 0.35) {
      return {
        language: lang,
        intent: "unknown",
        answer: lang === "ar"
          ? "عذراً، لا أملك إجابة مؤكدة في قاعدة المعرفة. يمكنني المساعدة بخصوص الأسعار، الحجز، الوثائق، المطار، أو الإلغاء."
          : "Sorry — I do not have a confident answer in the Sand & Sea knowledge base. I can help with prices, booking, documents, airport pickup, or cancellation.",
        matched_id: null,
        confidence: 0
      };
    }
    var best = hits[0].entry;
    return {
      language: lang,
      intent: best.category,
      answer: lang === "ar" ? best.answer_ar : best.answer_en,
      matched_id: best.id,
      confidence: Math.min(1, hits[0].score)
    };
  }

  var transcript = document.getElementById("transcript");
  var meta = document.getElementById("meta");
  var form = document.getElementById("ask-form");
  var input = document.getElementById("question");

  function addBubble(role, text, rtl) {
    var div = document.createElement("div");
    div.className = "bubble " + role + (rtl ? " rtl" : "");
    div.textContent = text;
    transcript.appendChild(div);
    transcript.scrollTop = transcript.scrollHeight;
  }

  function ask(text) {
    var lang = detectLanguage(text);
    addBubble("user", text, lang === "ar");
    var reply = answer(text);
    addBubble("bot", reply.answer, reply.language === "ar");
    meta.textContent = reply.matched_id
      ? ("Matched “" + reply.matched_id + "” · confidence " + reply.confidence.toFixed(2) + " · offline retrieval · LLM off")
      : ("Intent: " + reply.intent + " · offline retrieval · LLM off");
  }

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    var text = input.value.trim();
    if (!text) return;
    input.value = "";
    ask(text);
  });

  document.querySelectorAll(".chips button").forEach(function (btn) {
    btn.addEventListener("click", function () {
      ask(btn.getAttribute("data-q"));
    });
  });

  addBubble(
    "bot",
    "Welcome to the Sand & Sea Car Hire demo desk. Ask in English or Arabic — sample knowledge only, nothing is booked or charged.",
    false
  );
})();
