declare module "rxjs" {
  export class Observable<T> {
    constructor(
      subscribe?: (subscriber: {
        next: (value: T) => void;
        error: (err: unknown) => void;
        complete: () => void;
      }) => void | (() => void),
    );
    subscribe(
      observer?:
        | ((value: T) => void)
        | {
            next?: (value: T) => void;
            error?: (err: unknown) => void;
            complete?: () => void;
          },
    ): { unsubscribe(): void };
    pipe<R>(...ops: unknown[]): Observable<R>;
  }
  export class Subject<T> {
    next(value: T): void;
    subscribe(fn: (value: T) => void): { unsubscribe(): void };
  }
  export function of<T>(value: T): Observable<T>;
  export function from<T>(input: Promise<T> | Observable<T>): Observable<T>;
  export function throwError(error: unknown): Observable<never>;
  export function firstValueFrom<T>(source: Observable<T>): Promise<T>;
}

declare module "rxjs/operators" {
  export function catchError<T>(
    selector: (err: unknown, caught: import("rxjs").Observable<T>) => import("rxjs").Observable<T>,
  ): unknown;
  export function switchMap<T, R>(
    project: (value: T) => import("rxjs").Observable<R> | Promise<R>,
  ): unknown;
}
