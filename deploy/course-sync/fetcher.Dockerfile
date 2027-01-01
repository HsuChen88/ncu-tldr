# syntax=docker/dockerfile:1.7
#
# ncu-course-fetcher, pinned to one upstream commit. Built by sync-courses.sh; the image
# only scrapes and writes data/all.json — it never talks to the NCU-TLDR API.
#
# Upgrade deliberately: change FETCHER_REF in sync-courses.sh to a reviewed commit SHA.

FROM node:22-bookworm-slim@sha256:c88745c2d38bc82ba20d2bdfdb18423b1d2b8968dbcfc6dbae140044ed14b31e

ARG FETCHER_REPO=https://github.com/RogelioKG/ncu-course-fetcher.git
ARG FETCHER_REF
ARG PNPM_VERSION=11.22.0

ADD --keep-git-dir=false ${FETCHER_REPO}#${FETCHER_REF} /app
WORKDIR /app

# tsx is a dev dependency but runs the script, so dev dependencies are installed too.
# HUSKY=0: the checkout has no .git, so the prepare hook has nothing to install.
RUN corepack enable \
    && corepack prepare "pnpm@${PNPM_VERSION}" --activate \
    && HUSKY=0 pnpm install --frozen-lockfile \
    && mkdir -p /app/data \
    && chown -R node:node /app/data

# development mode writes data/all.json instead of POSTing. The upstream env check
# requires API_URL and API_TOKEN even then; these values are never used.
ENV NODE_ENV=development \
    LOG_LEVEL=info \
    API_URL=http://unused.invalid \
    API_TOKEN=unused

USER node
CMD ["node", "--import", "tsx", "src/scripts/update.ts"]
