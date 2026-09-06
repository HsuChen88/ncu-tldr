FROM node:22-alpine@sha256:c610fcdfb1d5b4740dd70c284ed3cb16bb857e0f7166196e36a5501df7a3aa32 AS base

WORKDIR /app/

RUN corepack enable pnpm


FROM base AS dev

COPY package.json pnpm-lock.yaml* ./

RUN pnpm install

COPY . ./

EXPOSE 5173

CMD ["pnpm", "run", "dev", "--host"]


FROM base AS build

COPY package.json pnpm-lock.yaml* ./

RUN pnpm install --frozen-lockfile

COPY . ./

RUN pnpm run build


FROM nginxinc/nginx-unprivileged:alpine-slim@sha256:021f32b23e2bfc8610ccdec499b709625dcee1369884d7a51bd8a23a3accb301 AS prod

COPY --chown=nginx:nginx nginx.conf /etc/nginx/conf.d/default.conf

COPY --chown=nginx:nginx --from=build /app/dist/ /usr/share/nginx/html/

EXPOSE 8080

USER nginx

CMD ["nginx", "-g", "daemon off;"]
