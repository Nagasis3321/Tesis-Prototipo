import { Component, Input } from "@angular/core";
import { extractFacts, parseAnswer, RichBlock } from "../../answer-highlight";

@Component({
  selector: "app-answer-rich-text",
  standalone: true,
  template: `
    @if (showFacts && facts.length) {
      <ul class="facts">
        @for (fact of facts; track fact) {
          <li>{{ fact }}</li>
        }
      </ul>
    }
    <div class="prose">
      @for (block of blocks; track $index) {
        @if (block.type === "li") {
          <p class="li">
            @for (tok of block.tokens; track $index) {
              <span [class]="tok.kind">{{ tok.text }}</span>
            }
          </p>
        } @else {
          <p>
            @for (tok of block.tokens; track $index) {
              <span [class]="tok.kind">{{ tok.text }}</span>
            }
          </p>
        }
      }
    </div>
  `,
  styles: `
    :host {
      display: block;
      min-height: 0;
    }
    .facts {
      display: flex;
      flex-wrap: wrap;
      gap: 0.35rem;
      list-style: none;
      margin: 0.65rem 0 0.75rem;
      padding: 0;
    }
    .facts li {
      font-size: 0.72rem;
      letter-spacing: 0.02em;
      text-transform: uppercase;
      padding: 0.2rem 0.5rem;
      border-radius: 999px;
      background: color-mix(in srgb, var(--accent-local, #10a37f) 18%, transparent);
      color: var(--text);
      border: 1px solid color-mix(in srgb, var(--accent-local, #10a37f) 45%, #3a3a3a);
    }
    .prose p {
      margin: 0 0 0.7rem;
      line-height: 1.65;
      font-size: 0.98rem;
    }
    .prose p:last-child {
      margin-bottom: 0;
    }
    .li {
      padding-left: 0.85rem;
      position: relative;
    }
    .li::before {
      content: "";
      position: absolute;
      left: 0;
      top: 0.55em;
      width: 0.35rem;
      height: 0.35rem;
      border-radius: 50%;
      background: var(--accent-local, #10a37f);
    }
    .mark,
    .org,
    .num,
    .strong {
      font-weight: 650;
    }
    .org {
      color: var(--mark-org);
    }
    .num {
      color: var(--mark-num);
      font-variant-numeric: tabular-nums;
    }
    .mark {
      color: var(--mark-text);
      box-shadow: inset 0 -0.35em 0 var(--mark-wash);
    }
    .strong {
      color: var(--text);
    }
  `,
})
export class AnswerRichTextComponent {
  @Input() showFacts = true;
  @Input() set text(value: string) {
    this.blocks = parseAnswer(value || "");
    this.facts = extractFacts(value || "");
  }

  blocks: RichBlock[] = [];
  facts: string[] = [];
}
