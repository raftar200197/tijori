const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function getHealth(): Promise<string> {
  try {
    const res = await fetch(`${API_URL}/api/health`, { cache: "no-store" });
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
