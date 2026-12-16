# Public client on Vercel

Run the Vercel CLI from the monorepo root. Select the rychi-handcrafting
project with Next.js, Node 24 and root directory `client`. Install with
`cd .. && npm ci --workspace client` and build with `npm run build`.
The root lockfile is required. Keep the Docker backend and admin private.

Configure both preview and production with an HTTPS `BACKEND_URL`,
a server-only `BACKEND_GATEWAY_TOKEN`, a secret `REVALIDATE_TOKEN`
and the canonical `NEXT_PUBLIC_SITE_URL` without a trailing slash.
Use separate revalidation secrets for preview and production.
Never put gateway credentials in a URL or a public variable.

Use `vercel deploy --environment preview` and verify both language
catalogs, details, photos and assistance before `vercel deploy --prod`.
Check that the CLI reports Preview, especially on a newly created project.
The build fails if no charms can be retrieved. Check gateway connectivity
and authentication before retrying. For an existing release, restore the
last known good production deployment from the Vercel dashboard.

When the GitHub integration is connected, main is the production branch.
For private repositories, check that the author of the pushed commit
has access to the Vercel team. Keep preview credentials limited to trusted
contributors. Never disable deployment protection to test a preview.
