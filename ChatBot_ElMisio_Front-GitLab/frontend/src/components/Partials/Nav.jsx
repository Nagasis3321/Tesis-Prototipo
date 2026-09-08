import { clearToken } from "../../components/config/Auth/AuthService.jsx";
import { useNavigate } from "react-router-dom";
import PermisionAccess from "../config/connection/Private/Access.jsx";

const Nav = () => {
  const navigate = useNavigate();

  const onclickColorSet = () => {
    document.body.classList.toggle("dark-mode");
  };

  const CloseSesion = () => {
    navigate("/Inicio_Sesion");
    clearToken();
    localStorage.removeItem("userData"); 
    localStorage.removeItem("token");   
  };

   const userData = JSON.parse(localStorage.getItem("userData"));
  const currentRoleName = userData?.role;

  const isAdmin = currentRoleName === "admin";
  const adminPages = PermisionAccess.AdminManage.PagesPermisons;

  return (
    <nav
      className="d-flex flex-column h-100 rounded-5 mx-3 pt-3"
      style={{ backgroundColor: "#006CB3" }}
    >
      {isAdmin && (
        <div className="d-flex flex-column gap-2 mb-4 px-3">
          {adminPages.map((route, idx) => (
            <button
              key={idx}
              type="button"
              className="btn btn-light text-start"
              onClick={() => navigate(route)}
            >
              {route.replace("/", "").replace(/_/g, " ")}
            </button>
          ))}
        </div>
      )}

      <div style={{ marginTop: "auto", paddingBottom: "60px" }}>
        <div className="d-flex flex-column gap-2 px-3">
          <button type="button" onClick={onclickColorSet}>
            Tema
          </button>
          <button type="button">Configuración</button>
          <button onClick={CloseSesion} type="button">
            Cerrar Sesión
          </button>
        </div>
      </div>
    </nav>
  );
};


export default Nav;
