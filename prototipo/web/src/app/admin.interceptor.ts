import { HttpErrorResponse, HttpInterceptorFn } from "@angular/common/http";
import { inject } from "@angular/core";
import { Router } from "@angular/router";
import { from, throwError } from "rxjs";
import { catchError, switchMap } from "rxjs/operators";
import { AdminAuthService } from "./admin-auth.service";
import { clientError, formatErrorForUi } from "./error-report";

export const adminAuthInterceptor: HttpInterceptorFn = (req, next) => {
  const auth = inject(AdminAuthService);
  const router = inject(Router);
  return next(auth.attach(req)).pipe(
    catchError((err: unknown) => {
      const httpErr = err as HttpErrorResponse;
      if (
        httpErr.status !== 401 ||
        req.url.includes("/v1/auth/") ||
        req.headers.has("X-Skip-Refresh")
      ) {
        return throwError(err);
      }
      return from(auth.tryRefresh()).pipe(
        switchMap((ok: boolean) => {
          if (!ok) {
            if (router.url.startsWith("/administracion") && !router.url.includes("/login")) {
              void router.navigate(["/administracion/login"], {
                queryParams: { reason: "AUTH_FRONTEND_SESSION_LOST" },
                state: {
                  errorBanner: formatErrorForUi(clientError("AUTH_FRONTEND_SESSION_LOST")),
                },
              });
            }
            return throwError(err);
          }
          const retry = auth.attach(req).clone({ setHeaders: { "X-Skip-Refresh": "1" } });
          return next(retry);
        }),
      );
    }),
  );
};
