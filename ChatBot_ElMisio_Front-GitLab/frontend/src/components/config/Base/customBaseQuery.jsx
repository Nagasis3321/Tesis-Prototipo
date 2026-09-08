import { fetchBaseQuery } from '@reduxjs/toolkit/query/react';
import { getToken } from '../Auth/AuthService.jsx'; 

let API_BASE_URL = '';

if (window.location.hostname === 'localhost') {
  API_BASE_URL = `${import.meta.env.VITE_BACKEND_LOCAL_URL}` + `${import.meta.env.VITE_BACKEND_LOCAL_PORT_URL}`;
} else {
  API_BASE_URL = `${import.meta.env.VITE_BACKEND_SERVER_URL}`;
}
console.log('Custom baseQuery module cargado');
console.log(API_BASE_URL);
console.log(import.meta.env.VITE_ENV_USE);

const customBaseQuery = fetchBaseQuery({
  baseUrl: API_BASE_URL,
  prepareHeaders: (headers, { getState }) => {
   
    headers.set('Access-Control-Allow-Origin', '*');
    headers.set('Access-Control-Allow-Methods', 'GET,PUT,POST,DELETE');
    headers.set('Access-Control-Allow-Headers', 'Content-Type');

    const token = getToken();
    if (token) {
      headers.set('Authorization', `Bearer ${token}`);
    }

    return headers;
  },
});

export default customBaseQuery;
