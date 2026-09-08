import { inject } from "@angular/core";
import { CanActivateFn, Router } from "@angular/router";
import { AdminAuthService } from "./admin-auth.service";

export const adminGuard: CanActivateFn = async () => {
  const auth = inject(AdminAuthService);
  const router = inject(Router);
  if (auth.hasAccess()) {
    return true;
  }
  if (await auth.tryRefresh()) {
    return true;
  }
  return router.createUrlTree(["/administracion/login"]);
};

export const adminGuestGuard: CanActivateFn = () => {
  const auth = inject(AdminAuthService);
  const router = inject(Router);
  if (auth.hasAccess()) {
    return router.createUrlTree(["/administracion/panel"]);
  }
  return true;
};
