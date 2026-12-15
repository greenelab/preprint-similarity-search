# Preprint Similarity Search client

## Local development and release

Use Node 24 and npm. Install the committed lock with `npm ci --ignore-scripts`.
Run `npm start` for a loopback-only preview and `npm run build` to populate
`build/`. The build uses Rsbuild. Public strings in .env ship to browsers.
Keep credentials out of client code and configuration.

Pull requests build with read-only repository permissions. Only pushes to master
publish the resulting artifact to gh-pages, in a separate job. Check the staged
site before merging. To roll back, revert the change and publish a fresh build.

The relative asset paths support deployment under /preprint-similarity-search/.
Check the plot and a synthetic text lookup in staging. The API must allow the
origin used by the client. The browser asks NCBI for matching public records.
