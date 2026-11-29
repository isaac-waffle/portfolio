/* Browser tests for site/assets/js/jobradar/core.js and pdf.js. Open core.test.html from a server at the repo root. */
(function () {
  "use strict";
  var results = [];
  function test(name, fn) {
    try { fn(); results.push({ name: name, ok: true }); }
    catch (e) { results.push({ name: name, ok: false, msg: e && e.message }); }
  }
  function eq(a, b, msg) {
    var A = JSON.stringify(a), B = JSON.stringify(b);
    if (A !== B) throw new Error((msg || "") + " expected " + B + " got " + A);
  }
  function ok(v, msg) { if (!v) throw new Error(msg || "expected truthy"); }

  function run(lexData) {
    var JR = window.JR, lex = JR.compileLexicon(lexData);
    var job = { id: "j1", company: "Acme", title: "Senior Data Analyst", family: "Analytics", level: "Senior",
      skills: ["Python", "SQL", "dbt", "Tableau"], salary: { monthly_min: 4500, period: "month" },
      sponsor: { status: "yes", name: "Acme B.V." }, dutch_required: false, city: "Amsterdam", posted: "2026-11-20", text: "" };
    var TH = { over30: 5942, under30: 4357, reduced: 3122 };

    test("extractSkills mirrors the Python lexicon", function () {
      var got = JR.extractSkills("Python, SQL (Postgres), Power BI and R. Our R&D team.", lex);
      ["Python", "SQL", "Power BI", "R"].forEach(function (s) { ok(got.indexOf(s) >= 0, s); });
      ok(JR.extractSkills("R&D only", lex).indexOf("R") < 0, "R&D is not R");
      ok(JR.extractSkills("JavaScript", lex).indexOf("Java") < 0, "JavaScript is not Java");
    });

    test("cvSkills adds skills implied by tools the CV names", function () {
      var got = JR.cvSkills("Built churn models with scikit-learn and dbt.", lex);
      ["scikit-learn", "Machine learning", "Python", "dbt", "ETL", "SQL"].forEach(function (s) { ok(got.indexOf(s) >= 0, s); });
      eq(JR.cvSkills("", lex), []);
    });

    test("letterTemplate words the team naturally", function () {
      var t = JR.letterTemplate(Object.assign({}, job, { family: "Science" }), ["Python"], "under30");
      ok(t.indexOf("data science team") >= 0, t);
    });

    test("fit scores matched over required skills", function () {
      var f = JR.fit(job, ["Python", "SQL", "Excel"]);
      eq(f.score, 50); eq(f.matched, ["Python", "SQL"]); eq(f.missing, ["dbt", "Tableau"]);
    });

    test("fit without a CV or job skills is null", function () {
      eq(JR.fit(job, []).score, null);
      eq(JR.fit(Object.assign({}, job, { skills: [] }), ["Python"]).score, null);
    });

    test("fit does not mutate the job", function () {
      var before = JSON.stringify(job); JR.fit(job, ["Python"]); eq(JSON.stringify(job), before);
    });

    test("salary verdict per visa route", function () {
      eq(JR.salaryVerdict(job, "reduced", TH).status, "ok");
      eq(JR.salaryVerdict(job, "over30", TH).status, "low");
      eq(JR.salaryVerdict(job, "eu", TH).status, "na");
      eq(JR.salaryVerdict(Object.assign({}, job, { salary: null }), "under30", TH).status, "unknown");
    });

    test("filterJobs applies every filter", function () {
      var jobs = [job,
        Object.assign({}, job, { id: "j2", family: "Science", title: "Data Scientist" }),
        Object.assign({}, job, { id: "j3", dutch_required: true }),
        Object.assign({}, job, { id: "j4", sponsor: { status: "no" } })];
      eq(JR.filterJobs(jobs, { family: "Science" }).map(function (j) { return j.id; }), ["j2"]);
      eq(JR.filterJobs(jobs, { hideDutch: true, sponsorOnly: true }).map(function (j) { return j.id; }), ["j1", "j2"]);
      eq(JR.filterJobs(jobs, { q: "scientist" }).map(function (j) { return j.id; }), ["j2"]);
      eq(JR.filterJobs(jobs, { q: "acme" }).length, 4);
    });

    test("hideLow filter drops jobs paying below the route threshold", function () {
      var low = Object.assign({}, job, { id: "low", salary: { monthly_min: 3000, period: "month" } });
      eq(JR.filterJobs([job, low], { hideLow: true, route: "under30", thresholds: TH }).map(function (j) { return j.id; }), ["j1"]);
    });

    test("safeUrl only allows https links", function () {
      eq(JR.safeUrl("javascript:alert(1)"), ""); eq(JR.safeUrl(" https://x.nl/a "), "https://x.nl/a"); eq(JR.safeUrl("http://x"), "");
    });

    test("sortJobs by fit puts unscored last and keeps input intact", function () {
      var a = Object.assign({}, job, { id: "a", skills: ["Python"] });
      var b = Object.assign({}, job, { id: "b", skills: ["Go"] });
      var c = Object.assign({}, job, { id: "c", skills: [] });
      var input = [c, b, a];
      eq(JR.sortJobs(input, "fit", ["Python"]).map(function (j) { return j.id; }), ["a", "b", "c"]);
      eq(input.map(function (j) { return j.id; }), ["c", "b", "a"]);
    });

    test("wordCount", function () { eq(JR.wordCount("  one two\nthree  "), 3); eq(JR.wordCount(""), 0); });

    test("letterChecks flag length, company, placeholders and generic openings", function () {
      var bad = JR.letterChecks("Dear Sir or Madam, I want a job. [Your name]", job, ["Python"]);
      var byId = {}; bad.forEach(function (c) { byId[c.id] = c.ok; });
      eq(byId.length, false); eq(byId.company, false); eq(byId.placeholders, false); eq(byId.opening, false);
      var words = new Array(281).join("word ");
      var good = "Dear Acme hiring team,\n\nI am applying for the Senior Data Analyst role. I use Python and SQL daily. " + words + "\n\nPara three.\n\nKind regards,\nAlex";
      var g = {}; JR.letterChecks(good, job, ["Python", "SQL"]).forEach(function (c) { g[c.id] = c.ok; });
      eq(g.length, true); eq(g.company, true); eq(g.role, true); eq(g.skills, true); eq(g.placeholders, true); eq(g.opening, true);
    });

    test("cvChecks find contact details, sections, numbers and keyword gaps", function () {
      var cv = "Alex Doe\nalex@example.com\nlinkedin.com/in/alex\n\nExperience\n- Cut report time by 40% using Python and SQL\n\nEducation\nMSc\n\nSkills\nPython, SQL";
      var r = JR.cvChecks(cv, job, lex), m = {};
      r.checks.forEach(function (c) { m[c.id] = c.ok; });
      eq(m.email, true); eq(m.links, true); eq(m.sections, true); eq(m.numbers, true);
      eq(r.missing, ["dbt", "Tableau"]);
    });

    test("letterTemplate names company, role and leaves clear placeholders", function () {
      var t = JR.letterTemplate(job, ["Python", "SQL"], "reduced");
      ok(t.indexOf("Acme") >= 0 && t.indexOf("Senior Data Analyst") >= 0, "names");
      ok(t.indexOf("Python") >= 0, "skill"); ok(/\[[^\]]+\]/.test(t), "placeholder");
      ok(t.indexOf("dbt") >= 0, "mentions a gap");
    });

    test("customJob builds a scorable job from pasted text", function () {
      var j = JR.customJob({ title: "Data Engineer", company: "Foo", text: "We use Spark and dbt. Fluent Dutch is required." }, lex);
      eq(j.family, "Engineering"); ok(j.skills.indexOf("Spark") >= 0); eq(j.dutch_required, true);
      eq(j.sponsor.status, "unknown"); ok(j.id.indexOf("custom-") === 0);
    });

    test("dutchRequired treats nice-to-have as optional", function () {
      eq(JR.dutchRequired("Dutch is a plus, not required."), false);
      eq(JR.dutchRequired("You speak fluent Dutch."), true);
      eq(JR.dutchRequired("Fluent Dutch is a pré."), false);
    });

    test("buildPrompt keeps the no-invention rule and the posting as data", function () {
      var p = JR.buildPrompt("letter", { job: job, cv: "CV TEXT", letter: "" });
      ok(/never invent/i.test(p.system), "rule"); ok(p.user.indexOf("CV TEXT") >= 0, "cv");
      ok(p.user.indexOf("<job_posting>") >= 0, "posting tag");
      var c = JR.buildPrompt("cv", { job: job, cv: "CV TEXT", letter: "" });
      ok(/edit/i.test(c.user), "cv task");
    });

    test("pdf writer makes a valid one-page PDF with WinAnsi text", function () {
      var bytes = window.JRPdf.textToPdf("Dear team,\n\nCafé – “quotes” and € sign.", { title: "Letter" });
      var head = String.fromCharCode.apply(null, bytes.slice(0, 8));
      eq(head, "%PDF-1.4");
      var tail = String.fromCharCode.apply(null, bytes.slice(bytes.length - 6));
      ok(tail.indexOf("%%EOF") >= 0, "eof");
      ok(Array.prototype.indexOf.call(bytes, 0x80) >= 0, "euro encoded as 0x80");
    });

    test("pdf writer paginates long text", function () {
      var long = new Array(400).join("A fairly long line of letter text that wraps. ");
      var s = String.fromCharCode.apply(null, window.JRPdf.textToPdf(long, {}).slice(0, 3000));
      ok(/\/Count ([2-9]|\d\d)/.test(s), "more than one page");
    });

    return results;
  }

  window.runJobRadarTests = function () {
    return fetch("../../site/data/jobradar-skills.json").then(function (r) { return r.json(); }).then(function (d) {
      var res = run(d), pass = res.filter(function (r) { return r.ok; }).length;
      document.getElementById("out").textContent = res.map(function (r) {
        return (r.ok ? "PASS " : "FAIL ") + r.name + (r.msg ? "  — " + r.msg : "");
      }).join("\n") + "\n\n" + pass + "/" + res.length + " passed";
      window.__results = { pass: pass, total: res.length, failed: res.filter(function (r) { return !r.ok; }) };
      return window.__results;
    });
  };
})();
