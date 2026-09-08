import { apiSlice } from "../../../Api/ApiSlice";

export const authApi = apiSlice.injectEndpoints({
  endpoints: (builder) => ({
    login: builder.mutation({
      query: (data) => {
        const formBody = new URLSearchParams();
        for (const key in data) {
          formBody.append(key, data[key]);
        }

        return {
          url: "/user/login",
          method: "POST",
          body: formBody.toString(),
          headers: {
            "Content-Type": "application/x-www-form-urlencoded"
          }
        };
      }
    })
  })
});

export const { useLoginMutation } = authApi;
