import { apiSlice } from "../../../Api/ApiSlice";

export const authApi = apiSlice.injectEndpoints({
  endpoints: (builder) => ({
    recover: builder.mutation({
      query: (data) => ({
        url: "/user/recover-password",
        method: "POST",
        body: JSON.stringify(data),
        headers: {
          "Content-Type": "application/json"
        }
      })
    })
  })
});

export const { useRecoverMutation } = authApi;