// On narrow screens the main menu scrolls sideways; open it on the current page rather than the first item.
export function revealCurrent(nav = document.querySelector('header nav')) {
  const current = nav?.querySelector('[aria-current="page"]');
  if (current && nav.scrollWidth > nav.clientWidth)
    nav.scrollLeft = current.offsetLeft - nav.offsetLeft - (nav.clientWidth - current.offsetWidth) / 2;
}
revealCurrent();
