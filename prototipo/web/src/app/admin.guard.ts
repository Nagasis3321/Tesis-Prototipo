import { inject } from "@angular/core";
import { CanActivateFn, Router } from "@angular/router";
import { AdminAuthService } from "./admin-auth.service";
import { clientError, formatErrorForUi } from "./error-report";

export const adminGuard: CanActivateFn = async () => {
  const auth = inject(AdminAuthService);
  const router = inject(Router);
  if (auth.hasAccess()) {
    return true;
  }
  if (await auth.tryRefresh()) {
    return true;
  }
  return router.createUrlTree(["/administracion/login"], {
    queryParams: { reason: "AUTH_FRONTEND_GUARD_BLOCKED" },
    // state no viaja en UrlTree; el reason en query basta para UI
  });
};

export const adminGuestGuard: CanActivateFn = () => {
  const auth = inject(AdminAuthService);
  const router = inject(Router);
  if (auth.hasAccess()) {
    return router.createUrlTree(["/administracion/panel"]);
  }
  return true;
};

/** Texto canónico si el login llega con reason=AUTH_FRONTEND_GUARD_BLOCKED. */
export function adminGuardBlockedMessage(): string {
  return formatErrorForUi(clientError("AUTH_FRONTEND_GUARD_BLOCKED"));
}
