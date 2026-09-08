import { z } from "zod";

export const registerSchema = z
  .object({
    email: z
      .string()
      .email("Correo inválido")
      .min(1, "El correo es obligatorio"),
    first_name: z.string().min(1, "El nombre es obligatorio"),
    last_name: z.string().min(1, "El apellido es obligatorio"),
    account_name: z.string().min(1, "El nombre de usuario es obligatorio"),
    password: z
      .string()
      .regex(
        /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?&])[A-Za-z\d@$!%*?&]{6,}$/,
        "La contraseña debe tener al menos 6 caracteres, una mayúscula, un número y un carácter especial"
      ),
    confirm_password: z
      .string()
      .min(6, "La contraseña debe tener al menos 6 caracteres")
  })
  .refine((data) => data.password === data.confirm_password, {
    message: "Las contraseñas no coinciden",
    path: ["confirm_password"]
  });