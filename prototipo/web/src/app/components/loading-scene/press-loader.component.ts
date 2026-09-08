import { Component } from "@angular/core";

@Component({
  selector: "app-press-loader",
  standalone: true,
  template: `
    <div class="wrapper" aria-hidden="true">
      <div class="press">
        <div class="holder"></div>
        <div class="lid"></div>
        <div class="carafe">
          <div class="drop"></div>
          <div class="spout"></div>
          <div class="contents">
            <div class="grounds"></div>
            <div class="water"></div>
          </div>
        </div>
        <div class="plunger">
          <div class="shaft">
            <div class="knob"></div>
          </div>
          <div class="filter"></div>
        </div>
      </div>
    </div>
  `,
  styleUrl: "./press-loader.component.css",
})
export class PressLoaderComponent {}
