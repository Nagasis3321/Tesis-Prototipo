import { Routes } from "@angular/router";
import { adminGuard, adminGuestGuard } from "./admin.guard";
import { AppShellComponent } from "./shell/app-shell.component";
import { ADMIN_NAV, PARTICIPANT_NAV } from "./lab-nav";
import { ChatViewComponent } from "./views/chat/chat.view";
import { InicioViewComponent } from "./views/inicio/inicio.view";
import { FichaViewComponent } from "./views/ficha/ficha.view";
import { ResumenViewComponent } from "./views/resumen/resumen.view";
import { FeedbackViewComponent } from "./views/feedback/feedback.view";
import { PanelViewComponent } from "./views/panel/panel.view";
import { UsuariosViewComponent } from "./views/usuarios/usuarios.view";
import { BancoViewComponent } from "./views/banco/banco.view";
import { TrazasViewComponent } from "./views/trazas/trazas.view";
import { SaludViewComponent } from "./views/salud/salud.view";
import { ContextosViewComponent } from "./views/contextos/contextos.view";
import { AnalisisViewComponent } from "./views/analisis/analisis.view";
import { ExportacionViewComponent } from "./views/exportacion/exportacion.view";
import { HipotesisViewComponent } from "./views/hipotesis/hipotesis.view";
import { LoginViewComponent } from "./views/login/login.view";

export const routes: Routes = [
  { path: "", redirectTo: "/participante/inicio", pathMatch: "full" },
  {
    path: "participante",
    component: AppShellComponent,
    data: {
      area: "Participante",
      hint: "Inicio, registro, chat, resumen y cierre.",
      items: PARTICIPANT_NAV,
      bare: true,
    },
    children: [
      { path: "", redirectTo: "inicio", pathMatch: "full" },
      { path: "inicio", component: InicioViewComponent },
      { path: "consentimiento", redirectTo: "inicio" },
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
          { path: "salud", component: SaludViewComponent },
          { path: "usuarios", component: UsuariosViewComponent },
          { path: "muestreo", redirectTo: "panel" },
          { path: "banco", component: BancoViewComponent },
          { path: "trazas", component: TrazasViewComponent },
          { path: "contextos", component: ContextosViewComponent },
          { path: "resultados", redirectTo: "analisis" },
          { path: "analisis", component: AnalisisViewComponent },
          { path: "tablas", redirectTo: "exportacion" },
          { path: "exportacion", component: ExportacionViewComponent },
          { path: "hipotesis", component: HipotesisViewComponent },
        ],
      },
    ],
  },
  { path: "inicio", redirectTo: "/participante/inicio" },
  { path: "consentimiento", redirectTo: "/participante/inicio" },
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
  { path: "contextos", redirectTo: "/administracion/contextos" },
  { path: "resultados", redirectTo: "/administracion/analisis" },
  { path: "tablas", redirectTo: "/administracion/tablas" },
  { path: "exportacion", redirectTo: "/administracion/exportacion" },
  { path: "hipotesis", redirectTo: "/administracion/hipotesis" },
  { path: "admin", redirectTo: "/administracion" },
  { path: "admin/panel", redirectTo: "/administracion/panel" },
  { path: "admin/usuarios", redirectTo: "/administracion/usuarios" },
  { path: "admin/muestreo", redirectTo: "/administracion/muestreo" },
  { path: "admin/banco", redirectTo: "/administracion/banco" },
  { path: "admin/trazas", redirectTo: "/administracion/trazas" },
  { path: "admin/contextos", redirectTo: "/administracion/contextos" },
  { path: "admin/resultados", redirectTo: "/administracion/analisis" },
  { path: "admin/tablas", redirectTo: "/administracion/tablas" },
  { path: "admin/exportacion", redirectTo: "/administracion/exportacion" },
  { path: "admin/hipotesis", redirectTo: "/administracion/hipotesis" },
];
