import React, { useEffect } from "react";
import Router from "./router/Router.jsx";
import { Provider } from "react-redux";
import { store } from "./components/store/ConfigureStore.jsx";

function App() {
  return (
    <>
      <React.StrictMode>
        <Provider store={store}>
          <Router />
        </Provider>
      </React.StrictMode>
    </>
  );
}

export default App;
