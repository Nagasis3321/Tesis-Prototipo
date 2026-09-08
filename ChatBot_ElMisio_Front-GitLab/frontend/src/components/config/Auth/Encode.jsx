import { useEffect } from "react";
import { useLocation } from "react-router-dom";
import { getToken } from "./AuthService.jsx";
import { jwtDecode } from "jwt-decode";

const Encode = () => {
  const location = useLocation();

  useEffect(() => {
    const token = getToken();
    if (!token) {
      localStorage.removeItem("userData");
      return;
    }

    try {
      const decoded = jwtDecode(token);
      console.log("Token decodificado:", decoded);
      const userData = {
        nick: decoded.nick,
        role: decoded.role,
        idUser: decoded.idUser,
        idrole: decoded.idRol,
        email: decoded.sub
      };
      localStorage.setItem("userData", JSON.stringify(userData));
      console.log("Usuario guardado:", userData);
    } catch (error) {
      console.error("Fallo al decodificar el token:", error);
      localStorage.removeItem("userData");
    }
  }, [location.pathname]);

  return null;
};

export default Encode;

export const getUserData = () => {
  const data = localStorage.getItem("userData");
  return data ? JSON.parse(data) : null;
};
