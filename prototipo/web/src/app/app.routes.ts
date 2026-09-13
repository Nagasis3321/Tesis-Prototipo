import { Routes } from "@angular/router";
import { adminGuard, adminGuestGuard } from "./admin.guard";
import { HomeComponent } from "./home/home.component";
import { AppShellComponent } from "./shell/app-shell.component";
import { ADMIN_NAV, PARTICIPANT_NAV } from "./lab-nav";
import { ChatViewComponent } from "./views/chat/chat.view";
import { ConsentimientoViewComponent } from "./views/consentimiento/consentimiento.view";
import { FichaViewComponent } from "./views/ficha/ficha.view";
import { ResumenViewComponent } from "./views/resumen/resumen.view";
import { FeedbackViewComponent } from "./views/feedback/feedback.view";
import { PanelViewComponent } from "./views/panel/panel.view";
import { UsuariosViewComponent } from "./views/usuarios/usuarios.view";
import { MuestreoViewComponent } from "./views/muestreo/muestreo.view";
import { BancoViewComponent } from "./views/banco/banco.view";
import { TrazasViewComponent } from "./views/trazas/trazas.view";
import { ResultadosViewComponent } from "./views/resultados/resultados.view";
import { TablasViewComponent } from "./views/tablas/tablas.view";
import { ExportacionViewComponent } from "./views/exportacion/exportacion.view";
import { HipotesisViewComponent } from "./views/hipotesis/hipotesis.view";
import { LoginViewComponent } from "./views/login/login.view";

export const routes: Routes = [
  { path: "", component: HomeComponent },
  {
    path: "participante",
    component: AppShellComponent,
    data: {
      area: "Participante",
      hint: "Te vamos guiando: consentimiento, datos, chat y cierre.",
      items: PARTICIPANT_NAV,
      bare: true,
    },
    children: [
      { path: "", redirectTo: "consentimiento", pathMatch: "full" },
      { path: "consentimiento", component: ConsentimientoViewComponent },
      { path: "ficha", component: FichaViewComponent },
      { path: "chat", component: ChatViewComponent },
      { path: "resumen", component: ResumenViewComponent },
      { path: "feedback", component: FeedbackViewComponent },
      { path: "briefing", redirectTo: "chat" },
      { path: "likert", redirectTo: "chat" },
      { path: "comparacion", redirectTo: "chat" },
    ],
  },
  {
    path: "administracion",
    children: [
      {
        path: "login",
        component: LoginViewComponent,
        canActivate: [adminGuestGuard],
      },
      {
        path: "",
        component: AppShellComponent,
        canActivate: [adminGuard],
        data: {
          area: "Administrador",
          hint: "Usuarios, respuestas, tokens y selecciones por técnica.",
          items: ADMIN_NAV,
        },
        children: [
          { path: "", redirectTo: "panel", pathMatch: "full" },
          { path: "panel", component: PanelViewComponent },
          { path: "usuarios", component: UsuariosViewComponent },
          { path: "muestreo", component: MuestreoViewComponent },
          { path: "banco", component: BancoViewComponent },
          { path: "trazas", component: TrazasViewComponent },
          { path: "resultados", component: ResultadosViewComponent },
          { path: "tablas", component: TablasViewComponent },
          { path: "exportacion", component: ExportacionViewComponent },
          { path: "hipotesis", component: HipotesisViewComponent },
        ],
      },
    ],
  },
  { path: "consentimiento", redirectTo: "/participante/consentimiento" },
  { path: "ficha", redirectTo: "/participante/ficha" },
  { path: "briefing", redirectTo: "/participante/chat" },
  { path: "chat", redirectTo: "/participante/chat" },
  { path: "resumen", redirectTo: "/participante/resumen" },
  { path: "likert", redirectTo: "/participante/chat" },
  { path: "comparacion", redirectTo: "/participante/chat" },
  { path: "feedback", redirectTo: "/participante/feedback" },
  { path: "panel", redirectTo: "/administracion/panel" },
  { path: "usuarios", redirectTo: "/administracion/usuarios" },
  { path: "muestreo", redirectTo: "/administracion/muestreo" },
  { path: "banco", redirectTo: "/administracion/banco" },
  { path: "trazas", redirectTo: "/administracion/trazas" },
  { path: "resultados", redirectTo: "/administracion/resultados" },
  { path: "tablas", redirectTo: "/administracion/tablas" },
  { path: "exportacion", redirectTo: "/administracion/exportacion" },
  { path: "hipotesis", redirectTo: "/administracion/hipotesis" },
  { path: "admin", redirectTo: "/administracion" },
  { path: "admin/panel", redirectTo: "/administracion/panel" },
  { path: "admin/usuarios", redirectTo: "/administracion/usuarios" },
  { path: "admin/muestreo", redirectTo: "/administracion/muestreo" },
  { path: "admin/banco", redirectTo: "/administracion/banco" },
  { path: "admin/trazas", redirectTo: "/administracion/trazas" },
  { path: "admin/resultados", redirectTo: "/administracion/resultados" },
  { path: "admin/tablas", redirectTo: "/administracion/tablas" },
  { path: "admin/exportacion", redirectTo: "/administracion/exportacion" },
  { path: "admin/hipotesis", redirectTo: "/administracion/hipotesis" },
];
