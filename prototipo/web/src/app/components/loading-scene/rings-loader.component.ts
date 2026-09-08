import { Component } from "@angular/core";

@Component({
  selector: "app-rings-loader",
  standalone: true,
  template: `
    <div class="loader" aria-hidden="true">
      <div class="inner one"></div>
      <div class="inner two"></div>
      <div class="inner three"></div>
    </div>
  `,
  styles: `
    :host {
      display: grid;
      place-items: center;
      width: 100%;
      height: 100%;
      min-height: 0;
      overflow: hidden;
      container-type: size;
    }
    .loader {
      position: relative;
      width: min(7.5rem, 38cqw, 38cqh);
      height: min(7.5rem, 38cqw, 38cqh);
      border-radius: 50%;
      perspective: 800px;
    }
    .inner {
      position: absolute;
      box-sizing: border-box;
      width: 100%;
      height: 100%;
      border-radius: 50%;
    }
    .inner.one {
      left: 0;
      top: 0;
      animation: rotate-one 1s linear infinite;
      border-bottom: 4px solid var(--load-sky, #6cb6ff);
    }
    .inner.two {
      right: 0;
      top: 0;
      animation: rotate-two 1s linear infinite;
      border-right: 4px solid var(--load-sky-mid, #4a9eef);
    }
    .inner.three {
      right: 0;
      bottom: 0;
      animation: rotate-three 1s linear infinite;
      border-top: 4px solid var(--load-sky-light, #a8d4ff);
    }
    @keyframes rotate-one {
      0% {
        transform: rotateX(35deg) rotateY(-45deg) rotateZ(0deg);
      }
      100% {
        transform: rotateX(35deg) rotateY(-45deg) rotateZ(360deg);
      }
    }
    @keyframes rotate-two {
      0% {
        transform: rotateX(50deg) rotateY(10deg) rotateZ(0deg);
      }
      100% {
        transform: rotateX(50deg) rotateY(10deg) rotateZ(360deg);
      }
    }
    @keyframes rotate-three {
      0% {
        transform: rotateX(35deg) rotateY(55deg) rotateZ(0deg);
      }
      100% {
        transform: rotateX(35deg) rotateY(55deg) rotateZ(360deg);
      }
    }
    @media (prefers-reduced-motion: reduce) {
      .inner {
        animation: none !important;
      }
    }
  `,
})
export class RingsLoaderComponent {}
