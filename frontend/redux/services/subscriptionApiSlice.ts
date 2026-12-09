import { apiSlice } from "./apiSlice";

export interface SubscriptionPlan {
  id: string;
  name: string;
  description: string;
  price: string;
  duration_days: number;
  listening_capacity: number | null;
  listening_checkout: boolean;
}

export interface Subscription {
  id: string;
  plan: SubscriptionPlan;
  status: string;
  started_at: string;
  expires_at: string;
  is_active: boolean;
}

export interface ListeningEntitlement {
  audio_ad_free: boolean;
  subscription: Subscription | null;
}

export interface ListeningReceipt {
  id: string;
  status: "PENDING" | "SUCCESS" | "FAILED" | "CANCELLED";
  amount: string;
  checkout_url: string | null;
  subscription: Subscription;
}

interface PurchaseSubscriptionResponse {
  status: string;
  message: string;
  balance: string;
  payment_id: string;
  subscription: Subscription;
}

interface PurchaseSubscriptionRequest {
  plan_id: string;
}

export const subscriptionApi =
  apiSlice.injectEndpoints({
    endpoints: (builder) => ({

      getListeningEntitlement: builder.query<ListeningEntitlement, void>({
        query: () => "subscriptions/listening-entitlement/",
        providesTags: ["MySubscription"],
      }),
      startListeningCheckout: builder.mutation<ListeningReceipt, { plan_id: string; request_key: string }>({
        query: (body) => ({
          url: "subscriptions/zibal/checkout/",
          method: "POST",
          body: { ...body, client: "pwa" },
        }),
      }),
      getListeningReceipt: builder.query<ListeningReceipt, string>({
        query: (id) => `subscriptions/zibal/payments/${encodeURIComponent(id)}/`,
      }),
      verifyListeningReceipt: builder.mutation<ListeningReceipt, string>({
        query: (id) => ({
          url: `subscriptions/zibal/payments/${encodeURIComponent(id)}/`,
          method: "POST",
        }),
        invalidatesTags: ["MySubscription"],
      }),

      getSubscriptionPlans:
        builder.query<
          SubscriptionPlan[],
          void
        >({
          query: () => ({
            url: "subscriptions/plans/",
            method: "GET",
          }),

          providesTags: [
            "SubscriptionPlans",
          ],
        }),

      getMySubscription:
        builder.query<
          {
            has_subscription: boolean;
            subscription:
              | Subscription
              | null;
          },
          void
        >({
          query: () => ({
            url: "subscriptions/me/",
            method: "GET",
          }),

          providesTags: [
            "MySubscription",
          ],
        }),

      purchaseSubscription:
        builder.mutation<
          PurchaseSubscriptionResponse,
          PurchaseSubscriptionRequest
        >({
          query: (body) => ({
            url: "subscriptions/purchase/",
            method: "POST",
            body,
          }),

          invalidatesTags: [
            "MySubscription",
          ],
        }),
    }),
  });

export const {
  useGetListeningEntitlementQuery,
  useStartListeningCheckoutMutation,
  useGetListeningReceiptQuery,
  useVerifyListeningReceiptMutation,
  useGetSubscriptionPlansQuery,
  useGetMySubscriptionQuery,
  usePurchaseSubscriptionMutation,
} = subscriptionApi;