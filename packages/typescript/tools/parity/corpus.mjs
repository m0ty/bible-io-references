// Writes a deterministic corpus of parity cases as JSON Lines.
//
// Usage: node tools/parity/corpus.mjs OUTPUT [SEED] [SCALE]

import { writeFileSync } from "node:fs";
import {
  BibleBook,
  BibleLanguage,
  bookAbbreviationsByLanguage,
  bookNamesByLanguage,
  englishBookAliases,
  supportedParsingLanguages,
} from "../../dist/index.js";

const [output, seedArgument = "1", scaleArgument = "1"] = process.argv.slice(2);
if (!output) {
  console.error("usage: corpus.mjs OUTPUT [SEED] [SCALE]");
  process.exit(64);
}
const scale = Number(scaleArgument);

// mulberry32
let state = Number(seedArgument) >>> 0;
function random() {
  state = (state + 0x6d2b79f5) >>> 0;
  let t = state;
  t = Math.imul(t ^ (t >>> 15), t | 1);
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}
const int = (n) => Math.floor(random() * n);
const pick = (list) => list[int(list.length)];
const chance = (p) => random() < p;

const codes = Object.keys(bookNamesByLanguage);
const aliasesByCode = { en: [] };
for (const book of BibleBook.values) {
  aliasesByCode.en.push(book.fullName, book.abbreviation, ...englishBookAliases[book.name]);
}
for (const code of codes) {
  aliasesByCode[code] = BibleBook.values.flatMap((book) => [
    ...bookNamesByLanguage[code][book.name],
    ...bookAbbreviationsByLanguage[code][book.name],
  ]);
}
const allAliases = Object.values(aliasesByCode).flat();
const languageInputs = [
  null,
  "auto",
  "en",
  ...codes,
  "fi", // known, without parser data
];

const cases = [];
const add = (value) => cases.push(value);

// Every registered alias, as a book, a reference and a passage.
for (const [code, aliases] of Object.entries(aliasesByCode)) {
  for (const alias of new Set(aliases)) {
    for (const language of [null, code]) {
      add({ op: "book", text: alias, language });
      add({ op: "ref", text: `${alias} 3:16`, language });
      add({ op: "passage", text: `${alias} 2`, language });
    }
    add({ op: "ref", text: `${alias.toUpperCase()}3.16a-4:1`, language: null });
    add({ op: "passage", text: `${alias.toLowerCase()} 3:16,18-20,4:1; ${alias}`, language: code });
    add({
      op: "extract",
      text: `Read ${alias} 3:16, then ${alias} 4.`,
      language: null,
      bare: false,
    });
    add({
      op: "extract",
      text: `(${alias}) ${alias} 3:16-18; ${alias}`,
      language: code,
      bare: true,
    });
  }
}

// Formatting of every book in every language and style.
for (const book of BibleBook.values) {
  for (const language of ["en", "auto", "fi", ...codes]) {
    for (const style of ["long", "short"]) {
      for (const compact of [true, false]) {
        add({
          op: "format",
          text: `${book.fullName} 3:16a-4:2; ${book.fullName} 2-3; ${book.fullName} 1:1,3-4,2:5`,
          language,
          style,
          compact,
        });
      }
    }
  }
}

for (const language of BibleLanguage.values) {
  for (const alias of language.allAliases) {
    add({ op: "lang", text: alias });
    add({ op: "lang", text: ` ${alias.toUpperCase()}-XX ` });
  }
}

const ordinals = [
  "I",
  "II",
  "III",
  "IV",
  "1st",
  "2nd",
  "3rd",
  "4th",
  "First",
  "Second",
  "Third",
  "Fourth",
  "1",
  "2",
  "3",
  "4",
  "ii.",
];
const digitSets = ["0123456789", "٠١٢٣٤٥٦٧٨٩", "۰۱۲۳۴۵۶۷۸۹", "０１２３４５６７８９"];
function number(max = 1100) {
  const value = chance(0.05) ? int(max) : 1 + int(chance(0.8) ? 30 : 200);
  const digits = chance(0.85) ? digitSets[0] : pick(digitSets);
  let text = String(value);
  if (chance(0.03)) text = `0${text}`;
  if (chance(0.01)) text = "99999999999999999999";
  return [...text].map((d) => digits[Number(d)]).join("");
}
const letter = () => (chance(0.2) ? pick([..."abcxyzABZ", "ａ", "é", "ab"]) : "");
const colon = () => pick([":", ":", ":", ".", " : ", "：", "∶", ": ", " ."]);
const dash = () => pick(["-", "-", "-", "–", "—", "―", " - ", "−", "־", "‐"]);
const comma = () => pick([",", ",", ", ", "،", "、", " ,"]);
const semicolon = () => pick([";", "; ", "؛", " ; "]);
const space = () => pick([" ", " ", " ", " ", "", "  ", " ", "　", "\t", " ", "\u0085", "\n"]);
const noise = ["‏", "‎", "́", "ְ", "َ", "️", "­", "‫", "⁧", "﻿", "😀", "\ud83d", "\udc00"];
function book() {
  let alias = pick(chance(0.5) ? aliasesByCode.en : allAliases);
  if (chance(0.1)) alias = alias.toUpperCase();
  if (chance(0.1)) alias = alias.toLowerCase();
  if (chance(0.05)) alias = `${alias}.`;
  if (chance(0.05)) alias = alias.replace(/ /g, "");
  if (chance(0.06)) alias = `${pick(ordinals)} ${alias.replace(/^[1-4] ?/, "")}`;
  if (chance(0.03))
    alias = pick([
      "İstanbul",
      "ΌΣΟΣ",
      "ß",
      "Xyz",
      "is",
      "am",
      "so",
      "at",
      "mark",
      "job",
      "Job",
      "Mark",
      "jn",
      "Jn",
      "PS2",
      "Ps",
    ]);
  if (chance(0.03)) {
    const at = int(alias.length + 1);
    alias = alias.slice(0, at) + pick(noise) + alias.slice(at);
  }
  return alias;
}
const verse = () => `${number()}${letter()}`;
function body() {
  const kind = int(12);
  if (kind === 0) return "";
  if (kind === 1) return number();
  if (kind === 2) return `${number()}${dash()}${number()}`;
  if (kind <= 5) return `${number()}${colon()}${verse()}`;
  if (kind <= 7) return `${number()}${colon()}${verse()}${dash()}${verse()}`;
  if (kind === 8) return `${number()}${colon()}${verse()}${dash()}${number()}${colon()}${verse()}`;
  if (kind === 9)
    return `${number()}${colon()}${verse()}${dash()}${book()}${space()}${number()}${colon()}${verse()}`;
  if (kind === 10) {
    let text = `${number()}${colon()}${verse()}`;
    for (let i = 1 + int(4); i > 0; i--) {
      text +=
        comma() +
        (chance(0.3) ? `${number()}${colon()}` : "") +
        verse() +
        (chance(0.4) ? dash() + verse() : "");
    }
    return text;
  }
  return `${verse()}${chance(0.5) ? dash() + verse() : ""}`;
}
function expression() {
  let text = `${book()}${space()}${body()}`;
  if (chance(0.15)) text += `${semicolon()}${book()}${space()}${body()}`;
  if (chance(0.05)) text += `${semicolon()}${book()}`;
  if (chance(0.04)) text = pick(noise) + text + pick(noise);
  if (chance(0.03)) text = `${space()}${text}${space()}`;
  return text;
}
const words = [
  "Read",
  "see",
  "and",
  "the",
  "in",
  "today.",
  "(",
  ")",
  "cf.",
  "vv.",
  "chapter",
  "at",
  "is",
  "so",
  "am",
  "mark",
  "Job",
  "page",
  "12",
  "3:16",
  "2026",
  "-",
  "–",
  ",",
  ";",
  ":",
  ".",
  "!",
  "?",
  '"',
  "'",
  "[",
  "]",
  "圣经",
  "ראה",
  "اقرأ",
  "см.",
  "v",
  "a",
  "b",
  "1",
  "John3",
  "x5",
  "_",
  "\n",
  "‏",
  "‫",
  "\u0085",
];
function prose() {
  const parts = [];
  for (let i = 2 + int(14); i > 0; i--) {
    parts.push(chance(0.45) ? expression() : pick(words));
    parts.push(chance(0.85) ? " " : pick(["", "\n", ", ", ". ", "; ", " - ", ":", "(", ")"]));
  }
  return parts.join("");
}
const language = () => (chance(0.6) ? null : pick(languageInputs));

const parserConfigs = [
  { aliases: { favorite: "jo", "my book": "gn", jn: "jon", "Ps 2": "ps151" } },
  { ambiguity: "reject" },
  { preferred: ["pt", "es"] },
  { preferred: ["de"], ambiguity: "reject", aliases: { Jn: "jo", JN: "jon" } },
  { aliasesByLanguage: { fi: { Johannes: "jo", "1 Moos": "gn" }, es: { Juanito: "jo" } } },
  { aliasesByLanguage: { eo: { Johano: "jo" }, ro: { Ioan: "jo" } }, preferred: ["ro"] },
];

for (let i = Math.round(6000 * scale); i > 0; i--) {
  const text = expression();
  const lang = language();
  add({ op: pick(["ref", "ref", "verse", "range"]), text, language: lang });
  add({ op: "passage", text, language: lang, single: chance(0.1) ? ["jo", "ps", "jd"] : null });
  if (chance(0.3)) add({ op: "book", text: book(), language: lang });
  if (chance(0.25)) {
    add({
      op: pick(["ref", "passage", "book"]),
      text,
      language: lang,
      config: pick(parserConfigs),
    });
  }
  if (chance(0.3)) add({ op: "norm", text });
}
for (let i = Math.round(2500 * scale); i > 0; i--) {
  const options = { op: "extract", text: prose(), language: language(), bare: chance(0.3) };
  if (chance(0.1)) Object.assign(options, { behind: 1 + int(40), ahead: 1 + int(60) });
  if (chance(0.1)) options.config = pick(parserConfigs);
  add(options);
  if (chance(0.3)) add({ op: "norm", text: options.text });
}
const osisBooks = BibleBook.values.map((b) => b.osisIdentifier);
const usfmBooks = BibleBook.values.map((b) => b.usfmIdentifier);
const plain = () => String(chance(0.05) ? int(1200) : 1 + int(40));
const sub = () => (chance(0.2) ? pick([..."abzA", "ab"]) : "");
for (let i = Math.round(1500 * scale); i > 0; i--) {
  const b = () => (chance(0.95) ? pick(osisBooks) : pick(["john", "Xyz", "JHN", ""]));
  const v = () => `${b()}.${plain()}.${plain()}${chance(0.2) ? `!${sub() || "a"}` : ""}`;
  add({ op: "osis", text: chance(0.5) ? v() : `${v()}-${v()}` + (chance(0.03) ? " " : "") });
  const u = () => (chance(0.95) ? pick(usfmBooks) : pick(["jhn", "XYZ", "John", "5XX"]));
  const kind = int(4);
  const c = () => `${plain()}:${plain()}${sub()}`;
  add({
    op: "usfm",
    text:
      kind === 0
        ? `${u()} ${c()}`
        : kind === 1
          ? `${u()} ${c()}-${plain()}${sub()}`
          : kind === 2
            ? `${u()} ${c()}-${c()}`
            : `${u()}-${u()} ${c()}-${c()}`,
  });
  add({
    op: "label",
    text: `${chance(0.1) ? space() : ""}${verse()}${chance(0.5) ? dash() + verse() : ""}${chance(0.1) ? space() : ""}`,
  });
}
add({ op: "ref", text: "", language: null });
add({ op: "passage", text: " ; ", language: null });
add({ op: "label", text: "" });
add({ op: "norm", text: "" });
add({ op: "norm", text: "‏́" });
add({ op: "extract", text: "", language: null, bare: true });
void supportedParsingLanguages;

writeFileSync(output, cases.map((value) => JSON.stringify(value)).join("\n") + "\n");
console.error(`${cases.length} parity cases written to ${output}`);
