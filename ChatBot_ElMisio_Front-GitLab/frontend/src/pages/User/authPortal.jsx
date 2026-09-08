import { useState } from "react";
import LoginForm from "./login";
import RecoverPassword from "./recoverPassword.jsx";
import RegisterForm from "./register.jsx";
import loginImage from "../../assets/images/Login_Image.svg";
import { MisioLogo } from "../../assets/icons/LoginLogo.jsx";

const AuthPortal = () => {
  const [view, setView] = useState("login");

  return (
    <>
      <div className="col-12 d-flex">
        <div className="col-6">
          <img src={loginImage} alt="Login Image" />
        </div>

        <div className="col-6">
          <div className="d-flex col-12">
            <div>
              <MisioLogo />
            </div>
            <div className="d-flex flex-column">
              <p>El Misio</p>
              <p>Asistente Virtual</p>
            </div>
          </div>

          <div>
            <p>Bienvenido</p>
            <p>Inicia sesión o regístrate para comenzar a usar ElMisio</p>
          </div>

          <div>
            <button
              type="button"
              onClick={() => setView("login")}
              style={{
                backgroundColor: view === "login" ? "#1814F3" : "transparent",
                color: view === "login" ? "white" : "#1814F3",
                borderRadius: "0.5rem",
                marginRight: "0.5rem"
              }}
            >
              Iniciar sesión
            </button>
            <button
              type="button"
              onClick={() => setView("register")}
              style={{
                backgroundColor:
                  view === "register" ? "#1814F3" : "transparent",
                color: view === "register" ? "white" : "#1814F3",
                borderRadius: "0.5rem"
              }}
            >
              Registrarse
            </button>
          </div>
          {view === "login" && <LoginForm setView={setView} />}
          {view === "register" && <RegisterForm />}
          {view === "recover" && <RecoverPassword />}
        </div>
      </div>
    </>
  );
};
export default AuthPortal;