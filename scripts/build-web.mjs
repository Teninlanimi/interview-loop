// Builds the static site for Vercel (or any static host) from interview-loop.html.
// claude.ai wraps the page in a full document; elsewhere we add the doctype, charset
// and viewport ourselves. Output: site/index.html
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";

const page = readFileSync(new URL("../interview-loop.html", import.meta.url), "utf8");
const head = [
  "<!DOCTYPE html>",
  '<html lang="en">',
  '<meta charset="utf-8">',
  '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">',
  '<meta name="description" content="Practice data science and machine learning interview questions with spaced repetition.">',
].join("\n");

mkdirSync(new URL("../site/", import.meta.url), { recursive: true });
writeFileSync(new URL("../site/index.html", import.meta.url), head + "\n" + page + "\n</html>\n");
console.log("Wrote site/index.html");
