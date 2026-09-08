import { Injectable, inject, signal } from "@angular/core";
import { HttpClient, HttpRequest } from "@angular/common/http";
import { firstValueFrom } from "rxjs";

const ACCESS_KEY = "prototipo.admin.access";
const REFRESH_KEY = "prototipo.admin.refresh";
const USER_KEY = "prototipo.admin.user";

interface TokenResponse {
  access_token: string;
  refresh_token: string;
  expires_in: number;
  username: string;
  token_type: string;
}

@Injectable({ providedIn: "root" })
export class AdminAuthService {
  private http = inject(HttpClient);
  private readonly base = "/api/v1/auth";
  private refreshWait: Promise<boolean> | null = null;

  readonly username = signal(sessionStorage.getItem(USER_KEY) || "");

  accessToken(): string {
    return sessionStorage.getItem(ACCESS_KEY) || "";
  }

  hasAccess(): boolean {
    const token = this.accessToken();
    return !!token && jwtExpMs(token) > Date.now() + 5000;
  }

  hasRefresh(): boolean {
    return !!sessionStorage.getItem(REFRESH_KEY);
  }

  attach<T>(req: HttpRequest<T>): HttpRequest<T> {
    const token = this.accessToken();
    if (!token) {
      return req;
    }
    return req.clone({ setHeaders: { Authorization: `Bearer ${token}` } });
  }

  login(username: string, password: string): Promise<void> {
    return firstValueFrom(
      this.http.post<TokenResponse>(`${this.base}/login`, { username, password }),
    ).then((body: TokenResponse) => {
      this.store(body);
    });
  }

  tryRefresh(): Promise<boolean> {
    if (this.hasAccess()) {
      return Promise.resolve(true);
    }
    const refresh = sessionStorage.getItem(REFRESH_KEY);
    if (!refresh) {
      return Promise.resolve(false);
    }
    if (this.refreshWait) {
      return this.refreshWait;
    }
    const wait = firstValueFrom(
      this.http.post<TokenResponse>(`${this.base}/refresh`, { refresh_token: refresh }),
    )
      .then((body: TokenResponse) => {
        this.store(body);
        return true;
      })
      .catch(() => {
        this.clear();
        return false;
      })
      .finally(() => {
        this.refreshWait = null;
      });
    this.refreshWait = wait;
    return wait;
  }

  logout(): void {
    const refresh = sessionStorage.getItem(REFRESH_KEY) || "";
    if (refresh) {
      this.http.post(`${this.base}/logout`, { refresh_token: refresh }).subscribe({
        error: () => undefined,
      });
    }
    this.clear();
  }

  clear(): void {
    sessionStorage.removeItem(ACCESS_KEY);
    sessionStorage.removeItem(REFRESH_KEY);
    sessionStorage.removeItem(USER_KEY);
    this.username.set("");
  }

  private store(body: TokenResponse): void {
    sessionStorage.setItem(ACCESS_KEY, body.access_token);
    sessionStorage.setItem(REFRESH_KEY, body.refresh_token);
    sessionStorage.setItem(USER_KEY, body.username || "");
    this.username.set(body.username || "");
  }
}

function jwtExpMs(token: string): number {
  try {
    const payload = token.split(".")[1] || "";
    const b64 = payload.replace(/-/g, "+").replace(/_/g, "/");
    const pad = "=".repeat((4 - (b64.length % 4)) % 4);
    const json = JSON.parse(atob(b64 + pad));
    return Number(json.exp || 0) * 1000;
  } catch {
    return 0;
  }
}
