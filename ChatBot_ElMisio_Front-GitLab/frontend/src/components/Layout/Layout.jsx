import { Outlet } from "react-router-dom";
import Header from "../Partials/header";
import Nav from "../Partials/Nav";

const Layout = () => {
  return (
    <div className="container-fluid vh-100">
      <div className="row h-100">
        <nav className="col-2 text-white p-0">
          <Nav />
        </nav>
        <div className="col-10 d-flex flex-column p-0">
          <header className="border-bottom">
            <Header />
          </header>
          <main className="flex-grow-1 h-100 overflow-auto p-3">
            <Outlet />
          </main>
        </div>
      </div>
    </div>
  );
};

export default Layout;