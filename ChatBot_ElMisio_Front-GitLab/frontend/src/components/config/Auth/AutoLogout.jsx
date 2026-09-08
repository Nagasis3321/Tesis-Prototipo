import { useEffect } from "react";
import { useLocation } from "react-router-dom";

const AutoLogout = () => {
  const location = useLocation();

  useEffect(() => {
    if (location.pathname === "/Inicio_Sesion") {
      localStorage.removeItem("token");
      localStorage.removeItem("userData");
      sessionStorage.clear();
      console.log("Logout automático en /Inicio_Sesion");
    }
  }, [location.pathname]);

  return null;
};

export default AutoLogout;