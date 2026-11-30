// Browser → backend URL (baked in at build time).
const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
// Server-side rendering → backend URL. In Docker Compose this is the internal
// service address (http://backend:8000); elsewhere it equals API_URL.
const SERVER_API_URL = process.env.INTERNAL_API_URL ?? API_URL;

export const dynamic = "force-dynamic";

async function getHealth(): Promise<string> {
  try {
    const res = await fetch(`${SERVER_API_URL}/api/health`, { cache: "no-store" });
    const data = (await res.json()) as { status: string };
    return data.status;
  } catch {
    return "unreachable";
  }
}

export default async function Home() {
  const status = await getHealth();
  return (
    <main style={{ padding: 24 }}>
      <h1>Tijori</h1>
      <p>Dump anything. Find everything by asking.</p>
      <p>
        Backend ({API_URL}): <strong>{status}</strong>
      </p>
    </main>
  );
}
