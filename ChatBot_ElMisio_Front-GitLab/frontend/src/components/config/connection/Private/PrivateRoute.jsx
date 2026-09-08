import { useLocation } from "react-router-dom";
import { useEffect, useState } from "react";
import NoAccess from "../../../../pages/NotPages/NotAccess/NotAccess.jsx";
import { getUserData } from "../../Auth/Encode.jsx";
import PermisionAccess from "./Access.jsx";

const ProtectedRoute = ({ element }) => {
  const location = useLocation();
  const [user, setUser] = useState(null);

  useEffect(() => {
    const storedUser = getUserData();
    setUser(storedUser);
  }, [location.pathname]);

  const currentPath = location.pathname.trim();

  if (currentPath === "/Inicio_Sesion") {
    return element;
  }

  const userRole = user?.role;
  const rolePermissions = Object.values(PermisionAccess).find(
    (perm) => perm.role === userRole
  );

  console.log("=== DEBUG PROTECTED ROUTE ===");
  console.log("Ruta actual: '", currentPath, "'");
  console.log("Rol del usuario:", userRole);
  console.log("Permisos del rol:", rolePermissions?.PagesPermisons);
  console.log("==============================");

  if (!user) return <NoAccess />;

  const hasAccess = rolePermissions?.PagesPermisons?.includes(currentPath);

  return hasAccess ? element : <NoAccess />;
};


export default ProtectedRoute;