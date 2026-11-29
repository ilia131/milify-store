import {apiSlice} from "@/redux/services/apiSlice";
export type Profile={email:string;username:string;first_name:string;last_name:string;image_url?:string};
export const sessionApi=apiSlice.enhanceEndpoints({addTagTypes:["Session"]}).injectEndpoints({endpoints:b=>({
 profile:b.query<Profile,void>({query:()=>"permissions/profile/",providesTags:["Session"]}),
 updateProfile:b.mutation<Profile,{first_name:string;last_name:string}>({query:body=>({url:"permissions/profile/",method:"PATCH",body}),invalidatesTags:["Session"]}),
 login:b.mutation<unknown,{email:string;password:string}>({query:body=>({url:"jwt/create/",method:"POST",body}),invalidatesTags:["Session"]}),
 register:b.mutation<unknown,Record<string,string>>({query:body=>({url:"users/",method:"POST",body})}),
 logout:b.mutation<unknown,void>({query:()=>({url:"logout/",method:"POST"}),invalidatesTags:["Session"]}),
 password:b.mutation<unknown,Record<string,string>>({query:body=>({url:"permissions/change-password/",method:"POST",body})}),
})});
export const {useProfileQuery,useUpdateProfileMutation,useLoginMutation,useRegisterMutation,useLogoutMutation,usePasswordMutation}=sessionApi;
export function useAuthenticated(){return !!useProfileQuery().data;}
