import { createApi } from '@reduxjs/toolkit/query/react';
import customBaseQuery from '../Base/customBaseQuery.jsx';

export const apiSlice = createApi({
  reducerPath: 'api',
  baseQuery: customBaseQuery,
  endpoints: () => ({}), 
});