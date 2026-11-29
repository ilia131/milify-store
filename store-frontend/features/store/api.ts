import { apiSlice } from "@/redux/services/apiSlice";

export type Page<T> = { count: number; next: string | null; previous: string | null; results: T[] };
export type Category = { code: string; name: string };
export type Store = { id: number; name: string; description: string; artist_name: string; artist_uuid: string;
  artist_bio: string; artist_image: string | null; banner: string | null; shipping_price: number; shipping_method: string };
export type Variant = { id: number; sku: string; selling_price: string; original_price: string; available: number;
  purchase_limit: number; attributes: Record<string, string> };
export type Product = { id: number; slug: string; title: string; store: number; artist_name: string; category: string;
  description: string; images: { id: number; image: string }[]; variants: Variant[]; specifications: Record<string, string> };
export type CartRow = { variant: number; quantity: number; product: number; title: string; slug: string; artist_name: string; image: string|null; sku: string; available: number; selling_price: string };
export type Address = { id: number; is_default: boolean; details: Record<string, string> };
export type Invoice = Record<string, string>;
export type Order = { id: string; total: string; state: string; created_at: string; address: Record<string,string>;
  payment: string|null; expires_at:string; payment_status:string; payment_reference:string|null; invoice: Invoice; shipments: {id:number; state:string; tracking:string; method:string;
  shipping_details: {estimated_delivery?:string}; lines: {id:number; product_title:string; quantity:number}[]}[] };
export type Event = { current:string; created_at:string; tracking:string; note:string };
export type Ledger = { id:string; amount:string; transaction_type:string; created_at:string; merchandise_order?:string; payment:string|null };
export type Items = { variant:number; quantity:number }[];

const storeApi = apiSlice.enhanceEndpoints({ addTagTypes: ["StoreCart","StoreOrders","StoreAddresses","StoreBalance"] }).injectEndpoints({
  endpoints: b => ({
    storeProducts:b.query<Page<Product>,Record<string,string>>({query:params=>({url:"artist-merchandise/",params})}),
    storeProduct:b.query<Product,string>({query:id=>`artist-merchandise/${id}/`}),
    storeCategories:b.query<Page<Category>,void>({query:()=>"merchandise-categories/"}),
    storeSeller:b.query<Store,string>({query:id=>`artist-stores/${id}/`}),
    storeCart:b.query<Page<CartRow>,number>({query:page=>({url:"cart/",params:{page}}),providesTags:["StoreCart"]}),
    storeCheckoutItems:b.query<Items,void>({query:()=>"cart/checkout-items/",providesTags:["StoreCart"]}),
    storeCartSet:b.mutation<unknown,{variant:number;quantity:number}>({query:body=>({url:"cart/",method:"POST",body}),invalidatesTags:["StoreCart"]}),
    storeCartRemove:b.mutation<unknown,number>({query:id=>({url:`cart/${id}/`,method:"DELETE"}),invalidatesTags:["StoreCart"]}),
    storeQuote:b.mutation<{invoice:Invoice},Items>({query:items=>({url:"cart/quote/",method:"POST",body:{items}})}),
    storeAddresses:b.query<Page<Address>,number>({query:page=>({url:"customer-addresses/",params:{page}}),providesTags:["StoreAddresses"]}),
    storeAddressSave:b.mutation<Address,{id?:number;details:Record<string,string>}>({query:({id,details})=>({url:id?`customer-addresses/${id}/`:"customer-addresses/",method:id?"PATCH":"POST",body:{details}}),invalidatesTags:["StoreAddresses"]}),
    storeAddressAction:b.mutation<unknown,{id:number;remove?:boolean}>({query:({id,remove})=>({url:`customer-addresses/${id}/${remove?"":"set-default/"}`,method:remove?"DELETE":"POST"}),invalidatesTags:["StoreAddresses"]}),
    storeCreate:b.mutation<Order,{request_key:string;items:Items;address_id:number}>({query:body=>({url:"orders/",method:"POST",body}),invalidatesTags:["StoreOrders"]}),
    storePay:b.mutation<Order,string>({query:id=>({url:`orders/${id}/pay/`,method:"POST",body:{method:"WALLET"}}),invalidatesTags:["StoreOrders","StoreBalance"]}),
    storeZibalStart:b.mutation<{checkout:string;status:string},string>({
      query:id=>({url:`orders/${id}/pay/`,method:"POST",body:{method:"DIRECT_BANK_GATEWAY"}}),
      invalidatesTags:["StoreOrders"],
    }),
    storeZibalVerify:b.mutation<Order,string>({
      query:id=>({url:`orders/${id}/verify-payment/`,method:"POST"}),
      invalidatesTags:["StoreOrders"],
    }),
    storeOrders:b.query<Page<Order>,number>({query:page=>({url:"orders/history/",params:{page}}),providesTags:["StoreOrders"]}),
    storeOrder:b.query<Order,string>({query:id=>`orders/${id}/`,providesTags:["StoreOrders"]}),
    storeInvoice:b.query<Invoice,string>({query:id=>`orders/${id}/invoice/`}),
    storeTracking:b.query<Page<Event>,{id:string;page:number}>({query:({id,page})=>({url:`orders/${id}/tracking/`,params:{page}})}),
    storeBalance:b.query<{balance:string},void>({query:()=>"wallet/",providesTags:["StoreBalance"]}),
    storeLedger:b.query<Page<Ledger>,number>({query:page=>({url:"wallet/transactions/",params:{page}}),providesTags:["StoreBalance"]}),
    storeProviders:b.query<Record<string,string>,void>({query:()=>"merchandise-payments/providers/"}),
  }),
});
export const {
 useStoreProductsQuery,useStoreProductQuery,useStoreCategoriesQuery,useStoreSellerQuery,useStoreCartQuery,
 useStoreCheckoutItemsQuery,useStoreCartSetMutation,useStoreCartRemoveMutation,useStoreQuoteMutation,useStoreAddressesQuery,
 useStoreAddressSaveMutation,useStoreAddressActionMutation,useStoreCreateMutation,useStorePayMutation,
 useStoreOrdersQuery,useStoreOrderQuery,useStoreInvoiceQuery,useStoreTrackingQuery,useStoreBalanceQuery,
 useStoreLedgerQuery,useStoreProvidersQuery,useStoreZibalStartMutation,useStoreZibalVerifyMutation,
} = storeApi;
