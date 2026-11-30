import type { Band, Item, LanguageCode, LowReason, QueryRequest, QueryResponse } from "../api/types";
import { db, findItem, uid } from "./db";

// A tiny rule-based stand-in for the backend's POST /query.
// It covers the demo acceptance queries and falls back to keyword search.

type Ranked = { itemId: string; score: number }[];

const HINDI_WORDS = /\b(ka|ki|ke|hai|kya|dikhao|mera|meri|ne|mein|bola|tha|kal|aaj|wala|kahan)\b/i;

export function detectLanguage(text: string): LanguageCode {
  return HINDI_WORDS.test(text) ? "hi-IN" : "en-IN";
}

const has = (text: string, ...words: string[]) => words.some((w) => text.includes(w));

interface Plan {
  ranked: Ranked;
  answers: { hi: string; en: string; speakHi?: string; speakEn?: string };
  reason?: LowReason;
  forceBand?: Band;
}

function lastTurnWasMovieChoice(sessionId: string | null) {
  const last = sessionId ? db.lastTurn.get(sessionId) : undefined;
  return last?.band === "medium" && last.itemIds.some((id) => id.startsWith("itm_movie"));
}

function plan(text: string, sessionId: string | null): Plan {
  const t = text.toLowerCase();
  const movieContext = has(t, "movie", "ticket", "film") || lastTurnWasMovieChoice(sessionId);

  if (!t.trim()) {
    return { ranked: [], reason: "unclear_speech", answers: { hi: "Samajh nahi aaya, phir se boliye.", en: "Didn't catch that. Please say it again." } };
  }
  if (has(t, "train")) {
    return { ranked: [], reason: "no_items_of_type", answers: { hi: "Koi train ticket save nahi hai.", en: "You haven't saved any train tickets." } };
  }
  if (has(t, "weekend") && movieContext) {
    return {
      ranked: [{ itemId: "itm_movie_sat", score: 78 }, { itemId: "itm_movie_sun", score: 74 }],
      answers: { hi: "Saturday PVR ya Sunday INOX?", en: "Saturday PVR or Sunday INOX?" },
    };
  }
  if (has(t, "saturday", "shaniwar") && movieContext) {
    return {
      ranked: [{ itemId: "itm_movie_sat", score: 94 }, { itemId: "itm_movie_sun", score: 61 }],
      answers: { hi: "Ye raha aapka Saturday PVR ka ticket.", en: "Here's your Saturday PVR ticket." },
    };
  }
  if (has(t, "sunday", "raviwar") && movieContext) {
    return {
      ranked: [{ itemId: "itm_movie_sun", score: 93 }, { itemId: "itm_movie_sat", score: 60 }],
      answers: { hi: "Ye raha aapka Sunday INOX ka ticket.", en: "Here's your Sunday INOX ticket." },
    };
  }
  if (has(t, "pan")) {
    return {
      ranked: [{ itemId: "itm_pan", score: 96 }],
      answers: { hi: "Aapka PAN card screen par hai.", en: "Your PAN card is on screen." },
    };
  }
  if (has(t, "grocery", "groceries", "sabzi", "kirana")) {
    const list = findItem("itm_grocery")?.checklist?.map((c) => c.text.replace(/\s*\(.*\)/, "")).join(", ") ?? "";
    return {
      ranked: [{ itemId: "itm_grocery", score: 92 }],
      answers: { hi: `Mom ne bola: ${list}.`, en: `Mom asked for: ${list}.` },
    };
  }
  if (has(t, "whiteboard", "metric", "meeting")) {
    return {
      ranked: [{ itemId: "itm_whiteboard", score: 90 }],
      answers: { hi: "Ye rahe whiteboard notes.", en: "Here are the whiteboard notes on the metric." },
    };
  }
  if (has(t, "boarding", "flight", "udaan")) {
    return {
      ranked: [{ itemId: "itm_boarding", score: 91 }, { itemId: "itm_flight", score: 62 }],
      answers: { hi: "Kal ka boarding pass ye raha. Seat 14C.", en: "Here's tomorrow's boarding pass. Seat 14C." },
    };
  }
  if (has(t, "wifi", "wi-fi", "password")) {
    return {
      ranked: [{ itemId: "itm_wifi", score: 95 }],
      answers: { hi: "WiFi details screen par hain.", en: "Your WiFi details are on screen." },
    };
  }
  return keywordSearch(t);
}

function keywordSearch(t: string): Plan {
  const words = t.split(/\W+/).filter((w) => w.length > 2);
  const scored = db.items
    .map((item) => {
      const hay = [item.title, item.summary, item.context, ...item.tags].join(" ").toLowerCase();
      const hits = words.filter((w) => hay.includes(w)).length;
      return { itemId: item.id, score: words.length ? Math.round((hits / words.length) * 85) : 0, item };
    })
    .filter((s) => s.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, 5);

  const processing = scored.find((s) => s.item.status === "processing");
  if (processing) {
    return { ranked: [], reason: "still_processing", answers: { hi: "Wo item abhi process ho raha hai.", en: "That item is still processing. Try again shortly." } };
  }
  if (!scored.length || scored[0].score < 50) {
    return { ranked: [], reason: "no_match", answers: { hi: "Isse match karta kuch nahi mila.", en: "Nothing you saved matches that." } };
  }
  return {
    ranked: scored.map(({ itemId, score }) => ({ itemId, score })),
    answers: { hi: "Ye mila aapke liye.", en: "Here's what I found." },
  };
}

function bandFor(ranked: Ranked): Band {
  const [top, second] = ranked;
  if (!top || top.score < 50) return "low";
  if (top.score >= 80 && (!second || top.score - second.score >= 10)) return "high";
  return "medium";
}

function buildResponse(
  queryId: string,
  sessionId: string,
  language: LanguageCode,
  ranked: Ranked,
  answers: Plan["answers"],
  reason: LowReason | null,
): QueryResponse {
  const band = bandFor(ranked);
  const take = band === "high" ? 1 : band === "medium" ? 3 : 0;
  const results = ranked
    .slice(0, take)
    .map((r) => ({ item: findItem(r.itemId) as Item, score: r.score }))
    .filter((r) => r.item);
  const hindi = language === "hi-IN";
  const answer = hindi ? answers.hi : answers.en;
  return {
    query_id: queryId,
    session_id: sessionId,
    band,
    language,
    results,
    answer_text: answer,
    speakable_text: (hindi ? answers.speakHi : answers.speakEn) ?? answer,
    reason: band === "low" ? (reason ?? "no_match") : null,
  };
}

export function runQuery(body: QueryRequest): QueryResponse {
  const language = body.language ?? detectLanguage(body.text);
  const sessionId = body.session_id ?? uid("ses");
  const queryId = uid("qry");
  const p = plan(body.text, body.session_id);

  const response = buildResponse(queryId, sessionId, language, p.ranked, p.answers, p.reason ?? null);
  db.lastTurn.set(sessionId, { band: response.band, itemIds: response.results.map((r) => r.item.id) });
  return response;
}
