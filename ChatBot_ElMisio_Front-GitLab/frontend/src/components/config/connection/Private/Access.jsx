const PermisionAccess = {
  AdminManage: {
    id_role: "1",
    role: "admin",
    PagesPermisons: ["/Panel_Principal", "/FAQS", "/Historial_Chat", "/Organismos", "/Reportes"],
  },
  UserManage: {
    id_role: "2",
    role: "user",
    PagesPermisons: ["/Chat-Bot"]
  }
};

export default PermisionAccess;