const NoAccess = () => {
  return (
    <div style={{ textAlign: "center", marginTop: "100px" }}>
      <h1>Acceso Denegado</h1>
      <p>No tienes permisos para acceder a esta página.</p>
      <button type="button" onClick={() => window.history.back()}>
        Volver
      </button>
    </div>
  );
};

export default NoAccess;