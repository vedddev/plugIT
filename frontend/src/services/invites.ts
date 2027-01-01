/** The token goes after the "#", which browsers never send to a server or its logs. */
export function inviteLink(token: string, page: string = window.location.href): string {
  const { origin, pathname } = new URL(page);
  return `${origin}${pathname}#/register?invite=${encodeURIComponent(token)}`;
}

export function inviteFromSearch(search: string): string | null {
  return new URLSearchParams(search).get("invite");
}
