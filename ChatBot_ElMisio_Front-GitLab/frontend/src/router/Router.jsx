import Login from "../pages/User/authPortal.jsx";
import Dashboard from "../pages/DashBoard/dashboard.jsx";
import ChatBot from "../pages/ChatBot/chatbot.jsx";
import FAQS from "../pages/FAQS/FAQS.jsx";
import HistoryChat from "../pages/HistoryChat/HistoryChat.jsx";
import Organism from "../pages/Organism/Organism.jsx";
import Report from "../pages/Report/Report.jsx";
import ProtectedRoute from "../components/config/connection/Private/PrivateRoute.jsx";
import NoAccess from "../pages/NotPages/NotAccess/NotAccess.jsx";
import AutoLogout from "../components/config/Auth/AutoLogout.jsx";
import AuthGate from "../components/config/Guards/AuthGate.jsx";
import Encode from "../components/config/Auth/Encode.jsx";
import Layout from "../components/Layout/Layout.jsx";
import { Routes, Route, Navigate } from "react-router-dom";

const Router = () => {
  return (
    <>
      <Encode />
      <Routes>
        <Route path="/" element={<Navigate to="/Inicio_Sesion" replace />} />
        <Route
          path="/Inicio_Sesion"
          element={
            <>
              <AutoLogout />
              <Login />
            </>
          }
        />
        <Route path="/NoAccess" element={<NoAccess />} />
        <Route element={<Layout />}>
          <Route
            path="/Panel_Principal"
            element={
              <AuthGate>
                <Dashboard />
              </AuthGate>
            }
          />
          <Route
            path="/Chat-Bot"
            element={
              <AuthGate>
                <ChatBot />
              </AuthGate>
            }
          />
          <Route path="/FAQS" element={<ProtectedRoute element={<FAQS />} />} />
          <Route
            path="/Historial_Chat"
            element={<ProtectedRoute element={<HistoryChat />} />}
          />
          <Route
            path="/Organismos"
            element={<ProtectedRoute element={<Organism />} />}
          />
          <Route
            path="/Reportes"
            element={<ProtectedRoute element={<Report />} />}
          />
        </Route>
      </Routes>
    </>
  );
};

export default Router;
