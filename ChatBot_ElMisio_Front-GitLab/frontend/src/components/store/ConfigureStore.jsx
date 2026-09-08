import { configureStore } from '@reduxjs/toolkit';
import { apiSlice } from '../../components/config/Api/ApiSlice.jsx';

export const store = configureStore({
  reducer: {
    [apiSlice.reducerPath]: apiSlice.reducer,
  },
  middleware: (getDefaultMiddleware) =>
    getDefaultMiddleware().concat(apiSlice.middleware),
});
