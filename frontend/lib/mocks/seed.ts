import type { Item, ItemField } from "../api/types";
import { mask } from "../utils/format";
import { mockArt } from "./art";

// Dates are relative to "now" so the demo always reads correctly.
const DAY = 86_400_000;
const now = () => new Date();

function daysAgo(days: number, hour = 10) {
  const d = new Date(now().getTime() - days * DAY);
  d.setHours(hour, 15, 0, 0);
  return d.toISOString();
}

function inDays(days: number, hour: number, minute = 0) {
  const d = new Date(now().getTime() + days * DAY);
  d.setHours(hour, minute, 0, 0);
  return d.toISOString();
}

/** Days from today until the next given weekday (0 = Sunday ... 6 = Saturday). */
function untilWeekday(target: number) {
  const diff = (target - now().getDay() + 7) % 7;
  return diff === 0 ? 7 : diff;
}

const f = (key: string, label: string, value: string, sensitive = false): ItemField => ({
  key,
  label,
  value,
  sensitive,
  masked_value: sensitive ? mask(value) : null,
});

function base(partial: Partial<Item> & Pick<Item, "id" | "kind" | "title">): Item {
  return {
    status: "ready",
    mime_type: partial.kind === "pdf" ? "application/pdf" : partial.kind === "image" ? "image/jpeg" : null,
    size_bytes: partial.kind === "image" || partial.kind === "pdf" ? 420_000 : null,
    source: "whatsapp",
    context: null,
    created_at: daysAgo(0),
    doc_type: "other",
    summary: null,
    tags: [],
    event_date: null,
    fields: [],
    checklist: null,
    bullets: null,
    supersedes_item_id: null,
    superseded_by: null,
    text: null,
    url: null,
    thumbnail_url: null,
    file_url: null,
    error: null,
    ...partial,
  };
}

function withArt(item: Item, art: Parameters<typeof mockArt>[0]): Item {
  const url = mockArt(art);
  return { ...item, thumbnail_url: url, file_url: url };
}

export function buildSeedItems(): Item[] {
  const sat = untilWeekday(6);
  const sun = untilWeekday(0);

  const items: Item[] = [
    // 1. Saturday movie ticket (PVR)
    withArt(
      base({
        id: "itm_movie_sat",
        kind: "image",
        doc_type: "movie_ticket",
        title: "Dune 3 - PVR Forum, Sat 7:30 PM",
        summary: "Movie ticket for 2 seats at PVR Forum on Saturday evening.",
        context: "Saturday movie with Riya",
        tags: ["movie", "pvr", "weekend"],
        created_at: daysAgo(0, 9),
        event_date: inDays(sat, 19, 30),
        fields: [
          f("movie", "Movie", "Dune 3"),
          f("theatre", "Theatre", "PVR Forum, Koramangala"),
          f("date", "Date", "Saturday"),
          f("time", "Time", "7:30 PM"),
          f("seats", "Seats", "H7, H8"),
          f("booking_id", "Booking ID", "PVR8823411"),
        ],
      }),
      { title: "PVR CINEMAS", lines: ["Dune 3", "PVR Forum, Koramangala", "Saturday · 7:30 PM", "Seats H7, H8", "Booking PVR8823411"], qr: true },
    ),
    // 1b. Sunday movie ticket (INOX)
    withArt(
      base({
        id: "itm_movie_sun",
        kind: "image",
        doc_type: "movie_ticket",
        title: "Kalki 2 - INOX Mantri, Sun 4:00 PM",
        summary: "Movie ticket for 3 seats at INOX Mantri Square on Sunday afternoon.",
        tags: ["movie", "inox", "weekend"],
        created_at: daysAgo(1, 20),
        event_date: inDays(sun, 16),
        fields: [
          f("movie", "Movie", "Kalki 2"),
          f("theatre", "Theatre", "INOX Mantri Square"),
          f("date", "Date", "Sunday"),
          f("time", "Time", "4:00 PM"),
          f("seats", "Seats", "D11, D12, D13"),
          f("booking_id", "Booking ID", "INX5520917"),
        ],
      }),
      { title: "INOX", accent: "#1d3b6b", lines: ["Kalki 2", "INOX Mantri Square", "Sunday · 4:00 PM", "Seats D11-D13", "Booking INX5520917"], qr: true },
    ),
    // 2. PAN card (sensitive)
    withArt(
      base({
        id: "itm_pan",
        kind: "image",
        doc_type: "pan_card",
        title: "PAN card - Viraj Kini",
        summary: "Permanent Account Number card issued by the Income Tax Department.",
        tags: ["pan", "id", "tax"],
        source: "camera",
        created_at: daysAgo(12),
        fields: [f("name", "Name", "Viraj Kini"), f("pan", "PAN", "ABCPK1234F", true), f("dob", "Date of birth", "14/08/1994")],
      }),
      { title: "INCOME TAX DEPT", accent: "#4a4441", lines: ["Permanent Account Number", "ABCPK1234F", "Viraj Kini", "DOB 14/08/1994"] },
    ),
    // 3. Grocery list from Mom
    withArt(
      base({
        id: "itm_grocery",
        kind: "image",
        doc_type: "grocery_list",
        title: "Grocery list from Mom",
        summary: "Weekly grocery list: 6 items.",
        context: "Mom sent this grocery list",
        tags: ["grocery", "mom", "shopping"],
        created_at: daysAgo(0, 8),
        checklist: [
          { text: "Doodh (2 packets)", done: false },
          { text: "Atta 5 kg", done: false },
          { text: "Tomatoes", done: false },
          { text: "Paneer", done: false },
          { text: "Haldi", done: false },
          { text: "Bread", done: false },
        ],
      }),
      { title: "Groceries", accent: "#3f6b47", handwritten: true, lines: ["- Doodh (2 packets)", "- Atta 5 kg", "- Tomatoes", "- Paneer", "- Haldi", "- Bread"] },
    ),
    // 4. Meeting whiteboard
    withArt(
      base({
        id: "itm_whiteboard",
        kind: "image",
        doc_type: "whiteboard",
        title: "Q4 metrics whiteboard",
        summary: "Team sync on the activation metric and next steps.",
        context: "Product sync whiteboard",
        source: "camera",
        tags: ["meeting", "metric", "whiteboard"],
        created_at: daysAgo(3, 15),
        bullets: [
          "North-star metric: weekly active savers",
          "Activation target moves from 32% to 40%",
          "Fix onboarding drop-off at step 3",
          "Review dashboard every Monday",
        ],
      }),
      { title: "Q4 Sync", accent: "#4a4441", paper: "#ffffff", handwritten: true, lines: ["North star = WAS", "Activation 32% -> 40%", "Onboarding step 3 drop!", "Dashboard review Mondays"] },
    ),
    // 5. Flight ticket PDF
    withArt(
      base({
        id: "itm_flight",
        kind: "pdf",
        doc_type: "flight_ticket",
        title: "IndiGo 6E 512 - BLR to DEL",
        summary: "E-ticket for tomorrow's IndiGo flight from Bengaluru to Delhi.",
        source: "email",
        tags: ["flight", "travel", "indigo"],
        created_at: daysAgo(6),
        event_date: inDays(1, 6, 40),
        fields: [f("flight", "Flight", "6E 512"), f("route", "Route", "BLR → DEL"), f("departure", "Departure", "6:40 AM"), f("pnr", "PNR", "X7K2QP")],
      }),
      { title: "IndiGo e-Ticket", accent: "#1d3b6b", lines: ["6E 512  BLR -> DEL", "Departs 6:40 AM", "PNR X7K2QP", "Passenger: Viraj Kini"] },
    ),
    // 5b. Boarding pass supersedes the flight ticket
    withArt(
      base({
        id: "itm_boarding",
        kind: "image",
        doc_type: "boarding_pass",
        title: "Boarding pass - 6E 512, Seat 14C",
        summary: "Boarding pass for tomorrow's flight. Gate 22, boarding 6:00 AM.",
        source: "whatsapp",
        tags: ["flight", "boarding pass", "travel"],
        created_at: daysAgo(0, 7),
        event_date: inDays(1, 6, 40),
        supersedes_item_id: "itm_flight",
        fields: [
          f("flight", "Flight", "6E 512"),
          f("seat", "Seat", "14C"),
          f("gate", "Gate", "22"),
          f("boarding", "Boarding", "6:00 AM"),
          f("pnr", "PNR", "X7K2QP"),
        ],
      }),
      { title: "BOARDING PASS", accent: "#1d3b6b", lines: ["6E 512  BLR -> DEL", "Seat 14C  ·  Gate 22", "Boarding 6:00 AM", "PNR X7K2QP"], qr: true },
    ),
    // 6. WiFi credentials (sensitive)
    base({
      id: "itm_wifi",
      kind: "text",
      doc_type: "wifi",
      title: "Home WiFi credentials",
      summary: "Network name and password for the home router.",
      source: "app",
      tags: ["wifi", "home", "password"],
      created_at: daysAgo(20),
      text: "WiFi: Kini_Home_5G / user admin / pass Tijori@2026",
      fields: [f("network", "Network", "Kini_Home_5G"), f("username", "Username", "admin"), f("password", "Password", "Tijori@2026", true)],
    }),
  ];

  // Ten unrelated items to test retrieval accuracy.
  const extras: Item[] = [
    base({ id: "itm_x1", kind: "pdf", title: "BESCOM electricity bill - November", summary: "Electricity bill of ₹1,840 due on the 10th.", tags: ["bill", "electricity"], created_at: daysAgo(2), source: "email", fields: [f("amount", "Amount", "₹1,840"), f("due", "Due", "10th")] }),
    base({ id: "itm_x2", kind: "link", title: "Paneer butter masala recipe", summary: "Recipe link shared by a friend.", tags: ["recipe", "cooking"], created_at: daysAgo(1, 13), url: "https://example.com/paneer-butter-masala" }),
    base({ id: "itm_x3", kind: "image", title: "Dr. Rao prescription", summary: "Prescription for a 5-day antibiotic course.", tags: ["health", "prescription"], created_at: daysAgo(4), source: "camera" }),
    base({ id: "itm_x4", kind: "pdf", title: "Car insurance policy - HDFC Ergo", summary: "Comprehensive car insurance valid till next August.", tags: ["insurance", "car"], created_at: daysAgo(30), source: "email", fields: [f("policy", "Policy no.", "HE-99812-22")] }),
    base({ id: "itm_x5", kind: "text", title: "Gym timings", summary: "Gym is open 6 AM to 10 PM, closed on Mondays.", tags: ["gym", "schedule"], created_at: daysAgo(5), source: "app" }),
    base({ id: "itm_x6", kind: "link", title: "Book: The Psychology of Money", summary: "Book recommendation from Arjun.", tags: ["book", "reading"], created_at: daysAgo(9), url: "https://example.com/psychology-of-money" }),
    base({ id: "itm_x7", kind: "text", title: "Riya's birthday gift ideas", summary: "Ideas: watercolor set, plant, concert tickets.", tags: ["birthday", "gift"], created_at: daysAgo(0, 11), source: "app" }),
    base({ id: "itm_x8", kind: "image", title: "Truffles restaurant bill", summary: "Dinner bill of ₹2,360 split among four.", tags: ["food", "bill"], created_at: daysAgo(2, 22) }),
    base({ id: "itm_x9", kind: "pdf", title: "Rent agreement 2026", summary: "11-month rental agreement for the Indiranagar flat.", tags: ["rent", "agreement"], created_at: daysAgo(45), source: "email" }),
    base({ id: "itm_x10", kind: "image", title: "Car service receipt", summary: "Periodic service at 30,000 km, ₹6,200.", tags: ["car", "service"], created_at: daysAgo(15), source: "camera" }),
  ];

  const all = [...items, ...extras];
  // Mirror the backend: the older item points at its replacement.
  for (const item of all) {
    const older = item.supersedes_item_id && all.find((i) => i.id === item.supersedes_item_id);
    if (older) older.superseded_by = item.id;
  }
  return all.sort((a, b) => b.created_at.localeCompare(a.created_at));
}
