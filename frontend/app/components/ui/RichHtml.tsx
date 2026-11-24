/**
 * Admin-written HTML on the storefront: product descriptions, blog posts, pages.
 * The backend sanitises it with nh3 on save (D30, D33), so only allow-listed
 * tags and attributes, with no scripts, styles or event handlers, reach here.
 * One of the few places `dangerouslySetInnerHTML` is allowed (eslint.config.js).
 */
export function RichHtml({ html, className }: { html: string; className?: string }) {
  return <div className={className} dangerouslySetInnerHTML={{ __html: html }} />;
}
