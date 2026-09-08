import { apiSlice } from "../../../Api/ApiSlice";

export const authApi = apiSlice.injectEndpoints({
  endpoints: (builder) => ({
    google: builder.mutation({
      query: (data) => ({
        url: "/user/google/",
        method: "POST",
        body: JSON.stringify(data),
        headers: {
          "Content-Type": "application/json"
        }
      })
    })
  })
});

export const { GoogleMutation } = authApi;