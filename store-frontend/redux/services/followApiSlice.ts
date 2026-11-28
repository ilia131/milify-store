import {apiSlice} from "./apiSlice";
export const {useFollowArtistMutation,useGetArtistFollowersQuery,useIsFollowingQuery}=apiSlice.injectEndpoints({endpoints:b=>({
 followArtist:b.mutation<unknown,string>({query:id=>({url:`artists/${id}/follow/`,method:"POST"})}),
 getArtistFollowers:b.query<{followers_count:number},string>({query:id=>`artists/${id}/followers/`}),
 isFollowing:b.query<{is_following:boolean},string>({query:id=>`artists/${id}/is-following/`}),
})});
