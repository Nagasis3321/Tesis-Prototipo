import { useNavigate } from "react-router-dom";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useLoginMutation } from "../../components/config/connection/service/Acount/LoginPetition.jsx";
import { saveToken } from "../../components/config/Auth/AuthService.jsx";
import { loginSchema } from "../../components/custom/schema/Acount/loginSchema.jsx";

const LoginForm = ({ setView }) => {
  const navigate = useNavigate();
  const [eyeOpen, setEyeOpen] = useState(false);
  const {
    register,
    handleSubmit,
    formState: { errors }
  } = useForm({
    resolver: zodResolver(loginSchema)
  });

  const [login, { isLoading, error }] = useLoginMutation();

  const onSubmit = async (data) => {
    try {
      const result = await login(data).unwrap();
      saveToken(result.access_token);
      console.log("inicio sesion exitoso:", result);
      navigate("/Chat-Bot");
    } catch (err) {
      console.error("el inicio sesion ha fallado:", err);
    }
  };

  return (
    <form
      className="col-12 d-flex flex-column"
      onSubmit={handleSubmit(onSubmit)}
    >
      <div className="d-flex flex-column col-6">
        <label htmlFor="email">Correo electrónico</label>
        <input type="email" id="email" {...register("email")} />
        {errors.email && <p style={{ color: "red" }}>{errors.email.message}</p>}
      </div>

      <div className="d-flex flex-column col-6">
        <label htmlFor="password">Contraseña</label>
        <input type={eyeOpen ? "text" : "password"} id="password" {...register("password")} />
        <button type="button" onClick={() => setEyeOpen(!eyeOpen)}>
          {eyeOpen ? "Ocultar" : "Mostrar"}
        </button>
        {errors.password && (
          <p style={{ color: "red" }}>{errors.password.message}</p>
        )}
      </div>

      <div className="d-flex mt-3 flex-column col-6">
        <button className="mb-3" type="submit" disabled={isLoading}>
          Iniciar Sesión
        </button>
        <button className="mb-3" type="button">
          Continuar con Google
        </button>
        <button
          className="mb-3 btn"
          type="button"
          onClick={() => setView("recover")}
        >
          Recuperar contraseña
        </button>
        {error && (
          <p style={{ color: "red" }}>
            Error: {error?.data?.message || "Fallo En intentar Iniciar Sesión"}
          </p>
        )}
      </div>
    </form>
  );
};

export default LoginForm;
