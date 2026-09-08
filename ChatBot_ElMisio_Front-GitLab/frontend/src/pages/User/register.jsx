import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useRegisterMutation } from "../../components/config/connection/service/Acount/RegisterPetition.jsx";
import SmallModal from "../../components/custom/ui/Modal/smallModal.jsx";
import { registerSchema } from "../../components/custom/schema/Acount/registerSchema.jsx";

const RegisterForm = () => {
  const [OpenMessageModal, setOpenMessageModal] = useState(false);
  const [eyeOpen, setEyeOpen] = useState(false);
  const [eyeConfirmOpen, setEyeConfirmOpen] = useState(false);
  const {
    register,
    handleSubmit,
    formState: { errors }
  } = useForm({
    resolver: zodResolver(registerSchema)
  });

  const [registerUser, { isLoading, isError, error, isSuccess }] =
    useRegisterMutation();

  const onSubmit = async (data) => {
    try {
      const res = await registerUser({
        first_name: data.first_name,
        last_name: data.last_name,
        email: data.email,
        password: data.password,
        account_name: data.account_name
      }).unwrap();
      if (res.status === "201") {
        setOpenMessageModal(true);
      }
    } catch (err) {
      console.error("Error al registrar:", err);
    }
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="col-6">
      <div className="d-flex flex-column">
        <label htmlFor="">Correo electrónico</label>
        <input type="email" {...register("email")} />
        {errors.email && <p style={{ color: "red" }}>{errors.email.message}</p>}
      </div>
      <div className="d-flex flex-column">
        <label htmlFor="">Nombre</label>
        <input type="text" {...register("first_name")} />
        {errors.first_name && (
          <p style={{ color: "red" }}>{errors.first_name.message}</p>
        )}
      </div>
      <div className="d-flex flex-column">
        <label htmlFor="">Apellido</label>
        <input type="text" {...register("last_name")} />
        {errors.last_name && (
          <p style={{ color: "red" }}>{errors.last_name.message}</p>
        )}
      </div>
      <div className="d-flex flex-column">
        <label htmlFor="">Nombre de Usuario</label>
        <input type="text" {...register("account_name")} />
        {errors.account_name && (
          <p style={{ color: "red" }}>{errors.account_name.message}</p>
        )}
      </div>
      <div className="d-flex flex-column">
        <label htmlFor="">Contraseña</label>
        <input type={eyeOpen ? "text" : "password"} {...register("password")} />
        {errors.password && (
          <p style={{ color: "red" }}>{errors.password.message}</p>
        )}
        <button type="button" onClick={() => setEyeOpen(!eyeOpen)}>
          {eyeOpen ? "Ocultar" : "Mostrar"}
        </button>
      </div>
      <div className="d-flex flex-column">
        <label htmlFor="">Confirmar Contraseña</label>
        <input
          type={eyeConfirmOpen ? "text" : "password"}
          {...register("confirm_password")}
        />
        {errors.confirm_password && (
          <p style={{ color: "red" }}>{errors.confirm_password.message}</p>
        )}
        <button
          type="button"
          onClick={() => setEyeConfirmOpen(!eyeConfirmOpen)}
        >
          {eyeConfirmOpen ? "Ocultar" : "Mostrar"}
        </button>
      </div>
      <div className="d-flex mt-3 flex-column">
        <button type="submit" disabled={isLoading}>
          {isLoading ? "Registrando..." : "Registrarse"}
        </button>
        <SmallModal
          isOpen={OpenMessageModal}
          onClose={() => setOpenMessageModal(false)}
          title="Registro Exitoso"
          body={
            <>
              <div className="d-flex flex-column align-items-center">
                <p>
                  ¡Tu cuenta ha sido creada exitosamente, ve a tu correo a
                  activarla!
                </p>
                <button
                  type="button"
                  onClick={() =>
                    window.open(
                      "https://mail.google.com/mail/u/0/#inbox",
                      "_blank"
                    )
                  }
                >
                  Ir a mi bandeja de entrada
                </button>
              </div>
            </>
          }
        />
        <button type="button" className="mt-3">
          Continuar con Google
        </button>
      </div>
      {isError && (
        <p style={{ color: "red" }}>
          Error: {error?.data?.message || "Ocurrió un error"}
        </p>
      )}
      {isSuccess && <p style={{ color: "green" }}>¡Registro exitoso!</p>}
    </form>
  );
};

export default RegisterForm;