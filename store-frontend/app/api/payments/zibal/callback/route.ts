import { NextRequest, NextResponse } from "next/server";
import { apiOrigin } from "@/lib/backend";

export async function GET(request: NextRequest) {
  const resultPage = new URL("/payment/result/", process.env.STORE_ORIGIN ?? request.nextUrl.origin);
  const trackIds = request.nextUrl.searchParams.getAll("trackId");
  if (trackIds.length === 1 && /^[1-9][0-9]{0,19}$/.test(trackIds[0])) {
    try {
      const endpoint = new URL("/api/payments/zibal/callback/", apiOrigin());
      endpoint.searchParams.set("trackId", trackIds[0]);
      const response = await fetch(endpoint, {
        cache: "no-store", redirect: "error", signal: AbortSignal.timeout(18000),
      });
      if (response.ok) {
        const { order } = await response.json();
        if (typeof order === "string" && /^[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}$/i.test(order)) {
          resultPage.searchParams.set("order", order);
        }
      }
    } catch {
      // The customer can recover the order from their authenticated order history.
    }
  }
  return NextResponse.redirect(resultPage, { status: 303, headers: { "Cache-Control": "no-store" } });
}
