import { useLocation, useNavigate } from "react-router-dom";
import { useEffect, useState } from "react";
import { getUserData } from "../Auth/Encode.jsx";

export default function AuthGate({ children }) {
  const [loading, setLoading] = useState(true);
  const [authorized, setAuthorized] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  console.log(getUserData());
  useEffect(() => {
    const tryAuthorize = () => {
      const user = getUserData();
      if (!user) {
        console.log("[AuthGate] Esperando userData...");
        setTimeout(tryAuthorize, 100);
        return;
      }

      const role = user.role;
      const rutaAdmin = "/Panel_Principal";
      const rutaUser = "/Chat-Bot";

      if (location.pathname === "/Inicio_Sesion") {
        setLoading(false);
        setAuthorized(false);
        return;
      }

      if (
        (role === "admin" && location.pathname === rutaAdmin) ||
        (role === "user" && location.pathname === rutaUser)
      ) {
        setAuthorized(true);
        setLoading(false);
        return;
      }

      if (role === "admin") {
        navigate(rutaAdmin);
      } else if (role === "user") {
        navigate(rutaUser);
      } else {
        navigate("/Inicio_Sesion");
      }
    };

    tryAuthorize();
  }, [location]);

  console.log(
    "[AuthGate] Render, loading:",
    loading,
    "authorized:",
    authorized
  );

  if (loading) return <div>Cargando...</div>;
  if (!authorized) return null;

  return children;
}