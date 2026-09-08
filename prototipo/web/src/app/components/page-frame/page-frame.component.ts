import { Component, Input } from "@angular/core";
import { PageChip } from "../../lab.types";

@Component({
  selector: "app-page-frame",
  standalone: true,
  templateUrl: "./page-frame.component.html",
  styleUrl: "./page-frame.component.css",
})
export class PageFrameComponent {
  @Input({ required: true }) kicker = "";
  @Input({ required: true }) title = "";
  @Input() lead = "";
  @Input() chips: PageChip[] = [];
  @Input() fill = false;
  @Input() wide = false;
}
