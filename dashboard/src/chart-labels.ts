import type { Selection } from 'd3';

type Point = { x: number; y: number };
type Marker = Point & { radius: number };
// offsets：標籤相對錨點的垂直位置，依序試到放得下為止；沒給就用預設的上下交錯
// alternates：錨點附近都放不下時，再改試這些位置（例如大跌段的中間）
// right：這個標籤可以用到的右界，沒給就是 bounds.right（例如國安基金標籤可以用到圖右側的留白）
type Label = Point & { day: number; text: string; priority: number; manual: boolean; offsets?: readonly number[]; alternates?: readonly Point[]; right?: number };
export type Box = { left: number; top: number; right: number; bottom: number };

const overlaps = (a: Box, b: Box) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;

function crossesPriceLine(box: Box, points: readonly Point[]) {
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1], b = points[i];
    if (b.x < box.left) continue;
    if (a.x > box.right) break;
    // Check only the part of the segment within the label's horizontal bounds.
    const slope = a.x === b.x ? 0 : (b.y - a.y) / (b.x - a.x);
    const leftY = a.y + (Math.max(a.x, box.left) - a.x) * slope;
    const rightY = b.y - (b.x - Math.min(b.x, box.right)) * slope;
    if (Math.min(leftY, rightY) <= box.bottom && Math.max(leftY, rightY) >= box.top) return true;
  }
  return false;
}

// avoid：標籤不能蓋到的其他方框（例如軌道標題）。回傳放得下的標籤（例如只替放得下的標籤畫點）
export function drawChartLabels(svg: Selection<SVGSVGElement, unknown, null, undefined>, labels: Label[],
  markers: readonly Marker[], bounds: Box, priceLine: readonly Point[], avoid: readonly Box[] = []) {
  const markerBoxes = [...markers.map(({ x, y, radius }) => ({ left: x - radius, top: y - radius, right: x + radius, bottom: y + radius })), ...avoid];
  const placed: { label: Label; box: Box }[] = [];
  const candidates = labels.filter(({ text }) => text).sort((a, b) => a.priority - b.priority || a.day - b.day);
  svg.append('g').attr('aria-hidden', 'true').selectAll<SVGTextElement, unknown>('text').data(candidates).join('text')
    .attr('class', 'lb-chart-label').attr('text-anchor', 'middle')
    .attr('data-manual', ({ manual }) => manual ? '' : null).text(({ text }) => text)
    .each(function (label) {
      const ink = this.getBBox(), padding = 3;
      const minX = bounds.left - ink.x + padding, maxX = (label.right ?? bounds.right) - ink.x - ink.width - padding;
      const redundant = placed.some(({ label: other }) => other.day === label.day || (other.text === label.text &&
        (Math.abs(other.day - label.day) <= 20 || Math.abs(other.x - label.x) < ink.width + 8)));
      if (!ink.width || minX > maxX || redundant) { this.remove(); return; }
      for (const anchor of [label, ...(label.alternates ?? [])]) {
      const x = Math.min(Math.max(anchor.x, minX), maxX);
      for (const offset of label.offsets ?? [-14, 20, -28, 34, -42, 48]) {
        const y = anchor.y + offset;
        const box = { left: x + ink.x - padding, right: x + ink.x + ink.width + padding,
          top: y + ink.y - padding, bottom: y + ink.y + ink.height + padding };
        if (box.top < bounds.top || box.bottom > bounds.bottom) continue;
        if (placed.some((other) => overlaps(box, other.box)) || markerBoxes.some((marker) => overlaps(box, marker))) continue;
        if (crossesPriceLine(box, priceLine)) continue;
        this.setAttribute('x', String(x));
        this.setAttribute('y', String(y));
        placed.push({ label, box });
        return;
      }
      }
      this.remove();
    });
  return placed.map(({ label }) => label);
}
