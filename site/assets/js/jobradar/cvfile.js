/* Read a CV file in the browser. PDF text extraction loads pdf.js on demand; nothing is uploaded. */
/* pdf.js 4.10.38 (after the CVE-2024-4367 fix), loaded only when a PDF is chosen; font eval is disabled as well. */
const PDFJS = "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/4.10.38/";
const MAX_BYTES = 5 * 1024 * 1024;

let pdfjsPromise = null;
function loadPdfJs() {
  if (!pdfjsPromise) {
    pdfjsPromise = import(PDFJS + "pdf.min.mjs").then((lib) => {
      lib.GlobalWorkerOptions.workerSrc = PDFJS + "pdf.worker.min.mjs";
      return lib;
    }).catch(() => { pdfjsPromise = null; throw new Error("Could not load the PDF reader. Paste the text instead."); });
  }
  return pdfjsPromise;
}

/* Rebuild lines from text items: a new line whenever the baseline moves. */
function pageText(content) {
  let lastY = null;
  return content.items.reduce((acc, it) => {
    const y = it.transform ? Math.round(it.transform[5]) : lastY;
    const sep = lastY !== null && y !== lastY ? "\n" : acc && !acc.endsWith(" ") && it.str && !it.str.startsWith(" ") ? " " : "";
    lastY = y;
    return acc + sep + it.str;
  }, "");
}

async function readPdf(file) {
  const pdfjs = await loadPdfJs();
  const doc = await pdfjs.getDocument({ data: new Uint8Array(await file.arrayBuffer()), isEvalSupported: false }).promise;
  const pages = [];
  for (let i = 1; i <= Math.min(doc.numPages, 6); i++) {
    pages.push(pageText(await (await doc.getPage(i)).getTextContent()));
  }
  return pages.join("\n\n");
}

export async function readCvFile(file) {
  if (!file) throw new Error("No file chosen.");
  if (file.size > MAX_BYTES) throw new Error("That file is over 5 MB. Paste the text instead.");
  const isPdf = file.type === "application/pdf" || /\.pdf$/i.test(file.name);
  if (/\.docx?$/i.test(file.name)) throw new Error("Word files cannot be read here. Save as PDF or paste the text.");
  const text = isPdf ? await readPdf(file) : await file.text();
  const clean = text.replace(/[ \t]+\n/g, "\n").replace(/\n{3,}/g, "\n\n").trim();
  if (clean.length < 80) throw new Error("Could not find much text in that file. If it is a scanned PDF, paste the text instead.");
  return clean;
}
