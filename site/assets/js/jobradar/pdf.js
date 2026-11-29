/* Dependency-free PDF writer for a plain-text letter: A4, Helvetica 11pt, word-wrap from real font widths, multi-page.
   Text is encoded as WinAnsi so accents, curly quotes, dashes and € render with the built-in font (selectable, ATS-readable). */
(function (root) {
  "use strict";
  var W = 595.28, H = 841.89, MARGIN = 64, SIZE = 11, LEADING = 15.5;
  /* Helvetica advance widths (1/1000 em) for ASCII 32–126, from the standard AFM. */
  var ASCII = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556, 556, 556, 556, 556,
    278, 278, 584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778, 667, 778, 722, 667, 611, 722,
    667, 944, 667, 667, 611, 278, 278, 278, 469, 556, 333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556,
    333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584];
  /* Unicode → WinAnsi byte for the 0x80–0x9F block, with widths. */
  var EXTRA = { "€": [0x80, 556], "‚": [0x82, 222], "„": [0x84, 333], "…": [0x85, 1000], "‘": [0x91, 222], "’": [0x92, 222],
    "“": [0x93, 333], "”": [0x94, 333], "•": [0x95, 350], "–": [0x96, 556], "—": [0x97, 1000], "™": [0x99, 1000] };

  function encodeChar(ch) {
    var c = ch.charCodeAt(0);
    if (c >= 32 && c <= 126) return [c, ASCII[c - 32]];
    if (EXTRA[ch]) return EXTRA[ch];
    if (c >= 0xA0 && c <= 0xFF) return [c, c === 0xA0 ? 278 : 556];
    return [63, 556]; /* "?" for anything outside WinAnsi */
  }
  function width(s) { var w = 0; for (var i = 0; i < s.length; i++) w += encodeChar(s[i])[1]; return w * SIZE / 1000; }

  function wrap(text, maxW) {
    var out = [];
    String(text || "").replace(/\r\n?/g, "\n").replace(/\t/g, "    ").split("\n").forEach(function (para) {
      if (!para.trim()) { out.push(""); return; }
      var line = "";
      para.split(/ +/).forEach(function (word) {
        var next = line ? line + " " + word : word;
        if (width(next) <= maxW) { line = next; return; }
        if (line) out.push(line);
        while (width(word) > maxW) { /* hard-break very long tokens such as URLs */
          var cut = word.length - 1; while (cut > 1 && width(word.slice(0, cut)) > maxW) cut--;
          out.push(word.slice(0, cut)); word = word.slice(cut);
        }
        line = word;
      });
      out.push(line);
    });
    return out;
  }

  function pdfString(s) {
    var bytes = [40];
    for (var i = 0; i < s.length; i++) {
      var b = encodeChar(s[i])[0];
      if (b === 40 || b === 41 || b === 92) bytes.push(92);
      bytes.push(b);
    }
    bytes.push(41);
    return bytes;
  }
  function ascii(s) { var a = []; for (var i = 0; i < s.length; i++) a.push(s.charCodeAt(i)); return a; }

  function pageStream(lines) {
    var bytes = ascii("BT /F1 " + SIZE + " Tf " + LEADING + " TL " + MARGIN + " " + (H - MARGIN - SIZE).toFixed(2) + " Td\n");
    lines.forEach(function (l, i) { bytes = bytes.concat(i ? ascii("T* ") : [], pdfString(l), ascii(" Tj\n")); });
    return bytes.concat(ascii("ET"));
  }

  function textToPdf(text, opts) {
    var o = opts || {}, perPage = Math.floor((H - 2 * MARGIN) / LEADING);
    var lines = wrap(text, W - 2 * MARGIN), pages = [];
    for (var i = 0; i < lines.length || i === 0; i += perPage) pages.push(lines.slice(i, i + perPage));
    /* objects: 1 catalog, 2 pages, 3 font, 4 info, then (page, content) pairs */
    var objs = [], kids = [];
    pages.forEach(function (_, p) { kids.push((5 + 2 * p) + " 0 R"); });
    objs.push(ascii("<< /Type /Catalog /Pages 2 0 R >>"));
    objs.push(ascii("<< /Type /Pages /Kids [" + kids.join(" ") + "] /Count " + pages.length + " >>"));
    objs.push(ascii("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"));
    objs.push(ascii("<< /Producer (NL Data Job Radar) /Title ").concat(pdfString(o.title || "Letter"), ascii(" >>")));
    pages.forEach(function (pl, p) {
      var content = pageStream(pl);
      objs.push(ascii("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 " + W + " " + H + "] /Resources << /Font << /F1 3 0 R >> >> /Contents " + (6 + 2 * p) + " 0 R >>"));
      objs.push(ascii("<< /Length " + content.length + " >>\nstream\n").concat(content, ascii("\nendstream")));
    });
    var out = ascii("%PDF-1.4\n%\xE2\xE3\xCF\xD3\n"), offsets = [];
    objs.forEach(function (body, i) {
      offsets.push(out.length);
      out = out.concat(ascii((i + 1) + " 0 obj\n"), body, ascii("\nendobj\n"));
    });
    var xref = out.length, table = "xref\n0 " + (objs.length + 1) + "\n0000000000 65535 f \n";
    offsets.forEach(function (off) { table += ("0000000000" + off).slice(-10) + " 00000 n \n"; });
    out = out.concat(ascii(table + "trailer\n<< /Size " + (objs.length + 1) + " /Root 1 0 R /Info 4 0 R >>\nstartxref\n" + xref + "\n%%EOF\n"));
    return new Uint8Array(out);
  }

  root.JRPdf = { textToPdf: textToPdf, wrap: wrap, width: width };
})(typeof self !== "undefined" ? self : this);
