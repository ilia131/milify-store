const PUBLIC_API_ORIGIN = "https://api.milify.ir";

export function apiOrigin() {
  const origin = process.env.MILIFY_API_ORIGIN;
  if (!origin) throw new Error("MILIFY_API_ORIGIN is required");
  return new URL(origin).origin;
}

export function normalizePublicMediaUrls(body: string): string {
  return body.replace(
    /https?:\/\/(?:backend|milify-store-backend):8000(?=\/media\/)/g,
    PUBLIC_API_ORIGIN
  );
}

export async function publicLookup<T>(
  path: string
): Promise<{ data: T | null; missing: boolean }> {
  if (!process.env.MILIFY_API_ORIGIN) {
    return { data: null, missing: false };
  }

  try {
    const response = await fetch(apiOrigin() + "/api/" + path, {
      next: { revalidate: 60 },
      signal: AbortSignal.timeout(5000),
    });

    if (!response.ok) {
      return { data: null, missing: response.status === 404 };
    }

    const body = await response.text();
    const normalized = normalizePublicMediaUrls(body);

    return {
      data: JSON.parse(normalized) as T,
      missing: false,
    };
  } catch {
    return { data: null, missing: false };
  }
}

export async function publicApi<T>(path: string): Promise<T | null> {
  return (await publicLookup<T>(path)).data;
}
