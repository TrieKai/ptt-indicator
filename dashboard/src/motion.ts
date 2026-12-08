const highlights = new WeakMap<Element, Animation>();

// 選到不同資料時短暫標出更新的位置。重畫或快速改選會先結束前一次提示。
export function highlightUpdate(element: Element, show = true) {
  highlights.get(element)?.cancel();
  highlights.delete(element);
  if (!show || !window.matchMedia('(prefers-reduced-motion: no-preference)').matches) return;
  const animation = element.animate?.(
    [{ backgroundColor: 'var(--lb-update-bg, var(--rule-2))' }, { backgroundColor: 'transparent' }],
    { duration: 180, easing: 'cubic-bezier(0.16, 1, 0.3, 1)' },
  );
  if (animation) highlights.set(element, animation);
}
