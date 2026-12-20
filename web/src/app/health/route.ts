/** Tells the platform that the server answers. It says nothing about the API, which has its own check. */
export function GET() {
  return new Response("alive");
}
