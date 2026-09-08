import { MisioLogo } from "../../assets/icons/LoginLogo.jsx";
import { getUserData } from "../../components/config/Auth/Encode.jsx";
import { useEffect, useState } from "react";

const Header = () => {
  const [user, setUser] = useState(null);

  useEffect(() => {
    const data = getUserData();
    setUser(data);
  }, []);

  return (
    <div className="d-flex flex-column justify-content-between">
      <div className="d-flex mt-4 justify-content-between col-12">
        <div className="col-6 ps-5">
          <div className="d-flex">
            <div>
              <MisioLogo />
            </div>
            <div className="ms-2">
              <p className="fw-bolder fs-4">El Misio</p>
              <p>Asistente Virtual</p>
            </div>
          </div>
        </div>
        <div className="col-6 d-flex justify-content-end pe-5">
          <p className="border border-1 d-flex fw-bolder justify-content-center align-items-center rounded-5 mb-5 px-5">
            {user ? <>¡Bienvenido {user.nick}!</> : <>Cargando...</>}
          </p>
        </div>
      </div>
    </div>
  );
};

export default Header;
