/** Hosting health check. Doesn't call the API, so a sleeping backend can't fail it. */
export function loader() {
  return new Response("ok", { headers: { "Content-Type": "text/plain" } });
}
