import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useRecoverMutation } from "../../components/config/connection/service/Acount/RecoverPetition.jsx";
import { recoverSchema } from "../../components/custom/schema/Acount/recoverSchema.jsx";
import SmallModal from "../../components/custom/ui/Modal/smallModal.jsx";
import { useState } from "react";

const RecoverPassword = () => {
  const {
    register,
    handleSubmit,
    formState: { errors }
  } = useForm({
    resolver: zodResolver(recoverSchema)
  });

  const [OpenMessageModal, setOpenMessageModal] = useState(false);

  const [recover, { isLoading }] = useRecoverMutation();

  const onSubmit = async (data) => {
    try {
      await recover(data);
      setOpenMessageModal(true);
    } catch (error) {
      console.error("Error al recuperar la contraseña:", error);
    }
  };

  return (
    <>
      <form onSubmit={handleSubmit(onSubmit)}>
        <div className="d-flex col-6 flex-column">
          <label htmlFor="email">Correo</label>
          <input
            id="email"
            type="email"
            {...register("email")}
            disabled={isLoading}
          />
          {errors.email && (
            <span className="text-danger">{errors.email.message}</span>
          )}
        </div>
        <SmallModal
          isOpen={OpenMessageModal}
          onClose={() => setOpenMessageModal(false)}
          title="Recuperación de contraseña"
          body={
            <>
              <div className="d-flex flex-column align-items-center">
                <p>
                  Si el correo ingresado está registrado, te hemos enviado un
                  enlace para recuperar tu contraseña. Por favor, revisa tu
                  bandeja de entrada.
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
        <button type="submit" disabled={isLoading}>
          {isLoading ? "Enviando..." : "Enviar"}
        </button>
      </form>
    </>
  );
};
export default RecoverPassword;