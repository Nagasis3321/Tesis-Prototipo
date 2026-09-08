import { apiSlice } from "../../../Api/ApiSlice";

export const authApi = apiSlice.injectEndpoints({
  endpoints: (builder) => ({
    chat: builder.mutation({
      query: (data) => ({
        url: "/answer/",
        method: "POST",
        body: JSON.stringify(data),
        headers: {
          "Content-Type": "application/json"
        }
      })
    })
  })
});

export const { useChatMutation } = authApi;
