# A bad image for the smoke test: npm is gone but a pnpm is on the PATH, so only a per-name lookup finds it.
FROM node:26.12.1-trixie-slim@sha256:94816674c62774da0d099a947bf4613b9e1972a2733abd0d0cd80e795f8411d0
RUN rm -rf /usr/local/lib/node_modules/npm /usr/local/bin/npm /usr/local/bin/npx \
    && printf '#!/bin/sh\n' > /usr/local/bin/pnpm && chmod +x /usr/local/bin/pnpm
USER node
CMD ["node", "-e", "setInterval(() => {}, 1000)"]
